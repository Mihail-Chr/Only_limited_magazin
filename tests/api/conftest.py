# tests/api/conftest.py
# Общие фикстуры и хелперы для API-тестов Кладовщика (И и УТ).
# Фикстуры заказов (ИП) остаются локально в test_seller_orders.py.

import re
import pytest


# =====================================================================
# ХЕЛПЕРЫ (разбор HTML-ответов)
# =====================================================================

def row_html(text, product_id, warehouse_id):
    # Возвращает внутренности <tr> товара на указанном складе.
    pattern = (
        r'<tr[^>]*data-product-id="' + str(product_id) + r'"'
        r'[^>]*data-warehouse-id="' + str(warehouse_id) + r'"[^>]*>(.*?)</tr>'
    )
    match = re.search(pattern, text, re.DOTALL)
    return match.group(1) if match else None


def warehouse_cell_text(row_html, warehouse_id):
    # Ячейка склада — select (class="... warehouse-select ...").
    # Возвращает текст ВЫБРАННОЙ опции (название склада) или None.
    cells = re.findall(r'<td[^>]*>(.*?)</td>', row_html, re.DOTALL)
    for cell in cells:
        if 'warehouse-select' not in cell:
            continue
        pattern = (
            r'<option[^>]*value="' + str(warehouse_id) + r'"[^>]*selected[^>]*>(.*?)</option>'
        )
        m = re.search(pattern, cell, re.DOTALL)
        if m:
            return m.group(1).strip()
    return None


def tbody(text):
    # Только тело таблицы (строки): без шапки и без JS страницы.
    if "<tbody>" not in text or "</tbody>" not in text:
        return ""
    return text.split("<tbody>", 1)[1].split("</tbody>", 1)[0]


# =====================================================================
# ФИКСТУРЫ ТОВАРОВ (для И и УТ)
# =====================================================================

@pytest.fixture
def product_two_warehouses(db_conn):
    # Товар 8001 на двух складах: Виталий=5, Вениамин=3
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive)"
        " VALUES (8001, 'UI Test Game', 'UI Test Game', 1)"
    )
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (1, 8001, 5)")
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (2, 8001, 3)")
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM stocks WHERE productId = 8001")
    db_conn.execute("DELETE FROM products WHERE productId = 8001")
    db_conn.commit()


@pytest.fixture
def product_zero_quantity(db_conn):
    # Товар 8002: на складе 1 количество 0
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive)"
        " VALUES (8002, 'UI Zero Game', 'UI Zero Game', 1)"
    )
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (1, 8002, 0)")
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM stocks WHERE productId = 8002")
    db_conn.execute("DELETE FROM products WHERE productId = 8002")
    db_conn.commit()


@pytest.fixture
def product_zero_on_warehouse_2(db_conn):
    # Товар 8006: на складе 2 количество 0, на складе 1 записи нет
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive)"
        " VALUES (8006, 'UI Zero Wh2', 'UI Zero Wh2', 1)"
    )
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (2, 8006, 0)")
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM stocks WHERE productId = 8006")
    db_conn.execute("DELETE FROM products WHERE productId = 8006")
    db_conn.commit()


@pytest.fixture
def product_with_offers(db_conn):
    # Товар 8003: один склад, ДВА артикула в разных магазинах
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive)"
        " VALUES (8003, 'UI Offer Game', 'UI Offer Game', 1)"
    )
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (1, 8003, 1)")
    db_conn.execute(
        "INSERT INTO offerIds (externalOfferId, storeId, productId, marketplaceId)"
        " VALUES ('UI-ART-001', 1, 8003, 1)"
    )
    db_conn.execute(
        "INSERT INTO offerIds (externalOfferId, storeId, productId, marketplaceId)"
        " VALUES ('UI-ART-002', 2, 8003, 1)"
    )
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM offerIds WHERE productId = 8003")
    db_conn.execute("DELETE FROM stocks WHERE productId = 8003")
    db_conn.execute("DELETE FROM products WHERE productId = 8003")
    db_conn.commit()


@pytest.fixture
def product_needs_review(db_conn):
    # Товар 8008 требует редактирования (needsReview = 1)
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive, needsReview)"
        " VALUES (8008, 'UI Review Game', 'UI Review Game', 1, 1)"
    )
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (1, 8008, 2)")
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM stocks WHERE productId = 8008")
    db_conn.execute("DELETE FROM products WHERE productId = 8008")
    db_conn.commit()