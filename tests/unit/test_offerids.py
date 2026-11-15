"""
Тесты для offerIds (связка: externalOfferId + storeId + productId + marketplaceId).

Проверяют:
1. Создание через create_product_with_offer.
2. Поиск через find_product_by_offer.
3. Поиск несуществующего — None.
4. Уникальность (externalOfferId, storeId, productId, marketplaceId).
5. Два товара с одинаковым externalOfferId в разных магазинах — разрешено.
"""
import pytest
import sqlite3
from src.db_helpers import find_product_by_offer, create_product_with_offer


# =====================================================================
# ПОЗИТИВНЫЕ
# =====================================================================

def test_offerids_create_and_find(test_conn):
    """Создание через create_product_with_offer + поиск через find_product_by_offer."""
    product_id = create_product_with_offer(
        test_conn, "TEST-001", store_id=1, marketplace_id=1, name="Товар TEST-001"
    )
    assert product_id is not None

    found = find_product_by_offer(test_conn, "TEST-001", store_id=1, marketplace_id=1)
    assert found == product_id


def test_offerids_find_none(test_conn):
    """Поиск несуществующего externalOfferId — None."""
    found = find_product_by_offer(test_conn, "NON-EXISTENT", store_id=1, marketplace_id=1)
    assert found is None


# =====================================================================
# УНИКАЛЬНОСТЬ
# =====================================================================

def test_offerids_unique_per_store(test_conn):
    """Два товара с одинаковым externalOfferId в разных магазинах — разрешено."""
    # store_id=1
    pid1 = create_product_with_offer(
        test_conn, "SAME-001", store_id=1, marketplace_id=1, name="Товар 1"
    )
    # store_id=2
    pid2 = create_product_with_offer(
        test_conn, "SAME-001", store_id=2, marketplace_id=1, name="Товар 2"
    )
    assert pid1 != pid2

    found1 = find_product_by_offer(test_conn, "SAME-001", store_id=1, marketplace_id=1)
    found2 = find_product_by_offer(test_conn, "SAME-001", store_id=2, marketplace_id=1)
    assert found1 == pid1
    assert found2 == pid2


def test_offerids_duplicate_in_same_store(test_conn):
    """Два товара с одинаковым externalOfferId в одном магазине — ошибка (UNIQUE)."""
    pid = create_product_with_offer(
        test_conn, "DUP-001", store_id=1, marketplace_id=1, name="Товар 1"
    )
    with pytest.raises(sqlite3.IntegrityError):
        # Пытаемся вставить дубль с тем же productId
        test_conn.execute(
            """INSERT INTO offerIds (externalOfferId, storeId, productId, marketplaceId)
               VALUES (?, ?, ?, ?)""",
            ("DUP-001", 1, pid, 1)
        )


# =====================================================================
# ПОИСК ПО РАЗНЫМ МАГАЗИНАМ
# =====================================================================

def test_offerids_find_different_stores(test_conn):
    """Поиск по (store_id, marketplace_id) — находит правильный товар."""
    pid1 = create_product_with_offer(
        test_conn, "MULTI-001", store_id=1, marketplace_id=1, name="Товар 1"
    )
    pid2 = create_product_with_offer(
        test_conn, "MULTI-001", store_id=2, marketplace_id=1, name="Товар 2"
    )

    assert find_product_by_offer(test_conn, "MULTI-001", store_id=1, marketplace_id=1) == pid1
    assert find_product_by_offer(test_conn, "MULTI-001", store_id=2, marketplace_id=1) == pid2
    assert find_product_by_offer(test_conn, "MULTI-001", store_id=3, marketplace_id=1) is None