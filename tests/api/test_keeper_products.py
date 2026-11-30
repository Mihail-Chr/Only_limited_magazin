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
# БАЗОВЫЕ ПРАВИЛА
# =====================================================================

def test_manage_products_multiple_warehouses(product_two_warehouses):
    """В режиме 'Все склады' товар выводится одной строкой."""
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8001"', r.text)
    assert len(rows) == 1

def test_manage_products_zero_quantity_shown(product_zero_quantity):
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8002"', r.text)
    assert len(rows) == 1

def test_manage_products_zero_on_warehouse_2_shows_warehouse_1(product_zero_on_warehouse_2):
    r = client.get("/keeper/manage_products?warehouse_id=1")
    assert r.status_code == 200
    rows = re.findall(r'<tr[^>]*data-product-id="8006"', r.text)
    assert len(rows) == 1

def test_manage_products_warehouse_name_displayed(product_two_warehouses):
    r = client.get("/keeper/manage_products?warehouse_id=2")
    assert r.status_code == 200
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
    body = tbody(r.text)
    assert "btn-save-row" in body
    # В режиме "Все склады" кнопка сохранения скрыта
    assert 'display:none' in body or 'display: none' in body

def test_manage_products_inline_save_mechanism(product_two_warehouses):
    r = client.get("/keeper/manage_products?warehouse_id=1")
    assert r.status_code == 200
    body = tbody(r.text)
    assert "qty-input" in body  # <--- ИЗМЕНЕНО: в УТ класс qty-input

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
    r = client.get("/keeper/manage_products?platform=PlayStation 5")
    assert r.status_code == 200
    assert 'data-product-id="7001"' in r.text
    assert 'data-product-id="7003"' in r.text
    assert 'data-product-id="7002"' not in r.text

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

def test_manage_products_has_offer_js_handler(product_two_warehouses):
    """Проверяем, что для кнопки 'А' есть JS-обработчик (fetch)."""
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    # Проверяем наличие ключевых слов в скрипте
    assert "btn-offer" in r.text
    assert "/keeper/api/offers/" in r.text

def test_inventory_products_warehouse_select_has_no_duplicates(db_conn):
    r = client.get("/keeper/inventory")
    body = tbody(r.text)
    # В одной строке должен быть только один селект с value="0"
    # Считаем количество селектов склада и количество value="0"
    assert body.count('row-warehouse-select') == body.count('<option value="0"')

# =====================================================================
# ТЕСТЫ НА БАГИ С ВИДИМОСТЬЮ (Защита от случайного скрытия)
# =====================================================================

def test_manage_products_specific_warehouse_input_not_disabled(product_two_warehouses):
    """При выборе конкретного склада инпут НЕ должен быть disabled в HTML."""
    # Запрашиваем конкретный склад (1 = Виталий)
    r = client.get("/keeper/manage_products?warehouse_id=1")
    assert r.status_code == 200
    body = tbody(r.text)
    
    # Ищем инпут для товара 8001
    # В регулярке ищем input, у которого есть value="5" (остаток на складе 1)
    # И проверяем, что в этом теге нет слова disabled
    import re
    input_match = re.search(r'<input[^>]*value="5"[^>]*>', body)
    assert input_match is not None, "Не найден инпут с остатком 5"
    input_tag = input_match.group(0)
    
    assert 'disabled' not in input_tag, "Инпут не должен быть disabled при выборе конкретного склада"

def test_manage_products_specific_warehouse_btn_visible(product_two_warehouses):
    """При выборе конкретного склада кнопка сохранения НЕ должна быть скрыта через display:none в HTML."""
    r = client.get("/keeper/manage_products?warehouse_id=1")
    assert r.status_code == 200
    body = tbody(r.text)
    
    # Ищем кнопку btn-save-row для товара 8001
    import re
    # Ищем кнопку, которая идет после btn-offer
    btn_match = re.search(r'<button[^>]*class="btn-save-row"[^>]*>', body)
    assert btn_match is not None, "Кнопка btn-save-row не найдена"
    btn_tag = btn_match.group(0)
    
    # В HTML не должно быть style="display:none" для этой кнопки, если склад выбран
    assert 'display:none' not in btn_tag, "Кнопка не должна быть скрыта через display:none в HTML при выборе склада"

def test_manage_products_all_warehouses_btn_hidden(product_two_warehouses):
    """При выборе 'Все склады' (0) кнопка сохранения должна быть скрыта в HTML."""
    r = client.get("/keeper/manage_products?warehouse_id=0")
    assert r.status_code == 200
    body = tbody(r.text)
    
    import re
    btn_match = re.search(r'<button[^>]*class="btn-save-row"[^>]*>', body)
    assert btn_match is not None, "Кнопка btn-save-row не найдена"
    btn_tag = btn_match.group(0)
    
    assert 'display:none' in btn_tag, "Кнопка должна быть скрыта через display:none при выборе 'Все склады'"
