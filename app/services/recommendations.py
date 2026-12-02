"""Алгоритм рекомендаций дисциплин на основе явных правил (rule-based).

ВНИМАНИЕ: это детерминированный алгоритм на основе правил, а не ИИ и не машинное обучение.
Условные пороги учебного проекта:
- проходной балл: 50 (ниже 50 — академическая задолженность);
- высокий результат в категории: средний балл >= 75.
"""

from collections import defaultdict

from app.core.config import get_settings
from app.models.models import Course, StudyPlanItem
from app.schemas.schemas import CourseResponse, RecommendationItem, RecommendationsResponse
from app.services.analytics import is_academic_debt


def generate_recommendations(
    student_id: int,
    plan_items: list[StudyPlanItem],
    all_courses: list[Course],
    passing_score: int | None = None,
    strong_threshold: int | None = None,
) -> RecommendationsResponse:
    """Формирует список рекомендаций с понятным текстовым объяснением."""
    settings = get_settings()
    pass_rule = settings.passing_score if passing_score is None else passing_score
    strong_rule = settings.strong_score_threshold if strong_threshold is None else strong_threshold

    algorithm_note = (
        f"Рекомендации сформированы по прозрачному набору учебных правил "
        f"(проходной порог — {pass_rule} баллов, порог сильного направления — {strong_rule} баллов)."
    )

    # Шаг 1. Проверяем наличие академических задолженностей (оценка < 50)
    debt_items = [
        item
        for item in plan_items
        if item.grade is not None and is_academic_debt(item.grade.score, passing_score=pass_rule)
    ]

    if debt_items:
        debt_items_sorted = sorted(debt_items, key=lambda x: (x.grade.score, x.semester.number))
        recommendations = [
            RecommendationItem(
                type="close_debt",
                priority="high",
                course=CourseResponse.model_validate(item.course),
                semester_title=item.semester.title,
                current_score=item.grade.score,
                reason=(
                    f"Академическая задолженность: текущая оценка {item.grade.score} из 100 "
                    f"(ниже условного проходного порога {pass_rule} баллов). "
                    f"Рекомендуется закрыть задолженность в первую очередь перед выбором новых дисциплин."
                ),
            )
            for item in debt_items_sorted
        ]
        return RecommendationsResponse(
            student_id=student_id,
            algorithm_note=algorithm_note,
            has_debts=True,
            summary=(
                f"Обнаружено академических задолженностей: {len(recommendations)}. "
                f"Сначала рекомендуется пересдать дисциплины с оценкой ниже {pass_rule} баллов."
            ),
            recommendations=recommendations,
        )

    # Шаг 2. Задолженностей нет — находим ещё не выбранные дисциплины каталога
    selected_course_ids = {item.course_id for item in plan_items}
    unselected_courses = [c for c in all_courses if c.id not in selected_course_ids]

    if not unselected_courses:
        summary = (
            "Каталог дисциплин пока пуст. Обратитесь к администратору для добавления дисциплин."
            if not all_courses
            else "Вы уже добавили в свой учебный план все доступные дисциплины каталога."
        )
        return RecommendationsResponse(
            student_id=student_id,
            algorithm_note=algorithm_note,
            has_debts=False,
            summary=summary,
            recommendations=[],
        )

    # Вычисляем средний балл студента по каждой категории (по оценённым дисциплинам)
    category_scores: dict[str, list[int]] = defaultdict(list)
    for item in plan_items:
        if item.grade is not None:
            category_scores[item.course.category].append(item.grade.score)

    category_avg: dict[str, float] = {
        cat: round(sum(scores) / len(scores), 2) for cat, scores in category_scores.items()
    }
    strong_categories = {cat: avg for cat, avg in category_avg.items() if avg >= strong_rule}

    strong_recs: list[tuple[float, RecommendationItem]] = []
    other_recs: list[RecommendationItem] = []

    for course in sorted(unselected_courses, key=lambda c: (-c.credits, c.title.lower())):
        if course.category in strong_categories:
            avg = strong_categories[course.category]
            strong_recs.append(
                (
                    avg,
                    RecommendationItem(
                        type="strong_category",
                        priority="high",
                        course=CourseResponse.model_validate(course),
                        reason=(
                            f"Высокий приоритет: в категории «{course.category}» ваш средний балл "
                            f"составляет {avg} (≥ {strong_rule} по учебному правилу). "
                            f"Рекомендуется для углубления сильной специализации."
                        ),
                    ),
                )
            )
        else:
            if category_avg:
                reason = (
                    f"Расширение учебного профиля: дисциплина из категории «{course.category}» "
                    f"({course.credits} кр.) ещё не включена в ваш план и поможет сбалансировать траекторию."
                )
            else:
                reason = (
                    f"Стартовая рекомендация: у вас пока нет выставленных оценок, поэтому "
                    f"дисциплина «{course.title}» из категории «{course.category}» ({course.credits} кр.) "
                    f"предлагается для формирования базового учебного плана."
                )
            other_recs.append(
                RecommendationItem(
                    type="expand_profile",
                    priority="medium",
                    course=CourseResponse.model_validate(course),
                    reason=reason,
                )
            )

    strong_recs.sort(key=lambda pair: (-pair[0], -pair[1].course.credits, pair[1].course.title))
    combined = [item for _, item in strong_recs] + other_recs

    if strong_recs:
        summary = (
            f"Задолженностей нет. На основе высоких результатов (≥ {strong_rule} баллов) "
            f"подобрано приоритетных дисциплин: {len(strong_recs)}, "
            f"а также дополнительных вариантов для расширения профиля: {len(other_recs)}."
        )
    else:
        summary = (
            "Задолженностей нет. Предложены доступные дисциплины каталога, которые ещё не выбраны "
            "в ваш индивидуальный учебный план."
        )

    return RecommendationsResponse(
        student_id=student_id,
        algorithm_note=algorithm_note,
        has_debts=False,
        summary=summary,
        recommendations=combined,
    )
