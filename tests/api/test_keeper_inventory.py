# tests/api/test_keeper_inventory.py
import re
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from web.routers.keeper.inventory_list import router as inventory_router
from .conftest import tbody, row_html, warehouse_cell_text

app = FastAPI()
app.include_router(inventory_router, prefix="/keeper")
client = TestClient(app)

# =====================================================================
# БАЗОВЫЕ ПРАВИЛА ОТОБРАЖЕНИЯ (ТОВАР x СКЛАД)
# =====================================================================

def test_inventory_multiple_warehouses(product_two_warehouses):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8001"', r.text)
    assert len(rows) == 2

def test_inventory_zero_quantity_shown(product_zero_quantity):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8002"', r.text)
    assert len(rows) == 1

def test_inventory_zero_on_warehouse_2_shows_warehouse_1(product_zero_on_warehouse_2):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8006"[^>]*data-warehouse-id="1"', r.text)
    assert len(rows) == 1

def test_inventory_warehouse_name_displayed(product_two_warehouses):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    rh = row_html(r.text, 8001, 1)
    assert rh is not None
    wc = warehouse_cell_text(rh, 1)
    assert wc not in (None, "1", "—", "")
    assert not wc.isdigit()
    assert wc == "Виталий"

def test_inventory_has_offer_button(product_two_warehouses):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    assert 'btn-offer' in tbody(r.text)

def test_inventory_add_button(db_conn):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    assert "/keeper/add_product" in r.text

def test_inventory_required_columns(db_conn):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    head = r.text.split("</thead>")[0] if "</thead>" in r.text else r.text
    for col in ("Наименование", "Платформа", "Издание", "Издатель", "Склад", "Кол-во"):
        assert col in head, f"Нет колонки '{col}'"
    assert ">Л<" in head or ">л<" in head

def test_inventory_has_new_and_refresh_buttons(db_conn):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    assert "/keeper/add_product" in r.text
    assert "Обновить" in r.text

def test_inventory_inline_save_mechanism(product_two_warehouses):
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    body = tbody(r.text)
    assert "quantity-input" in body
    assert "warehouse-select" in body
    assert "btn-save" in body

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

def test_inventory_server_search_filter(products_for_sif):
    r = client.get("/keeper/inventory?search=SIF Game B")
    assert r.status_code == 200
    assert 'data-product-id="7002"' in r.text
    assert 'data-product-id="7001"' not in r.text
    assert 'data-product-id="7003"' not in r.text

def test_inventory_server_platform_filter(products_for_sif):
    r = client.get("/keeper/inventory?platform=PlayStation 5")
    assert r.status_code == 200
    assert 'data-product-id="7001"' in r.text
    assert 'data-product-id="7003"' in r.text
    assert 'data-product-id="7002"' not in r.text

def test_inventory_server_sorting_name(products_for_sif):
    r_asc = client.get("/keeper/inventory?sort=name&direction=asc")
    pos_a = r_asc.text.find('SIF Game A')
    pos_c = r_asc.text.find('SIF Game C')
    assert pos_a < pos_c
    
    r_desc = client.get("/keeper/inventory?sort=name&direction=desc")
    pos_a_desc = r_desc.text.find('SIF Game A')
    pos_c_desc = r_desc.text.find('SIF Game C')
    assert pos_c_desc < pos_a_desc

def test_inventory_server_sorting_platform(products_for_sif):
    r = client.get("/keeper/inventory?sort=platform&direction=asc")
    pos_b = r.text.find('SIF Game B')
    pos_a = r.text.find('SIF Game A')
    assert pos_b < pos_a