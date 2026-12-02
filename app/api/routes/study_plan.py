"""Маршруты управления индивидуальным учебным планом студента."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_authorized_student, get_current_user, require_roles
from app.core.database import get_db
from app.models.models import Course, Semester, StudyPlanItem, User
from app.schemas.schemas import MessageResponse, StudyPlanAddRequest, StudyPlanItemResponse
from app.services.analytics import serialize_study_plan_item

router = APIRouter(prefix="/api", tags=["Индивидуальный учебный план"])


def _fetch_student_plan(db: Session, student_id: int) -> list[StudyPlanItemResponse]:
    items = db.scalars(select(StudyPlanItem).where(StudyPlanItem.student_id == student_id)).all()
    sorted_items = sorted(items, key=lambda x: (x.semester.number, x.course.title.lower(), x.id))
    return [serialize_study_plan_item(item) for item in sorted_items]


@router.get(
    "/study-plan",
    response_model=list[StudyPlanItemResponse],
    summary="Получить собственный учебный план (студент)",
)
def get_my_study_plan(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
) -> list[StudyPlanItemResponse]:
    """Возвращает учебный план текущего авторизованного студента."""
    return _fetch_student_plan(db, current_user.id)


@router.post(
    "/study-plan",
    response_model=StudyPlanItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить дисциплину в учебный план (студент)",
)
def add_to_study_plan(
    payload: StudyPlanAddRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
) -> StudyPlanItemResponse:
    """Добавляет дисциплину из каталога в выбранный семестр учебного плана студента."""
    course = db.scalar(select(Course).where(Course.id == payload.course_id))
    if course is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Выбранная дисциплина не найдена в каталоге.",
        )

    semester = db.scalar(select(Semester).where(Semester.id == payload.semester_id))
    if semester is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Указанный семестр не найден.",
        )

    duplicate = db.scalar(
        select(StudyPlanItem).where(
            StudyPlanItem.student_id == current_user.id,
            StudyPlanItem.course_id == payload.course_id,
        )
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Дисциплина «{course.title}» уже добавлена в ваш учебный план "
                f"({duplicate.semester.title}). Повторное добавление не допускается."
            ),
        )

    item = StudyPlanItem(
        student_id=current_user.id,
        course_id=course.id,
        semester_id=semester.id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_study_plan_item(item)


@router.delete(
    "/study-plan/{item_id}",
    response_model=MessageResponse,
    summary="Удалить дисциплину из учебного плана, если оценка ещё не выставлена (студент)",
)
def remove_from_study_plan(
    item_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Удаляет запись из учебного плана текущего студента, если оценка по ней не выставлена."""
    item = db.scalar(select(StudyPlanItem).where(StudyPlanItem.id == item_id))
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Запись учебного плана не найдена.",
        )

    if item.student_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Вы не можете удалять дисциплины из чужого учебного плана.",
        )

    if item.grade is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Нельзя удалить дисциплину из учебного плана, так как по ней уже выставлена оценка.",
        )

    course_title = item.course.title
    db.delete(item)
    db.commit()
    return MessageResponse(detail=f"Дисциплина «{course_title}» удалена из вашего учебного плана.")


@router.get(
    "/students/{student_id}/study-plan",
    response_model=list[StudyPlanItemResponse],
    summary="Получить учебный план указанного студента (с проверкой прав доступа)",
)
def get_student_study_plan(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StudyPlanItemResponse]:
    """Возвращает учебный план студента при наличии прав (сам студент, его преподаватель или админ)."""
    student = get_authorized_student(db, current_user, student_id)
    return _fetch_student_plan(db, student.id)
