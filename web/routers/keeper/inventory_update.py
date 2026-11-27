# web/routers/keeper/inventory_update.py
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from src.db import get_conn

router = APIRouter()


@router.post("/update_stock_inline")
async def update_stock_inline(request: Request):
    data = await request.json()
    product_id = data.get("product_id")
    warehouse_id = data.get("warehouse_id", 1)   # из УТ склад не шлётся -> 1
    quantity = data.get("quantity")

    # Мягкая валидация: из JS прилетают строки
    try:
        product_id = int(product_id)
        warehouse_id = int(warehouse_id)
        quantity = int(quantity)
    except (TypeError, ValueError):
        return JSONResponse({"ok": False, "error": "Некорректные поля"}, status_code=400)

    if product_id <= 0 or warehouse_id <= 0:
        return JSONResponse({"ok": False, "error": "Некорректные id"}, status_code=400)
    if quantity < 0:
        return JSONResponse({"ok": False, "error": "Количество не может быть отрицательным"}, status_code=400)

    with get_conn() as conn:
        try:
            existing = conn.execute(
                "SELECT stockId FROM stocks WHERE warehouseId = ? AND productId = ?",
                (warehouse_id, product_id)
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE stocks SET quantity = ?, updatedAt = datetime('now') WHERE stockId = ?",
                    (quantity, existing["stockId"])
                )
            else:
                conn.execute(
                    "INSERT INTO stocks (warehouseId, productId, quantity) VALUES (?, ?, ?)",
                    (warehouse_id, product_id, quantity)
                )
            conn.execute(
                "UPDATE products SET needsReview = 0 WHERE productId = ?",
                (product_id,)
            )
            conn.commit()
            return {"ok": True}
        except Exception as e:
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)