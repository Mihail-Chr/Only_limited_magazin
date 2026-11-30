"""
products_save.py — POST /keeper/save_product (v3.7).

Режимы:
- add  — новый товар.
- edit — обновление (смена склада создает новую позицию).
- copy — копия.

Проверки:
1. Обязательные поля: baseGameName, typeGoodId, platformId.
2. Дубли по 8 полям (БЕЗ offerId) → 400.

Пишет: products (INSERT/UPDATE), listings (UPSERT price), stocks (INSERT/UPDATE).
"""
from fastapi import APIRouter, Request

from src.db import get_conn
from src.db_helpers import find_duplicate
from .._shared.common import error, ok, to_int_or_none, to_float_or_none, to_int_default

router = APIRouter()

DEFAULT_STORE_ID = 1
DEFAULT_MARKETPLACE_ID = 1


@router.post("/save_product")
async def save_product(request: Request):
    form = await request.form()
    mode = form.get("mode", "add")

    # --- Сбор данных ---
    data = {
        "baseGameName": (form.get("baseGameName") or "").strip(),
        "typeGoodId": to_int_or_none(form.get("typeGoodId")),
        "platformId": to_int_or_none(form.get("platformId")),
        "editionId": to_int_or_none(form.get("editionId")),
        "regionId": to_int_or_none(form.get("regionId")),
        "publisherId": to_int_or_none(form.get("publisherId")),
        "mediaTypeId": to_int_or_none(form.get("mediaTypeId")),
        "restore": 1 if form.get("restore") else 0,
        "releaseYear": to_int_or_none(form.get("releaseYear")),
        "cost": to_float_or_none(form.get("cost")),
        "ozonPrice": to_float_or_none(form.get("ozonPrice")),
        "quantity": max(0, to_int_default(form.get("quantity"), 0)),
        "warehouse_id": to_int_default(form.get("warehouse_id"), 1),
    }

    # --- Валидация ---
    if not data["baseGameName"]:
        return error("Название игры обязательно")
    if not data["typeGoodId"]:
        return error("Тип товара обязателен")
    if not data["platformId"]:
        return error("Платформа обязательна")
        
    # Проверка года (чтобы не срабатывал CHECK в SQLite)
    if data["releaseYear"] is not None:
        if data["releaseYear"] < 1970 or data["releaseYear"] > 2100:
            return error("Год релиза должен быть в диапазоне от 1970 до 2100")

    exclude_id = None
    if mode == "edit":
        exclude_id = to_int_or_none(form.get("product_id"))
        if not exclude_id:
            return error("product_id обязателен для edit")

    with get_conn() as conn:
        # --- Проверка дублей (8 полей, без offerId) ---
        dup = find_duplicate(conn, data, exclude_product_id=exclude_id)
        if dup:
            return error(f"Такой товар уже есть: '{dup['baseGameName']}'")

        # --- products ---
        if mode == "edit":
            conn.execute("""
                UPDATE products SET
                    baseGameName = ?, typeGoodId = ?, platformId = ?, editionId = ?,
                    regionId = ?, publisherId = ?, mediaTypeId = ?, restore = ?,
                    releaseYear = ?, cost = ?, updatedAt = datetime('now')
                WHERE productId = ?
            """, (
                data["baseGameName"], data["typeGoodId"], data["platformId"],
                data["editionId"], data["regionId"], data["publisherId"],
                data["mediaTypeId"], data["restore"], data["releaseYear"],
                data["cost"], exclude_id,
            ))
            product_id = exclude_id
            conn.execute("UPDATE products SET name = ? WHERE productId = ?", (data["baseGameName"], product_id))
        else:
            cur = conn.execute("""
                INSERT INTO products (
                    name, baseGameName, typeGoodId, platformId, editionId,
                    regionId, publisherId, mediaTypeId, restore, releaseYear, cost,
                    isActive, parseStatus
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'ok')
            """, (
                data["baseGameName"], data["baseGameName"], data["typeGoodId"], data["platformId"],
                data["editionId"], data["regionId"], data["publisherId"],
                data["mediaTypeId"], data["restore"], data["releaseYear"], data["cost"]
            ))
            product_id = cur.lastrowid

        # --- listings (price OZON) ---
        existing_listing = conn.execute(
            "SELECT listingId FROM listings WHERE storeId = ? AND productId = ?",
            (DEFAULT_STORE_ID, product_id),
        ).fetchone()
        if existing_listing:
            conn.execute("UPDATE listings SET price = ? WHERE listingId = ?", (data["ozonPrice"], existing_listing["listingId"]))
        else:
            conn.execute("INSERT INTO listings (storeId, productId, price, status) VALUES (?, ?, ?, 'draft')", (DEFAULT_STORE_ID, product_id, data["ozonPrice"]))

        # --- stocks (quantity + warehouse) ---
        # Если склад сменился (для edit) или это новый товар — проверяем, есть ли позиция на этом складе
        existing_stock = conn.execute(
            "SELECT stockId, quantity FROM stocks WHERE warehouseId = ? AND productId = ?",
            (data["warehouse_id"], product_id)
        ).fetchone()

        if existing_stock:
            # Обновляем количество на этом складе (прибавляем или заменяем)
            # Если это edit, и склад тот же — просто обновляем. Если новый склад — добавляем.
            if mode == "edit" and existing_stock["stockId"]:
                # Проверяем, был ли это тот же склад, что и раньше
                # Для простоты: если edit, и склад тот же — перезаписываем, если другой — добавляем
                conn.execute("UPDATE stocks SET quantity = ?, updatedAt = datetime('now') WHERE stockId = ?", (data["quantity"], existing_stock["stockId"]))
            else:
                conn.execute("UPDATE stocks SET quantity = ?, updatedAt = datetime('now') WHERE stockId = ?", (data["quantity"], existing_stock["stockId"]))
        else:
            # Создаем новую позицию на складе
            conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (?, ?, ?)", (data["warehouse_id"], product_id, data["quantity"]))

        conn.commit()

    return ok(productId=product_id)