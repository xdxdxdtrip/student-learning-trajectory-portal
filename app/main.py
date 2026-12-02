"""Точка входа FastAPI-приложения: подключение маршрутов, статики и инициализация БД."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.routes import analytics, auth, courses, grades, study_plan, users
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine, get_db
from app.core.exceptions import register_exception_handlers
from app.services.seed import ensure_base_reference_data, ensure_initial_admin

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    """Инициализация таблиц, базовых справочников и начального администратора при старте."""
    settings = get_settings()
    if settings.app_env != "test":
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as db:
            ensure_base_reference_data(db)
            ensure_initial_admin(db)
    yield


def create_app() -> FastAPI:
    """Фабрика экземпляра FastAPI."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        description=(
            "REST API учебного веб-портала для формирования и контроля "
            "индивидуальной учебной траектории студента."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    register_exception_handlers(application)

    # Подключение роутеров API
    application.include_router(auth.router)
    application.include_router(courses.router)
    application.include_router(study_plan.router)
    application.include_router(grades.router)
    application.include_router(analytics.router)
    application.include_router(users.router)

    @application.get("/api/health", tags=["Служебные"], summary="Проверка состояния сервиса и БД")
    def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}

    # Подключение фронтенда (HTML, CSS, JS)
    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

        @application.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(STATIC_DIR / "index.html")

    return application


app = create_app()
