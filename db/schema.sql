-- =============================================================================
-- Схема базы данных PostgreSQL
-- Проект: «Система управления индивидуальной учебной траекторией студента»
-- =============================================================================

-- 1. Роли пользователей
CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    code VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(64) NOT NULL,
    description VARCHAR(255) NOT NULL DEFAULT ''
);

-- 2. Пользователи системы
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role_id ON users(role_id);

-- 3. Закрепление студентов за преподавателями (разграничение доступа преподавателей)
CREATE TABLE IF NOT EXISTS teacher_students (
    id SERIAL PRIMARY KEY,
    teacher_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    student_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_teacher_student UNIQUE (teacher_id, student_id),
    CONSTRAINT ck_teacher_not_same_student CHECK (teacher_id <> student_id)
);

-- 4. Семестры обучения
CREATE TABLE IF NOT EXISTS semesters (
    id SERIAL PRIMARY KEY,
    number INTEGER NOT NULL UNIQUE CHECK (number >= 1 AND number <= 12),
    title VARCHAR(64) NOT NULL,
    academic_year VARCHAR(32) NOT NULL DEFAULT ''
);

-- 5. Каталог учебных дисциплин
CREATE TABLE IF NOT EXISTS courses (
    id SERIAL PRIMARY KEY,
    code VARCHAR(32) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    credits INTEGER NOT NULL CHECK (credits >= 1 AND credits <= 15),
    description TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_courses_title ON courses(title);
CREATE INDEX IF NOT EXISTS idx_courses_category ON courses(category);

-- 6. Индивидуальный учебный план (выбранные студентом дисциплины)
CREATE TABLE IF NOT EXISTS study_plan_items (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
    semester_id INTEGER NOT NULL REFERENCES semesters(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_student_course UNIQUE (student_id, course_id)
);

CREATE INDEX IF NOT EXISTS idx_study_plan_student ON study_plan_items(student_id);
CREATE INDEX IF NOT EXISTS idx_study_plan_semester ON study_plan_items(semester_id);

-- 7. Оценки по выбранным дисциплинам (связь 1:1 с study_plan_items)
CREATE TABLE IF NOT EXISTS grades (
    id SERIAL PRIMARY KEY,
    study_plan_item_id INTEGER NOT NULL UNIQUE REFERENCES study_plan_items(id) ON DELETE CASCADE,
    score INTEGER NOT NULL CHECK (score >= 0 AND score <= 100),
    graded_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    comment VARCHAR(500) NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Базовые справочные записи ролей
INSERT INTO roles (code, name, description) VALUES
    ('student', 'Студент', 'Формирует индивидуальный учебный план и отслеживает успеваемость'),
    ('teacher', 'Преподаватель', 'Просматривает планы закреплённых студентов и выставляет оценки'),
    ('admin', 'Администратор', 'Управляет пользователями, ролями, закреплениями и каталогом дисциплин')
ON CONFLICT (code) DO NOTHING;

-- Базовые справочные записи семестров (1-8)
INSERT INTO semesters (number, title, academic_year) VALUES
    (1, '1 семестр', '1 курс, осенний'),
    (2, '2 семестр', '1 курс, весенний'),
    (3, '3 семестр', '2 курс, осенний'),
    (4, '4 семестр', '2 курс, весенний'),
    (5, '5 семестр', '3 курс, осенний'),
    (6, '6 семестр', '3 курс, весенний'),
    (7, '7 семестр', '4 курс, осенний'),
    (8, '8 семестр', '4 курс, весенний')
ON CONFLICT (number) DO NOTHING;
