"""ORM-модели базы данных PostgreSQL."""

from app.models.models import (
    Course,
    Grade,
    Role,
    Semester,
    StudyPlanItem,
    TeacherStudent,
    User,
)

__all__ = [
    "Role",
    "User",
    "TeacherStudent",
    "Semester",
    "Course",
    "StudyPlanItem",
    "Grade",
]
