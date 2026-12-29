import base64
import hashlib
import os
import sys
import webbrowser
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

DEFAULT_OWNER = "01315921"
DEFAULT_REPO = "C-Users-Matheus-Campos-Desktop-am-cosmeticos"
DEFAULT_BRANCH = "main"
DEFAULT_SUBFOLDER = "am-cosmeticos"

SKIP_DIRS = {"__pycache__", "data", ".git", ".venv", "venv"}
SKIP_FILES = {".env", "DEPLOY_RENDER.bat", "INICIAR_LOJA.bat", "Thumbs.db", ".DS_Store"}
SKIP_EXTS = {".pyc", ".pyo", ".db", ".db-wal", ".db-shm"}


def git_blob_sha(data: bytes) -> str:
    header = f"blob {len(data)}\0".encode("utf-8")
    return hashlib.sha1(header + data).hexdigest()


def get_saved_token() -> str:
    load_dotenv(ENV_PATH, override=True)
    return (os.environ.get("GITHUB_TOKEN") or "").strip()


def save_env_var(key: str, value: str):
    lines = []
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines()
    found = False
    new_lines = []
    for line in lines:
        if line.strip().startswith(f"{key}="):
            new_lines.append(f"{key}={value}")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(new_lines).strip() + "\n", encoding="utf-8")
    os.environ[key] = value


def collect_local_files(subfolder: str) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    prefix = subfolder.strip("/")
    for root, dirs, filenames in os.walk(BASE_DIR):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in filenames:
            if fname in SKIP_FILES:
                continue
            fpath = Path(root) / fname
            if fpath.suffix.lower() in SKIP_EXTS:
                continue
            rel = fpath.relative_to(BASE_DIR).as_posix()
            remote_path = f"{prefix}/{rel}" if prefix else rel
            files[remote_path] = fpath.read_bytes()
    return files


def gh_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def run_deploy(token_override: str = "", commit_message: str = "Deploy rapido A&M Cosmeticos") -> dict:
    load_dotenv(ENV_PATH, override=True)
    owner = (os.environ.get("GITHUB_OWNER") or DEFAULT_OWNER).strip()
    repo = (os.environ.get("GITHUB_REPO") or DEFAULT_REPO).strip()
    branch = (os.environ.get("GITHUB_BRANCH") or DEFAULT_BRANCH).strip()
    subfolder = (os.environ.get("GITHUB_SUBFOLDER") or DEFAULT_SUBFOLDER).strip()
    render_hook = (os.environ.get("RENDER_DEPLOY_HOOK") or "").strip()

    token = (token_override or os.environ.get("GITHUB_TOKEN") or "").strip()
    if not token:
        raise ValueError("Token do GitHub não configurado.")

    if token_override:
        save_env_var("GITHUB_TOKEN", token)

    local_files = collect_local_files(subfolder)
    headers = gh_headers(token)
    api = f"https://api.github.com/repos/{owner}/{repo}"

    ref_resp = requests.get(f"{api}/git/ref/heads/{branch}", headers=headers, timeout=20)
    if ref_resp.status_code == 401:
        save_env_var("GITHUB_TOKEN", "")
        raise ValueError("Token do GitHub inválido ou expirado. Gere um novo token com permissão 'repo'.")
    if ref_resp.status_code != 200:
        raise RuntimeError(f"Erro ao acessar repositório {owner}/{repo} (HTTP {ref_resp.status_code}).")

    head_sha = ref_resp.json()["object"]["sha"]
    commit_resp = requests.get(f"{api}/git/commits/{head_sha}", headers=headers, timeout=20)
    commit_resp.raise_for_status()
    base_tree_sha = commit_resp.json()["tree"]["sha"]

    tree_resp = requests.get(f"{api}/git/trees/{base_tree_sha}?recursive=1", headers=headers, timeout=20)
    tree_resp.raise_for_status()
    remote_blobs = {
        item["path"]: item["sha"]
        for item in tree_resp.json().get("tree", [])
        if item.get("type") == "blob"
    }

    changed = []
    for path, content in local_files.items():
        if remote_blobs.get(path) != git_blob_sha(content):
            changed.append((path, content))

    commit_sha = head_sha
    changed_paths = [p for p, _ in changed]

    if changed:
        tree_entries = []
        for path, content in changed:
            blob_resp = requests.post(
                f"{api}/git/blobs",
                headers=headers,
                json={"content": base64.b64encode(content).decode("ascii"), "encoding": "base64"},
                timeout=30,
            )
            blob_resp.raise_for_status()
            tree_entries.append({"path": path, "mode": "100644", "type": "blob", "sha": blob_resp.json()["sha"]})

        new_tree_resp = requests.post(
            f"{api}/git/trees",
            headers=headers,
            json={"base_tree": base_tree_sha, "tree": tree_entries},
            timeout=30,
        )
        new_tree_resp.raise_for_status()

        new_commit_resp = requests.post(
            f"{api}/git/commits",
            headers=headers,
            json={"message": commit_message, "tree": new_tree_resp.json()["sha"], "parents": [head_sha]},
            timeout=20,
        )
        new_commit_resp.raise_for_status()
        commit_sha = new_commit_resp.json()["sha"]

        patch_resp = requests.patch(
            f"{api}/git/refs/heads/{branch}",
            headers=headers,
            json={"sha": commit_sha, "force": False},
            timeout=20,
        )
        patch_resp.raise_for_status()

    if render_hook:
        try:
            requests.post(render_hook, timeout=15)
        except Exception:
            pass

    return {
        "ok": True,
        "changed_count": len(changed_paths),
        "changed_files": changed_paths,
        "commit_sha": commit_sha[:7],
        "repo": f"{owner}/{repo}",
        "message": (
            f"{len(changed_paths)} arquivo(s) enviado(s)! O Render já está atualizando sua loja automaticamente."
            if changed_paths
            else "Todos os arquivos já estavam 100% sincronizados no GitHub/Render!"
        ),
    }


def cli_main():
    if "--dry-run" in sys.argv:
        files = collect_local_files(DEFAULT_SUBFOLDER)
        print(f"[DRY-RUN] {len(files)} arquivos prontos.")
        return

    token = get_saved_token()
    if not token:
        url = "https://github.com/settings/tokens/new?description=Deploy+AM+Cosmeticos&scopes=repo"
        print("Abra este link, clique em 'Generate token' e cole aqui:\n", url)
        try:
            webbrowser.open(url)
        except Exception:
            pass
        token = input("\nCole seu GitHub Token (ghp_...): ").strip()
    try:
        res = run_deploy(token_override=token)
        print("\n[SUCESSO]", res["message"])
    except Exception as exc:
        print("\n[ERRO]", exc)
        sys.exit(1)


if __name__ == "__main__":
    cli_main()
