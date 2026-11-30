# web/errors.py
import logging
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

# Словарь для перевода полей Pydantic на русский
FIELD_NAMES = {
    "releaseYear": "Год релиза",
    "baseGameName": "Название игры",
    "typeGoodId": "Тип товара",
    "platformId": "Платформа",
    "quantity": "Количество",
    "cost": "Входная цена",
    "ozon_price": "Цена OZON",
    "warehouse_id": "Склад",
    "product_id": "Товар",
    "item_ids": "Выбранные позиции"
}

async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Перехватывает ошибки валидации (введены неверные данные)."""
    errors = exc.errors()
    error_messages = []
    
    for err in errors:
        field_raw = err['loc'][-1] if err['loc'] else 'Поле'
        field_ru = FIELD_NAMES.get(field_raw, str(field_raw))
        
        # Определяем тип ошибки и пишем понятный текст
        if err['type'] in ('int_parsing', 'int_type', 'int_from_float'):
            msg = f"В поле «{field_ru}» нужно ввести целое число."
        elif err['type'] in ('float_parsing', 'float_type'):
            msg = f"В поле «{field_ru}» нужно ввести число."
        elif err['type'] == 'missing':
            msg = f"Поле «{field_ru}» обязательно для заполнения."
        elif err['type'] == 'value_error':
            # Убираем префикс "Value error, " из сообщения Pydantic
            clean_msg = str(err['msg']).replace("Value error, ", "")
            msg = f"Ошибка в поле «{field_ru}»: {clean_msg}"
        else:
            msg = f"Некорректное значение в поле «{field_ru}»."
            
        error_messages.append(msg)
        
    # Логируем для себя (в консоль сервера)
    logger.warning(f"Ошибка валидации: {error_messages}")
    
    # Возвращаем чистый JSON пользователю
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"ok": False, "error": " ".join(error_messages)},
    )

async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Перехватывает HTTP-ошибки (404, 400 и т.д.), чтобы не светить стек."""
    logger.error(f"HTTP Ошибка {exc.status_code}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"ok": False, "error": str(exc.detail)},
    )

async def generic_exception_handler(request: Request, exc: Exception):
    """Перехватывает ВСЕ остальные ошибки (500), чтобы не отдавать traceback в браузер."""
    # Пишем полный стек в консоль сервера (для вас)
    logger.exception(f"Необработанная ошибка на {request.url.path}: {exc}")
    
    # Пользователю отдаем общую фразу
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"ok": False, "error": "Внутренняя ошибка сервера. Попробуйте позже или обратитесь к администратору."},
    )