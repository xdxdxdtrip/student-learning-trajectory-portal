"""Unit-тесты бизнес-правил: пороги оценок, кредиты, средний балл, безопасность и рекомендации."""

from datetime import UTC, datetime
from types import SimpleNamespace

from app.core.security import hash_password, verify_password
from app.services.analytics import (
    PlanMetricInput,
    calculate_average_score,
    calculate_credits,
    compute_item_status,
    is_academic_debt,
    is_passing_score,
)
from app.services.recommendations import generate_recommendations


def _fake_course(course_id: int, code: str, title: str, category: str, credits: int) -> SimpleNamespace:
    return SimpleNamespace(
        id=course_id,
        code=code,
        title=title,
        category=category,
        credits=credits,
        description="",
        created_at=datetime.now(UTC),
    )


def _fake_plan_item(course: SimpleNamespace, score: int | None, sem_number: int = 1) -> SimpleNamespace:
    return SimpleNamespace(
        course_id=course.id,
        course=course,
        semester=SimpleNamespace(id=sem_number, number=sem_number, title=f"{sem_number} семестр"),
        grade=SimpleNamespace(score=score) if score is not None else None,
    )


def test_passing_score_and_debt_boundaries() -> None:
    """Граничные значения проходного порога 50 баллов: 49 — задолженность, 50 — зачтено."""
    assert is_passing_score(50) is True
    assert is_passing_score(100) is True
    assert is_passing_score(49) is False
    assert is_passing_score(0) is False

    assert is_academic_debt(None) is False
    assert is_academic_debt(49) is True
    assert is_academic_debt(50) is False

    assert compute_item_status(None) == "planned"
    assert compute_item_status(49) == "debt"
    assert compute_item_status(50) == "passed"


def test_calculate_credits_counts_only_passed_courses() -> None:
    """Полученные кредиты учитывают только дисциплины с оценкой >= 50."""
    metrics = [
        PlanMetricInput(credits=5, score=85),  # зачтено -> +5
        PlanMetricInput(credits=4, score=50),  # зачтено на границе -> +4
        PlanMetricInput(credits=5, score=42),  # долг -> 0
        PlanMetricInput(credits=3, score=None),  # без оценки -> 0
    ]
    planned, earned = calculate_credits(metrics)
    assert planned == 17
    assert earned == 9


def test_calculate_average_score_handles_empty_and_non_empty() -> None:
    """Средний балл корректно округляется до 2 знаков и возвращает None при отсутствии оценок."""
    assert calculate_average_score([]) is None
    assert calculate_average_score([80, 90, 75]) == 81.67
    assert calculate_average_score([45, 55]) == 50.0


def test_bcrypt_password_hashing_and_verification() -> None:
    """Хеш bcrypt не равен открытому паролю и корректно проходит проверку."""
    raw = "StrongPass2026!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert hashed.startswith("$2")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass2026!", hashed) is False


def test_recommendations_prioritize_debts_first() -> None:
    """При наличии задолженности алгоритм рекомендует сначала закрыть её."""
    c_debt = _fake_course(1, "DB-501", "Базы данных", "Данные", 5)
    c_new = _fake_course(2, "SE-502", "Архитектура ПО", "Инженерия", 5)
    plan = [_fake_plan_item(c_debt, score=38)]

    result = generate_recommendations(
        student_id=10,
        plan_items=plan,
        all_courses=[c_debt, c_new],
    )
    assert result.has_debts is True
    assert len(result.recommendations) == 1
    assert result.recommendations[0].type == "close_debt"
    assert result.recommendations[0].course.code == "DB-501"
    assert result.recommendations[0].priority == "high"


def test_recommendations_prioritize_strong_category_when_no_debts() -> None:
    """Без долгов дисциплины из сильной категории (средний балл >= 75) идут первыми."""
    c_done = _fake_course(1, "SE-501", "Технология ПО", "Программная инженерия", 5)
    c_strong = _fake_course(2, "SE-502", "Архитектура ПО", "Программная инженерия", 4)
    c_other = _fake_course(3, "UX-501", "UX-дизайн", "Веб-разработка", 5)
    plan = [_fake_plan_item(c_done, score=88)]

    result = generate_recommendations(
        student_id=10,
        plan_items=plan,
        all_courses=[c_done, c_strong, c_other],
    )
    assert result.has_debts is False
    assert len(result.recommendations) == 2
    assert result.recommendations[0].course.code == "SE-502"
    assert result.recommendations[0].type == "strong_category"
    assert result.recommendations[0].priority == "high"
    assert result.recommendations[1].course.code == "UX-501"
    assert result.recommendations[1].type == "expand_profile"
