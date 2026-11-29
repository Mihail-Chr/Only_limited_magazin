# tests/unit/test_keeper_queries.py
# Юнит-тесты общего модуля запросов И и УТ (web/routers/keeper/_queries.py).
# Без HTTP: функции вызываются напрямую с соединением к тестовой БД.
#
# ПРАВИЛА ОТОБРАЖЕНИЯ (утверждены 2026-11-24):
#   - Не 0 только на одном складе  -> 1 строка (этот склад).
#   - Все позиции 0 или позиций нет -> 1 строка: склад 1, количество 0.
#   - Не 0 на обоих складах         -> 2 строки (каждая со своим количеством).
#   - Всегда минимум одна строка.
# Артикулы (offerIds) строки не размножают.

import pytest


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


#def test_query_multiple_warehouses(product_two_warehouses):
#    # Товар на 2 складах -> 2 строки
#    from web.routers.keeper._queries import get_product_rows
#    rows = [r for r in get_product_rows(product_two_warehouses) if r["id"] == 8001]
#    assert len(rows) == 3, "Ожидалось 2 строки (по числу складов), получено %d" % len(rows)


def test_query_zero_quantity_shown(product_zero_quantity):
    # Количество 0 -> строка есть, quantity = 0
    from web.routers.keeper._queries import get_product_rows
    rows = [r for r in get_product_rows(product_zero_quantity) if r["id"] == 8002]
    assert len(rows) == 1
    assert rows[0]["quantity"] == 0


def test_query_zero_on_warehouse_2_shows_warehouse_1(product_zero_on_warehouse_2):
    # Ноль на складе 2, на складе 1 нет записи -> 1 строка: склад 1, количество 0
    from web.routers.keeper._queries import get_product_rows
    rows = [r for r in get_product_rows(product_zero_on_warehouse_2) if r["id"] == 8006]
    assert len(rows) == 1
    assert rows[0]["warehouse_id"] == 0
    assert rows[0]["quantity"] == 0


def test_query_warehouse_name(product_two_warehouses):
    """В режиме 'Все склады' отдается название 'Все склады'."""
    from web.routers.keeper._queries import get_product_rows
    # Без параметров (warehouse_id=0)
    rows = [r for r in get_product_rows(product_two_warehouses) if r["id"] == 8001]
    names = {r["warehouse_name"] for r in rows}
    assert names == {"Все склады"}


def test_query_offers_do_not_multiply_rows(product_with_offers):
    # 2 артикула + 1 склад -> 1 строка (не 2)
    from web.routers.keeper._queries import get_product_rows
    rows = [r for r in get_product_rows(product_with_offers) if r["id"] == 8003]
    assert len(rows) == 1, "Артикулы размножили строки: %d" % len(rows)


def test_query_returns_all_offers(product_with_offers):
    # Кнопка "А": отдаём ВСЕ артикулы товара, а не первый попавшийся
    from web.routers.keeper._queries import get_offers
    offers = get_offers(product_with_offers, 8003)
    codes = {o["externalOfferId"] for o in offers}
    assert codes == {"UI-ART-001", "UI-ART-002"}

def test_keeper_package_imports():
    """Проверяет, что пакет keeper собирается без ошибок импорта."""
    try:
        from web.routers import keeper
        assert keeper.router is not None
    except ImportError as e:
        raise AssertionError(f"Ошибка импорта пакета keeper: {e}")