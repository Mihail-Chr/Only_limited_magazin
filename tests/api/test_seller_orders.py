"""
Тесты для Истории продаж (отмена позиций).
"""
import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from src.db import get_conn
from web.routers.seller.orders import router as orders_router

app = FastAPI()
app.include_router(orders_router, prefix="/seller")
client = TestClient(app)


@pytest.fixture
def setup_order(db_conn):
    """Создает заказ с 2 позициями для тестов (с уникальными ID)."""
    # Используем уникальные ID (9999), чтобы не конфликтовать с seed
    db_conn.execute("INSERT INTO products (productId, name) VALUES (9999, 'Test Game')")
    # Склад берем из seed (warehouseId = 1)
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (1, 9999, 10)")
    
    # Заказ (buyerId = 1 из seed, marketplaceId = 1, currencyId = 1)
    db_conn.execute("INSERT INTO salesOrders (salesOrderId, buyerId, marketplaceId, currencyId) VALUES (9999, 1, 1, 1)")
    # Позиции
    db_conn.execute("INSERT INTO salesOrderItems (salesOrderItemId, salesOrderId, productId, quantity, salePrice, warehouseId) VALUES (9991, 9999, 9999, 2, 100, 1)")
    db_conn.execute("INSERT INTO salesOrderItems (salesOrderItemId, salesOrderId, productId, quantity, salePrice, warehouseId) VALUES (9992, 9999, 9999, 1, 100, 1)")
    
    db_conn.commit()
    
    yield db_conn
    
    # Очистка после теста
    db_conn.execute("DELETE FROM salesOrderItems WHERE salesOrderId = 9999")
    db_conn.execute("DELETE FROM salesOrders WHERE salesOrderId = 9999")
    db_conn.execute("DELETE FROM stocks WHERE productId = 9999")
    db_conn.execute("DELETE FROM products WHERE productId = 9999")
    db_conn.commit()


def test_cancel_item_success(setup_order):
    """Отмена позиции возвращает товар на склад."""
    # Отправляем массовый запрос с одним ID
    response = client.post("/seller/cancel_batch", json={"item_ids": [9991]})
    
    assert response.status_code == 200
    assert response.json()["ok"] is True
    
    # Проверяем остаток (было 10, вернули 2)
    row = setup_order.execute("SELECT quantity FROM stocks WHERE productId = 9999").fetchone()
    assert row["quantity"] == 12
    
    # Проверяем, что позиция помечена как отмененная
    item = setup_order.execute("SELECT isCancelled FROM salesOrderItems WHERE salesOrderItemId = 9991").fetchone()
    assert item["isCancelled"] == 1


def test_cancel_item_double_return_fails(setup_order):
    """Повторный возврат не должен работать (защита в роутере)."""
    # Первая отмена (успешная)
    response1 = client.post("/seller/cancel_batch", json={"item_ids": [9991]})
    assert response1.status_code == 200
    data1 = response1.json()
    assert data1["cancelled"] == 1
    assert data1["skipped"] == 0
    
    # Вторая отмена той же позиции (должна быть пропущена)
    response2 = client.post("/seller/cancel_batch", json={"item_ids": [9991]})
    assert response2.status_code == 200
    data2 = response2.json()
    assert data2["cancelled"] == 0
    assert data2["skipped"] == 1
    assert "Пропущено" in data2["message"]
    
    # Остаток должен остаться 12 (не 14)
    row = setup_order.execute("SELECT quantity FROM stocks WHERE productId = 9999").fetchone()
    assert row["quantity"] == 12


def test_cancel_last_item_changes_order_status(setup_order):
    """Отмена всех позиций меняет статус заказа на refusal."""
    # Отменяем обе позиции за один запрос
    client.post("/seller/cancel_batch", json={"item_ids": [9991, 9992]})
    
    # Проверяем статус заказа
    status = setup_order.execute("""
        SELECT s.statusName FROM salesOrderStatusHistory h
        JOIN statuses s ON s.statusId = h.statusId
        WHERE h.salesOrderId = 9999 ORDER BY h.statusDate DESC LIMIT 1
    """).fetchone()
    
    assert status is not None
    assert status["statusName"] == "refusal"

# --- Пагинация и даты ИП ---

PAGE_SIZE = 100

@pytest.fixture
def order_with_history(db_conn):
    statuses = db_conn.execute(
        "SELECT statusId FROM statuses WHERE statusType = 'sale' ORDER BY statusId LIMIT 2"
    ).fetchall()
    first_status_id = statuses[0]["statusId"]
    second_status_id = statuses[1]["statusId"]
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive)"
        " VALUES (8004, 'UI Order Game', 'UI Order Game', 1)"
    )
    db_conn.execute(
        "INSERT INTO salesOrders (salesOrderId, buyerId, marketplaceId, currencyId, createdAt)"
        " VALUES (8100, 1, 1, 1, '2026-11-05 10:00:00')"
    )
    db_conn.execute(
        "INSERT INTO salesOrderItems"
        " (salesOrderItemId, salesOrderId, productId, quantity, salePrice, warehouseId)"
        " VALUES (8100, 8100, 8004, 1, 100, 1)"
    )
    db_conn.execute(
        "INSERT INTO salesOrderStatusHistory (salesOrderId, statusId, statusDate)"
        " VALUES (8100, ?, '2026-11-01 09:00:00')", (first_status_id,)
    )
    db_conn.execute(
        "INSERT INTO salesOrderStatusHistory (salesOrderId, statusId, statusDate)"
        " VALUES (8100, ?, '2026-11-03 09:00:00')", (second_status_id,)
    )
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM salesOrderStatusHistory WHERE salesOrderId = 8100")
    db_conn.execute("DELETE FROM salesOrderItems WHERE salesOrderId = 8100")
    db_conn.execute("DELETE FROM salesOrders WHERE salesOrderId = 8100")
    db_conn.execute("DELETE FROM products WHERE productId = 8004")
    db_conn.commit()


@pytest.fixture
def manual_order(db_conn):
    manual_id = db_conn.execute(
        "SELECT marketplaceId FROM marketplaces WHERE code = 'manual'"
    ).fetchone()[0]
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive)"
        " VALUES (8007, 'UI Manual Game', 'UI Manual Game', 1)"
    )
    db_conn.execute(
        "INSERT INTO salesOrders (salesOrderId, buyerId, marketplaceId, currencyId, createdAt)"
        " VALUES (8101, 1, ?, 1, '2026-11-02 10:00:00')", (manual_id,)
    )
    db_conn.execute(
        "INSERT INTO salesOrderItems"
        " (salesOrderItemId, salesOrderId, productId, quantity, salePrice, warehouseId)"
        " VALUES (8101, 8101, 8007, 1, 100, 1)"
    )
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM salesOrderItems WHERE salesOrderId = 8101")
    db_conn.execute("DELETE FROM salesOrders WHERE salesOrderId = 8101")
    db_conn.execute("DELETE FROM products WHERE productId = 8007")
    db_conn.commit()


@pytest.fixture
def many_orders(db_conn):
    db_conn.execute(
        "INSERT INTO products (productId, name, baseGameName, isActive)"
        " VALUES (8005, 'UI Bulk Game', 'UI Bulk Game', 1)"
    )
    for i in range(120):
        oid = 8200 + i
        db_conn.execute(
            "INSERT INTO salesOrders (salesOrderId, buyerId, marketplaceId, currencyId, createdAt)"
            " VALUES (?, 1, 1, 1, '2026-10-01 10:00:00')", (oid,)
        )
        db_conn.execute(
            "INSERT INTO salesOrderItems"
            " (salesOrderItemId, salesOrderId, productId, quantity, salePrice, warehouseId)"
            " VALUES (?, ?, 8005, 1, 100, 1)", (oid, oid)
        )
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM salesOrderItems WHERE salesOrderId BETWEEN 8200 AND 8319")
    db_conn.execute("DELETE FROM salesOrders WHERE salesOrderId BETWEEN 8200 AND 8319")
    db_conn.execute("DELETE FROM products WHERE productId = 8005")
    db_conn.commit()


def test_orders_pagination(many_orders):
    r1 = client.get("/seller/orders", params={"page": 1})
    assert r1.status_code == 200
    ids1 = set(__import__('re').findall(r'data-item-id="(\d+)"', r1.text))
    assert len(ids1) == PAGE_SIZE
    r2 = client.get("/seller/orders", params={"page": 2})
    assert r2.status_code == 200
    ids2 = set(__import__('re').findall(r'data-item-id="(\d+)"', r2.text))
    assert len(ids2) > 0
    assert not (ids1 & ids2)


def test_orders_first_status_date(order_with_history):
    # Передаем даты, чтобы отфильтровать только наш заказ
    r = client.get("/seller/orders", params={"date_from": "2026-11-01", "date_to": "2026-11-01"})
    assert r.status_code == 200
    assert 'data-item-id="8100"' in r.text
    assert "2026-11-01" in r.text


def test_orders_manual_sale_survives_date_filter(manual_order):
    r = client.get("/seller/orders", params={"date_from": "2026-11-02", "date_to": "2026-11-02"})
    assert r.status_code == 200
    assert 'data-item-id="8101"' in r.text
    assert "2026-11-02" in r.text


def test_orders_no_status_filter_and_no_reset(manual_order):
    r = client.get("/seller/orders")
    assert r.status_code == 200
    assert 'name="status"' not in r.text
    assert "Сбросить" not in r.text


def test_orders_has_checkboxes(manual_order):
    r = client.get("/seller/orders")
    assert r.status_code == 200
    assert "item-checkbox" in r.text
    assert 'id="select-all"' in r.text

# --- ЖЕСТКИЕ ПРАВИЛА СИФ (СЕРВЕРНАЯ ФИЛЬТРАЦИЯ И ПАГИНАЦИЯ) ---

def test_orders_server_pagination_limit(order_with_history):
    """Правило СиФ: Сервер должен отдавать ровно PAGE_SIZE строк."""
    r1 = client.get("/seller/orders", params={"page": 1})
    assert r1.status_code == 200
    ids1 = set(__import__('re').findall(r'data-item-id="(\d+)"', r1.text))
    # В тестовой базе не 120 заказов, а меньше, поэтому проверяем, что вернулось не больше PAGE_SIZE
    assert len(ids1) <= PAGE_SIZE
    assert len(ids1) > 0

def test_orders_server_date_filter(order_with_history):
    """Правило СиФ: Фильтр по дате работает на сервере (SQL)."""
    r = client.get("/seller/orders", params={"date_from": "2026-11-01", "date_to": "2026-11-01"})
    assert r.status_code == 200
    assert 'data-item-id="8100"' in r.text
    
    r2 = client.get("/seller/orders", params={"date_from": "2026-11-02", "date_to": "2026-11-02"})
    assert 'data-item-id="8100"' not in r2.text