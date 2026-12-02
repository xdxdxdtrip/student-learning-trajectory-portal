"""Маршруты выставления и изменения оценок преподавателем или администратором."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_authorized_student, require_roles
from app.core.database import get_db
from app.models.models import Grade, StudyPlanItem, User
from app.schemas.schemas import GradeUpsertRequest, StudyPlanItemResponse
from app.services.analytics import serialize_study_plan_item

router = APIRouter(prefix="/api/grades", tags=["Оценки"])


@router.put(
    "/{study_plan_item_id}",
    response_model=StudyPlanItemResponse,
    summary="Выставить или изменить оценку по дисциплине (преподаватель или администратор)",
)
def upsert_grade(
    study_plan_item_id: int,
    payload: GradeUpsertRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
) -> StudyPlanItemResponse:
    """Выставляет новую оценку (0..100) или обновляет существующую.

    Преподаватель может оценивать только закреплённых за ним студентов;
    администратор может оценивать любого студента.
    """
    item = db.scalar(select(StudyPlanItem).where(StudyPlanItem.id == study_plan_item_id))
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Запись учебного плана не найдена.",
        )

    # Проверяем, имеет ли текущий преподаватель (или админ) право доступа к этому студенту
    get_authorized_student(db, current_user, item.student_id)

    if item.grade is None:
        grade = Grade(
            study_plan_item_id=item.id,
            score=payload.score,
            comment=payload.comment,
            graded_by_id=current_user.id,
        )
        db.add(grade)
    else:
        item.grade.score = payload.score
        item.grade.comment = payload.comment
        item.grade.graded_by_id = current_user.id

    db.commit()
    db.refresh(item)
    return serialize_study_plan_item(item)
