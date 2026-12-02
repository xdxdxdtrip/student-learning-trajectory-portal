"""Маршруты каталога учебных дисциплин и справочника семестров."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.models import Course, Semester, User
from app.schemas.schemas import (
    CourseCreateRequest,
    CourseResponse,
    DemoSeedResponse,
    SemesterResponse,
)
from app.services.seed import seed_demo_courses

router = APIRouter(prefix="/api", tags=["Каталог дисциплин и семестры"])


@router.get(
    "/semesters",
    response_model=list[SemesterResponse],
    summary="Получить список учебных семестров",
)
def list_semesters(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SemesterResponse]:
    """Возвращает упорядоченный список семестров."""
    semesters = db.scalars(select(Semester).order_by(Semester.number.asc())).all()
    return [SemesterResponse.model_validate(s) for s in semesters]


@router.get(
    "/courses",
    response_model=list[CourseResponse],
    summary="Получить каталог дисциплин с поиском и фильтром по категории",
)
def list_courses(
    search: str | None = Query(default=None, description="Поиск по названию или коду дисциплины"),
    category: str | None = Query(default=None, description="Фильтр по категории"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CourseResponse]:
    """Возвращает список дисциплин каталога с поддержкой поиска по названию/коду."""
    stmt = select(Course)
    if search and search.strip():
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(func.lower(Course.title).like(pattern) | func.lower(Course.code).like(pattern))
    if category and category.strip():
        stmt = stmt.where(Course.category == category.strip())

    courses = db.scalars(stmt.order_by(Course.category.asc(), Course.title.asc())).all()
    return [CourseResponse.model_validate(c) for c in courses]


@router.post(
    "/courses",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить новую дисциплину в каталог (только администратор)",
)
def create_course(
    payload: CourseCreateRequest,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> CourseResponse:
    """Создаёт новую учебную дисциплину в каталоге."""
    existing_code = db.scalar(select(Course).where(func.lower(Course.code) == payload.code.lower()))
    if existing_code is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Дисциплина с кодом «{payload.code}» уже существует в каталоге.",
        )

    course = Course(
        code=payload.code.upper(),
        title=payload.title,
        category=payload.category,
        credits=payload.credits,
        description=payload.description,
    )
    db.add(course)
    db.commit()
    db.refresh(course)
    return CourseResponse.model_validate(course)


@router.post(
    "/courses/seed-demo",
    response_model=DemoSeedResponse,
    summary="Загрузить демонстрационный набор дисциплин (только администратор)",
)
def load_demo_courses(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> DemoSeedResponse:
    """Добавляет примерный набор из 12 дисциплин магистратуры, пропуская уже существующие."""
    created, total = seed_demo_courses(db)
    if created == 0:
        detail = f"Все демонстрационные дисциплины уже загружены (всего в каталоге: {total})."
    else:
        detail = f"Добавлено демонстрационных дисциплин: {created} (всего в каталоге: {total})."
    return DemoSeedResponse(detail=detail, created_count=created, total_courses=total)
