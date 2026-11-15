"""
db_helpers.py — помощники для работы с БД (v3.2).

Пока — только offerIds (связка: externalOfferId + storeId + productId + marketplaceId).

Использование:
    from src.db_helpers import find_product_by_offer, create_product_with_offer

    product_id = find_product_by_offer(conn, "TEST-001", store_id=1, marketplace_id=1)
    if not product_id:
        product_id = create_product_with_offer(conn, "TEST-001", store_id=1, marketplace_id=1, name="Товар TEST-001")
"""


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