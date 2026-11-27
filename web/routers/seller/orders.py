# web/routers/seller/orders.py
from pathlib import Path
from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from src.db import get_conn
from datetime import datetime
from pydantic import BaseModel
from typing import List

router = APIRouter()
BASE_DIR = Path(__file__).resolve().parent.parent.parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")

STATUS_MAP = {
    'paid': 'Оплачен', 'shipped': 'Отправлен', 'received': 'Получен',
    'refusal': 'Возврат', 'cancelled': 'Отменён',
    'awaiting_packaging': 'Ожидает упаковки', 'awaiting_deliver': 'Ожидает отгрузки',
    'delivering': 'Доставляется', 'delivered': 'Доставлен'
}

PAGE_SIZE = 100

# Выражение даты заказа: первый статус, иначе дата создания.
DATE_EXPR = (
    "COALESCE("
    "(SELECT MIN(statusDate) FROM salesOrderStatusHistory "
    " WHERE salesOrderId = so.salesOrderId), "
    "so.createdAt)"
)

@router.get("/orders", response_class=HTMLResponse)
def orders_list(
    request: Request,
    date_from: str = Query(None),
    date_to: str = Query(None),
    page: int = Query(1),
    sort_date: str = Query("asc"),
    sort_status: str = Query(""),
):
    with get_conn() as conn:
        query = (
            "SELECT so.salesOrderId AS id, "
            "       so.marketplaceOrderId AS order_num, "
            "       so.createdAt AS created_at, "
            "       " + DATE_EXPR + " AS display_date, "
            "       b.buyerNickname AS buyer, "
            "       m.name AS marketplace, "
            "       p.baseGameName AS product_name, "
            "       soi.quantity, "
            "       soi.salePrice AS price, "
            "       soi.salesOrderItemId AS item_id, "
            "       soi.isCancelled, "
            "       (SELECT statusName FROM salesOrderStatusHistory h "
            "        JOIN statuses st ON st.statusId = h.statusId "
            "        WHERE h.salesOrderId = so.salesOrderId "
            "        ORDER BY h.statusDate DESC LIMIT 1) AS current_status "
            "FROM salesOrders so "
            "JOIN marketplaces m ON m.marketplaceId = so.marketplaceId "
            "JOIN buyers b ON b.buyerId = so.buyerId "
            "JOIN salesOrderItems soi ON soi.salesOrderId = so.salesOrderId "
            "JOIN products p ON p.productId = soi.productId "
            "WHERE 1=1 "
        )
        params = []
        if date_from:
            query += " AND " + DATE_EXPR + " >= ? "
            params.append(date_from + " 00:00:00")
        if date_to:
            query += " AND " + DATE_EXPR + " <= ? "
            params.append(date_to + " 23:59:59")
        
        if sort_status:
            query += f" ORDER BY current_status {sort_status.upper()}, {DATE_EXPR} {sort_date.upper()} "
        else:
            query += f" ORDER BY {DATE_EXPR} {sort_date.upper()} "

        query += " LIMIT ? OFFSET ? "
        params.extend([PAGE_SIZE, max(page - 1, 0) * PAGE_SIZE])

        rows = conn.execute(query, params).fetchall()

        result_rows = []
        for row in rows:
            row_dict = dict(row)
            st = row_dict.get('current_status')
            if row_dict['isCancelled']:
                row_dict['status_ru'] = 'Отменён'
            else:
                row_dict['status_ru'] = STATUS_MAP.get(st, st or '—')
            result_rows.append(row_dict)

        return templates.TemplateResponse(request, "seller_orders.html", {
            "rows": result_rows,
            "date_from": date_from or "",
            "date_to": date_to or "",
            "page": page,
            "page_size": PAGE_SIZE,
            "sort_date": sort_date,
            "sort_status": sort_status,
        })


@router.get("/pending", response_class=HTMLResponse)
def pending_orders(request: Request):
    with get_conn() as conn:
        query = (
            "SELECT so.salesOrderId AS id, "
            "       so.marketplaceOrderId AS order_num, "
            "       " + DATE_EXPR + " AS display_date, "
            "       m.name AS marketplace, "
            "       st.name AS store_name, "
            "       b.buyerNickname AS buyer, "
            "       p.baseGameName AS product_name, "
            "       o.externalOfferId AS offer_id, "
            "       soi.quantity, "
            "       w.name AS warehouse_name, "
            "       soi.salesOrderItemId AS item_id, "
            "       (SELECT statusName FROM salesOrderStatusHistory h2 "
            "        JOIN statuses st2 ON st2.statusId = h2.statusId "
            "        WHERE h2.salesOrderId = so.salesOrderId "
            "        ORDER BY h2.statusDate DESC LIMIT 1) AS current_status "
            "FROM salesOrders so "
            "JOIN marketplaces m ON m.marketplaceId = so.marketplaceId "
            "JOIN stores st ON st.marketplaceId = m.marketplaceId "
            "JOIN buyers b ON b.buyerId = so.buyerId "
            "JOIN salesOrderItems soi ON soi.salesOrderId = so.salesOrderId "
            "JOIN products p ON p.productId = soi.productId "
            "JOIN warehouses w ON w.warehouseId = soi.warehouseId "
            "LEFT JOIN offerIds o ON o.productId = p.productId AND o.storeId = st.storeId "
            "WHERE soi.isCancelled = 0 "
            "AND ( "
            "  (SELECT statusName FROM salesOrderStatusHistory h "
            "   JOIN statuses st3 ON st3.statusId = h.statusId "
            "   WHERE h.salesOrderId = so.salesOrderId "
            "   ORDER BY h.statusDate DESC LIMIT 1) "
            "  IN ('awaiting_packaging', 'awaiting_deliver') "
            "  OR m.code = 'manual' "
            ") "
            "ORDER BY " + DATE_EXPR + " ASC"
        )
        rows = conn.execute(query).fetchall()
        result_rows = []
        for row in rows:
            row_dict = dict(row)
            st = row_dict.get('current_status')
            row_dict['status_ru'] = STATUS_MAP.get(st, st or '—')
            result_rows.append(row_dict)
        return templates.TemplateResponse(request, "seller_pending.html", {"rows": result_rows})


# =====================================================================
# ОТМЕНА ПОЗИЦИЙ (восстановлено!)
# =====================================================================

class CancelBatchRequest(BaseModel):
    item_ids: List[int]

@router.post("/cancel_batch")
def cancel_batch(data: CancelBatchRequest):
    if not data.item_ids:
        return JSONResponse({"ok": False, "error": "Нет выбранных позиций"}, status_code=400)
    
    with get_conn() as conn:
        placeholders = ",".join(["?"] * len(data.item_ids))
        items = conn.execute(
            "SELECT salesOrderItemId, productId, quantity, warehouseId, salesOrderId, isCancelled "
            "FROM salesOrderItems WHERE salesOrderItemId IN (" + placeholders + ")",
            data.item_ids
        ).fetchall()
        
        if not items:
            return JSONResponse({"ok": False, "error": "Позиции не найдены"}, status_code=404)

        cancelled_count = 0
        skipped_count = 0
        
        for item in items:
            if not item["isCancelled"]:
                # Возвращаем остаток на склад
                existing = conn.execute(
                    "SELECT stockId, quantity FROM stocks WHERE warehouseId = ? AND productId = ?",
                    (item["warehouseId"], item["productId"])
                ).fetchone()
                
                if existing:
                    new_qty = existing["quantity"] + item["quantity"]
                    conn.execute(
                        "UPDATE stocks SET quantity = ?, updatedAt = datetime('now') WHERE stockId = ?",
                        (new_qty, existing["stockId"])
                    )
                else:
                    conn.execute(
                        "INSERT INTO stocks (warehouseId, productId, quantity) VALUES (?, ?, ?)",
                        (item["warehouseId"], item["productId"], item["quantity"])
                    )
                
                # Помечаем как отмененный
                conn.execute(
                    "UPDATE salesOrderItems SET isCancelled = 1 WHERE salesOrderItemId = ?",
                    (item["salesOrderItemId"],)
                )
                cancelled_count += 1
            else:
                skipped_count += 1

        # Если отменили все позиции в заказе — меняем статус заказа на 'refusal'
        order_ids = set(item["salesOrderId"] for item in items)
        for order_id in order_ids:
            remaining = conn.execute(
                "SELECT COUNT(*) FROM salesOrderItems WHERE salesOrderId = ? AND isCancelled = 0",
                (order_id,)
            ).fetchone()[0]
            
            if remaining == 0:
                status_row = conn.execute(
                    "SELECT statusId FROM statuses WHERE statusName = 'refusal' AND statusType = 'sale'"
                ).fetchone()
                if status_row:
                    conn.execute(
                        "INSERT INTO salesOrderStatusHistory (salesOrderId, statusId, statusDate) VALUES (?, ?, ?)",
                        (order_id, status_row["statusId"], datetime.now().isoformat())
                    )
        conn.commit()

        msg = "Отменено: " + str(cancelled_count) + "."
        if skipped_count:
            msg += " Пропущено (уже отменены): " + str(skipped_count) + "."
            
        return JSONResponse({
            "ok": True,
            "cancelled": cancelled_count,
            "skipped": skipped_count,
            "message": msg
        })