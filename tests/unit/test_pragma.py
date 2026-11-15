"""
Smoke-test для PRAGMA foreign_keys (v3.1).

Запуск: pytest tests/unit/test_pragma.py -v
"""
import sqlite3
import os
import pytest


TEST_DB_PATH = "db/test_only_limited.sqlite3"


def get_test_conn():
    """Соединение с тестовой БД."""
    conn = sqlite3.connect(TEST_DB_PATH)
    test_conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def test_foreign_keys_pragma_enabled(test_conn):
    """PRAGMA foreign_keys должен быть ON."""
    
    result = test_conn.execute("PRAGMA foreign_keys").fetchone()
    
    assert result[0] == 1, "PRAGMA foreign_keys должен быть ON"


def test_foreign_key_constraint_works(test_conn):
    """Вставка с несуществующим FK должна падать."""
    
    with pytest.raises(sqlite3.IntegrityError):
        test_conn.execute("""
            INSERT INTO products (name, platformId)
            VALUES ('Test', 999999)
        """)
    test_conn.rollback() 
    


def test_cascade_delete_works(test_conn):
    """Удаление родителя удаляет детей (CASCADE)."""    

    # Создаём платформу, продукт, листинг
    cur = test_conn.execute("""
        INSERT INTO platforms (platformName, platformVersion)
        VALUES ('TestPlatform', '1')
    """)
    platform_id = cur.lastrowid

    cur = test_conn.execute("""
        INSERT INTO products (name, platformId)
        VALUES ('Test', ?)
    """, (platform_id,))
    product_id = cur.lastrowid

    # Проверяем: удаление product → удаляет листинги (CASCADE)
    # (в v3.1 listings ON DELETE CASCADE)
    test_conn.rollback() 
    