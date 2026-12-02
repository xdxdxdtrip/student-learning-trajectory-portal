"""Бизнес-логика расчёта статусов дисциплин, кредитов, среднего балла и задолженностей.

Условное правило учебного проекта:
- проходной порог: 50 баллов и выше;
- оценка ниже 50 баллов считается академической задолженностью;
- кредиты засчитываются в полученные только при проходной оценке (>= 50).
"""

from collections import defaultdict
from dataclasses import dataclass

from app.core.config import get_settings
from app.models.models import StudyPlanItem, User
from app.schemas.schemas import (
    AnalyticsResponse,
    CategoryStats,
    CourseResponse,
    GradeResponse,
    PlanItemStatus,
    SemesterResponse,
    SemesterStats,
    StudyPlanItemResponse,
)


@dataclass(frozen=True)
class PlanMetricInput:
    """Упрощённая структура для изолированного unit-тестирования расчётов."""

    credits: int
    score: int | None


def is_passing_score(score: int, passing_score: int | None = None) -> bool:
    """Возвращает True, если оценка является проходной (>= 50 по умолчанию)."""
    threshold = get_settings().passing_score if passing_score is None else passing_score
    return score >= threshold


def is_academic_debt(score: int | None, passing_score: int | None = None) -> bool:
    """Возвращает True, если оценка выставлена и ниже проходного порога."""
    if score is None:
        return False
    return not is_passing_score(score, passing_score=passing_score)


def compute_item_status(score: int | None, passing_score: int | None = None) -> PlanItemStatus:
    """Определяет статус дисциплины в учебном плане: planned, passed или debt."""
    if score is None:
        return "planned"
    if is_passing_score(score, passing_score=passing_score):
        return "passed"
    return "debt"


def calculate_credits(
    items: list[PlanMetricInput],
    passing_score: int | None = None,
) -> tuple[int, int]:
    """Подсчитывает (запланированные кредиты, полученные кредиты)."""
    planned = sum(item.credits for item in items)
    earned = sum(
        item.credits
        for item in items
        if item.score is not None and is_passing_score(item.score, passing_score=passing_score)
    )
    return planned, earned


def calculate_average_score(scores: list[int]) -> float | None:
    """Вычисляет средний балл по выставленным оценкам или None, если оценок нет."""
    if not scores:
        return None
    return round(sum(scores) / len(scores), 2)


def serialize_study_plan_item(
    item: StudyPlanItem,
    passing_score: int | None = None,
) -> StudyPlanItemResponse:
    """Преобразует ORM-запись учебного плана в схему ответа API."""
    score = item.grade.score if item.grade is not None else None
    item_status = compute_item_status(score, passing_score=passing_score)

    grade_dto: GradeResponse | None = None
    if item.grade is not None:
        grade_dto = GradeResponse(
            id=item.grade.id,
            score=item.grade.score,
            comment=item.grade.comment,
            graded_by_name=item.grade.graded_by.full_name if item.grade.graded_by else None,
            updated_at=item.grade.updated_at,
        )

    return StudyPlanItemResponse(
        id=item.id,
        student_id=item.student_id,
        course=CourseResponse.model_validate(item.course),
        semester=SemesterResponse.model_validate(item.semester),
        grade=grade_dto,
        status=item_status,
        can_delete=item.grade is None,
        created_at=item.created_at,
    )


def build_student_analytics(
    student: User,
    plan_items: list[StudyPlanItem],
    passing_score: int | None = None,
) -> AnalyticsResponse:
    """Формирует полную аналитику успеваемости, кредитов, задолженностей и данных графика."""
    threshold = get_settings().passing_score if passing_score is None else passing_score

    sorted_items = sorted(
        plan_items,
        key=lambda x: (x.semester.number, x.course.title.lower(), x.id),
    )
    serialized_items = [serialize_study_plan_item(item, threshold) for item in sorted_items]

    metric_inputs = [
        PlanMetricInput(
            credits=item.course.credits,
            score=item.grade.score if item.grade is not None else None,
        )
        for item in sorted_items
    ]
    planned_credits, earned_credits = calculate_credits(metric_inputs, passing_score=threshold)

    graded_scores = [item.grade.score for item in sorted_items if item.grade is not None]
    average_score = calculate_average_score(graded_scores)

    debts = [item for item in serialized_items if item.status == "debt"]
    passed_count = sum(1 for item in serialized_items if item.status == "passed")

    # Группировка по семестрам
    sem_groups: dict[int, list[StudyPlanItem]] = defaultdict(list)
    sem_titles: dict[int, str] = {}
    for item in sorted_items:
        sem_groups[item.semester.number].append(item)
        sem_titles[item.semester.number] = item.semester.title

    by_semester: list[SemesterStats] = []
    for sem_num in sorted(sem_groups.keys()):
        group = sem_groups[sem_num]
        sem_metrics = [
            PlanMetricInput(
                credits=entry.course.credits,
                score=entry.grade.score if entry.grade is not None else None,
            )
            for entry in group
        ]
        sem_planned, sem_earned = calculate_credits(sem_metrics, passing_score=threshold)
        sem_scores = [entry.grade.score for entry in group if entry.grade is not None]
        by_semester.append(
            SemesterStats(
                semester_number=sem_num,
                semester_title=sem_titles[sem_num],
                courses_count=len(group),
                planned_credits=sem_planned,
                earned_credits=sem_earned,
                average_score=calculate_average_score(sem_scores),
            )
        )

    # Группировка по категориям (только по оценённым дисциплинам)
    cat_scores: dict[str, list[int]] = defaultdict(list)
    for item in sorted_items:
        if item.grade is not None:
            cat_scores[item.course.category].append(item.grade.score)

    by_category = [
        CategoryStats(
            category=cat,
            graded_count=len(scores),
            average_score=calculate_average_score(scores) or 0.0,
        )
        for cat, scores in sorted(
            cat_scores.items(),
            key=lambda kv: (-(sum(kv[1]) / len(kv[1])), kv[0]),
        )
    ]

    # Точки для графика успеваемости (каждая оценённая дисциплина)
    grade_points = [
        {
            "course_code": item.course.code,
            "course_title": item.course.title,
            "semester_number": item.semester.number,
            "semester_title": item.semester.title,
            "score": item.grade.score,
            "status": compute_item_status(item.grade.score, threshold),
        }
        for item in sorted_items
        if item.grade is not None
    ]

    return AnalyticsResponse(
        student_id=student.id,
        student_name=student.full_name,
        passing_score_rule=threshold,
        total_courses=len(sorted_items),
        graded_courses=len(graded_scores),
        passed_courses=passed_count,
        planned_credits=planned_credits,
        earned_credits=earned_credits,
        average_score=average_score,
        debts_count=len(debts),
        debts=debts,
        by_semester=by_semester,
        by_category=by_category,
        grade_points=grade_points,
    )
