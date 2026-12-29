import csv
import io
import os
import re
import secrets
from datetime import datetime, timedelta
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, request, send_from_directory
from werkzeug.utils import secure_filename

from database import (
    BASE_DIR,
    create_session,
    get_conn,
    get_settings,
    hash_password,
    init_db,
    now_iso,
    validate_session,
    verify_password,
)
from flash_sales import apply_flash_sale_to_product, evaluate_flash_sale, get_flash_sales_context, now_brasilia
from payments import create_card_checkout, create_pix_payment, fetch_mercadopago_payment
from shipping import calculate_shipping_options, lookup_cep

try:
    from deploy import get_saved_token, run_deploy
except Exception:
    get_saved_token = None
    run_deploy = None

IS_CLOUD_RENDER = bool(os.environ.get("RENDER"))

load_dotenv(os.path.join(BASE_DIR, ".env"))

app = Flask(__name__, static_folder=os.path.join(BASE_DIR, "static"), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB uploads

UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp"}

init_db()


def slugify(text: str) -> str:
    text = (text or "").lower().strip()
    replacements = {
        "á": "a", "à": "a", "ã": "a", "â": "a",
        "é": "e", "ê": "e", "í": "i",
        "ó": "o", "ô": "o", "õ": "o",
        "ú": "u", "ü": "u", "ç": "c",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or f"produto-{secrets.token_hex(3)}"


def get_bearer_token() -> str:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:].strip()
    return request.args.get("token", "").strip()


def require_admin(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        conn = get_conn()
        try:
            user = validate_session(conn, get_bearer_token())
            if not user:
                return jsonify({"error": "Sessão expirada ou não autorizada."}), 401
            request.admin_user = user
        finally:
            conn.close()
        return fn(*args, **kwargs)

    return wrapper


def require_super_admin(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        conn = get_conn()
        try:
            user = validate_session(conn, get_bearer_token())
            if not user:
                return jsonify({"error": "Sessão expirada ou não autorizada."}), 401
            if user.get("role") != "admin":
                return jsonify({"error": "Acesso restrito a administradores (ADM)."}), 403
            request.admin_user = user
        finally:
            conn.close()
        return fn(*args, **kwargs)

    return wrapper


def public_settings(settings: dict) -> dict:
    return {
        "store_name": settings.get("store_name", "A&M Cosméticos"),
        "tagline": settings.get("tagline", ""),
        "announcement_bar": settings.get("announcement_bar", ""),
        "whatsapp": settings.get("whatsapp", ""),
        "instagram": settings.get("instagram", ""),
        "email": settings.get("email", ""),
        "local_delivery_city": settings.get("local_delivery_city", "São Paulo"),
        "free_shipping_threshold": float(settings.get("free_shipping_threshold", 149.90) or 149.90),
        "pix_discount_percent": float(settings.get("pix_discount_percent", 5) or 5),
        "max_installments": int(settings.get("max_installments", 3) or 3),
        "mp_mode": settings.get("mp_mode", "demo"),
        "mp_public_key": settings.get("mp_public_key", ""),
        "mp_configured": bool((settings.get("mp_access_token") or "").strip()) and settings.get("mp_mode", "demo") != "demo",
    }


def serialize_product(row) -> dict:
    d = dict(row)
    d["featured"] = bool(d.get("featured"))
    d["active"] = bool(d.get("active"))
    d["price"] = round(float(d.get("price", 0)), 2)
    d["compare_at_price"] = round(float(d.get("compare_at_price", 0) or 0), 2)
    d["cost_price"] = round(float(d.get("cost_price", 0) or 0), 2)
    d["rating_avg"] = round(float(d.get("rating_avg", 5.0) or 5.0), 1)
    if d["compare_at_price"] > d["price"]:
        d["discount_percent"] = round((1 - d["price"] / d["compare_at_price"]) * 100)
    else:
        d["discount_percent"] = 0
    return d


# ============================================================
# FRONTEND ROUTES
# ============================================================
@app.route("/")
def serve_store():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/admin")
@app.route("/admin/")
def serve_admin():
    return send_from_directory(app.static_folder, "admin.html")


# ============================================================
# PUBLIC STOREFRONT API
# ============================================================
@app.route("/api/store/bootstrap")
def api_bootstrap():
    conn = get_conn()
    try:
        settings = get_settings(conn)
        banners = [
            dict(r)
            for r in conn.execute("SELECT * FROM banners WHERE active = 1 ORDER BY sort_order ASC, id ASC").fetchall()
        ]
        categories = [
            {"name": r["category"], "count": r["cnt"]}
            for r in conn.execute(
                "SELECT category, COUNT(*) AS cnt FROM products WHERE active = 1 GROUP BY category ORDER BY cnt DESC"
            ).fetchall()
        ]
        families = [
            r["olfactory_family"]
            for r in conn.execute(
                "SELECT DISTINCT olfactory_family FROM products WHERE active = 1 AND olfactory_family != '' ORDER BY olfactory_family"
            ).fetchall()
        ]
        reviews = [
            dict(r)
            for r in conn.execute(
                """
                SELECT r.id, r.customer_name, r.rating, r.comment, r.created_at, p.name AS product_name
                FROM reviews r
                JOIN products p ON p.id = r.product_id
                WHERE r.approved = 1
                ORDER BY r.id DESC
                LIMIT 6
                """
            ).fetchall()
        ]
        flash_ctx = get_flash_sales_context(conn)
        return jsonify(
            {
                "settings": public_settings(settings),
                "banners": banners,
                "categories": categories,
                "olfactory_families": families,
                "featured_reviews": reviews,
                "flash_sale": flash_ctx["banner_sale"],
                "server_time_br": flash_ctx["server_time_br"],
            }
        )
    finally:
        conn.close()


@app.route("/api/products")
def api_products():
    q = (request.args.get("q") or "").strip().lower()
    category = (request.args.get("category") or "").strip()
    family = (request.args.get("family") or "").strip()
    intensity = (request.args.get("intensity") or "").strip()
    gender = (request.args.get("gender") or "").strip()
    max_price = request.args.get("max_price", type=float)
    min_price = request.args.get("min_price", type=float)
    featured = request.args.get("featured")
    sort = (request.args.get("sort") or "bestsellers").strip()

    sql = "SELECT * FROM products WHERE active = 1"
    params = []

    if q:
        like = f"%{q}%"
        sql += """
            AND (
                LOWER(name) LIKE ? OR LOWER(category) LIKE ? OR LOWER(olfactory_family) LIKE ?
                OR LOWER(notes_top) LIKE ? OR LOWER(notes_heart) LIKE ? OR LOWER(notes_base) LIKE ?
                OR LOWER(description) LIKE ? OR LOWER(inspired_reference) LIKE ?
            )
        """
        params.extend([like] * 8)

    if category and category != "Todos":
        sql += " AND category = ?"
        params.append(category)
    if family and family != "Todas":
        sql += " AND olfactory_family = ?"
        params.append(family)
    if intensity and intensity != "Todas":
        sql += " AND intensity = ?"
        params.append(intensity)
    if gender and gender != "Todos":
        sql += " AND gender = ?"
        params.append(gender)
    if min_price is not None:
        sql += " AND price >= ?"
        params.append(min_price)
    if max_price is not None:
        sql += " AND price <= ?"
        params.append(max_price)
    if featured == "1":
        sql += " AND featured = 1"

    order_map = {
        "bestsellers": "sales_count DESC, featured DESC, id ASC",
        "price_asc": "price ASC, sales_count DESC",
        "price_desc": "price DESC, sales_count DESC",
        "rating": "rating_avg DESC, sales_count DESC",
        "newest": "id DESC",
    }
    sql += f" ORDER BY {order_map.get(sort, order_map['bestsellers'])}"

    conn = get_conn()
    try:
        rows = conn.execute(sql, params).fetchall()
        flash_ctx = get_flash_sales_context(conn)
        products = [apply_flash_sale_to_product(serialize_product(r), flash_ctx["active_sales"]) for r in rows]
        if sort == "price_asc":
            products.sort(key=lambda x: x["price"])
        elif sort == "price_desc":
            products.sort(key=lambda x: x["price"], reverse=True)
        return jsonify({"products": products, "flash_sale": flash_ctx["banner_sale"]})
    finally:
        conn.close()


@app.route("/api/products/<key>")
def api_product_detail(key):
    conn = get_conn()
    try:
        if key.isdigit():
            row = conn.execute("SELECT * FROM products WHERE id = ? AND active = 1", (int(key),)).fetchone()
        else:
            row = conn.execute("SELECT * FROM products WHERE slug = ? AND active = 1", (key,)).fetchone()
        if not row:
            return jsonify({"error": "Produto não encontrado."}), 404

        flash_ctx = get_flash_sales_context(conn)
        product = apply_flash_sale_to_product(serialize_product(row), flash_ctx["active_sales"])
        reviews = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM reviews WHERE product_id = ? AND approved = 1 ORDER BY id DESC",
                (product["id"],),
            ).fetchall()
        ]
        # Cross-sell suggestions (complementary category or same olfactory family)
        related = [
            apply_flash_sale_to_product(serialize_product(r), flash_ctx["active_sales"])
            for r in conn.execute(
                """
                SELECT * FROM products
                WHERE active = 1 AND id != ?
                ORDER BY CASE WHEN category != ? THEN 0 ELSE 1 END,
                         CASE WHEN olfactory_family = ? THEN 0 ELSE 1 END,
                         sales_count DESC
                LIMIT 3
                """,
                (product["id"], product["category"], product["olfactory_family"]),
            ).fetchall()
        ]
        return jsonify({"product": product, "reviews": reviews, "related": related})
    finally:
        conn.close()


@app.route("/api/products/<int:product_id>/reviews", methods=["POST"])
def api_add_review(product_id):
    data = request.get_json(silent=True) or {}
    name = (data.get("customer_name") or "").strip()
    comment = (data.get("comment") or "").strip()
    rating = int(data.get("rating") or 5)
    rating = max(1, min(5, rating))

    if len(name) < 2 or len(comment) < 5:
        return jsonify({"error": "Preencha seu nome e um comentário sobre a fragrância."}), 400

    conn = get_conn()
    try:
        prod = conn.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
        if not prod:
            return jsonify({"error": "Produto não encontrado."}), 404

        conn.execute(
            """
            INSERT INTO reviews (product_id, customer_name, rating, comment, verified_purchase, approved, created_at)
            VALUES (?, ?, ?, ?, 0, 1, ?)
            """,
            (product_id, name, rating, comment, now_iso()),
        )
        avg = conn.execute(
            "SELECT AVG(rating) FROM reviews WHERE product_id = ? AND approved = 1", (product_id,)
        ).fetchone()[0]
        if avg:
            conn.execute("UPDATE products SET rating_avg = ? WHERE id = ?", (round(float(avg), 1), product_id))
        conn.commit()
        return jsonify({"ok": True, "message": "Obrigada por compartilhar sua avaliação!"})
    finally:
        conn.close()


@app.route("/api/quiz/recommend", methods=["POST"])
def api_quiz_recommend():
    data = request.get_json(silent=True) or {}
    vibe = (data.get("vibe") or "").lower()          # doce, floral, fresco, marcante
    occasion = (data.get("occasion") or "").lower()  # dia, noite, presente, posbanho
    intensity = (data.get("intensity") or "").lower()  # suave, moderada, marcante
    budget = (data.get("budget") or "").lower()      # ate40, ate70, qualquer

    conn = get_conn()
    try:
        flash_ctx = get_flash_sales_context(conn)
        rows = conn.execute("SELECT * FROM products WHERE active = 1 AND stock > 0").fetchall()
        scored = []
        for row in rows:
            p = apply_flash_sale_to_product(serialize_product(row), flash_ctx["active_sales"])
            score = 52
            reasons = []

            fam = p["olfactory_family"].lower()
            if vibe == "doce" and fam in ("gourmand", "frutal"):
                score += 24
                reasons.append("notas adocicadas envolventes")
            elif vibe == "floral" and fam == "floral":
                score += 26
                reasons.append("buquê floral delicado")
            elif vibe == "fresco" and fam in ("fresco", "frutal"):
                score += 25
                reasons.append("sensação leve e refrescante")
            elif vibe == "marcante" and fam in ("amadeirado", "gourmand", "floral"):
                score += 22
                reasons.append("rastro elegante e sofisticado")

            occ = p["occasion"].lower()
            cat = p["category"].lower()
            if occasion == "presente" and ("kit" in cat or "presente" in occ):
                score += 18
                reasons.append("embalagem perfeita para presentear")
            elif occasion == "noite" and ("noite" in occ or "festa" in occ or "evento" in occ):
                score += 14
                reasons.append("ótimo para sair à noite")
            elif occasion == "dia" and ("dia" in occ or "trabalho" in occ):
                score += 14
                reasons.append("versátil para sua rotina diária")
            elif occasion == "posbanho" and ("body splash" in cat or "hidratante" in cat):
                score += 16
                reasons.append("sensação prolongada de pós-banho")

            inten = p["intensity"].lower()
            if intensity and intensity in inten:
                score += 10
                reasons.append(f"intensidade {p['intensity'].lower()}")

            if budget == "ate40" and p["price"] <= 42:
                score += 8
                reasons.append("custo-benefício incrível")
            elif budget == "ate70" and p["price"] <= 72:
                score += 6
            elif budget == "qualquer":
                score += 4

            match_pct = min(99, score)
            reason_text = (
                "Combina com você por unir " + " e ".join(reasons[:2]) + "."
                if reasons
                else "Um dos favoritos absolutos das clientes A&M Cosméticos."
            )
            scored.append({"product": p, "match_percent": match_pct, "reason": reason_text})

        scored.sort(key=lambda x: (x["match_percent"], x["product"]["sales_count"]), reverse=True)
        return jsonify({"recommendations": scored[:3]})
    finally:
        conn.close()


@app.route("/api/cep/<cep>")
def api_cep(cep):
    info = lookup_cep(cep)
    if not info:
        return jsonify({"error": "CEP inválido. Digite os 8 números."}), 400
    return jsonify(info)


@app.route("/api/shipping/calculate", methods=["POST"])
def api_shipping_calculate():
    data = request.get_json(silent=True) or {}
    cep = data.get("cep", "")
    subtotal = float(data.get("subtotal") or 0)
    conn = get_conn()
    try:
        settings = get_settings(conn)
        result = calculate_shipping_options(cep, subtotal, settings)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    finally:
        conn.close()


def evaluate_coupon(conn, code: str, subtotal: float):
    clean = (code or "").strip().upper()
    if not clean:
        return None, 0.0, None
    row = conn.execute("SELECT * FROM coupons WHERE UPPER(code) = ? AND active = 1", (clean,)).fetchone()
    if not row:
        return None, 0.0, "Cupom não encontrado ou inativo."
    c = dict(row)
    if c["max_uses"] > 0 and c["uses_count"] >= c["max_uses"]:
        return None, 0.0, "Este cupom atingiu o limite de usos."
    if subtotal < float(c["min_order"]):
        return None, 0.0, f"Pedido mínimo de R$ {float(c['min_order']):.2f} para usar este cupom."
    if c["discount_type"] == "percent":
        discount = round(subtotal * (float(c["discount_value"]) / 100.0), 2)
    else:
        discount = round(min(subtotal, float(c["discount_value"])), 2)
    return c, discount, None


@app.route("/api/coupons/validate", methods=["POST"])
def api_validate_coupon():
    data = request.get_json(silent=True) or {}
    code = data.get("code", "")
    subtotal = float(data.get("subtotal") or 0)
    conn = get_conn()
    try:
        coupon, discount, err = evaluate_coupon(conn, code, subtotal)
        if err:
            return jsonify({"valid": False, "error": err}), 400
        return jsonify(
            {
                "valid": True,
                "code": coupon["code"],
                "description": coupon["description"],
                "discount": discount,
            }
        )
    finally:
        conn.close()


@app.route("/api/orders", methods=["POST"])
def api_create_order():
    data = request.get_json(silent=True) or {}
    items_req = data.get("items") or []
    customer = data.get("customer") or {}
    address = data.get("address") or {}
    shipping_req = data.get("shipping") or {}
    payment_method = (data.get("payment_method") or "pix").strip().lower()
    coupon_code = (data.get("coupon_code") or "").strip().upper()
    notes = (data.get("notes") or "").strip()

    if not items_req:
        return jsonify({"error": "Seu carrinho está vazio."}), 400

    required_cust = ["name", "email", "phone"]
    for field in required_cust:
        if not (customer.get(field) or "").strip():
            return jsonify({"error": "Preencha nome, e-mail e WhatsApp para continuar."}), 400

    required_addr = ["cep", "address", "number", "city", "state"]
    for field in required_addr:
        if not (address.get(field) or "").strip():
            return jsonify({"error": "Preencha o endereço completo de entrega."}), 400

    if payment_method not in ("pix", "card"):
        return jsonify({"error": "Forma de pagamento inválida."}), 400

    conn = get_conn()
    try:
        settings = get_settings(conn)
        flash_ctx = get_flash_sales_context(conn)
        resolved_items = []
        subtotal = 0.0

        for entry in items_req:
            pid = int(entry.get("product_id") or 0)
            qty = max(1, int(entry.get("quantity") or 1))
            prod = conn.execute("SELECT * FROM products WHERE id = ? AND active = 1", (pid,)).fetchone()
            if not prod:
                return jsonify({"error": f"Produto #{pid} não está mais disponível."}), 400
            if prod["stock"] < qty:
                return jsonify({"error": f"Estoque insuficiente para {prod['name']} (restam {prod['stock']} un.)."}), 400
            prod_priced = apply_flash_sale_to_product(serialize_product(prod), flash_ctx["active_sales"])
            unit_price = round(float(prod_priced["price"]), 2)
            line_sub = round(unit_price * qty, 2)
            subtotal = round(subtotal + line_sub, 2)
            resolved_items.append(
                {
                    "product_id": prod["id"],
                    "product_name": prod["name"],
                    "product_image": prod["image_url"],
                    "unit_price": unit_price,
                    "quantity": qty,
                    "subtotal": line_sub,
                }
            )

        # Coupon calculation on server
        coupon_obj, coupon_discount, coupon_err = evaluate_coupon(conn, coupon_code, subtotal)
        if coupon_code and coupon_err:
            return jsonify({"error": coupon_err}), 400

        # Shipping calculation on server
        ship_calc = calculate_shipping_options(address.get("cep", ""), subtotal, settings)
        chosen_ship_id = (shipping_req.get("id") or "").strip()
        chosen_ship = next((o for o in ship_calc["options"] if o["id"] == chosen_ship_id), ship_calc["options"][0])
        shipping_cost = round(float(chosen_ship["price"]), 2)

        # Pix discount calculation
        pix_pct = float(settings.get("pix_discount_percent", 5) or 5)
        discounted_products = max(0.0, subtotal - coupon_discount)
        pix_discount = round(discounted_products * (pix_pct / 100.0), 2) if payment_method == "pix" else 0.0

        total = round(max(1.0, discounted_products - pix_discount + shipping_cost), 2)

        # Generate unique order code
        year = datetime.now().strftime("%Y")
        last_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM orders").fetchone()[0]
        order_code = f"AM-{year}-{1001 + int(last_id)}"
        ts = now_iso()

        order_draft = {
            "order_code": order_code,
            "customer_name": customer["name"].strip(),
            "customer_email": customer["email"].strip(),
            "customer_phone": customer["phone"].strip(),
            "customer_cpf": (customer.get("cpf") or "").strip(),
            "shipping_cost": shipping_cost,
            "discount": round(coupon_discount + pix_discount, 2),
            "coupon_code": coupon_obj["code"] if coupon_obj else "",
            "total": total,
        }

        base_url = request.host_url.rstrip("/")
        if payment_method == "pix":
            pay_info = create_pix_payment(order_draft, settings, base_url)
        else:
            pay_info = create_card_checkout(order_draft, resolved_items, settings, base_url)

        order_status = "preparando" if pay_info["payment_status"] == "approved" else "recebido"

        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO orders (
                order_code, customer_name, customer_email, customer_phone, customer_cpf,
                shipping_cep, shipping_address, shipping_number, shipping_complement,
                shipping_neighborhood, shipping_city, shipping_state, shipping_method,
                shipping_days, shipping_cost, subtotal, discount, pix_discount, total,
                coupon_code, payment_method, payment_status, payment_provider, payment_external_id,
                pix_qr_code, pix_qr_code_base64, checkout_url, order_status, tracking_code,
                notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_code,
                customer["name"].strip(),
                customer["email"].strip(),
                customer["phone"].strip(),
                (customer.get("cpf") or "").strip(),
                address["cep"].strip(),
                address["address"].strip(),
                address["number"].strip(),
                (address.get("complement") or "").strip(),
                (address.get("neighborhood") or "").strip(),
                address["city"].strip(),
                address["state"].strip().upper()[:2],
                chosen_ship["name"],
                chosen_ship["days"],
                shipping_cost,
                subtotal,
                coupon_discount,
                pix_discount,
                total,
                coupon_obj["code"] if coupon_obj else "",
                payment_method,
                pay_info["payment_status"],
                pay_info["provider"],
                pay_info["external_id"],
                pay_info["pix_qr_code"],
                pay_info["pix_qr_code_base64"],
                pay_info["checkout_url"],
                order_status,
                "",
                notes,
                ts,
                ts,
            ),
        )
        order_id = cur.lastrowid

        for it in resolved_items:
            cur.execute(
                """
                INSERT INTO order_items (order_id, product_id, product_name, product_image, unit_price, quantity, subtotal)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    it["product_id"],
                    it["product_name"],
                    it["product_image"],
                    it["unit_price"],
                    it["quantity"],
                    it["subtotal"],
                ),
            )
            cur.execute(
                "UPDATE products SET stock = MAX(0, stock - ?), sales_count = sales_count + ?, updated_at = ? WHERE id = ?",
                (it["quantity"], it["quantity"], ts, it["product_id"]),
            )

        if coupon_obj:
            cur.execute("UPDATE coupons SET uses_count = uses_count + 1 WHERE id = ?", (coupon_obj["id"],))

        conn.commit()

        saved_order = dict(conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
        saved_order["items"] = resolved_items
        saved_order["is_demo"] = pay_info.get("is_demo", False)
        if pay_info.get("warning"):
            saved_order["payment_warning"] = pay_info["warning"]

        return jsonify({"order": saved_order}), 201
    finally:
        conn.close()


@app.route("/api/orders/<order_code>/simulate-payment", methods=["POST"])
def api_simulate_payment(order_code):
    conn = get_conn()
    try:
        order = conn.execute("SELECT * FROM orders WHERE order_code = ?", (order_code,)).fetchone()
        if not order:
            return jsonify({"error": "Pedido não encontrado."}), 404
        if "demo" not in (order["payment_provider"] or ""):
            return jsonify({"error": "Aprovação simulada permitida apenas em modo demonstração."}), 403

        conn.execute(
            """
            UPDATE orders
            SET payment_status = 'approved',
                order_status = CASE WHEN order_status = 'recebido' THEN 'preparando' ELSE order_status END,
                updated_at = ?
            WHERE id = ?
            """,
            (now_iso(), order["id"]),
        )
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM orders WHERE id = ?", (order["id"],)).fetchone())
        return jsonify({"ok": True, "order": updated})
    finally:
        conn.close()


@app.route("/api/orders/track")
def api_track_order():
    query = (request.args.get("q") or "").strip()
    if len(query) < 4:
        return jsonify({"error": "Digite o código do pedido (ex.: AM-2026-1001) ou seu e-mail."}), 400

    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT id, order_code, customer_name, shipping_city, shipping_state, shipping_method,
                   shipping_days, subtotal, discount, pix_discount, shipping_cost, total,
                   payment_method, payment_status, payment_provider, pix_qr_code, checkout_url,
                   order_status, tracking_code, created_at, updated_at
            FROM orders
            WHERE UPPER(order_code) = UPPER(?) OR LOWER(customer_email) = LOWER(?)
            ORDER BY id DESC
            LIMIT 5
            """,
            (query, query),
        ).fetchall()

        if not rows:
            return jsonify({"error": "Nenhum pedido encontrado com esse código ou e-mail."}), 404

        results = []
        for r in rows:
            o = dict(r)
            o["items"] = [
                dict(it) for it in conn.execute("SELECT * FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
            ]
            results.append(o)
        return jsonify({"orders": results})
    finally:
        conn.close()


@app.route("/api/webhooks/mercadopago", methods=["POST"])
def api_mercadopago_webhook():
    payload = request.get_json(silent=True) or {}
    payment_id = str((payload.get("data") or {}).get("id") or request.args.get("data.id") or "")
    if not payment_id:
        return jsonify({"received": True}), 200

    conn = get_conn()
    try:
        settings = get_settings(conn)
        token = (settings.get("mp_access_token") or "").strip()
        mp_data = fetch_mercadopago_payment(payment_id, token)
        if mp_data and mp_data.get("external_reference"):
            status = mp_data.get("status", "pending")
            order_code = mp_data["external_reference"]
            new_order_status = "preparando" if status == "approved" else "recebido"
            conn.execute(
                """
                UPDATE orders
                SET payment_status = ?,
                    payment_external_id = ?,
                    order_status = CASE WHEN ? = 'approved' AND order_status = 'recebido' THEN ? ELSE order_status END,
                    updated_at = ?
                WHERE order_code = ?
                """,
                (status, str(payment_id), status, new_order_status, now_iso(), order_code),
            )
            conn.commit()
    finally:
        conn.close()
    return jsonify({"received": True}), 200


@app.route("/api/newsletter", methods=["POST"])
def api_newsletter():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    name = (data.get("name") or "").strip()
    whatsapp = (data.get("whatsapp") or "").strip()

    if "@" not in email or "." not in email:
        return jsonify({"error": "Informe um e-mail válido."}), 400

    conn = get_conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO newsletter (name, email, whatsapp, created_at) VALUES (?, ?, ?, ?)",
            (name, email, whatsapp, now_iso()),
        )
        conn.commit()
        return jsonify({"ok": True, "message": "Bem-vinda ao Clube A&M! Use o cupom BEMVINDO10 na sua compra."})
    finally:
        conn.close()


# ============================================================
# ADMIN AUTH & MANAGEMENT API
# ============================================================
@app.route("/api/admin/login", methods=["POST"])
def api_admin_login():
    data = request.get_json(silent=True) or {}
    login_id = (data.get("username") or data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    conn = get_conn()
    try:
        user = conn.execute("SELECT * FROM users WHERE LOWER(email) = ?", (login_id,)).fetchone()
        if not user or not verify_password(password, user["password_hash"]):
            return jsonify({"error": "Usuário ou senha inválidos."}), 401
        token = create_session(conn, user["id"])
        return jsonify(
            {
                "token": token,
                "user": {
                    "id": user["id"],
                    "name": user["name"],
                    "email": user["email"],
                    "role": user["role"],
                    "is_admin": user["role"] == "admin",
                },
            }
        )
    finally:
        conn.close()


@app.route("/api/admin/logout", methods=["POST"])
@require_admin
def api_admin_logout():
    conn = get_conn()
    try:
        conn.execute("DELETE FROM admin_sessions WHERE token = ?", (get_bearer_token(),))
        conn.commit()
        return jsonify({"ok": True})
    finally:
        conn.close()


@app.route("/api/admin/me")
@require_admin
def api_admin_me():
    user = dict(request.admin_user)
    user["is_admin"] = user.get("role") == "admin"
    return jsonify({"user": user})


@app.route("/api/admin/profile", methods=["PUT"])
@require_admin
def api_admin_update_profile():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    username = (data.get("username") or data.get("email") or "").strip()
    current_pw = data.get("current_password") or ""
    new_pw = data.get("new_password") or ""

    if len(name) < 2:
        return jsonify({"error": "Informe um nome com pelo menos 2 caracteres."}), 400
    if len(username) < 3 or " " in username:
        return jsonify({"error": "O usuário/e-mail deve ter ao menos 3 caracteres e sem espaços."}), 400

    conn = get_conn()
    try:
        uid = request.admin_user["id"]
        user = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        dup = conn.execute(
            "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?", (username, uid)
        ).fetchone()
        if dup:
            return jsonify({"error": "Este usuário ou e-mail já está em uso por outra conta."}), 400

        new_hash = user["password_hash"]
        if new_pw:
            if len(new_pw) < 6:
                return jsonify({"error": "A nova senha deve ter pelo menos 6 caracteres."}), 400
            if not verify_password(current_pw, user["password_hash"]):
                return jsonify({"error": "Para trocar a senha, informe corretamente sua senha atual."}), 400
            new_hash = hash_password(new_pw)

        conn.execute(
            "UPDATE users SET name = ?, email = ?, password_hash = ? WHERE id = ?",
            (name, username, new_hash, uid),
        )
        conn.commit()
        updated = conn.execute("SELECT id, name, email, role, created_at FROM users WHERE id = ?", (uid,)).fetchone()
        u = dict(updated)
        u["is_admin"] = u["role"] == "admin"
        return jsonify({"ok": True, "message": "Seus dados de acesso foram atualizados!", "user": u})
    finally:
        conn.close()


@app.route("/api/admin/users", methods=["GET", "POST"])
@require_super_admin
def api_admin_users():
    conn = get_conn()
    try:
        if request.method == "GET":
            rows = conn.execute("SELECT id, name, email, role, created_at FROM users ORDER BY id ASC").fetchall()
            users = []
            for r in rows:
                d = dict(r)
                d["is_admin"] = d["role"] == "admin"
                users.append(d)
            return jsonify({"users": users})

        data = request.get_json(silent=True) or {}
        name = (data.get("name") or "").strip()
        username = (data.get("username") or data.get("email") or "").strip()
        password = data.get("password") or ""
        role = "admin" if data.get("is_admin") else "operador"

        if len(name) < 2:
            return jsonify({"error": "Informe o nome do usuário."}), 400
        if len(username) < 3 or " " in username:
            return jsonify({"error": "Informe um usuário ou e-mail válido (mín. 3 caracteres, sem espaços)."}), 400
        if len(password) < 6:
            return jsonify({"error": "A senha deve ter pelo menos 6 caracteres."}), 400

        dup = conn.execute("SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (username,)).fetchone()
        if dup:
            return jsonify({"error": "Já existe um usuário com esse login/e-mail."}), 400

        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, username, hash_password(password), role, now_iso()),
        )
        conn.commit()
        created = conn.execute(
            "SELECT id, name, email, role, created_at FROM users WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        d = dict(created)
        d["is_admin"] = d["role"] == "admin"
        return jsonify({"user": d}), 201
    finally:
        conn.close()


@app.route("/api/admin/users/<int:user_id>", methods=["PUT", "DELETE"])
@require_super_admin
def api_admin_user_item(user_id):
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Usuário não encontrado."}), 404

        if request.method == "DELETE":
            if user_id == request.admin_user["id"]:
                return jsonify({"error": "Você não pode excluir a própria conta que está logada."}), 400
            if existing["role"] == "admin":
                admins_count = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
                if admins_count <= 1:
                    return jsonify({"error": "É obrigatório manter pelo menos 1 administrador ativo."}), 400
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
            return jsonify({"ok": True})

        data = request.get_json(silent=True) or {}
        name = (data.get("name") or existing["name"]).strip()
        username = (data.get("username") or data.get("email") or existing["email"]).strip()
        new_pw = data.get("password") or ""
        new_role = "admin" if data.get("is_admin", existing["role"] == "admin") else "operador"

        if len(name) < 2:
            return jsonify({"error": "Nome inválido."}), 400
        if len(username) < 3 or " " in username:
            return jsonify({"error": "Usuário/e-mail inválido (mín. 3 caracteres, sem espaços)."}), 400

        dup = conn.execute(
            "SELECT id FROM users WHERE LOWER(email) = LOWER(?) AND id != ?", (username, user_id)
        ).fetchone()
        if dup:
            return jsonify({"error": "Este usuário ou e-mail já está em uso."}), 400

        if existing["role"] == "admin" and new_role != "admin":
            admins_count = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
            if admins_count <= 1:
                return jsonify({"error": "Não é possível remover ADM do único administrador do sistema."}), 400

        pw_hash = existing["password_hash"]
        if new_pw:
            if len(new_pw) < 6:
                return jsonify({"error": "A nova senha deve ter pelo menos 6 caracteres."}), 400
            pw_hash = hash_password(new_pw)

        conn.execute(
            "UPDATE users SET name = ?, email = ?, password_hash = ?, role = ? WHERE id = ?",
            (name, username, pw_hash, new_role, user_id),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT id, name, email, role, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        d = dict(updated)
        d["is_admin"] = d["role"] == "admin"
        return jsonify({"user": d})
    finally:
        conn.close()


@app.route("/api/admin/dashboard")
@require_admin
def api_admin_dashboard():
    conn = get_conn()
    try:
        kpi = conn.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(CASE WHEN order_status != 'cancelado' THEN total ELSE 0 END), 0) AS total_revenue,
                COALESCE(SUM(CASE WHEN payment_status = 'approved' AND order_status != 'cancelado' THEN total ELSE 0 END), 0) AS paid_revenue,
                COALESCE(AVG(CASE WHEN order_status != 'cancelado' THEN total END), 0) AS avg_ticket,
                SUM(CASE WHEN order_status IN ('recebido', 'preparando') THEN 1 ELSE 0 END) AS pending_fulfillment
            FROM orders
            """
        ).fetchone()

        low_stock = [
            serialize_product(r)
            for r in conn.execute("SELECT * FROM products WHERE active = 1 AND stock <= 20 ORDER BY stock ASC LIMIT 6").fetchall()
        ]
        top_products = [
            serialize_product(r)
            for r in conn.execute("SELECT * FROM products ORDER BY sales_count DESC LIMIT 5").fetchall()
        ]
        by_category = [
            {"category": r["category"], "revenue": round(float(r["revenue"]), 2), "units": int(r["units"])}
            for r in conn.execute(
                """
                SELECT p.category,
                       COALESCE(SUM(oi.subtotal), 0) AS revenue,
                       COALESCE(SUM(oi.quantity), 0) AS units
                FROM products p
                LEFT JOIN order_items oi ON oi.product_id = p.id
                GROUP BY p.category
                ORDER BY revenue DESC
                """
            ).fetchall()
        ]
        recent_orders = [
            dict(r) for r in conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 6").fetchall()
        ]
        newsletter_count = conn.execute("SELECT COUNT(*) FROM newsletter").fetchone()[0]
        products_count = conn.execute("SELECT COUNT(*) FROM products WHERE active = 1").fetchone()[0]

        return jsonify(
            {
                "kpis": {
                    "total_orders": int(kpi["total_orders"] or 0),
                    "total_revenue": round(float(kpi["total_revenue"] or 0), 2),
                    "paid_revenue": round(float(kpi["paid_revenue"] or 0), 2),
                    "avg_ticket": round(float(kpi["avg_ticket"] or 0), 2),
                    "pending_fulfillment": int(kpi["pending_fulfillment"] or 0),
                    "newsletter_count": int(newsletter_count or 0),
                    "products_count": int(products_count or 0),
                },
                "low_stock": low_stock,
                "top_products": top_products,
                "by_category": by_category,
                "recent_orders": recent_orders,
            }
        )
    finally:
        conn.close()


@app.route("/api/admin/products", methods=["GET", "POST"])
@require_admin
def api_admin_products():
    conn = get_conn()
    try:
        if request.method == "GET":
            rows = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
            return jsonify({"products": [serialize_product(r) for r in rows]})

        data = request.get_json(silent=True) or {}
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"error": "Nome do produto é obrigatório."}), 400

        base_slug = slugify(name)
        slug = base_slug
        idx = 2
        while conn.execute("SELECT 1 FROM products WHERE slug = ?", (slug,)).fetchone():
            slug = f"{base_slug}-{idx}"
            idx += 1

        ts = now_iso()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO products (
                name, slug, category, price, compare_at_price, cost_price, stock, sku, volume_ml,
                badge, featured, active, olfactory_family, intensity, fixation_hours, occasion, gender,
                inspired_reference, notes_top, notes_heart, notes_base, description, image_url,
                sales_count, rating_avg, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 5.0, ?, ?)
            """,
            (
                name,
                slug,
                (data.get("category") or "Body Splash").strip(),
                float(data.get("price") or 0),
                float(data.get("compare_at_price") or 0),
                float(data.get("cost_price") or 0),
                int(data.get("stock") or 0),
                (data.get("sku") or "").strip(),
                (data.get("volume_ml") or "200ml").strip(),
                (data.get("badge") or "").strip(),
                1 if data.get("featured") else 0,
                1 if data.get("active", True) else 0,
                (data.get("olfactory_family") or "Floral").strip(),
                (data.get("intensity") or "Moderada").strip(),
                (data.get("fixation_hours") or "6h a 8h").strip(),
                (data.get("occasion") or "Dia a dia").strip(),
                (data.get("gender") or "Feminino").strip(),
                (data.get("inspired_reference") or "").strip(),
                (data.get("notes_top") or "").strip(),
                (data.get("notes_heart") or "").strip(),
                (data.get("notes_base") or "").strip(),
                (data.get("description") or "").strip(),
                (data.get("image_url") or "/static/images/prod-baunilha.svg").strip(),
                ts,
                ts,
            ),
        )
        conn.commit()
        created = conn.execute("SELECT * FROM products WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify({"product": serialize_product(created)}), 201
    finally:
        conn.close()


@app.route("/api/admin/products/<int:product_id>", methods=["PUT", "DELETE"])
@require_admin
def api_admin_product_item(product_id):
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Produto não encontrado."}), 404

        if request.method == "DELETE":
            conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
            conn.commit()
            return jsonify({"ok": True})

        data = request.get_json(silent=True) or {}
        conn.execute(
            """
            UPDATE products SET
                name = ?, category = ?, price = ?, compare_at_price = ?, cost_price = ?,
                stock = ?, sku = ?, volume_ml = ?, badge = ?, featured = ?, active = ?,
                olfactory_family = ?, intensity = ?, fixation_hours = ?, occasion = ?, gender = ?,
                inspired_reference = ?, notes_top = ?, notes_heart = ?, notes_base = ?,
                description = ?, image_url = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                (data.get("name") or existing["name"]).strip(),
                (data.get("category") or existing["category"]).strip(),
                float(data.get("price", existing["price"])),
                float(data.get("compare_at_price", existing["compare_at_price"]) or 0),
                float(data.get("cost_price", existing["cost_price"]) or 0),
                int(data.get("stock", existing["stock"])),
                (data.get("sku", existing["sku"]) or "").strip(),
                (data.get("volume_ml", existing["volume_ml"]) or "").strip(),
                (data.get("badge", existing["badge"]) or "").strip(),
                1 if data.get("featured", existing["featured"]) else 0,
                1 if data.get("active", existing["active"]) else 0,
                (data.get("olfactory_family", existing["olfactory_family"]) or "").strip(),
                (data.get("intensity", existing["intensity"]) or "").strip(),
                (data.get("fixation_hours", existing["fixation_hours"]) or "").strip(),
                (data.get("occasion", existing["occasion"]) or "").strip(),
                (data.get("gender", existing["gender"]) or "").strip(),
                (data.get("inspired_reference", existing["inspired_reference"]) or "").strip(),
                (data.get("notes_top", existing["notes_top"]) or "").strip(),
                (data.get("notes_heart", existing["notes_heart"]) or "").strip(),
                (data.get("notes_base", existing["notes_base"]) or "").strip(),
                (data.get("description", existing["description"]) or "").strip(),
                (data.get("image_url", existing["image_url"]) or "").strip(),
                now_iso(),
                product_id,
            ),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        return jsonify({"product": serialize_product(updated)})
    finally:
        conn.close()


@app.route("/api/admin/upload", methods=["POST"])
@require_admin
def api_admin_upload():
    file = request.files.get("file")
    if not file or not file.filename:
        return jsonify({"error": "Selecione uma imagem válida."}), 400

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXT:
        return jsonify({"error": "Formato permitido: PNG, JPG ou WEBP."}), 400

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    safe = secure_filename(file.filename.rsplit(".", 1)[0])[:40] or "produto"
    final_name = f"{safe}-{secrets.token_hex(4)}.{ext}"
    dest = os.path.join(UPLOAD_DIR, final_name)
    file.save(dest)
    return jsonify({"url": f"/static/uploads/{final_name}"})


@app.route("/api/admin/orders")
@require_admin
def api_admin_orders():
    status_filter = (request.args.get("status") or "").strip()
    conn = get_conn()
    try:
        if status_filter and status_filter != "todos":
            rows = conn.execute("SELECT * FROM orders WHERE order_status = ? ORDER BY id DESC", (status_filter,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()

        orders = []
        for r in rows:
            o = dict(r)
            o["items"] = [
                dict(it) for it in conn.execute("SELECT * FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
            ]
            orders.append(o)
        return jsonify({"orders": orders})
    finally:
        conn.close()


@app.route("/api/admin/orders/<int:order_id>", methods=["PATCH"])
@require_admin
def api_admin_update_order(order_id):
    data = request.get_json(silent=True) or {}
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Pedido não encontrado."}), 404

        conn.execute(
            """
            UPDATE orders
            SET order_status = ?, payment_status = ?, tracking_code = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                data.get("order_status", existing["order_status"]),
                data.get("payment_status", existing["payment_status"]),
                (data.get("tracking_code", existing["tracking_code"]) or "").strip(),
                (data.get("notes", existing["notes"]) or "").strip(),
                now_iso(),
                order_id,
            ),
        )
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
        updated["items"] = [
            dict(it) for it in conn.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
        ]
        return jsonify({"order": updated})
    finally:
        conn.close()


@app.route("/api/admin/flash-sales", methods=["GET", "POST"])
@require_admin
def api_admin_flash_sales():
    conn = get_conn()
    try:
        now = now_brasilia()
        if request.method == "GET":
            rows = conn.execute("SELECT * FROM flash_sales ORDER BY id DESC").fetchall()
            sales = []
            for r in rows:
                s = dict(r)
                s["active"] = bool(s["active"])
                s["show_countdown_before"] = bool(s["show_countdown_before"])
                s.update(evaluate_flash_sale(s, now))
                sales.append(s)
            return jsonify(
                {
                    "flash_sales": sales,
                    "server_time_br": now.strftime("%Y-%m-%d %H:%M:%S"),
                    "server_clock_br": now.strftime("%H:%M:%S"),
                }
            )

        data = request.get_json(silent=True) or {}
        name = (data.get("name") or "").strip()
        if len(name) < 2:
            return jsonify({"error": "Informe um nome para a campanha relâmpago."}), 400

        discount_pct = float(data.get("discount_percent") or 0)
        if discount_pct <= 0 or discount_pct > 90:
            return jsonify({"error": "Informe um desconto entre 1% e 90%."}), 400

        schedule_mode = data.get("schedule_mode") if data.get("schedule_mode") in ("daily_midnight", "scheduled") else "daily_midnight"
        apply_scope = data.get("apply_scope") if data.get("apply_scope") in ("all", "category", "products") else "all"
        prod_ids = data.get("target_product_ids") or ""
        if isinstance(prod_ids, list):
            prod_ids = ",".join(str(x) for x in prod_ids)

        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO flash_sales (
                name, badge_text, discount_percent, schedule_mode,
                daily_start_time, daily_end_time, start_at, end_at,
                apply_scope, target_category, target_product_ids,
                active, show_countdown_before, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                (data.get("badge_text") or "Relâmpago da Meia-Noite").strip(),
                discount_pct,
                schedule_mode,
                (data.get("daily_start_time") or "00:00").strip(),
                (data.get("daily_end_time") or "06:00").strip(),
                (data.get("start_at") or "").strip().replace("T", " "),
                (data.get("end_at") or "").strip().replace("T", " "),
                apply_scope,
                (data.get("target_category") or "").strip(),
                str(prod_ids).strip(),
                1 if data.get("active", True) else 0,
                1 if data.get("show_countdown_before", True) else 0,
                now_iso(),
            ),
        )
        conn.commit()
        created = dict(conn.execute("SELECT * FROM flash_sales WHERE id = ?", (cur.lastrowid,)).fetchone())
        created["active"] = bool(created["active"])
        created["show_countdown_before"] = bool(created["show_countdown_before"])
        created.update(evaluate_flash_sale(created, now))
        return jsonify({"flash_sale": created}), 201
    finally:
        conn.close()


@app.route("/api/admin/flash-sales/<int:sale_id>", methods=["PUT", "PATCH", "DELETE"])
@require_admin
def api_admin_flash_sale_item(sale_id):
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM flash_sales WHERE id = ?", (sale_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Promoção relâmpago não encontrada."}), 404

        if request.method == "DELETE":
            conn.execute("DELETE FROM flash_sales WHERE id = ?", (sale_id,))
            conn.commit()
            return jsonify({"ok": True})

        data = request.get_json(silent=True) or {}
        now = now_brasilia()

        # Quick action: test immediately for 1 hour!
        if data.get("activate_now_test"):
            start_str = (now - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M")
            end_str = (now + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
            conn.execute(
                "UPDATE flash_sales SET schedule_mode = 'scheduled', start_at = ?, end_at = ?, active = 1 WHERE id = ?",
                (start_str, end_str, sale_id),
            )
            conn.commit()
        else:
            prod_ids = data.get("target_product_ids", existing["target_product_ids"])
            if isinstance(prod_ids, list):
                prod_ids = ",".join(str(x) for x in prod_ids)

            conn.execute(
                """
                UPDATE flash_sales SET
                    name = ?, badge_text = ?, discount_percent = ?, schedule_mode = ?,
                    daily_start_time = ?, daily_end_time = ?, start_at = ?, end_at = ?,
                    apply_scope = ?, target_category = ?, target_product_ids = ?,
                    active = ?, show_countdown_before = ?
                WHERE id = ?
                """,
                (
                    (data.get("name", existing["name"]) or "").strip(),
                    (data.get("badge_text", existing["badge_text"]) or "").strip(),
                    float(data.get("discount_percent", existing["discount_percent"])),
                    data.get("schedule_mode", existing["schedule_mode"]),
                    (data.get("daily_start_time", existing["daily_start_time"]) or "00:00").strip(),
                    (data.get("daily_end_time", existing["daily_end_time"]) or "06:00").strip(),
                    (data.get("start_at", existing["start_at"]) or "").strip().replace("T", " "),
                    (data.get("end_at", existing["end_at"]) or "").strip().replace("T", " "),
                    data.get("apply_scope", existing["apply_scope"]),
                    (data.get("target_category", existing["target_category"]) or "").strip(),
                    str(prod_ids or "").strip(),
                    1 if data.get("active", existing["active"]) else 0,
                    1 if data.get("show_countdown_before", existing["show_countdown_before"]) else 0,
                    sale_id,
                ),
            )
            conn.commit()

        updated = dict(conn.execute("SELECT * FROM flash_sales WHERE id = ?", (sale_id,)).fetchone())
        updated["active"] = bool(updated["active"])
        updated["show_countdown_before"] = bool(updated["show_countdown_before"])
        updated.update(evaluate_flash_sale(updated, now))
        return jsonify({"flash_sale": updated})
    finally:
        conn.close()


@app.route("/api/admin/coupons", methods=["GET", "POST"])
@require_admin
def api_admin_coupons():
    conn = get_conn()
    try:
        if request.method == "GET":
            rows = conn.execute("SELECT * FROM coupons ORDER BY id DESC").fetchall()
            return jsonify({"coupons": [dict(r) for r in rows]})

        data = request.get_json(silent=True) or {}
        code = re.sub(r"[^A-Z0-9]", "", (data.get("code") or "").strip().upper())
        if len(code) < 3:
            return jsonify({"error": "Código do cupom deve ter ao menos 3 caracteres."}), 400
        try:
            conn.execute(
                """
                INSERT INTO coupons (code, description, discount_type, discount_value, min_order, max_uses, uses_count, active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, 1, ?)
                """,
                (
                    code,
                    (data.get("description") or "").strip(),
                    data.get("discount_type") if data.get("discount_type") in ("percent", "fixed") else "percent",
                    float(data.get("discount_value") or 10),
                    float(data.get("min_order") or 0),
                    int(data.get("max_uses") or 0),
                    now_iso(),
                ),
            )
            conn.commit()
        except Exception:
            return jsonify({"error": "Já existe um cupom com este código."}), 400

        row = conn.execute("SELECT * FROM coupons WHERE code = ?", (code,)).fetchone()
        return jsonify({"coupon": dict(row)}), 201
    finally:
        conn.close()


@app.route("/api/admin/coupons/<int:coupon_id>", methods=["PATCH", "DELETE"])
@require_admin
def api_admin_coupon_item(coupon_id):
    conn = get_conn()
    try:
        if request.method == "DELETE":
            conn.execute("DELETE FROM coupons WHERE id = ?", (coupon_id,))
            conn.commit()
            return jsonify({"ok": True})

        data = request.get_json(silent=True) or {}
        conn.execute("UPDATE coupons SET active = ? WHERE id = ?", (1 if data.get("active") else 0, coupon_id))
        conn.commit()
        row = conn.execute("SELECT * FROM coupons WHERE id = ?", (coupon_id,)).fetchone()
        return jsonify({"coupon": dict(row)})
    finally:
        conn.close()


@app.route("/api/admin/reviews", methods=["GET"])
@require_admin
def api_admin_reviews():
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT r.*, p.name AS product_name
            FROM reviews r
            JOIN products p ON p.id = r.product_id
            ORDER BY r.id DESC
            """
        ).fetchall()
        return jsonify({"reviews": [dict(r) for r in rows]})
    finally:
        conn.close()


@app.route("/api/admin/reviews/<int:review_id>", methods=["PATCH", "DELETE"])
@require_admin
def api_admin_review_item(review_id):
    conn = get_conn()
    try:
        if request.method == "DELETE":
            conn.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
            conn.commit()
            return jsonify({"ok": True})
        data = request.get_json(silent=True) or {}
        conn.execute("UPDATE reviews SET approved = ? WHERE id = ?", (1 if data.get("approved") else 0, review_id))
        conn.commit()
        return jsonify({"ok": True})
    finally:
        conn.close()


@app.route("/api/admin/newsletter")
@require_admin
def api_admin_newsletter():
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM newsletter ORDER BY id DESC").fetchall()
        return jsonify({"subscribers": [dict(r) for r in rows]})
    finally:
        conn.close()


@app.route("/api/admin/newsletter/export")
@require_admin
def api_admin_newsletter_export():
    conn = get_conn()
    try:
        rows = conn.execute("SELECT name, email, whatsapp, created_at FROM newsletter ORDER BY id DESC").fetchall()
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=";")
        writer.writerow(["Nome", "E-mail", "WhatsApp", "Data Cadastro"])
        for r in rows:
            writer.writerow([r["name"], r["email"], r["whatsapp"], r["created_at"]])
        return Response(
            buf.getvalue().encode("utf-8-sig"),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=clube_am_cosmeticos.csv"},
        )
    finally:
        conn.close()


@app.route("/api/admin/settings", methods=["GET", "PUT"])
@require_super_admin
def api_admin_settings():
    conn = get_conn()
    try:
        if request.method == "GET":
            return jsonify({"settings": get_settings(conn)})

        data = request.get_json(silent=True) or {}
        allowed_keys = {
            "store_name",
            "tagline",
            "announcement_bar",
            "whatsapp",
            "instagram",
            "email",
            "origin_cep",
            "local_delivery_city",
            "local_delivery_fee",
            "free_shipping_threshold",
            "pix_discount_percent",
            "max_installments",
            "mp_mode",
            "mp_access_token",
            "mp_public_key",
            "pix_key_fallback",
            "pix_merchant_name",
            "pix_merchant_city",
        }
        for k, v in data.items():
            if k in allowed_keys:
                conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, str(v)))
        conn.commit()
        return jsonify({"ok": True, "settings": get_settings(conn)})
    finally:
        conn.close()


@app.route("/api/admin/deploy/status")
@require_super_admin
def api_admin_deploy_status():
    if IS_CLOUD_RENDER or not run_deploy:
        return jsonify({"enabled": False, "has_token": False})
    return jsonify(
        {
            "enabled": True,
            "has_token": bool(get_saved_token()),
            "token_url": "https://github.com/settings/tokens/new?description=Deploy+AM+Cosmeticos&scopes=repo",
        }
    )


@app.route("/api/admin/deploy", methods=["POST"])
@require_super_admin
def api_admin_deploy_trigger():
    if IS_CLOUD_RENDER or not run_deploy:
        return jsonify({"error": "O deploy em 1 clique só funciona no servidor local do seu computador."}), 400
    data = request.get_json(silent=True) or {}
    token = (data.get("github_token") or "").strip()
    try:
        result = run_deploy(token_override=token)
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Falha ao publicar: {exc}"}), 500


@app.route("/api/admin/change-password", methods=["POST"])
@require_admin
def api_admin_change_password():
    data = request.get_json(silent=True) or {}
    current_pw = data.get("current_password") or ""
    new_pw = data.get("new_password") or ""
    if len(new_pw) < 6:
        return jsonify({"error": "A nova senha deve ter pelo menos 6 caracteres."}), 400

    conn = get_conn()
    try:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (request.admin_user["id"],)).fetchone()
        if not verify_password(current_pw, user["password_hash"]):
            return jsonify({"error": "Senha atual incorreta."}), 400
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_pw), user["id"]))
        conn.commit()
        return jsonify({"ok": True, "message": "Senha alterada com sucesso!"})
    finally:
        conn.close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    from waitress import serve

    print(f"A&M Cosméticos rodando em http://127.0.0.1:{port} (Admin: http://127.0.0.1:{port}/admin)", flush=True)
    serve(app, host="0.0.0.0", port=port, threads=8)
