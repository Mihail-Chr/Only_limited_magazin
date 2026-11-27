# web/routers/keeper/_queries.py
# Общие SQL-запросы для Инвентаризации и УТ.
# Серверная фильтрация + сортировка (SQLite).

def _build_filters(search, platform, edition, region, publisher, needs_review_only):
    """Возвращает (sql_where, params) — общий кусок для обеих веток UNION."""
    where = []
    params = []

    if search:
        where.append("(p.baseGameName LIKE ? OR EXISTS("
                     "  SELECT 1 FROM offerIds oi2 WHERE oi2.productId = p.productId"
                     "  AND oi2.externalOfferId LIKE ?))")
        like = f"%{search}%"
        params += [like, like]

    if platform:
        where.append("(pl.platformName || ' ' || pl.platformVersion) = ?")
        params.append(platform)

    if edition:
        where.append("ed.editionName = ?")
        params.append(edition)

    if region:
        where.append("r.regionName = ?")
        params.append(region)

    if publisher:
        where.append("pub.publisherName = ?")
        params.append(publisher)

    if needs_review_only:
        where.append("p.needsReview = 1")

    sql = (" WHERE p.isActive = 1" + (" AND " + " AND ".join(where) if where else ""))
    return sql, params


def get_product_rows(
    conn,
    search: str = "",
    platform: str = "",
    edition: str = "",
    region: str = "",
    publisher: str = "",
    needs_review_only: bool = False,
    sort: str = "name",
    direction: str = "asc",
):
    """
    Правила отображения (утверждены 2026-11-24):
      - Не 0 только на одном складе  -> 1 строка (этот склад).
      - Все позиции 0 или позиций нет -> 1 строка: склад 1, количество 0.
      - Не 0 на обоих складах         -> 2 строки (каждая со своим количеством).
      - Всегда минимум одна строка.
    """
    # Белый список сортируемых колонок — защита от инъекций
    sort_map = {
        "name":     "name COLLATE NOCASE",
        "platform": "platform COLLATE NOCASE",
        "offer_id": "offer_id COLLATE NOCASE",
    }
    order_col = sort_map.get(sort, "name COLLATE NOCASE")
    order_dir = "DESC" if direction == "desc" else "ASC"

    where_sql, params = _build_filters(
        search, platform, edition, region, publisher, needs_review_only
    )

    # Часть 1: склады с положительным остатком
        # Часть 1: склады с положительным остатком
    sql_part1 = (
        "SELECT p.productId AS id, "
        "       p.baseGameName AS name, "
        "       pl.platformName || ' ' || pl.platformVersion AS platform, "
        "       ed.editionName AS edition, "
        "       r.regionName   AS region, "
        "       pub.publisherName AS publisher, "
        "       s.quantity AS quantity, "
        "       s.warehouseId AS warehouse_id, "
        "       w.name AS warehouse_name, "
        "       p.restore, "
        "       p.needsReview, "
        "       p.cost, "        
        "       (SELECT COALESCE("
        "            (SELECT price FROM listings WHERE storeId = 1 AND productId = p.productId), "
        "            (SELECT salePrice FROM salesOrderItems WHERE productId = p.productId AND salePrice > 0 ORDER BY salesOrderItemId DESC LIMIT 1)"
        "        )) AS ozon_price, "
        "       (SELECT oi.externalOfferId FROM offerIds oi "
        "         WHERE oi.productId = p.productId AND oi.storeId = 1 LIMIT 1) AS offer_id "
        "FROM products p "
        "JOIN stocks s ON s.productId = p.productId AND s.quantity > 0 "
        "JOIN warehouses w ON w.warehouseId = s.warehouseId "
        "LEFT JOIN platforms pl ON pl.platformId = p.platformId "
        "LEFT JOIN editionTypes ed ON ed.editionId = p.editionId "
        "LEFT JOIN regions r ON r.regionId = p.regionId "
        "LEFT JOIN publishers pub ON pub.publisherId = p.publisherId "
        + where_sql
    )

    # Часть 2 (fallback): товары без положительных остатков
    sql_part2 = (
        "SELECT p.productId, "
        "       p.baseGameName, "
        "       pl.platformName || ' ' || pl.platformVersion, "
        "       ed.editionName, "
        "       r.regionName, "
        "       pub.publisherName, "
        "       0, "  
        "       1, "  
        "       w1.name, " 
        "       p.restore, "
        "       p.needsReview, "
        "       p.cost, "       
        "       (SELECT COALESCE("
        "            (SELECT price FROM listings WHERE storeId = 1 AND productId = p.productId), "
        "            (SELECT salePrice FROM salesOrderItems WHERE productId = p.productId AND salePrice > 0 ORDER BY salesOrderItemId DESC LIMIT 1)"
        "        )), "
        "       (SELECT oi.externalOfferId FROM offerIds oi "
        "         WHERE oi.productId = p.productId AND oi.storeId = 1 LIMIT 1) "
        "FROM products p "
        "JOIN warehouses w1 ON w1.warehouseId = 1 "
        "LEFT JOIN platforms pl ON pl.platformId = p.platformId "
        "LEFT JOIN editionTypes ed ON ed.editionId = p.editionId "
        "LEFT JOIN regions r ON r.regionId = p.regionId "
        "LEFT JOIN publishers pub ON pub.publisherId = p.publisherId "
        + where_sql +
        " AND NOT EXISTS (SELECT 1 FROM stocks s2 "
        "                 WHERE s2.productId = p.productId AND s2.quantity > 0)"
    )

    sql = f"SELECT * FROM ({sql_part1} UNION ALL {sql_part2}) ORDER BY {order_col} {order_dir}"
    return conn.execute(sql, params + params).fetchall()


def get_needs_review_count(conn):
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM products WHERE needsReview = 1 AND isActive = 1"
    ).fetchone()
    return row["cnt"] if row else 0


def get_offers(conn, product_id):
    sql = (
        "SELECT o.externalOfferId, m.name AS marketplace_name "
        "FROM offerIds o "
        "JOIN marketplaces m ON m.marketplaceId = o.marketplaceId "
        "WHERE o.productId = ? "
        "ORDER BY o.marketplaceId"
    )
    return conn.execute(sql, (product_id,)).fetchall()