"""
db_helpers.py — помощники для работы с БД (v3.3).

Содержит:
- offerIds: find_product_by_offer, create_product_with_offer.
- Поиск дублей: find_duplicate (перенесено из web/routers/keeper/_duplicates.py).
"""


# =====================================================================
# ВНУТРЕННИЕ ПОМОЩНИКИ
# =====================================================================

def _to_int_or_none(value):
    """Приведение к int (или None)."""
    if value in ("", "None", None):
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


# =====================================================================
# OFFER IDS
# =====================================================================

def find_product_by_offer(conn, external_offer_id: str, store_id: int, marketplace_id: int):
    """
    Ищет productId через offerIds по связке (externalOfferId, storeId, marketplaceId).

    Args:
        conn: соединение с БД.
        external_offer_id: артикул на площадке.
        store_id: ID магазина.
        marketplace_id: ID площадки.

    Returns:
        productId или None (если не найдено).
    """
    if not external_offer_id:
        return None
    row = conn.execute(
        """SELECT productId FROM offerIds
           WHERE externalOfferId = ? AND storeId = ? AND marketplaceId = ?""",
        (external_offer_id, store_id, marketplace_id)
    ).fetchone()
    return row["productId"] if row else None


def create_product_with_offer(conn, external_offer_id: str, store_id: int,
                              marketplace_id: int, name: str) -> int:
    """
    Создаёт products (без offerId) + offerIds (с externalOfferId).

    Args:
        conn: соединение с БД.
        external_offer_id: артикул на площадке.
        store_id: ID магазина.
        marketplace_id: ID площадки.
        name: название товара (обычно "Товар X" — заглушка).

    Returns:
        productId (новый).
    """
    cur = conn.execute(
        "INSERT INTO products (name, isActive, parseStatus) VALUES (?, 1, 'ok')",
        (name,)
    )
    product_id = cur.lastrowid

    conn.execute(
        """INSERT INTO offerIds (externalOfferId, storeId, productId, marketplaceId)
           VALUES (?, ?, ?, ?)""",
        (external_offer_id, store_id, product_id, marketplace_id)
    )
    return product_id


# =====================================================================
# ПОИСК ДУБЛЕЙ (перенесено из web/routers/keeper/_duplicates.py)
# =====================================================================

def _norm(value):
    """Нормализация значения для сравнения (None/'' -> -1)."""
    if value is None or value == "":
        return -1
    return value


def _key(baseGameName, platformId, editionId, regionId, mediaTypeId,
         publisherId, typeGoodId, restore):
    """Ключ для сравнения дублей (8 полей)."""
    return (
        (baseGameName or "").strip().lower(),
        _norm(platformId),
        _norm(editionId),
        _norm(regionId),
        _norm(mediaTypeId),
        _norm(publisherId),
        _norm(typeGoodId),
        int(restore or 0),
    )


def find_duplicate(conn, data: dict, exclude_product_id=None):
    """
    Ищет дубль среди isActive=1.

    Ключ: baseGameName + platformId + editionId + regionId + mediaTypeId
          + publisherId + typeGoodId + restore (NULL ≠ значение, через -1).

    Args:
        conn: соединение с БД.
        data: dict с полями (baseGameName, platformId, editionId, ...).
        exclude_product_id: ID товара, который исключить из поиска (для edit).

    Returns:
        row (productId, baseGameName) или None.
    """
    key = _key(
        data.get("baseGameName"),
        _to_int_or_none(data.get("platformId")),
        _to_int_or_none(data.get("editionId")),
        _to_int_or_none(data.get("regionId")),
        _to_int_or_none(data.get("mediaTypeId")),
        _to_int_or_none(data.get("publisherId")),
        _to_int_or_none(data.get("typeGoodId")),
        _to_int_or_none(data.get("restore")) or 0,
    )

    rows = conn.execute("""
        SELECT productId, baseGameName,
               platformId, editionId, regionId, mediaTypeId,
               publisherId, typeGoodId, restore
        FROM products
        WHERE isActive = 1
    """).fetchall()

    for r in rows:
        if exclude_product_id is not None and r["productId"] == exclude_product_id:
            continue
        rkey = _key(
            r["baseGameName"], r["platformId"], r["editionId"],
            r["regionId"], r["mediaTypeId"], r["publisherId"],
            r["typeGoodId"], r["restore"],
        )
        if rkey == key:
            return r
    return None