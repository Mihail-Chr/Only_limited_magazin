# web/routers/keeper/_queries.py

def _build_filters(search, platform, edition, region, publisher, needs_review_only):
    """Возвращает (sql_where, params) — общий кусок для фильтрации."""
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
    warehouse_id: int = 0,  # 0 = Все склады
    sort: str = "name",
    direction: str = "asc",
):
    # Белый список сортируемых колонок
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

    # Если warehouse_id = 0 (Все склады) — группируем и суммируем
    if warehouse_id == 0:
        group_by = "GROUP BY p.productId"
        select_qty = "SUM(s.quantity) AS quantity"
        select_wh_id = "0 AS warehouse_id"
        select_wh_name = "'Все склады' AS warehouse_name"
        stock_join = "LEFT JOIN stocks s ON s.productId = p.productId"
    else:
        # Конкретный склад — берем его остатки
        group_by = "" # Не группируем, будет одна строка на склад
        select_qty = "COALESCE(s.quantity, 0) AS quantity"
        select_wh_id = "? AS warehouse_id"  # Параметр
        select_wh_name = "w.name AS warehouse_name"
        stock_join = "LEFT JOIN stocks s ON s.productId = p.productId AND s.warehouseId = ? AND s.quantity > 0"
        params = [warehouse_id] + params # Важно: параметры для JOIN идут первыми в запросе!
        params = params + [warehouse_id] # И для SELECT

    sql = (
        "SELECT p.productId AS id, "
        "       p.baseGameName AS name, "
        "       pl.platformName || ' ' || pl.platformVersion AS platform, "
        "       ed.editionName AS edition, "
        "       r.regionName   AS region, "
        "       pub.publisherName AS publisher, "
        f"       {select_qty}, "
        f"       {select_wh_id}, "
        f"       {select_wh_name}, "
        "       p.restore, p.needsReview, p.cost, "
        "       (SELECT COALESCE("
        "            (SELECT price FROM listings WHERE storeId = 1 AND productId = p.productId), "
        "            (SELECT salePrice FROM salesOrderItems WHERE productId = p.productId AND salePrice > 0 ORDER BY salesOrderItemId DESC LIMIT 1)"
        "        )) AS ozon_price, "
        "       (SELECT oi.externalOfferId FROM offerIds oi "
        "         WHERE oi.productId = p.productId AND oi.storeId = 1 LIMIT 1) AS offer_id "
        "FROM products p "
        f"{stock_join} "
        "LEFT JOIN warehouses w ON w.warehouseId = s.warehouseId "
        "LEFT JOIN platforms pl ON pl.platformId = p.platformId "
        "LEFT JOIN editionTypes ed ON ed.editionId = p.editionId "
        "LEFT JOIN regions r ON r.regionId = p.regionId "
        "LEFT JOIN publishers pub ON pub.publisherId = p.publisherId "
        f"{where_sql} "
        f"{group_by} "
        f"ORDER BY {order_col} {order_dir}"
    )

    return conn.execute(sql, params).fetchall()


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