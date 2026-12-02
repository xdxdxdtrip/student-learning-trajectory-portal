"""Pydantic v2 схемы для валидации запросов и сериализации ответов API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

RoleCode = Literal["student", "teacher", "admin"]
PlanItemStatus = Literal["planned", "passed", "debt"]


class MessageResponse(BaseModel):
    """Стандартный ответ с текстовым сообщением."""

    detail: str


class RegisterRequest(BaseModel):
    """Данные формы регистрации студента."""

    full_name: str = Field(..., min_length=2, max_length=150, examples=["Артур Душманов"])
    email: EmailStr = Field(..., examples=["artur.dushmanov@university.edu"])
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Введите имя и фамилию (не менее 2 символов).")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @model_validator(mode="after")
    def validate_passwords_match(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Пароль и повтор пароля не совпадают.")
        return self


class LoginRequest(BaseModel):
    """Данные формы входа."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserResponse(BaseModel):
    """Публичная информация о пользователе."""

    id: int
    full_name: str
    email: str
    role: RoleCode
    role_name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserWithSummaryResponse(UserResponse):
    """Карточка пользователя с краткой академической сводкой (для преподавателя и администратора)."""

    courses_count: int = 0
    planned_credits: int = 0
    earned_credits: int = 0
    average_score: float | None = None
    debts_count: int = 0


class TokenResponse(BaseModel):
    """Ответ успешной авторизации с JWT-токеном."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class RoleUpdateRequest(BaseModel):
    """Запрос на изменение роли пользователя администратором."""

    role_code: RoleCode


class SemesterResponse(BaseModel):
    """Данные учебного семестра."""

    id: int
    number: int
    title: str
    academic_year: str

    model_config = ConfigDict(from_attributes=True)


class CourseCreateRequest(BaseModel):
    """Запрос на добавление новой дисциплины в каталог."""

    code: str = Field(..., min_length=2, max_length=32, examples=["CS-501"])
    title: str = Field(..., min_length=3, max_length=200, examples=["Архитектура программных систем"])
    category: str = Field(
        ...,
        min_length=2,
        max_length=100,
        examples=["Программная инженерия"],
    )
    credits: int = Field(..., ge=1, le=15, examples=[5])
    description: str = Field(default="", max_length=1000)

    @field_validator("code", "title", "category", "description")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class CourseResponse(BaseModel):
    """Дисциплина из каталога."""

    id: int
    code: str
    title: str
    category: str
    credits: int
    description: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DemoSeedResponse(BaseModel):
    """Результат загрузки демонстрационного каталога дисциплин."""

    detail: str
    created_count: int
    total_courses: int


class StudyPlanAddRequest(BaseModel):
    """Запрос на добавление дисциплины в учебный план студента."""

    course_id: int = Field(..., ge=1)
    semester_id: int = Field(..., ge=1)


class GradeUpsertRequest(BaseModel):
    """Запрос на выставление или изменение оценки."""

    score: int = Field(..., ge=0, le=100)
    comment: str = Field(default="", max_length=500)

    @field_validator("comment")
    @classmethod
    def strip_comment(cls, value: str) -> str:
        return value.strip()


class GradeResponse(BaseModel):
    """Информация о выставленной оценке."""

    id: int
    score: int
    comment: str
    graded_by_name: str | None = None
    updated_at: datetime


class StudyPlanItemResponse(BaseModel):
    """Элемент индивидуального учебного плана студента."""

    id: int
    student_id: int
    course: CourseResponse
    semester: SemesterResponse
    grade: GradeResponse | None = None
    status: PlanItemStatus
    can_delete: bool
    created_at: datetime


class SemesterStats(BaseModel):
    """Статистика успеваемости в разрезе одного семестра (для графика)."""

    semester_number: int
    semester_title: str
    courses_count: int
    planned_credits: int
    earned_credits: int
    average_score: float | None = None


class CategoryStats(BaseModel):
    """Средний балл студента по категории дисциплин."""

    category: str
    graded_count: int
    average_score: float


class AnalyticsResponse(BaseModel):
    """Сводная аналитика успеваемости и кредитов студента."""

    student_id: int
    student_name: str
    passing_score_rule: int
    total_courses: int
    graded_courses: int
    passed_courses: int
    planned_credits: int
    earned_credits: int
    average_score: float | None = None
    debts_count: int
    debts: list[StudyPlanItemResponse]
    by_semester: list[SemesterStats]
    by_category: list[CategoryStats]
    grade_points: list[dict]


class RecommendationItem(BaseModel):
    """Отдельная рекомендация дисциплины."""

    type: Literal["close_debt", "strong_category", "expand_profile"]
    priority: Literal["high", "medium"]
    course: CourseResponse
    semester_title: str | None = None
    current_score: int | None = None
    reason: str


class RecommendationsResponse(BaseModel):
    """Ответ модуля рекомендаций (на основе явных правил)."""

    student_id: int
    algorithm_note: str
    has_debts: bool
    summary: str
    recommendations: list[RecommendationItem]


class TeacherAssignmentCreateRequest(BaseModel):
    """Запрос на закрепление студента за преподавателем."""

    teacher_id: int = Field(..., ge=1)
    student_id: int = Field(..., ge=1)


class TeacherAssignmentResponse(BaseModel):
    """Запись закрепления студента за преподавателем."""

    id: int
    teacher_id: int
    teacher_name: str
    teacher_email: str
    student_id: int
    student_name: str
    student_email: str
    assigned_at: datetime
