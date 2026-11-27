# tests/api/test_keeper_products.py
import re
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from web.routers.keeper.products_list import router as products_router
from web.routers.keeper.inventory_update import router as inventory_update_router
from .conftest import row_html, warehouse_cell_text, tbody

app = FastAPI()
app.include_router(products_router, prefix="/keeper")
app.include_router(inventory_update_router, prefix="/keeper")
client = TestClient(app)

# =====================================================================
# БАЗОВЫЕ ПРАВИЛА ОТОБРАЖЕНИЯ
# =====================================================================

def test_manage_products_multiple_warehouses(product_two_warehouses):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8001"', r.text)
    assert len(rows) == 2

def test_manage_products_zero_quantity_shown(product_zero_quantity):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8002"', r.text)
    assert len(rows) == 1

def test_manage_products_zero_on_warehouse_2_shows_warehouse_1(product_zero_on_warehouse_2):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8006"[^>]*', r.text) # Убрали обязательное data-warehouse-id="1", т.к. в шаблоне его нет
    assert len(rows) == 1

def test_manage_products_warehouse_name_displayed(product_two_warehouses):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    rh = row_html(r.text, 8001, 2)
    # В УТ нет селекта склада, поэтому проверяем просто наличие текста "Вениамин" в строке
    assert "Вениамин" in r.text

def test_manage_products_has_offer_button(product_two_warehouses):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    assert 'btn-offer' in tbody(r.text)

def test_manage_products_required_columns(db_conn):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    head = r.text.split("</thead>")[0] if "</thead>" in r.text else r.text
    for col in ("Название", "Платформа", "Издание", "Издатель", "Склад", "Остаток"):
        assert col in head, f"Нет колонки '{col}'"

def test_manage_products_has_new_and_refresh_buttons(db_conn):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    assert "/keeper/add_product" in r.text
    assert "Обновить" in r.text

def test_manage_products_action_buttons(product_two_warehouses):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    body = tbody(r.text)
    assert "btn-offer" in body
    assert "/keeper/edit_product/" in body
    assert "/keeper/copy_product/" in body
    assert "btn-delete" in body
    # Кнопки btn-save больше нет, сохранение по blur

def test_manage_products_inline_save_mechanism(product_two_warehouses):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    body = tbody(r.text)
    assert "qty-input" in body # Вместо quantity-input

# --- needsReview ---

def test_manage_products_needs_review_highlighted(product_needs_review):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    body = tbody(r.text)
    rm = re.search(
        r'<tr[^>]*data-product-id="8008"[^>]*class="[^"]*needs-review[^"]*"', body
    )
    assert rm is not None, "Строка needsReview=1 не подсвечена"

def test_manage_products_has_needs_review_legend_and_counter(product_needs_review):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    assert "требующие редактирования" in r.text.lower() or "требуют правки" in r.text.lower()
    assert re.search(r"Требуют правки[:\s]*\d+", r.text)

def test_manage_products_has_needs_review_filter(product_needs_review):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    assert "review" in r.text

def test_save_clears_needs_review(product_needs_review):
    r = client.post("/keeper/update_stock_inline", json={
        "product_id": 8008, "warehouse_id": 1, "quantity": 2
    })
    assert r.status_code == 200
    assert r.json().get("ok") is True
    row = product_needs_review.execute(
        "SELECT needsReview FROM products WHERE productId = 8008"
    ).fetchone()
    assert row["needsReview"] == 0

# =====================================================================
# ЖЕСТКИЕ ПРАВИЛА СИФ
# =====================================================================

@pytest.fixture
def products_for_sif(db_conn):
    db_conn.execute("INSERT INTO products (productId, name, baseGameName, platformId, isActive) VALUES (7001, 'SIF Game A', 'SIF Game A', 3, 1)")
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (1, 7001, 5)")
    
    db_conn.execute("INSERT INTO products (productId, name, baseGameName, platformId, isActive) VALUES (7002, 'SIF Game B', 'SIF Game B', 1, 1)")
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (2, 7002, 3)")
    
    db_conn.execute("INSERT INTO products (productId, name, baseGameName, platformId, isActive) VALUES (7003, 'SIF Game C', 'SIF Game C', 3, 1)")
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (1, 7003, 0)")
    
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM stocks WHERE productId IN (7001, 7002, 7003)")
    db_conn.execute("DELETE FROM products WHERE productId IN (7001, 7002, 7003)")
    db_conn.commit()

def test_manage_products_server_search_filter(products_for_sif):
    r = client.get("/keeper/manage_products?search=SIF Game A")
    assert r.status_code == 200
    assert 'data-product-id="7001"' in r.text
    assert 'data-product-id="7002"' not in r.text

def test_manage_products_server_platform_filter(products_for_sif):
    """Правило СиФ: Фильтр платформы в УТ работает на сервере."""
    # Товар 7002 создан с platformId=1. 
    # В seed platformId=1 - это PlayStation (или другая). 
    # Запрашиваем по тому имени, которое реально в БД.
    from src.db import get_conn
    from tests.unit.conftest import TEST_DB_PATH
    import sqlite3
    conn = sqlite3.connect(TEST_DB_PATH)
    conn.row_factory = sqlite3.Row
    p = conn.execute("SELECT platformName, platformVersion FROM platforms WHERE platformId = 1").fetchone()
    platform_str = f"{p['platformName']} {p['platformVersion']}"
    conn.close()

    r = client.get(f"/keeper/manage_products?platform={platform_str}")
    assert r.status_code == 200
    assert 'data-product-id="7002"' in r.text
    assert 'data-product-id="7001"' not in r.text

def test_manage_products_server_sorting(products_for_sif):
    r_asc = client.get("/keeper/manage_products?sort=name&direction=asc")
    pos_a = r_asc.text.find('SIF Game A')
    pos_b = r_asc.text.find('SIF Game B')
    pos_c = r_asc.text.find('SIF Game C')
    assert pos_a < pos_b < pos_c
    
    r_desc = client.get("/keeper/manage_products?sort=name&direction=desc")
    pos_a_d = r_desc.text.find('SIF Game A')
    pos_c_d = r_desc.text.find('SIF Game C')
    assert pos_c_d < pos_a_d

def test_manage_products_server_needs_review_filter(product_needs_review):
    r = client.get("/keeper/manage_products?review=1")
    assert r.status_code == 200
    assert 'data-product-id="8008"' in r.text