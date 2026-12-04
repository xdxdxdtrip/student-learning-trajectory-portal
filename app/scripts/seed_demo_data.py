"""CLI-скрипт для наполнения локальной базы данных демонстрационным набором для защиты.

Создаёт (идемпотентно, без дубликатов):
- 12 учебных дисциплин каталога;
- 2 преподавателей;
- 4 студентов с разными сценариями успеваемости (с задолженностями, отличница, новичок);
- закрепления студентов за преподавателями (teacher_students);
- учебные планы по семестрам и оценки.

ВНИМАНИЕ: используйте этот скрипт ТОЛЬКО для локальной демонстрации учебного проекта.
Пример запуска в Docker:
    docker compose exec web python -m app.scripts.seed_demo_data --password "DemoUser123!"
"""

import argparse
import os
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.models import (
    Course,
    Grade,
    Role,
    Semester,
    StudyPlanItem,
    TeacherStudent,
    User,
)
from app.services.seed import ensure_base_reference_data, seed_demo_courses

DEMO_TEACHERS = [
    ("Айгерим Серикова", "aigerim.serikova@university.edu"),
    ("Марат Касымов", "marat.kasymov@university.edu"),
]

DEMO_STUDENTS = [
    ("Артур Душманов", "artur.dushmanov@university.edu"),
    ("Алина Нурпеисова", "alina.nurpeisova@university.edu"),
    ("Данияр Ахметов", "daniyar.akhmetov@university.edu"),
    ("Санжар Бекетов", "sanzhar.beketov@university.edu"),
]

# Закрепления: (email преподавателя, email студента)
DEMO_ASSIGNMENTS = [
    ("aigerim.serikova@university.edu", "artur.dushmanov@university.edu"),
    ("aigerim.serikova@university.edu", "alina.nurpeisova@university.edu"),
    ("aigerim.serikova@university.edu", "daniyar.akhmetov@university.edu"),
    ("marat.kasymov@university.edu", "alina.nurpeisova@university.edu"),
    ("marat.kasymov@university.edu", "sanzhar.beketov@university.edu"),
]

# Учебные планы и оценки:
# (student_email, course_code, semester_number, score | None, teacher_email | None, comment)
DEMO_STUDY_PLANS: list[tuple[str, str, int, int | None, str | None, str]] = [
    # 1. Артур Душманов — главный демо-сценарий: сильная категория (>=75), 1 долг (<50) и 1 курс без оценки
    (
        "artur.dushmanov@university.edu",
        "SE-501",
        1,
        88,
        "aigerim.serikova@university.edu",
        "Отличная защита архитектуры и тестов",
    ),
    (
        "artur.dushmanov@university.edu",
        "DB-501",
        1,
        42,
        "aigerim.serikova@university.edu",
        "Необходимо досдать лабораторные по индексам PostgreSQL",
    ),
    (
        "artur.dushmanov@university.edu",
        "CL-501",
        1,
        79,
        "aigerim.serikova@university.edu",
        "Уверенная работа с Docker Compose и CI",
    ),
    (
        "artur.dushmanov@university.edu",
        "SE-503",
        2,
        91,
        "aigerim.serikova@university.edu",
        "Полное покрытие API автотестами pytest",
    ),
    ("artur.dushmanov@university.edu", "AI-501", 2, None, None, ""),
    # 2. Алина Нурпеисова — отличница без долгов (рекомендации сразу по сильным направлениям)
    (
        "alina.nurpeisova@university.edu",
        "AI-501",
        1,
        94,
        "aigerim.serikova@university.edu",
        "Блестящий анализ данных",
    ),
    (
        "alina.nurpeisova@university.edu",
        "DB-501",
        1,
        86,
        "marat.kasymov@university.edu",
        "Грамотная нормализация схемы БД",
    ),
    (
        "alina.nurpeisova@university.edu",
        "SE-501",
        1,
        82,
        "aigerim.serikova@university.edu",
        "Хорошее качество кода и документации",
    ),
    (
        "alina.nurpeisova@university.edu",
        "AI-502",
        2,
        90,
        "marat.kasymov@university.edu",
        "Высокое качество исследовательского проекта",
    ),
    ("alina.nurpeisova@university.edu", "WB-502", 2, None, None, ""),
    # 3. Данияр Ахметов — студент с двумя академическими задолженностями
    (
        "daniyar.akhmetov@university.edu",
        "SE-501",
        1,
        64,
        "aigerim.serikova@university.edu",
        "Базовые требования выполнены",
    ),
    (
        "daniyar.akhmetov@university.edu",
        "DB-501",
        1,
        35,
        "aigerim.serikova@university.edu",
        "Не сдан экзамен, назначена пересдача",
    ),
    (
        "daniyar.akhmetov@university.edu",
        "CL-501",
        1,
        46,
        "aigerim.serikova@university.edu",
        "Не хватает баллов за практическую часть",
    ),
    (
        "daniyar.akhmetov@university.edu",
        "UX-501",
        2,
        71,
        "aigerim.serikova@university.edu",
        "Хороший прототип интерфейса",
    ),
    # 4. Санжар Бекетов — новый студент без выставленных оценок
    ("sanzhar.beketov@university.edu", "SE-501", 1, None, None, ""),
    ("sanzhar.beketov@university.edu", "UX-501", 1, None, None, ""),
]


def _get_or_create_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    role_code: str,
    password: str,
) -> tuple[User, bool]:
    normalized = email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized))
    role = db.scalar(select(Role).where(Role.code == role_code))
    assert role is not None, f"Роль {role_code} не найдена"

    if existing is not None:
        return existing, False

    user = User(
        full_name=full_name,
        email=normalized,
        password_hash=hash_password(password),
        role_id=role.id,
    )
    db.add(user)
    db.flush()
    return user, True


def populate_demo_data(db: Session, demo_password: str) -> dict[str, int]:
    """Идемпотентно заполняет БД демонстрационными дисциплинами, пользователями, планами и оценками."""
    ensure_base_reference_data(db)
    courses_created, total_courses = seed_demo_courses(db)

    users_by_email: dict[str, User] = {}
    teachers_created = 0
    students_created = 0

    for full_name, email in DEMO_TEACHERS:
        user, created = _get_or_create_user(
            db, full_name=full_name, email=email, role_code="teacher", password=demo_password
        )
        users_by_email[email] = user
        teachers_created += int(created)

    for full_name, email in DEMO_STUDENTS:
        user, created = _get_or_create_user(
            db, full_name=full_name, email=email, role_code="student", password=demo_password
        )
        users_by_email[email] = user
        students_created += int(created)

    assignments_created = 0
    for teacher_email, student_email in DEMO_ASSIGNMENTS:
        teacher = users_by_email[teacher_email]
        student = users_by_email[student_email]
        existing = db.scalar(
            select(TeacherStudent).where(
                TeacherStudent.teacher_id == teacher.id,
                TeacherStudent.student_id == student.id,
            )
        )
        if existing is None:
            db.add(TeacherStudent(teacher_id=teacher.id, student_id=student.id))
            assignments_created += 1

    courses_by_code = {c.code: c for c in db.scalars(select(Course)).all()}
    semesters_by_num = {s.number: s for s in db.scalars(select(Semester)).all()}

    plan_items_created = 0
    grades_created = 0

    for student_email, course_code, sem_num, score, teacher_email, comment in DEMO_STUDY_PLANS:
        student = users_by_email[student_email]
        course = courses_by_code[course_code]
        semester = semesters_by_num[sem_num]

        plan_item = db.scalar(
            select(StudyPlanItem).where(
                StudyPlanItem.student_id == student.id,
                StudyPlanItem.course_id == course.id,
            )
        )
        if plan_item is None:
            plan_item = StudyPlanItem(
                student_id=student.id,
                course_id=course.id,
                semester_id=semester.id,
            )
            db.add(plan_item)
            db.flush()
            plan_items_created += 1

        if score is not None and plan_item.grade is None:
            grader_id = users_by_email[teacher_email].id if teacher_email else None
            db.add(
                Grade(
                    study_plan_item_id=plan_item.id,
                    score=score,
                    graded_by_id=grader_id,
                    comment=comment,
                )
            )
            grades_created += 1

    db.commit()
    return {
        "courses_created": courses_created,
        "total_courses": total_courses,
        "teachers_created": teachers_created,
        "students_created": students_created,
        "assignments_created": assignments_created,
        "plan_items_created": plan_items_created,
        "grades_created": grades_created,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Наполнение локальной БД демо-данными (дисциплины, преподаватели, студенты, оценки)."
    )
    parser.add_argument(
        "--password",
        default=os.getenv("DEMO_USERS_PASSWORD", ""),
        help="Пароль для создаваемых демонстрационных аккаунтов (не менее 8 символов).",
    )
    args = parser.parse_args()

    if len(args.password) < 8:
        print(
            "Ошибка: укажите пароль длиной не менее 8 символов через --password "
            "или переменную окружения DEMO_USERS_PASSWORD.",
            file=sys.stderr,
        )
        return 1

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        stats = populate_demo_data(db, demo_password=args.password)

    print("Демонстрационные данные успешно загружены:")
    print(f"  Дисциплин добавлено: {stats['courses_created']} (всего: {stats['total_courses']})")
    print(f"  Преподавателей создано: {stats['teachers_created']}")
    print(f"  Студентов создано: {stats['students_created']}")
    print(f"  Закреплений создано: {stats['assignments_created']}")
    print(f"  Записей учебных планов создано: {stats['plan_items_created']}")
    print(f"  Оценок выставлено: {stats['grades_created']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
