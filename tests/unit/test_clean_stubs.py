"""
Тесты для src/scripts/clean_stubs.py (v3.1).

Проверяют:
1. Заглушка (name LIKE 'Товар %') — удаляется.
2. Реальный товар (name не 'Товар %') — не удаляется.
3. Пустая БД (нет заглушек) — не падает.

Запуск: pytest tests/unit/test_clean_stubs.py -v
"""
import sqlite3
import pytest

TEST_DB_PATH = "db/test_only_limited.sqlite3"


def get_test_conn():
    """Соединение с тестовой БД."""
    conn = sqlite3.connect(TEST_DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def _run_clean_stubs():
    """Запускает clean_stubs.main() с TEST_DB_PATH."""
    import os
    os.environ["TEST_DB_PATH"] = TEST_DB_PATH
    from src.scripts import clean_stubs
    clean_stubs.main()


# =====================================================================
# 1. ПОЗИТИВНЫЙ: заглушка удаляется
# =====================================================================

def test_clean_stubs_deletes_stub(db_conn):
    """Заглушка (name = 'Товар X') удаляется."""
    # Создаём заглушку
    cur = db_conn.execute(
        "INSERT INTO products (offerId, name, isActive) VALUES (?, ?, 1)",
        ("STUB-001", "Товар STUB-001")
    )
    stub_id = cur.lastrowid
    # Создаём листинг (чтобы проверить, что тоже удалится)
    db_conn.execute(
        "INSERT INTO listings (storeId, productId, price, status) VALUES (1, ?, 100, 'draft')",
        (stub_id,)
    )
    db_conn.commit()

    # Проверяем, что заглушка есть
    row = db_conn.execute("SELECT productId FROM products WHERE productId = ?", (stub_id,)).fetchone()
    assert row is not None

    # Запускаем clean_stubs
    _run_clean_stubs()

    # Проверяем, что заглушка удалена
    row = db_conn.execute("SELECT productId FROM products WHERE productId = ?", (stub_id,)).fetchone()
    assert row is None

    # Проверяем, что листинг удалён
    row = db_conn.execute("SELECT listingId FROM listings WHERE productId = ?", (stub_id,)).fetchone()
    assert row is None


# =====================================================================
# 2. НЕГАТИВНЫЙ: реальный товар не удаляется
# =====================================================================

def test_clean_stubs_keeps_real_product(db_conn):
    """Реальный товар (name = 'God of War') не удаляется."""
    # Создаём реальный товар
    cur = db_conn.execute(
        "INSERT INTO products (offerId, name, isActive) VALUES (?, ?, 1)",
        ("REAL-001", "God of War (PS4)")
    )
    real_id = cur.lastrowid
    db_conn.commit()

    # Запускаем clean_stubs
    _run_clean_stubs()

    # Проверяем, что реальный товар остался
    row = db_conn.execute("SELECT productId FROM products WHERE productId = ?", (real_id,)).fetchone()
    assert row is not None


# =====================================================================
# 3. ПУСТАЯ БД: нет заглушек — не падает
# =====================================================================

def test_clean_stubs_empty_db(db_conn):
    """Пустая БД (нет заглушек) — не падает."""
    # Проверяем, что заглушек нет
    rows = db_conn.execute(
        "SELECT productId FROM products WHERE name LIKE 'Товар %'"
    ).fetchall()
    assert len(rows) == 0

    # Запускаем clean_stubs — не должно упасть
    _run_clean_stubs()

    # Проверяем, что ничего не сломалось
    count = db_conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    assert count == 0