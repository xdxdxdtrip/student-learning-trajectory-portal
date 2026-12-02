"""Описание реляционных таблиц базы данных (SQLAlchemy 2.0)."""

from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    """Возвращает текущее время в UTC."""
    return datetime.now(UTC)


class Role(Base):
    """Справочник ролей пользователей (student, teacher, admin)."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    users: Mapped[list["User"]] = relationship("User", back_populates="role")


class User(Base):
    """Пользователь системы (студент, преподаватель или администратор)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    role: Mapped["Role"] = relationship("Role", back_populates="users", lazy="joined")
    study_plan_items: Mapped[list["StudyPlanItem"]] = relationship(
        "StudyPlanItem",
        back_populates="student",
        cascade="all, delete-orphan",
    )


class TeacherStudent(Base):
    """Закрепление студентов за преподавателями для разграничения доступа."""

    __tablename__ = "teacher_students"
    __table_args__ = (
        UniqueConstraint("teacher_id", "student_id", name="uq_teacher_student"),
        CheckConstraint("teacher_id <> student_id", name="ck_teacher_not_same_student"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    teacher_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    teacher: Mapped["User"] = relationship("User", foreign_keys=[teacher_id], lazy="joined")
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id], lazy="joined")


class Semester(Base):
    """Учебный семестр."""

    __tablename__ = "semesters"
    __table_args__ = (CheckConstraint("number >= 1 AND number <= 12", name="ck_semester_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(64), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(32), nullable=False, default="")

    study_plan_items: Mapped[list["StudyPlanItem"]] = relationship(
        "StudyPlanItem",
        back_populates="semester",
    )


class Course(Base):
    """Учебная дисциплина в каталоге."""

    __tablename__ = "courses"
    __table_args__ = (CheckConstraint("credits >= 1 AND credits <= 15", name="ck_course_credits"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    study_plan_items: Mapped[list["StudyPlanItem"]] = relationship(
        "StudyPlanItem",
        back_populates="course",
    )


class StudyPlanItem(Base):
    """Запись индивидуального учебного плана (выбранная студентом дисциплина в семестре)."""

    __tablename__ = "study_plan_items"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_student_course"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("courses.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    semester_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("semesters.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    student: Mapped["User"] = relationship("User", back_populates="study_plan_items")
    course: Mapped["Course"] = relationship(
        "Course",
        back_populates="study_plan_items",
        lazy="joined",
    )
    semester: Mapped["Semester"] = relationship(
        "Semester",
        back_populates="study_plan_items",
        lazy="joined",
    )
    grade: Mapped["Grade | None"] = relationship(
        "Grade",
        back_populates="study_plan_item",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="joined",
    )


class Grade(Base):
    """Оценка по дисциплине из учебного плана (связь 1:1 с StudyPlanItem)."""

    __tablename__ = "grades"
    __table_args__ = (CheckConstraint("score >= 0 AND score <= 100", name="ck_grade_score"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    study_plan_item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("study_plan_items.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    graded_by_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    comment: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    study_plan_item: Mapped["StudyPlanItem"] = relationship(
        "StudyPlanItem",
        back_populates="grade",
    )
    graded_by: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[graded_by_id],
        lazy="joined",
    )
