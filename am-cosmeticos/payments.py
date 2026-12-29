import re
import uuid
import requests


def _crc16_ccitt(payload: str) -> str:
    crc = 0xFFFF
    for ch in payload.encode("utf-8"):
        crc ^= ch << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def _emv_field(field_id: str, value: str) -> str:
    return f"{field_id}{len(value):02d}{value}"


def build_pix_br_code(pix_key: str, merchant_name: str, merchant_city: str, amount: float, txid: str) -> str:
    """Generates a valid EMVCo / Banco Central Pix Copia-e-Cola payload."""
    clean_name = re.sub(r"[^A-Za-z0-9 ]", "", (merchant_name or "AM COSMETICOS"))[:25].upper() or "AM COSMETICOS"
    clean_city = re.sub(r"[^A-Za-z0-9 ]", "", (merchant_city or "SAO PAULO"))[:15].upper() or "SAO PAULO"
    clean_txid = re.sub(r"[^A-Za-z0-9]", "", txid)[:25] or "AMCOSMETICOS"
    clean_key = (pix_key or "contato@amcosmeticos.com.br").strip()

    merchant_account = _emv_field("00", "br.gov.bcb.pix") + _emv_field("01", clean_key)
    additional_data = _emv_field("05", clean_txid)

    payload = (
        _emv_field("00", "01")
        + _emv_field("26", merchant_account)
        + _emv_field("52", "0000")
        + _emv_field("53", "986")
        + _emv_field("54", f"{amount:.2f}")
        + _emv_field("58", "BR")
        + _emv_field("59", clean_name)
        + _emv_field("60", clean_city)
        + _emv_field("62", additional_data)
        + "6304"
    )
    return payload + _crc16_ccitt(payload)


def create_pix_payment(order: dict, settings: dict, base_url: str) -> dict:
    """
    Integrates with Mercado Pago Pix API (/v1/payments) when an Access Token is configured
    and mode is set to 'sandbox' or 'production'.
    Falls back cleanly to EMV Pix Demo mode so checkout can be tested immediately.
    """
    token = (settings.get("mp_access_token") or "").strip()
    mode = (settings.get("mp_mode") or "demo").strip().lower()

    if token and mode in ("sandbox", "production"):
        name_parts = (order.get("customer_name") or "Cliente AM").strip().split(" ", 1)
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else "Cosmeticos"
        cpf_digits = re.sub(r"\D", "", order.get("customer_cpf") or "")

        payload = {
            "transaction_amount": round(float(order["total"]), 2),
            "description": f"Pedido {order['order_code']} - A&M Cosméticos",
            "payment_method_id": "pix",
            "external_reference": order["order_code"],
            "payer": {
                "email": order["customer_email"],
                "first_name": first_name,
                "last_name": last_name,
            },
        }
        if len(cpf_digits) == 11:
            payload["payer"]["identification"] = {"type": "CPF", "number": cpf_digits}
        if base_url and base_url.startswith("https://"):
            payload["notification_url"] = f"{base_url.rstrip('/')}/api/webhooks/mercadopago"

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Idempotency-Key": str(uuid.uuid4()),
        }
        try:
            resp = requests.post("https://api.mercadopago.com/v1/payments", json=payload, headers=headers, timeout=15)
            data = resp.json()
            if resp.status_code in (200, 201) and data.get("id"):
                tx = data.get("point_of_interaction", {}).get("transaction_data", {})
                return {
                    "provider": f"mercadopago_{mode}",
                    "external_id": str(data["id"]),
                    "payment_status": data.get("status", "pending"),
                    "pix_qr_code": tx.get("qr_code", ""),
                    "pix_qr_code_base64": tx.get("qr_code_base64", ""),
                    "checkout_url": tx.get("ticket_url", ""),
                    "is_demo": False,
                }
            err_msg = data.get("message") or str(data)
            raise RuntimeError(f"Mercado Pago Pix erro ({resp.status_code}): {err_msg}")
        except Exception as exc:
            # Return clear fallback notice while still generating valid Pix payload
            br_code = build_pix_br_code(
                settings.get("pix_key_fallback", "contato@amcosmeticos.com.br"),
                settings.get("pix_merchant_name", "AM COSMETICOS"),
                settings.get("pix_merchant_city", "SAO PAULO"),
                float(order["total"]),
                order["order_code"],
            )
            return {
                "provider": "mercadopago_demo",
                "external_id": f"DEMO-PIX-{order['order_code']}",
                "payment_status": "pending",
                "pix_qr_code": br_code,
                "pix_qr_code_base64": "",
                "checkout_url": "",
                "is_demo": True,
                "warning": f"Fallback para Pix local: {exc}",
            }

    # Immediate ready-to-use EMV Pix mode (no API key needed yet)
    br_code = build_pix_br_code(
        settings.get("pix_key_fallback", "contato@amcosmeticos.com.br"),
        settings.get("pix_merchant_name", "AM COSMETICOS"),
        settings.get("pix_merchant_city", "SAO PAULO"),
        float(order["total"]),
        order["order_code"],
    )
    return {
        "provider": "mercadopago_demo",
        "external_id": f"DEMO-PIX-{order['order_code']}",
        "payment_status": "pending",
        "pix_qr_code": br_code,
        "pix_qr_code_base64": "",
        "checkout_url": "",
        "is_demo": True,
    }


def create_card_checkout(order: dict, items: list, settings: dict, base_url: str) -> dict:
    """
    Integrates with Mercado Pago Checkout Pro (/checkout/preferences) for Credit Card
    when Access Token is configured, or runs in interactive Sandbox/Demo mode.
    """
    token = (settings.get("mp_access_token") or "").strip()
    mode = (settings.get("mp_mode") or "demo").strip().lower()

    if token and mode in ("sandbox", "production"):
        mp_items = [
            {
                "title": it["product_name"],
                "quantity": int(it["quantity"]),
                "unit_price": round(float(it["unit_price"]), 2),
                "currency_id": "BRL",
            }
            for it in items
        ]
        if float(order.get("discount", 0)) > 0:
            mp_items.append(
                {
                    "title": f"Desconto Cupom {order.get('coupon_code', '')}".strip(),
                    "quantity": 1,
                    "unit_price": -round(float(order["discount"]), 2),
                    "currency_id": "BRL",
                }
            )

        clean_base = (base_url or "http://127.0.0.1:5000").rstrip("/")
        payload = {
            "items": mp_items,
            "payer": {
                "name": order["customer_name"],
                "email": order["customer_email"],
            },
            "shipments": {
                "cost": round(float(order.get("shipping_cost", 0)), 2),
                "mode": "not_specified",
            },
            "external_reference": order["order_code"],
            "back_urls": {
                "success": f"{clean_base}/?pedido={order['order_code']}&status=approved",
                "pending": f"{clean_base}/?pedido={order['order_code']}&status=pending",
                "failure": f"{clean_base}/?pedido={order['order_code']}&status=failure",
            },
            "payment_methods": {
                "installments": int(settings.get("max_installments", 3) or 3),
            },
        }
        if clean_base.startswith("https://"):
            payload["auto_return"] = "approved"
            payload["notification_url"] = f"{clean_base}/api/webhooks/mercadopago"

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        try:
            resp = requests.post(
                "https://api.mercadopago.com/checkout/preferences",
                json=payload,
                headers=headers,
                timeout=15,
            )
            data = resp.json()
            if resp.status_code in (200, 201) and data.get("id"):
                url = data.get("sandbox_init_point") if mode == "sandbox" else data.get("init_point")
                return {
                    "provider": f"mercadopago_{mode}",
                    "external_id": str(data["id"]),
                    "payment_status": "pending",
                    "pix_qr_code": "",
                    "pix_qr_code_base64": "",
                    "checkout_url": url or data.get("init_point", ""),
                    "is_demo": False,
                }
            raise RuntimeError(data.get("message") or str(data))
        except Exception as exc:
            return {
                "provider": "mercadopago_demo",
                "external_id": f"DEMO-CARD-{order['order_code']}",
                "payment_status": "pending",
                "pix_qr_code": "",
                "pix_qr_code_base64": "",
                "checkout_url": "",
                "is_demo": True,
                "warning": f"Fallback para Cartão Demo: {exc}",
            }

    return {
        "provider": "mercadopago_demo",
        "external_id": f"DEMO-CARD-{order['order_code']}",
        "payment_status": "approved",
        "pix_qr_code": "",
        "pix_qr_code_base64": "",
        "checkout_url": "",
        "is_demo": True,
    }


def fetch_mercadopago_payment(payment_id: str, access_token: str) -> dict | None:
    if not payment_id or not access_token:
        return None
    try:
        resp = requests.get(
            f"https://api.mercadopago.com/v1/payments/{payment_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        return None
    return None
