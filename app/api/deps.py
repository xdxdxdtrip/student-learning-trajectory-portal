"""Зависимости FastAPI для аутентификации (JWT) и разграничения прав доступа (RBAC)."""

from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.models import TeacherStudent, User
from app.schemas.schemas import UserResponse

bearer_scheme = HTTPBearer(auto_error=False)


def serialize_user(user: User) -> UserResponse:
    """Преобразует ORM-объект User в схему UserResponse."""
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role.code,
        role_name=user.role.name,
        created_at=user.created_at,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Извлекает и проверяет JWT-токен, загружая актуального пользователя из БД."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется авторизация. Войдите в личный кабинет.",
        )

    payload = decode_access_token(credentials.credentials)
    if payload is None or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Сессия недействительна или истекла. Пожалуйста, войдите снова.",
        )

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Некорректный токен авторизации.",
        ) from exc

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пользователь не найден. Повторите вход в систему.",
        )
    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    """Фабрика зависимостей для проверки роли пользователя на сервере."""

    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.code not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Недостаточно прав для выполнения этого действия.",
            )
        return current_user

    return role_checker


def get_authorized_student(
    db: Session,
    current_user: User,
    student_id: int,
) -> User:
    """Проверяет право доступа current_user к данным студента student_id.

    Правила:
    - student: только собственные данные (current_user.id == student_id);
    - teacher: только студенты, закреплённые за преподавателем в таблице teacher_students;
    - admin: любой студент.
    """
    student = db.scalar(select(User).where(User.id == student_id))
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Студент с указанным идентификатором не найден.",
        )

    if student.role.code != "student":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Указанный пользователь не имеет роли «Студент».",
        )

    role_code = current_user.role.code
    if role_code == "admin":
        return student

    if role_code == "student":
        if current_user.id != student.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Доступ запрещён: студент может просматривать только собственные данные.",
            )
        return student

    if role_code == "teacher":
        assignment = db.scalar(
            select(TeacherStudent).where(
                TeacherStudent.teacher_id == current_user.id,
                TeacherStudent.student_id == student.id,
            )
        )
        if assignment is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Доступ запрещён: данный студент не закреплён за вами.",
            )
        return student

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Недостаточно прав для просмотра данных студента.",
    )
