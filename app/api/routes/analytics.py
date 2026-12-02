"""Маршруты аналитики успеваемости, кредитов, задолженностей и рекомендаций."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_authorized_student, get_current_user, require_roles
from app.core.database import get_db
from app.models.models import Course, StudyPlanItem, User
from app.schemas.schemas import AnalyticsResponse, RecommendationsResponse
from app.services.analytics import build_student_analytics
from app.services.recommendations import generate_recommendations

router = APIRouter(prefix="/api", tags=["Аналитика и рекомендации"])


def _compute_analytics_for_student(db: Session, student: User) -> AnalyticsResponse:
    plan_items = list(db.scalars(select(StudyPlanItem).where(StudyPlanItem.student_id == student.id)).all())
    return build_student_analytics(student=student, plan_items=plan_items)


def _compute_recommendations_for_student(db: Session, student: User) -> RecommendationsResponse:
    plan_items = list(db.scalars(select(StudyPlanItem).where(StudyPlanItem.student_id == student.id)).all())
    all_courses = list(db.scalars(select(Course)).all())
    return generate_recommendations(
        student_id=student.id,
        plan_items=plan_items,
        all_courses=all_courses,
    )


@router.get(
    "/analytics/me",
    response_model=AnalyticsResponse,
    summary="Получить собственную статистику успеваемости (студент)",
)
def get_my_analytics(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    """Возвращает кредиты, средний балл, задолженности и данные для графика текущего студента."""
    return _compute_analytics_for_student(db, current_user)


@router.get(
    "/students/{student_id}/analytics",
    response_model=AnalyticsResponse,
    summary="Получить статистику успеваемости указанного студента",
)
def get_student_analytics(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    """Возвращает аналитику по студенту с учётом прав доступа (сам студент, преподаватель, админ)."""
    student = get_authorized_student(db, current_user, student_id)
    return _compute_analytics_for_student(db, student)


@router.get(
    "/recommendations/me",
    response_model=RecommendationsResponse,
    summary="Получить рекомендации дисциплин для текущего студента",
)
def get_my_recommendations(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
) -> RecommendationsResponse:
    """Формирует рекомендации дисциплин на основе прозрачного набора правил."""
    return _compute_recommendations_for_student(db, current_user)


@router.get(
    "/students/{student_id}/recommendations",
    response_model=RecommendationsResponse,
    summary="Получить рекомендации дисциплин для указанного студента",
)
def get_student_recommendations(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecommendationsResponse:
    """Возвращает рекомендации дисциплин для студента с проверкой прав доступа."""
    student = get_authorized_student(db, current_user, student_id)
    return _compute_recommendations_for_student(db, student)
