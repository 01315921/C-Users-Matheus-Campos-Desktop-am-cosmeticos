from datetime import datetime, time, timedelta, timezone

try:
    from zoneinfo import ZoneInfo

    BR_TZ = ZoneInfo("America/Sao_Paulo")
except Exception:
    BR_TZ = timezone(timedelta(hours=-3))


def now_brasilia() -> datetime:
    return datetime.now(BR_TZ)


def _parse_hhmm(val: str, fallback=(0, 0)) -> time:
    try:
        parts = (val or "").strip().split(":")
        return time(int(parts[0]) % 24, int(parts[1]) % 60)
    except Exception:
        return time(fallback[0], fallback[1])


def _parse_local_dt(val: str) -> datetime | None:
    raw = (val or "").strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            dt = datetime.strptime(raw[:19], fmt)
            return dt.replace(tzinfo=BR_TZ)
        except Exception:
            continue
    return None


def _scope_label(sale: dict) -> str:
    scope = sale.get("apply_scope") or "all"
    if scope == "category" and sale.get("target_category"):
        return f"Categoria {sale['target_category']}"
    if scope == "products":
        ids = [x for x in str(sale.get("target_product_ids") or "").split(",") if x.strip()]
        return f"{len(ids)} produto(s) selecionado(s)"
    return "Toda a Loja"


def sale_applies_to_product(sale: dict, product: dict) -> bool:
    scope = sale.get("apply_scope") or "all"
    if scope == "all":
        return True
    if scope == "category":
        return (product.get("category") or "").strip().lower() == (sale.get("target_category") or "").strip().lower()
    if scope == "products":
        allowed = {x.strip() for x in str(sale.get("target_product_ids") or "").split(",") if x.strip()}
        return str(product.get("id")) in allowed
    return False


def evaluate_flash_sale(sale: dict, now: datetime | None = None) -> dict:
    """
    Evaluates a flash sale schedule in Brasília time (America/Sao_Paulo).
    Returns status: 'active' | 'upcoming' | 'inactive' | 'ended', plus window timestamps & seconds.
    """
    now = now or now_brasilia()
    if not sale.get("active"):
        return {
            "state": "inactive",
            "starts_at_iso": "",
            "ends_at_iso": "",
            "seconds_remaining": 0,
            "seconds_until_start": 0,
            "scope_label": _scope_label(sale),
        }

    mode = (sale.get("schedule_mode") or "daily_midnight").strip()

    if mode == "scheduled":
        start_dt = _parse_local_dt(sale.get("start_at", ""))
        end_dt = _parse_local_dt(sale.get("end_at", ""))
        if not start_dt or not end_dt or end_dt <= start_dt:
            return {
                "state": "inactive",
                "starts_at_iso": "",
                "ends_at_iso": "",
                "seconds_remaining": 0,
                "seconds_until_start": 0,
                "scope_label": _scope_label(sale),
            }
        if start_dt <= now < end_dt:
            return {
                "state": "active",
                "starts_at_iso": start_dt.isoformat(),
                "ends_at_iso": end_dt.isoformat(),
                "seconds_remaining": max(0, int((end_dt - now).total_seconds())),
                "seconds_until_start": 0,
                "scope_label": _scope_label(sale),
            }
        if now < start_dt:
            return {
                "state": "upcoming",
                "starts_at_iso": start_dt.isoformat(),
                "ends_at_iso": end_dt.isoformat(),
                "seconds_remaining": 0,
                "seconds_until_start": max(0, int((start_dt - now).total_seconds())),
                "scope_label": _scope_label(sale),
            }
        return {
            "state": "ended",
            "starts_at_iso": start_dt.isoformat(),
            "ends_at_iso": end_dt.isoformat(),
            "seconds_remaining": 0,
            "seconds_until_start": 0,
            "scope_label": _scope_label(sale),
        }

    # Daily recurring window (default: 00:00 -> 06:00 every midnight!)
    start_t = _parse_hhmm(sale.get("daily_start_time", "00:00"), (0, 0))
    end_t = _parse_hhmm(sale.get("daily_end_time", "06:00"), (6, 0))

    today = now.date()
    start_today = datetime.combine(today, start_t, tzinfo=BR_TZ)
    end_today = datetime.combine(today, end_t, tzinfo=BR_TZ)

    # Support overnight windows like 23:00 -> 06:00 as well as 00:00 -> 06:00
    if end_today <= start_today:
        # Check if we are in the post-midnight tail of yesterday's window
        start_prev = start_today - timedelta(days=1)
        end_prev = end_today
        if start_prev <= now < end_prev:
            return {
                "state": "active",
                "starts_at_iso": start_prev.isoformat(),
                "ends_at_iso": end_prev.isoformat(),
                "seconds_remaining": max(0, int((end_prev - now).total_seconds())),
                "seconds_until_start": 0,
                "scope_label": _scope_label(sale),
            }
        end_today = end_today + timedelta(days=1)

    if start_today <= now < end_today:
        return {
            "state": "active",
            "starts_at_iso": start_today.isoformat(),
            "ends_at_iso": end_today.isoformat(),
            "seconds_remaining": max(0, int((end_today - now).total_seconds())),
            "seconds_until_start": 0,
            "scope_label": _scope_label(sale),
        }

    next_start = start_today if now < start_today else start_today + timedelta(days=1)
    next_end = end_today if now < start_today else end_today + timedelta(days=1)
    return {
        "state": "upcoming",
        "starts_at_iso": next_start.isoformat(),
        "ends_at_iso": next_end.isoformat(),
        "seconds_remaining": 0,
        "seconds_until_start": max(0, int((next_start - now).total_seconds())),
        "scope_label": _scope_label(sale),
    }


def get_flash_sales_context(conn, now: datetime | None = None) -> dict:
    """
    Returns active flash sales and the primary storefront banner campaign (active preferred over soonest upcoming).
    """
    now = now or now_brasilia()
    rows = conn.execute("SELECT * FROM flash_sales ORDER BY discount_percent DESC, id DESC").fetchall()
    active_sales = []
    upcoming_sales = []

    for r in rows:
        sale = dict(r)
        sale["active"] = bool(sale.get("active"))
        sale["show_countdown_before"] = bool(sale.get("show_countdown_before", 1))
        sale["discount_percent"] = float(sale.get("discount_percent") or 0)
        ev = evaluate_flash_sale(sale, now)
        sale.update(ev)
        if ev["state"] == "active":
            active_sales.append(sale)
        elif ev["state"] == "upcoming" and sale["show_countdown_before"]:
            upcoming_sales.append(sale)

    upcoming_sales.sort(key=lambda s: s["seconds_until_start"])
    banner = active_sales[0] if active_sales else (upcoming_sales[0] if upcoming_sales else None)

    return {
        "server_time_br": now.strftime("%Y-%m-%d %H:%M:%S"),
        "server_clock_br": now.strftime("%H:%M:%S"),
        "active_sales": active_sales,
        "banner_sale": banner,
    }


def apply_flash_sale_to_product(product: dict, active_sales: list[dict]) -> dict:
    """
    Applies the highest-discount matching active flash sale to a serialized product dict.
    """
    best = None
    for sale in active_sales:
        if sale_applies_to_product(sale, product):
            if not best or sale["discount_percent"] > best["discount_percent"]:
                best = sale

    base_price = round(float(product.get("price", 0)), 2)
    product["original_price"] = base_price
    product["flash_sale_active"] = False
    product["flash_sale_percent"] = 0
    product["flash_sale_name"] = ""
    product["flash_sale_badge"] = ""

    if not best or best["discount_percent"] <= 0:
        return product

    pct = min(90.0, float(best["discount_percent"]))
    discounted = round(max(1.0, base_price * (1.0 - pct / 100.0)), 2)
    compare = max(float(product.get("compare_at_price") or 0), base_price)

    product["price"] = discounted
    product["compare_at_price"] = round(compare, 2)
    product["discount_percent"] = round((1 - discounted / compare) * 100) if compare > discounted else round(pct)
    product["flash_sale_active"] = True
    product["flash_sale_percent"] = round(pct)
    product["flash_sale_name"] = best["name"]
    product["flash_sale_badge"] = f"⚡ Relâmpago -{round(pct)}%"
    return product
