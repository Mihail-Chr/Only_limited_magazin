"""
db_helpers.py — помощники для работы с БД (v3.4).
"""
def _to_int_or_none(value):
    if value in ("", "None", None):
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None

def find_product_by_offer(conn, external_offer_id: str, store_id: int, marketplace_id: int):
    if not external_offer_id: return None
    row = conn.execute(
        "SELECT productId FROM offerIds WHERE externalOfferId = ? AND storeId = ? AND marketplaceId = ?",
        (external_offer_id, store_id, marketplace_id)
    ).fetchone()
    return row["productId"] if row else None

def create_product_with_offer(conn, external_offer_id: str, store_id: int, marketplace_id: int, name: str) -> int:
    cur = conn.execute("INSERT INTO products (name, isActive, parseStatus) VALUES (?, 1, 'ok')", (name,))
    product_id = cur.lastrowid
    conn.execute(
        "INSERT INTO offerIds (externalOfferId, storeId, productId, marketplaceId) VALUES (?, ?, ?, ?)",
        (external_offer_id, store_id, product_id, marketplace_id)
    )
    return product_id

def find_duplicate(conn, data: dict, exclude_product_id=None):
    """Ищет дубли одним SQL-запросом."""
    base = (data.get("baseGameName") or "").strip().lower()
    sql = """
        SELECT productId, baseGameName
        FROM products
        WHERE isActive = 1
          AND LOWER(TRIM(baseGameName)) = ?
          AND COALESCE(platformId, -1) = COALESCE(?, -1)
          AND COALESCE(editionId, -1) = COALESCE(?, -1)
          AND COALESCE(regionId, -1) = COALESCE(?, -1)
          AND COALESCE(mediaTypeId, -1) = COALESCE(?, -1)
          AND COALESCE(publisherId, -1) = COALESCE(?, -1)
          AND COALESCE(typeGoodId, -1) = COALESCE(?, -1)
          AND COALESCE(restore, 0) = ?
    """
    params = [
        base,
        _to_int_or_none(data.get("platformId")),
        _to_int_or_none(data.get("editionId")),
        _to_int_or_none(data.get("regionId")),
        _to_int_or_none(data.get("mediaTypeId")),
        _to_int_or_none(data.get("publisherId")),
        _to_int_or_none(data.get("typeGoodId")),
        int(data.get("restore") or 0),
    ]
    if exclude_product_id is not None:
        sql += " AND productId != ?"
        params.append(exclude_product_id)
    return conn.execute(sql, params).fetchone()