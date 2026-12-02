"""Фикстуры pytest для интеграционного тестирования API на PostgreSQL."""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

os.environ.setdefault("APP_ENV", "test")

from app.core.database import Base, get_db  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models.models import Role, User  # noqa: E402
from app.services.seed import ensure_base_reference_data  # noqa: E402

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://trajectory_user:change_me_strong_db_password@localhost:5432/trajectory_db",
    ),
)

test_engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True, future=True)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
    class_=Session,
)


@pytest.fixture(scope="function")
def db_session() -> Generator[Session, None, None]:
    """Создаёт чистую схему PostgreSQL перед каждым тестом и очищает после."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    session = TestingSessionLocal()
    try:
        ensure_base_reference_data(session)
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Возвращает TestClient FastAPI с подменённой зависимостью get_db."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def create_user_with_role(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    role_code: str,
) -> tuple[User, dict[str, str]]:
    """Вспомогательная фабрика пользователя и заголовков Authorization для тестов."""
    role = db.scalar(select(Role).where(Role.code == role_code))
    assert role is not None, f"Роль {role_code} должна существовать"
    user = User(
        full_name=full_name,
        email=email.lower(),
        password_hash=hash_password(password),
        role_id=role.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user_id=user.id, role_code=role.code)
    return user, {"Authorization": f"Bearer {token}"}
