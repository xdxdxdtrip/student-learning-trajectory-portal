"""Маршруты регистрации, авторизации и профиля текущего пользователя."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, serialize_user
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models.models import Role, User
from app.schemas.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/api/auth", tags=["Авторизация"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация нового студента",
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> UserResponse:
    """Регистрирует нового пользователя. Роль всегда назначается сервером как 'student'."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким адресом электронной почты уже зарегистрирован.",
        )

    student_role = db.scalar(select(Role).where(Role.code == "student"))
    if student_role is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Справочник ролей не инициализирован.",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role_id=student_role.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return serialize_user(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Вход в систему и получение JWT-токена",
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Проверяет учётные данные и возвращает JWT-токен доступа."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный адрес электронной почты или пароль.",
        )

    token = create_access_token(user_id=user.id, role_code=user.role.code)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=serialize_user(user),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Получить данные текущего пользователя",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Возвращает профиль и актуальную роль авторизованного пользователя."""
    return serialize_user(current_user)
