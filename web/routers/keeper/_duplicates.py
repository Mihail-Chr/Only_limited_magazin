"""
_duplicates.py — поиск дублей (перенесено в src/db_helpers.py).

Оставлено для обратной совместимости (импорт из db_helpers).
"""
from src.db_helpers import find_duplicate, _key, _norm

__all__ = ["find_duplicate", "_key", "_norm"]
