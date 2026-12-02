"""Конфигурация приложения на основе переменных окружения."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки сервиса, загружаемые из переменных окружения или файла .env."""

    app_name: str = "Система управления индивидуальной учебной траекторией студента"
    app_env: str = "development"

    database_url: str = "postgresql+psycopg2://trajectory_user:change_me_strong_db_password@db:5432/trajectory_db"
    test_database_url: str | None = None

    secret_key: str = "dev_only_fallback_secret_key_change_in_env_32chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120

    # Необязательные параметры для первичного создания администратора при старте
    initial_admin_email: str | None = None
    initial_admin_password: str | None = None
    initial_admin_full_name: str = "Системный Администратор"

    # Условные правила учебного проекта (вынесены в константы для прозрачности)
    passing_score: int = 50
    strong_score_threshold: int = 75

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Возвращает кешированный экземпляр настроек."""
    return Settings()
