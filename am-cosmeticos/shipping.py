import re
import unicodedata
import requests


def clean_cep(cep: str) -> str:
    return re.sub(r"\D", "", cep or "")


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", (text or "").strip().lower())
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def lookup_cep(cep: str) -> dict | None:
    digits = clean_cep(cep)
    if len(digits) != 8:
        return None
    try:
        resp = requests.get(f"https://viacep.com.br/ws/{digits}/json/", timeout=6)
        if resp.status_code == 200:
            data = resp.json()
            if not data.get("erro"):
                return {
                    "cep": data.get("cep", f"{digits[:5]}-{digits[5:]}"),
                    "address": data.get("logradouro", ""),
                    "neighborhood": data.get("bairro", ""),
                    "city": data.get("localidade", ""),
                    "state": data.get("uf", ""),
                }
    except Exception:
        pass
    return {
        "cep": f"{digits[:5]}-{digits[5:]}",
        "address": "",
        "neighborhood": "",
        "city": "",
        "state": "",
    }


def calculate_shipping_options(cep: str, subtotal: float, settings: dict) -> dict:
    digits = clean_cep(cep)
    if len(digits) != 8:
        raise ValueError("Informe um CEP válido com 8 dígitos.")

    info = lookup_cep(digits) or {"cep": f"{digits[:5]}-{digits[5:]}", "city": "", "state": ""}
    origin_digits = clean_cep(settings.get("origin_cep", "01310100"))
    free_threshold = float(settings.get("free_shipping_threshold", 149.90) or 149.90)
    local_city = settings.get("local_delivery_city", "São Paulo")
    local_fee = float(settings.get("local_delivery_fee", 12.90) or 12.90)

    # Regional pricing model based on Brazilian CEP prefix distance
    dest_region = int(digits[0])
    orig_region = int(origin_digits[0]) if len(origin_digits) == 8 else 0
    region_diff = abs(dest_region - orig_region)

    if region_diff == 0:
        pac_price, pac_days = 14.90, "3 a 5 dias úteis"
        sedex_price, sedex_days = 21.90, "1 a 2 dias úteis"
    elif region_diff <= 2:
        pac_price, pac_days = 18.90, "4 a 7 dias úteis"
        sedex_price, sedex_days = 28.90, "2 a 4 dias úteis"
    elif region_diff <= 5:
        pac_price, pac_days = 23.90, "6 a 9 dias úteis"
        sedex_price, sedex_days = 36.90, "3 a 5 dias úteis"
    else:
        pac_price, pac_days = 27.90, "7 a 12 dias úteis"
        sedex_price, sedex_days = 44.90, "4 a 6 dias úteis"

    options = []

    if subtotal >= free_threshold:
        options.append(
            {
                "id": "free",
                "name": "Frete Grátis A&M",
                "carrier": "Correios / Transportadora",
                "price": 0.0,
                "days": pac_days,
                "badge": "Grátis",
            }
        )

    if info.get("city") and _normalize(info["city"]) == _normalize(local_city):
        options.append(
            {
                "id": "motoboy",
                "name": f"Entrega Expressa ({local_city})",
                "carrier": "Motoboy Parceiro",
                "price": 0.0 if subtotal >= free_threshold else round(local_fee, 2),
                "days": "Mesmo dia ou até 1 dia útil",
                "badge": "Mais Rápido",
            }
        )

    if subtotal < free_threshold:
        options.append(
            {
                "id": "pac",
                "name": "PAC Econômico",
                "carrier": "Correios",
                "price": round(pac_price, 2),
                "days": pac_days,
                "badge": "Econômico",
            }
        )

    options.append(
        {
            "id": "sedex",
            "name": "SEDEX Expresso",
            "carrier": "Correios",
            "price": round(sedex_price, 2),
            "days": sedex_days,
            "badge": "Rápido",
        }
    )

    return {
        "cep_info": info,
        "free_shipping_threshold": free_threshold,
        "missing_for_free": round(max(0.0, free_threshold - subtotal), 2),
        "options": options,
    }
