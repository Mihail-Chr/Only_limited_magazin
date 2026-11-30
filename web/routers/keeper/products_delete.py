from fastapi import APIRouter
from src.db import get_conn
from .._shared.common import error, ok

router = APIRouter()

@router.post("/delete_product/{product_id}")
def delete_product(product_id: int):
    with get_conn() as conn:
        # 1. Проверяем, есть ли продажи
        sales = conn.execute(
            "SELECT COUNT(*) FROM salesOrderItems WHERE productId = ?",
            (product_id,)
        ).fetchone()[0]

        if sales > 0:
            return error("Нельзя удалить: товар есть в истории продаж")

        # 2. Проверяем остатки (СУММА по всем складам)
        total_stock = conn.execute(
            "SELECT COALESCE(SUM(quantity), 0) FROM stocks WHERE productId = ?",
            (product_id,)
        ).fetchone()[0]

        if total_stock > 0:
            return error("Нельзя удалить: товар есть на складе (остаток больше 0)")

        # 3. Удаляем связанные записи (если есть) и сам товар
        conn.execute("DELETE FROM offerIds WHERE productId = ?", (product_id,))
        conn.execute("DELETE FROM listings WHERE productId = ?", (product_id,))
        conn.execute("DELETE FROM stocks WHERE productId = ?", (product_id,))
        conn.execute("DELETE FROM products WHERE productId = ?", (product_id,))
        conn.commit()
        
        return ok()