"""Маршруты управления пользователями, ролями и закреплением студентов за преподавателями."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles, serialize_user
from app.core.database import get_db
from app.models.models import Role, StudyPlanItem, TeacherStudent, User
from app.schemas.schemas import (
    MessageResponse,
    RoleUpdateRequest,
    TeacherAssignmentCreateRequest,
    TeacherAssignmentResponse,
    UserResponse,
    UserWithSummaryResponse,
)
from app.services.analytics import (
    PlanMetricInput,
    calculate_average_score,
    calculate_credits,
    is_academic_debt,
)

router = APIRouter(prefix="/api", tags=["Пользователи и разграничение доступа"])


def _build_user_summary(db: Session, user: User) -> UserWithSummaryResponse:
    base = serialize_user(user)
    if user.role.code != "student":
        return UserWithSummaryResponse(**base.model_dump())

    items = list(db.scalars(select(StudyPlanItem).where(StudyPlanItem.student_id == user.id)).all())
    metrics = [
        PlanMetricInput(
            credits=i.course.credits,
            score=i.grade.score if i.grade is not None else None,
        )
        for i in items
    ]
    planned, earned = calculate_credits(metrics)
    scores = [i.grade.score for i in items if i.grade is not None]
    debts_count = sum(1 for i in items if i.grade is not None and is_academic_debt(i.grade.score))
    return UserWithSummaryResponse(
        **base.model_dump(),
        courses_count=len(items),
        planned_credits=planned,
        earned_credits=earned,
        average_score=calculate_average_score(scores),
        debts_count=debts_count,
    )


@router.get(
    "/users",
    response_model=list[UserWithSummaryResponse],
    summary="Получить список пользователей с учётом прав доступа",
)
def list_users(
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
) -> list[UserWithSummaryResponse]:
    """Администратор видит всех пользователей; преподаватель — только закреплённых за ним студентов."""
    if current_user.role.code == "admin":
        users = list(db.scalars(select(User).order_by(User.created_at.desc(), User.id.desc())).all())
        return [_build_user_summary(db, u) for u in users]

    # Для преподавателя — только закреплённые студенты
    assignments = list(
        db.scalars(
            select(TeacherStudent)
            .where(TeacherStudent.teacher_id == current_user.id)
            .order_by(TeacherStudent.assigned_at.desc())
        ).all()
    )
    students = [a.student for a in assignments if a.student.role.code == "student"]
    return [_build_user_summary(db, s) for s in students]


@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
    summary="Назначить роль пользователю (только администратор)",
)
def update_user_role(
    user_id: int,
    payload: RoleUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Изменяет роль пользователя на student, teacher или admin."""
    target = db.scalar(select(User).where(User.id == user_id))
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден.",
        )

    if target.id == current_user.id and payload.role_code != "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Администратор не может снять права администратора с собственной учётной записи.",
        )

    new_role = db.scalar(select(Role).where(Role.code == payload.role_code))
    if new_role is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Указанная роль не существует.",
        )

    target.role_id = new_role.id
    db.commit()
    db.refresh(target)
    return serialize_user(target)


@router.get(
    "/teacher-assignments",
    response_model=list[TeacherAssignmentResponse],
    summary="Получить список закреплений студентов за преподавателями",
)
def list_teacher_assignments(
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
) -> list[TeacherAssignmentResponse]:
    """Администратор видит все закрепления, преподаватель — только свои."""
    stmt = select(TeacherStudent).order_by(TeacherStudent.assigned_at.desc())
    if current_user.role.code == "teacher":
        stmt = stmt.where(TeacherStudent.teacher_id == current_user.id)

    rows = list(db.scalars(stmt).all())
    return [
        TeacherAssignmentResponse(
            id=row.id,
            teacher_id=row.teacher_id,
            teacher_name=row.teacher.full_name,
            teacher_email=row.teacher.email,
            student_id=row.student_id,
            student_name=row.student.full_name,
            student_email=row.student.email,
            assigned_at=row.assigned_at,
        )
        for row in rows
    ]


@router.post(
    "/teacher-assignments",
    response_model=TeacherAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Закрепить студента за преподавателем (только администратор)",
)
def create_teacher_assignment(
    payload: TeacherAssignmentCreateRequest,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> TeacherAssignmentResponse:
    """Предоставляет преподавателю доступ к учебному плану и оцениванию выбранного студента."""
    teacher = db.scalar(select(User).where(User.id == payload.teacher_id))
    if teacher is None or teacher.role.code != "teacher":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Выбранный пользователь не найден или не имеет роли «Преподаватель».",
        )

    student = db.scalar(select(User).where(User.id == payload.student_id))
    if student is None or student.role.code != "student":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Выбранный пользователь не найден или не имеет роли «Студент».",
        )

    existing = db.scalar(
        select(TeacherStudent).where(
            TeacherStudent.teacher_id == teacher.id,
            TeacherStudent.student_id == student.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Этот студент уже закреплён за выбранным преподавателем.",
        )

    assignment = TeacherStudent(teacher_id=teacher.id, student_id=student.id)
    db.add(assignment)
    db.commit()
    db.refresh(assignment)

    return TeacherAssignmentResponse(
        id=assignment.id,
        teacher_id=assignment.teacher_id,
        teacher_name=teacher.full_name,
        teacher_email=teacher.email,
        student_id=assignment.student_id,
        student_name=student.full_name,
        student_email=student.email,
        assigned_at=assignment.assigned_at,
    )


@router.delete(
    "/teacher-assignments/{assignment_id}",
    response_model=MessageResponse,
    summary="Открепить студента от преподавателя (только администратор)",
)
def delete_teacher_assignment(
    assignment_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Удаляет закрепление студента за преподавателем."""
    assignment = db.scalar(select(TeacherStudent).where(TeacherStudent.id == assignment_id))
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Запись закрепления не найдена.",
        )
    db.delete(assignment)
    db.commit()
    return MessageResponse(detail="Закрепление студента за преподавателем удалено.")
