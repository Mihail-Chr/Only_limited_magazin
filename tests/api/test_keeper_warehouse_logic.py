# tests/api/test_keeper_warehouse_logic.py
"""
Тесты для новой логики складов (Все склады = ID 0).
Проверяют серверную фильтрацию, суммирование и состояние полей ввода.
"""
import re
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from web.routers.keeper.inventory_list import router as inventory_router
from web.routers.keeper.products_list import router as products_router
from .conftest import tbody

app = FastAPI()
app.include_router(inventory_router, prefix="/keeper")
app.include_router(products_router, prefix="/keeper")
client = TestClient(app)

@pytest.fixture
def stocks_for_warehouse_test(db_conn):
    """Создает тестовые склады и товар на них."""
    # 1. Создаем два тестовых склада с уникальными ID
    db_conn.execute("INSERT INTO warehouses (warehouseId, code, name) VALUES (9901, 'test_wh1', 'Test WH 1')")
    db_conn.execute("INSERT INTO warehouses (warehouseId, code, name) VALUES (9902, 'test_wh2', 'Test WH 2')")
    
    # 2. Создаем товар
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive)"
        " VALUES (9001, 'Warehouse Logic Game', 'Warehouse Logic Game', 1)"
    )
    
    # 3. Остатки: на 9901 - 5 шт, на 9902 - 3 шт.
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (9901, 9001, 5)")
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (9902, 9001, 3)")
    db_conn.commit()
    
    yield db_conn
    
    # Очистка
    db_conn.execute("DELETE FROM stocks WHERE productId = 9001")
    db_conn.execute("DELETE FROM products WHERE productId = 9001")
    db_conn.execute("DELETE FROM warehouses WHERE warehouseId IN (9901, 9902)")
    db_conn.commit()

# =====================================================================
# ИНВЕНТАРИЗАЦИЯ (И)
# =====================================================================

def test_inventory_default_all_warehouses_sum(stocks_for_warehouse_test):
    """По умолчанию (warehouse_id=0) выводится сумма всех складов."""
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    
    # Проверяем, что выбрано "Все склады" (value="0")
    assert 'value="0" selected' in r.text or 'value="0" selected>' in r.text
    
    # Проверяем, что остаток = 5 + 3 = 8
    body = tbody(r.text)
    assert 'value="8"' in body or '>8<' in body

def test_inventory_all_warehouses_input_disabled(stocks_for_warehouse_test):
    """В режиме 'Все склады' поле ввода количества имеет атрибут disabled/readonly."""
    r = client.get("/keeper/inventory")
    assert r.status_code == 200
    
    body = tbody(r.text)
    # Ищем инпут с остатком и проверяем наличие атрибута disabled или readonly
    # (точный селектор зависит от вашего HTML, ищем по контексту)
    input_match = re.search(r'<input[^>]*value="8"[^>]*>', body)
    assert input_match is not None, "Не найден инпут с остатком 8"
    input_tag = input_match.group(0)
    assert 'disabled' in input_tag or 'readonly' in input_tag, "Инпут в режиме 'Все склады' должен быть заблокирован"

def test_inventory_specific_warehouse_shows_only_its_rows(stocks_for_warehouse_test):
    """При выборе конкретного склада (9901) показывается только он."""
    r = client.get("/keeper/inventory?warehouse_id=9901")
    assert r.status_code == 200
    
    # Проверяем, что остаток = 5 (только с этого склада)
    body = tbody(r.text)
    assert 'value="5"' in body
    # Убеждаемся, что суммы 8 нет
    assert 'value="8"' not in body

def test_inventory_specific_warehouse_input_editable(stocks_for_warehouse_test):
    """При выборе конкретного склада (9901) поле ввода активно."""
    r = client.get("/keeper/inventory?warehouse_id=9901")
    assert r.status_code == 200
    
    body = tbody(r.text)
    input_match = re.search(r'<input[^>]*value="5"[^>]*>', body)
    assert input_match is not None
    input_tag = input_match.group(0)
    assert 'disabled' not in input_tag, "Инпут на конкретном складе не должен быть disabled"
    assert 'readonly' not in input_tag

# =====================================================================
# УПРАВЛЕНИЕ ТОВАРАМИ (УТ)
# =====================================================================

def test_manage_products_default_all_warehouses_sum(stocks_for_warehouse_test):
    """УТ: По умолчанию выводится сумма всех складов."""
    r = client.get("/keeper/manage_products")
    assert r.status_code == 200
    # В УТ у нас колонка "Остаток" (текст)
    assert '8' in tbody(r.text)

def test_manage_products_specific_warehouse(stocks_for_warehouse_test):
    """УТ: При выборе склада 9901 показывается только его остаток."""
    r = client.get("/keeper/manage_products?warehouse_id=9901")
    assert r.status_code == 200
    # В УТ у нас колонка "Остаток" (текст)
    assert '5' in tbody(r.text)
    # Убеждаемся, что суммы нет
    assert '8' not in tbody(r.text)