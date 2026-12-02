"""Глобальные обработчики ошибок FastAPI для понятных сообщений на русском языке."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

FIELD_LABELS: dict[str, str] = {
    "full_name": "Имя и фамилия",
    "email": "Электронная почта",
    "password": "Пароль",
    "confirm_password": "Повтор пароля",
    "code": "Код дисциплины",
    "title": "Название дисциплины",
    "category": "Категория",
    "credits": "Количество кредитов",
    "description": "Описание",
    "course_id": "Дисциплина",
    "semester_id": "Семестр",
    "score": "Оценка",
    "comment": "Комментарий",
    "role_code": "Роль",
    "teacher_id": "Преподаватель",
    "student_id": "Студент",
}


def _format_validation_error(exc: RequestValidationError) -> str:
    """Преобразует технические ошибки валидации Pydantic в понятное сообщение на русском."""
    messages: list[str] = []
    for err in exc.errors():
        loc = err.get("loc", ())
        field_key = str(loc[-1]) if loc else ""
        label = FIELD_LABELS.get(field_key, field_key)
        err_type = err.get("type", "")
        raw_msg = str(err.get("msg", ""))

        # Пользовательские валидаторы Pydantic v2 добавляют префикс "Value error, "
        if raw_msg.startswith("Value error, "):
            messages.append(raw_msg.removeprefix("Value error, "))
            continue

        if "email" in err_type or field_key == "email" and "valid email" in raw_msg.lower():
            messages.append("Укажите корректный адрес электронной почты.")
        elif err_type == "missing":
            messages.append(f"Поле «{label}» обязательно для заполнения.")
        elif err_type == "string_too_short":
            min_len = err.get("ctx", {}).get("min_length")
            messages.append(f"Поле «{label}» должно содержать не менее {min_len} символов.")
        elif err_type == "string_too_long":
            max_len = err.get("ctx", {}).get("max_length")
            messages.append(f"Поле «{label}» не должно превышать {max_len} символов.")
        elif err_type in ("greater_than_equal", "less_than_equal"):
            if field_key == "score":
                messages.append("Оценка должна быть целым числом от 0 до 100.")
            elif field_key == "credits":
                messages.append("Количество кредитов должно быть от 1 до 15.")
            else:
                messages.append(f"Значение поля «{label}» выходит за допустимые пределы.")
        elif err_type in ("int_parsing", "int_type"):
            messages.append(f"Поле «{label}» должно быть целым числом.")
        else:
            messages.append(f"Проверьте корректность поля «{label}».")

    # Убираем дубликаты, сохраняя порядок
    unique_messages = list(dict.fromkeys(messages))
    return " ".join(unique_messages) if unique_messages else "Проверьте корректность введённых данных."


def register_exception_handlers(app: FastAPI) -> None:
    """Регистрирует обработчики исключений для единого формата ответов об ошибках."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": _format_validation_error(exc)},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Необработанная ошибка при обработке %s %s", request.method, request.url)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Произошла внутренняя ошибка сервера. Попробуйте повторить действие позже."},
        )
