import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from web.routers.keeper.products_save import router as save_router
from src.db import get_conn

app = FastAPI()
app.include_router(save_router, prefix="/keeper")
client = TestClient(app)

@pytest.fixture
def setup_product(db_conn):
    db_conn.execute("INSERT INTO products (productId, baseGameName, name) VALUES (9999, 'Test Game', 'Test Game')")
    db_conn.execute("INSERT INTO stocks (warehouseId, productId, quantity) VALUES (1, 9999, 5)")
    db_conn.commit()
    yield db_conn
    db_conn.execute("DELETE FROM stocks WHERE productId = 9999")
    db_conn.execute("DELETE FROM products WHERE productId = 9999")
    db_conn.commit()

def test_edit_change_warehouse_creates_new_position(setup_product):
    """Смена склада при редактировании создает новую позицию."""
    # Отправляем форму редактирования (меняем склад с 1 на 2)
    response = client.post("/keeper/save_product", data={
        "mode": "edit",
        "product_id": 9999,
        "baseGameName": "Test Game",
        "typeGoodId": 1,
        "platformId": 3,
        "warehouse_id": 2,
        "quantity": 3,
    })
    assert response.status_code == 200
    
    # Проверяем, что на складе 1 осталось 5, а на складе 2 появилось 3
    row1 = setup_product.execute("SELECT quantity FROM stocks WHERE productId = 9999 AND warehouseId = 1").fetchone()
    row2 = setup_product.execute("SELECT quantity FROM stocks WHERE productId = 9999 AND warehouseId = 2").fetchone()
    assert row1["quantity"] == 5
    assert row2["quantity"] == 3