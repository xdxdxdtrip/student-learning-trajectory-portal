"""Интеграционные тесты REST API с реальной базой данных PostgreSQL."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Semester, TeacherStudent
from tests.conftest import create_user_with_role


def test_01_register_student_success_and_role_cannot_be_escalated(client: TestClient) -> None:
    """Регистрация создаёт студента и игнорирует попытку передать роль admin с клиента."""
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Артур Душманов",
            "email": "artur.dushmanov@university.edu",
            "password": "Password123!",
            "confirm_password": "Password123!",
            "role": "admin",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["full_name"] == "Артур Душманов"
    assert data["email"] == "artur.dushmanov@university.edu"
    assert data["role"] == "student"


def test_02_register_duplicate_email_and_validation_errors(client: TestClient) -> None:
    """Повторная регистрация с тем же email запрещена; короткий пароль и несовпадение отклоняются."""
    payload = {
        "full_name": "Артур Душманов",
        "email": "artur@university.edu",
        "password": "Password123!",
        "confirm_password": "Password123!",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    duplicate = client.post("/api/auth/register", json=payload)
    assert duplicate.status_code == 409
    assert "уже зарегистрирован" in duplicate.json()["detail"]

    mismatch = client.post(
        "/api/auth/register",
        json={
            "full_name": "Тимур Алимов",
            "email": "timur@university.edu",
            "password": "Password123!",
            "confirm_password": "DifferentPassword!",
        },
    )
    assert mismatch.status_code == 422
    assert "не совпадают" in mismatch.json()["detail"]

    short_pwd = client.post(
        "/api/auth/register",
        json={
            "full_name": "Тимур Алимов",
            "email": "timur2@university.edu",
            "password": "short",
            "confirm_password": "short",
        },
    )
    assert short_pwd.status_code == 422
    assert "8" in short_pwd.json()["detail"]


def test_03_login_success_and_wrong_password(client: TestClient) -> None:
    """Вход с верным паролем выдаёт JWT, с неверным — возвращает 401."""
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Артур Душманов",
            "email": "artur@university.edu",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )

    ok_resp = client.post(
        "/api/auth/login",
        json={"email": "artur@university.edu", "password": "Password123!"},
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["token_type"] == "bearer"
    assert len(body["access_token"]) > 20
    assert body["user"]["role"] == "student"

    bad_resp = client.post(
        "/api/auth/login",
        json={"email": "artur@university.edu", "password": "WrongPassword!"},
    )
    assert bad_resp.status_code == 401
    assert "Неверный" in bad_resp.json()["detail"]


def test_04_access_without_authorization_rejected(client: TestClient) -> None:
    """Защищённые endpoint'ы отклоняют запросы без JWT-токена (401)."""
    for url in ["/api/auth/me", "/api/courses", "/api/study-plan", "/api/analytics/me"]:
        resp = client.get(url)
        assert resp.status_code == 401


def test_05_admin_can_create_course_and_seed_demo(client: TestClient, db_session: Session) -> None:
    """Администратор может создавать дисциплины и загружать демонстрационный каталог."""
    _, admin_headers = create_user_with_role(
        db_session,
        full_name="Админ Системы",
        email="admin@university.edu",
        password="AdminPassword123!",
        role_code="admin",
    )

    create_resp = client.post(
        "/api/courses",
        headers=admin_headers,
        json={
            "code": "CS-601",
            "title": "Распределённые вычисления",
            "category": "Программная инженерия",
            "credits": 5,
            "description": "Согласованность, репликация и отказоустойчивость.",
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["code"] == "CS-601"

    seed_resp = client.post("/api/courses/seed-demo", headers=admin_headers)
    assert seed_resp.status_code == 200
    assert seed_resp.json()["created_count"] == 12
    assert seed_resp.json()["total_courses"] == 13


def test_06_student_forbidden_from_creating_course(client: TestClient, db_session: Session) -> None:
    """Студент не может добавлять дисциплины в каталог (403)."""
    _, student_headers = create_user_with_role(
        db_session,
        full_name="Артур Душманов",
        email="student@university.edu",
        password="Password123!",
        role_code="student",
    )

    resp = client.post(
        "/api/courses",
        headers=student_headers,
        json={
            "code": "HACK-101",
            "title": "Самостоятельно добавленный курс",
            "category": "Тест",
            "credits": 5,
        },
    )
    assert resp.status_code == 403


def test_07_08_add_course_prevent_duplicate_and_delete_ungraded(client: TestClient, db_session: Session) -> None:
    """Студент добавляет дисциплину, дубликат блокируется (409), неоценённая удаляется (200)."""
    _, admin_headers = create_user_with_role(
        db_session,
        full_name="Админ",
        email="admin@university.edu",
        password="AdminPassword123!",
        role_code="admin",
    )
    _, student_headers = create_user_with_role(
        db_session,
        full_name="Артур Душманов",
        email="artur@university.edu",
        password="Password123!",
        role_code="student",
    )

    course = client.post(
        "/api/courses",
        headers=admin_headers,
        json={
            "code": "SE-501",
            "title": "Технология разработки ПО",
            "category": "Программная инженерия",
            "credits": 5,
        },
    ).json()
    sem1 = db_session.scalar(select(Semester).where(Semester.number == 1))
    assert sem1 is not None

    add_resp = client.post(
        "/api/study-plan",
        headers=student_headers,
        json={"course_id": course["id"], "semester_id": sem1.id},
    )
    assert add_resp.status_code == 201
    item_id = add_resp.json()["id"]
    assert add_resp.json()["can_delete"] is True

    dup_resp = client.post(
        "/api/study-plan",
        headers=student_headers,
        json={"course_id": course["id"], "semester_id": sem1.id},
    )
    assert dup_resp.status_code == 409

    del_resp = client.delete(f"/api/study-plan/{item_id}", headers=student_headers)
    assert del_resp.status_code == 200
    assert client.get("/api/study-plan", headers=student_headers).json() == []


def test_09_10_teacher_grading_student_forbidden_and_delete_locked_after_grade(
    client: TestClient, db_session: Session
) -> None:
    """Закреплённый преподаватель выставляет оценку; студент не может оценивать или удалять курс."""
    _, admin_headers = create_user_with_role(
        db_session,
        full_name="Админ",
        email="admin@university.edu",
        password="AdminPassword123!",
        role_code="admin",
    )
    teacher, teacher_headers = create_user_with_role(
        db_session,
        full_name="Доцент Касымов",
        email="teacher@university.edu",
        password="Password123!",
        role_code="teacher",
    )
    other_teacher, other_teacher_headers = create_user_with_role(
        db_session,
        full_name="Другой Преподаватель",
        email="other.teacher@university.edu",
        password="Password123!",
        role_code="teacher",
    )
    student, student_headers = create_user_with_role(
        db_session,
        full_name="Артур Душманов",
        email="artur@university.edu",
        password="Password123!",
        role_code="student",
    )

    # Закрепляем студента только за первым преподавателем
    db_session.add(TeacherStudent(teacher_id=teacher.id, student_id=student.id))
    db_session.commit()

    course = client.post(
        "/api/courses",
        headers=admin_headers,
        json={
            "code": "DB-501",
            "title": "Современные СУБД",
            "category": "Данные",
            "credits": 5,
        },
    ).json()
    sem1 = db_session.scalar(select(Semester).where(Semester.number == 1))
    assert sem1 is not None

    plan_item = client.post(
        "/api/study-plan",
        headers=student_headers,
        json={"course_id": course["id"], "semester_id": sem1.id},
    ).json()

    # Студент не может поставить оценку сам себе
    student_grade = client.put(
        f"/api/grades/{plan_item['id']}",
        headers=student_headers,
        json={"score": 95},
    )
    assert student_grade.status_code == 403

    # Незакреплённый преподаватель не может оценивать чужого студента
    unassigned_grade = client.put(
        f"/api/grades/{plan_item['id']}",
        headers=other_teacher_headers,
        json={"score": 90},
    )
    assert unassigned_grade.status_code == 403

    # Закреплённый преподаватель успешно выставляет оценку
    ok_grade = client.put(
        f"/api/grades/{plan_item['id']}",
        headers=teacher_headers,
        json={"score": 84, "comment": "Отличная защита лабораторных"},
    )
    assert ok_grade.status_code == 200
    assert ok_grade.json()["grade"]["score"] == 84
    assert ok_grade.json()["status"] == "passed"
    assert ok_grade.json()["can_delete"] is False

    # После выставления оценки студент не может удалить дисциплину из плана
    del_locked = client.delete(f"/api/study-plan/{plan_item['id']}", headers=student_headers)
    assert del_locked.status_code == 400
    assert "выставлена оценка" in del_locked.json()["detail"]


def test_11_12_13_credits_debt_analytics_and_recommendations_flow(client: TestClient, db_session: Session) -> None:
    """Полный сценарий: расчёт кредитов, задолженности (< 50) и адаптация рекомендаций."""
    _, admin_headers = create_user_with_role(
        db_session,
        full_name="Админ",
        email="admin@university.edu",
        password="AdminPassword123!",
        role_code="admin",
    )
    teacher, teacher_headers = create_user_with_role(
        db_session,
        full_name="Преподаватель",
        email="teacher@university.edu",
        password="Password123!",
        role_code="teacher",
    )
    student, student_headers = create_user_with_role(
        db_session,
        full_name="Артур Душманов",
        email="artur@university.edu",
        password="Password123!",
        role_code="student",
    )
    db_session.add(TeacherStudent(teacher_id=teacher.id, student_id=student.id))
    db_session.commit()

    c1 = client.post(
        "/api/courses",
        headers=admin_headers,
        json={
            "code": "SE-501",
            "title": "Технология ПО",
            "category": "Программная инженерия",
            "credits": 5,
        },
    ).json()
    c2 = client.post(
        "/api/courses",
        headers=admin_headers,
        json={
            "code": "DB-501",
            "title": "Базы данных",
            "category": "Данные",
            "credits": 4,
        },
    ).json()
    c3 = client.post(
        "/api/courses",
        headers=admin_headers,
        json={
            "code": "SE-502",
            "title": "Архитектура ПО",
            "category": "Программная инженерия",
            "credits": 4,
        },
    ).json()
    client.post(
        "/api/courses",
        headers=admin_headers,
        json={
            "code": "UX-501",
            "title": "Дизайн интерфейсов",
            "category": "Веб-разработка",
            "credits": 3,
        },
    )

    sem1 = db_session.scalar(select(Semester).where(Semester.number == 1))
    assert sem1 is not None

    p1 = client.post(
        "/api/study-plan",
        headers=student_headers,
        json={"course_id": c1["id"], "semester_id": sem1.id},
    ).json()
    p2 = client.post(
        "/api/study-plan",
        headers=student_headers,
        json={"course_id": c2["id"], "semester_id": sem1.id},
    ).json()

    # По SE-501 ставим 88 (зачтено, сильная категория >= 75), по DB-501 ставим 42 (долг)
    client.put(f"/api/grades/{p1['id']}", headers=teacher_headers, json={"score": 88})
    client.put(f"/api/grades/{p2['id']}", headers=teacher_headers, json={"score": 42})

    analytics = client.get("/api/analytics/me", headers=student_headers).json()
    assert analytics["planned_credits"] == 9
    assert analytics["earned_credits"] == 5
    assert analytics["average_score"] == 65.0
    assert analytics["debts_count"] == 1
    assert analytics["debts"][0]["course"]["code"] == "DB-501"

    # Пока есть долг, рекомендации предлагают закрыть DB-501
    recs_with_debt = client.get("/api/recommendations/me", headers=student_headers).json()
    assert recs_with_debt["has_debts"] is True
    assert recs_with_debt["recommendations"][0]["type"] == "close_debt"
    assert recs_with_debt["recommendations"][0]["course"]["code"] == "DB-501"

    # Преподаватель исправляет оценку по DB-501 после пересдачи на 70
    client.put(f"/api/grades/{p2['id']}", headers=teacher_headers, json={"score": 70})

    analytics_after = client.get("/api/analytics/me", headers=student_headers).json()
    assert analytics_after["earned_credits"] == 9
    assert analytics_after["debts_count"] == 0

    # Теперь рекомендации без долгов приоритезируют SE-502 из сильной категории
    recs_clean = client.get("/api/recommendations/me", headers=student_headers).json()
    assert recs_clean["has_debts"] is False
    assert recs_clean["recommendations"][0]["course"]["id"] == c3["id"]
    assert recs_clean["recommendations"][0]["type"] == "strong_category"


def test_14_student_cannot_view_another_students_plan_or_analytics(
    client: TestClient, db_session: Session
) -> None:
    """Студент получает 403 при попытке открыть учебный план, аналитику или рекомендации другого."""
    student_a, headers_a = create_user_with_role(
        db_session,
        full_name="Студент А",
        email="student.a@university.edu",
        password="Password123!",
        role_code="student",
    )
    student_b, _ = create_user_with_role(
        db_session,
        full_name="Студент Б",
        email="student.b@university.edu",
        password="Password123!",
        role_code="student",
    )

    # Свои данные доступны
    assert client.get(f"/api/students/{student_a.id}/study-plan", headers=headers_a).status_code == 200

    # Чужие данные строго запрещены
    assert client.get(f"/api/students/{student_b.id}/study-plan", headers=headers_a).status_code == 403
    assert client.get(f"/api/students/{student_b.id}/analytics", headers=headers_a).status_code == 403
    assert client.get(f"/api/students/{student_b.id}/recommendations", headers=headers_a).status_code == 403


def test_15_admin_role_assignment_and_teacher_student_binding(client: TestClient, db_session: Session) -> None:
    """Администратор назначает роль преподавателя и закрепляет студента через API."""
    _, admin_headers = create_user_with_role(
        db_session,
        full_name="Администратор",
        email="admin@university.edu",
        password="AdminPassword123!",
        role_code="admin",
    )
    future_teacher, teacher_headers = create_user_with_role(
        db_session,
        full_name="Айгерим Серикова",
        email="aigerim@university.edu",
        password="Password123!",
        role_code="student",
    )
    student, _ = create_user_with_role(
        db_session,
        full_name="Артур Душманов",
        email="artur@university.edu",
        password="Password123!",
        role_code="student",
    )

    # Назначаем роль преподавателя
    role_resp = client.patch(
        f"/api/users/{future_teacher.id}/role",
        headers=admin_headers,
        json={"role_code": "teacher"},
    )
    assert role_resp.status_code == 200
    assert role_resp.json()["role"] == "teacher"

    # Пока студент не закреплён, список студентов преподавателя пуст
    assert client.get("/api/users", headers=teacher_headers).json() == []

    # Закрепляем студента за преподавателем
    bind_resp = client.post(
        "/api/teacher-assignments",
        headers=admin_headers,
        json={"teacher_id": future_teacher.id, "student_id": student.id},
    )
    assert bind_resp.status_code == 201

    # Теперь преподаватель видит закреплённого студента
    visible_students = client.get("/api/users", headers=teacher_headers).json()
    assert len(visible_students) == 1
    assert visible_students[0]["email"] == "artur@university.edu"
