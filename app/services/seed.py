"""Инициализация базовых справочников (роли, семестры), администратора и демо-каталога."""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.models import Course, Role, Semester, User

logger = logging.getLogger(__name__)

BASE_ROLES = [
    (
        "student",
        "Студент",
        "Формирует индивидуальный учебный план и отслеживает свою успеваемость",
    ),
    (
        "teacher",
        "Преподаватель",
        "Просматривает учебные планы закреплённых студентов и выставляет оценки",
    ),
    (
        "admin",
        "Администратор",
        "Управляет пользователями, ролями, закреплениями и каталогом дисциплин",
    ),
]

BASE_SEMESTERS = [
    (1, "1 семестр", "1 курс, осенний"),
    (2, "2 семестр", "1 курс, весенний"),
    (3, "3 семестр", "2 курс, осенний"),
    (4, "4 семестр", "2 курс, весенний"),
    (5, "5 семестр", "3 курс, осенний"),
    (6, "6 семестр", "3 курс, весенний"),
    (7, "7 семестр", "4 курс, осенний"),
    (8, "8 семестр", "4 курс, весенний"),
]

DEMO_COURSES = [
    {
        "code": "SE-501",
        "title": "Технология разработки программного обеспечения",
        "category": "Программная инженерия",
        "credits": 5,
        "description": "Жизненный цикл ПО, методологии Agile/Scrum, проектирование, тестирование и CI/CD.",
    },
    {
        "code": "SE-502",
        "title": "Архитектура корпоративных программных систем",
        "category": "Программная инженерия",
        "credits": 5,
        "description": "Архитектурные стили, микросервисы, шаблоны проектирования и масштабирование.",
    },
    {
        "code": "SE-503",
        "title": "Обеспечение качества и автоматизация тестирования",
        "category": "Программная инженерия",
        "credits": 4,
        "description": "Модульное, интеграционное и нагрузочное тестирование, пирамида тестов.",
    },
    {
        "code": "DB-501",
        "title": "Современные системы управления базами данных",
        "category": "Данные и базы данных",
        "credits": 5,
        "description": "Проектирование реляционных БД, индексы, транзакции и оптимизация запросов PostgreSQL.",
    },
    {
        "code": "DB-502",
        "title": "Хранилища данных и аналитическая обработка",
        "category": "Данные и базы данных",
        "credits": 4,
        "description": "OLAP-системы, ETL-конвейеры, витрины данных и моделирование измерений.",
    },
    {
        "code": "AI-501",
        "title": "Методы анализа данных и прикладная статистика",
        "category": "Интеллектуальные системы",
        "credits": 5,
        "description": "Описательная статистика, проверка гипотез, регрессия и визуализация данных.",
    },
    {
        "code": "AI-502",
        "title": "Введение в машинное обучение",
        "category": "Интеллектуальные системы",
        "credits": 5,
        "description": "Обучение с учителем и без учителя, оценка качества моделей, выбор признаков.",
    },
    {
        "code": "CL-501",
        "title": "Контейнеризация и облачная инфраструктура",
        "category": "Инфраструктура и DevOps",
        "credits": 4,
        "description": "Docker, Docker Compose, оркестрация сервисов, мониторинг и автоматизация доставки.",
    },
    {
        "code": "CL-502",
        "title": "Информационная безопасность веб-приложений",
        "category": "Инфраструктура и DevOps",
        "credits": 4,
        "description": "Модели угроз OWASP, аутентификация, авторизация, защита API и управление секретами.",
    },
    {
        "code": "UX-501",
        "title": "Проектирование пользовательских интерфейсов (UX/UI)",
        "category": "Веб-разработка",
        "credits": 3,
        "description": "Информационная архитектура, доступность, адаптивная вёрстка и юзабилити-тестирование.",
    },
    {
        "code": "WB-502",
        "title": "Разработка высоконагруженных REST API",
        "category": "Веб-разработка",
        "credits": 5,
        "description": "Проектирование контрактов OpenAPI, асинхронная обработка запросов, кеширование.",
    },
    {
        "code": "PM-501",
        "title": "Управление ИТ-проектами и продуктовая аналитика",
        "category": "Управление проектами",
        "credits": 3,
        "description": "Планирование бэклога, приоритизация MoSCoW, оценка рисков и метрики продукта.",
    },
]


def ensure_base_reference_data(db: Session) -> None:
    """Создаёт базовые роли и семестры, если их ещё нет в базе данных."""
    existing_roles = {r.code for r in db.scalars(select(Role)).all()}
    for code, name, description in BASE_ROLES:
        if code not in existing_roles:
            db.add(Role(code=code, name=name, description=description))

    existing_semesters = {s.number for s in db.scalars(select(Semester)).all()}
    for number, title, academic_year in BASE_SEMESTERS:
        if number not in existing_semesters:
            db.add(Semester(number=number, title=title, academic_year=academic_year))

    db.commit()


def ensure_initial_admin(db: Session) -> None:
    """Создаёт начального администратора из переменных окружения, если в системе нет ни одного."""
    settings = get_settings()
    if not settings.initial_admin_email or not settings.initial_admin_password:
        return

    admin_role = db.scalar(select(Role).where(Role.code == "admin"))
    if admin_role is None:
        return

    existing_admin = db.scalar(select(User).where(User.role_id == admin_role.id))
    if existing_admin is not None:
        return

    normalized_email = settings.initial_admin_email.strip().lower()
    existing_email_user = db.scalar(select(User).where(User.email == normalized_email))
    if existing_email_user is not None:
        return

    if len(settings.initial_admin_password) < 8:
        logger.warning("INITIAL_ADMIN_PASSWORD короче 8 символов — начальный администратор не создан.")
        return

    admin_user = User(
        full_name=settings.initial_admin_full_name.strip() or "Системный Администратор",
        email=normalized_email,
        password_hash=hash_password(settings.initial_admin_password),
        role_id=admin_role.id,
    )
    db.add(admin_user)
    db.commit()
    logger.info("Создан начальный администратор: %s", normalized_email)


def seed_demo_courses(db: Session) -> tuple[int, int]:
    """Добавляет демонстрационный набор дисциплин, пропуская уже существующие по коду."""
    existing_codes = {c.code for c in db.scalars(select(Course)).all()}
    created = 0
    for item in DEMO_COURSES:
        if item["code"] not in existing_codes:
            db.add(Course(**item))
            created += 1
    db.commit()
    total = len(db.scalars(select(Course)).all())
    return created, total
