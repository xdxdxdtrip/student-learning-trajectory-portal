# Этап 3. Проектирование системы и базы данных

## 1. Архитектурное решение

Система построена по классической **трёхуровневой клиент-серверной архитектуре** с чётким разделением ответственности:

1. **Уровень представления (Frontend):** одностраничный адаптивный веб-интерфейс на чистых `HTML5`, `CSS3` и `JavaScript (ES6+)`, отдаваемый сервером FastAPI как статические файлы (`/` и `/static/*`). Взаимодействие с сервером идёт исключительно через REST API по JSON.
2. **Уровень приложений и бизнес-логики (Backend — FastAPI):**
   - `app/api/routes/` — тонкий слой HTTP-маршрутов, валидация входных данных через Pydantic v2 и проверка прав доступа (RBAC) через зависимости (`app/api/deps.py`);
   - `app/services/` — изолированный слой бизнес-логики (расчёт кредитов, среднего балла, статусов, задолженностей и rule-based рекомендаций);
   - `app/core/` — конфигурация из переменных окружения, подключение к PostgreSQL, утилиты `bcrypt`/`PyJWT` и глобальные обработчики ошибок на русском языке.
3. **Уровень хранения данных (Database — PostgreSQL 16):** реляционная СУБД со строгими внешними ключами, ограничениями целостности (`UNIQUE`, `CHECK`) и постоянным томом Docker (`postgres_data`).

### Обоснование выбора механизма авторизации (JWT)
Для авторизации выбран **JWT (JSON Web Token, алгоритм HS256)** в заголовке `Authorization: Bearer <token>`:
- **Stateless-природа:** удобно работает как для веб-интерфейса, так и для внешних клиентов (Postman, Swagger UI `/docs`, мобильные приложения).
- **Актуальность прав доступа:** несмотря на наличие поля `role` в payload токена, сервер на каждом защищённом запросе загружает актуальную запись пользователя и его текущую роль из PostgreSQL. Благодаря этому изменение роли администратором вступает в силу немедленно, без ожидания истечения токена.
- **Ограниченный срок жизни (`exp`):** по умолчанию токен действует 120 минут (настраивается через `ACCESS_TOKEN_EXPIRE_MINUTES`).

### Модель разграничения доступа преподавателей к студентам
В системе реализована **явная таблица закреплений `teacher_students` (`teacher_id`, `student_id`)**:
- администратор в панели управления закрепляет конкретных студентов за преподавателем;
- преподаватель видит в списке и может оценивать **только закреплённых за ним студентов**;
- при попытке открыть учебный план или выставить оценку незакреплённому студенту сервер возвращает `HTTP 403 Forbidden`.

> **Пояснение для учебного прототипа:** в реальной информационной системе крупного вуза доступ преподавателя обычно определяется более сложной цепочкой сущностей «Преподаватель → Назначенный поток/дисциплина в семестре → Академическая группа → Студент». В данном учебном прототипе выбрана упрощённая, но строгая модель прямого закрепления `teacher_students`, которая гарантирует реальное разграничение доступа на уровне сервера и БД, оставаясь понятной для демонстрации на защите.

---

## 2. Проектирование базы данных PostgreSQL

Реляционная схема включает **7 таблиц** (полный SQL-скрипт находится в файле [`db/schema.sql`](../db/schema.sql)).

### Почему `study_plan_items` и `grades` разделены, а не объединены в одну таблицу?
- Запись в `study_plan_items` создаёт **студент**, когда выбирает дисциплину и семестр.
- Запись в `grades` (связь `1:1` через `UNIQUE(study_plan_item_id)`) создаёт **преподаватель или администратор** при выставлении оценки.
- Такое разделение обеспечивает:
  1. чёткое разграничение ответственности между планированием и оцениванием;
  2. хранение метаданных оценивания (`graded_by_id`, `comment`, `updated_at`) без лишних `NULL`-полей у неоценённых дисциплин;
  3. наглядную проверку правила «нельзя удалить дисциплину из плана, если в `grades` уже есть связанная запись».

### Подробное описание таблиц

#### 1. `roles` — Справочник ролей
| Поле | Тип PostgreSQL | Ключи и ограничения | Назначение |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Идентификатор роли |
| `code` | `VARCHAR(32)` | `NOT NULL`, `UNIQUE` | Системный код (`student`, `teacher`, `admin`) |
| `name` | `VARCHAR(64)` | `NOT NULL` | Отображаемое название на русском |
| `description` | `VARCHAR(255)` | `NOT NULL`, `DEFAULT ''` | Краткое описание прав |

#### 2. `users` — Пользователи системы
| Поле | Тип PostgreSQL | Ключи и ограничения | Назначение |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Идентификатор пользователя |
| `full_name` | `VARCHAR(150)` | `NOT NULL` | Имя и фамилия |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE`, индекс | Уникальный адрес электронной почты |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Хеш пароля (`bcrypt`) |
| `role_id` | `INTEGER` | `NOT NULL`, `FK -> roles(id)` (`ON DELETE RESTRICT`) | Текущая роль пользователя |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Дата и время регистрации |

#### 3. `teacher_students` — Закрепление студентов за преподавателями
| Поле | Тип PostgreSQL | Ключи и ограничения | Назначение |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Идентификатор закрепления |
| `teacher_id` | `INTEGER` | `NOT NULL`, `FK -> users(id)` (`ON DELETE CASCADE`) | Преподаватель |
| `student_id` | `INTEGER` | `NOT NULL`, `FK -> users(id)` (`ON DELETE CASCADE`) | Студент |
| `assigned_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Дата закрепления |
| *Ограничения* | — | `UNIQUE(teacher_id, student_id)`, `CHECK(teacher_id <> student_id)` | Защита от дублей и самозакрепления |

#### 4. `semesters` — Справочник семестров
| Поле | Тип PostgreSQL | Ключи и ограничения | Назначение |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Идентификатор семестра |
| `number` | `INTEGER` | `NOT NULL`, `UNIQUE`, `CHECK(number BETWEEN 1 AND 12)` | Порядковый номер семестра |
| `title` | `VARCHAR(64)` | `NOT NULL` | Название (`1 семестр`, `2 семестр`, ...) |
| `academic_year` | `VARCHAR(32)` | `NOT NULL`, `DEFAULT ''` | Пояснение (`1 курс, осенний`) |

#### 5. `courses` — Каталог учебных дисциплин
| Поле | Тип PostgreSQL | Ключи и ограничения | Назначение |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Идентификатор дисциплины |
| `code` | `VARCHAR(32)` | `NOT NULL`, `UNIQUE` | Код дисциплины (например, `SE-501`) |
| `title` | `VARCHAR(200)` | `NOT NULL`, индекс | Название дисциплины |
| `category` | `VARCHAR(100)` | `NOT NULL`, индекс | Тематическая категория |
| `credits` | `INTEGER` | `NOT NULL`, `CHECK(credits BETWEEN 1 AND 15)` | Трудоёмкость в кредитах |
| `description` | `TEXT` | `NOT NULL`, `DEFAULT ''` | Краткое описание курса |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Дата добавления в каталог |

#### 6. `study_plan_items` — Индивидуальный учебный план
| Поле | Тип PostgreSQL | Ключи и ограничения | Назначение |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Идентификатор записи плана |
| `student_id` | `INTEGER` | `NOT NULL`, `FK -> users(id)` (`ON DELETE CASCADE`) | Студент-владелец плана |
| `course_id` | `INTEGER` | `NOT NULL`, `FK -> courses(id)` (`ON DELETE RESTRICT`) | Выбранная дисциплина |
| `semester_id` | `INTEGER` | `NOT NULL`, `FK -> semesters(id)` (`ON DELETE RESTRICT`) | Выбранный семестр |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Дата добавления |
| *Ограничение* | — | `UNIQUE(student_id, course_id)` | Запрет повторного выбора одной дисциплины |

#### 7. `grades` — Оценки по дисциплинам учебного плана
| Поле | Тип PostgreSQL | Ключи и ограничения | Назначение |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Идентификатор оценки |
| `study_plan_item_id` | `INTEGER` | `NOT NULL`, `UNIQUE`, `FK -> study_plan_items(id)` (`ON DELETE CASCADE`) | Связь 1:1 с записью учебного плана |
| `score` | `INTEGER` | `NOT NULL`, `CHECK(score BETWEEN 0 AND 100)` | Оценка от 0 до 100 баллов |
| `graded_by_id` | `INTEGER` | `NULL`, `FK -> users(id)` (`ON DELETE SET NULL`) | Кто выставил/изменил оценку |
| `comment` | `VARCHAR(500)` | `NOT NULL`, `DEFAULT ''` | Комментарий преподавателя |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Время последнего обновления |

---

## 3. UML- и ER-диаграммы (в формате Mermaid)

Все диаграммы ниже можно открыть в VS Code (с расширением *Markdown Preview Mermaid Support*), на GitHub или экспортировать в PNG/SVG через [mermaid.live](https://mermaid.live).

### 3.1. ER-диаграмма базы данных

```mermaid
erDiagram
    ROLES ||--o{ USERS : "назначается"
    USERS ||--o{ STUDY_PLAN_ITEMS : "формирует (студент)"
    COURSES ||--o{ STUDY_PLAN_ITEMS : "включается в план"
    SEMESTERS ||--o{ STUDY_PLAN_ITEMS : "планируется на"
    STUDY_PLAN_ITEMS ||--o| GRADES : "имеет оценку 0..1"
    USERS ||--o{ GRADES : "выставляет (graded_by)"
    USERS ||--o{ TEACHER_STUDENTS : "преподаватель (teacher_id)"
    USERS ||--o{ TEACHER_STUDENTS : "студент (student_id)"

    ROLES {
        int id PK
        varchar code UK
        varchar name
        varchar description
    }

    USERS {
        int id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        int role_id FK
        timestamptz created_at
    }

    TEACHER_STUDENTS {
        int id PK
        int teacher_id FK
        int student_id FK
        timestamptz assigned_at
    }

    SEMESTERS {
        int id PK
        int number UK
        varchar title
        varchar academic_year
    }

    COURSES {
        int id PK
        varchar code UK
        varchar title
        varchar category
        int credits
        text description
        timestamptz created_at
    }

    STUDY_PLAN_ITEMS {
        int id PK
        int student_id FK
        int course_id FK
        int semester_id FK
        timestamptz created_at
    }

    GRADES {
        int id PK
        int study_plan_item_id FK, UK
        int score
        int graded_by_id FK
        varchar comment
        timestamptz updated_at
    }
```

### 3.2. Use Case-диаграмма (Диаграмма прецедентов)

```mermaid
flowchart LR
    Guest(["Гость"])
    Student(["Студент"])
    Teacher(["Преподаватель"])
    Admin(["Администратор"])

    subgraph System["Система управления индивидуальной учебной траекторией"]
        UC1["Регистрация (роль Студент)"]
        UC2["Вход в систему (JWT) и выход"]
        UC3["Просмотр и поиск в каталоге дисциплин"]
        UC4["Добавление дисциплины в план на семестр"]
        UC5["Удаление неоценённой дисциплины из плана"]
        UC6["Просмотр кредитов, среднего балла, долгов и графика"]
        UC7["Получение рекомендаций дисциплин"]
        UC8["Просмотр закреплённых студентов и их планов"]
        UC9["Выставление и изменение оценок (0-100)"]
        UC10["Управление пользователями и ролями"]
        UC11["Закрепление студентов за преподавателями"]
        UC12["Добавление дисциплин и загрузка демо-набора"]
    end

    Guest --> UC1
    Guest --> UC2

    Student --> UC2
    Student --> UC3
    Student --> UC4
    Student --> UC5
    Student --> UC6
    Student --> UC7

    Teacher --> UC2
    Teacher --> UC3
    Teacher --> UC8
    Teacher --> UC9

    Admin --> UC2
    Admin --> UC3
    Admin --> UC9
    Admin --> UC10
    Admin --> UC11
    Admin --> UC12
```

### 3.3. Activity-диаграмма (Сценарий формирования плана, оценивания и рекомендаций)

```mermaid
flowchart TD
    Start(["Начало"]) --> Auth["Студент регистрируется и входит в портал"]
    Auth --> Search["Поиск дисциплины в каталоге"]
    Search --> Select["Выбор дисциплины и семестра"]
    Select --> DupCheck{"Дисциплина уже есть в плане?"}
    DupCheck -- "Да" --> DupErr["Показать ошибку: повторное добавление запрещено"]
    DupErr --> Search
    DupCheck -- "Нет" --> SavePlan["Сохранить запись в study_plan_items"]
    SavePlan --> WaitGrade["Статус: Запланировано (можно удалить)"]
    WaitGrade --> TeacherAction["Закреплённый преподаватель или админ выставляет оценку (0-100)"]
    TeacherAction --> LockDel["Запись блокируется от удаления студентом"]
    LockDel --> Threshold{"Оценка >= 50?"}
    Threshold -- "Да" --> Passed["Статус: Зачтено; кредиты добавлены в Полученные"]
    Threshold -- "Нет" --> Debt["Статус: Академическая задолженность; кредиты не засчитаны"]
    Passed --> RecCalc["Пересчёт среднего балла, графика и рекомендаций"]
    Debt --> RecDebt["Модуль рекомендаций выводит долг с высоким приоритетом"]
    RecCalc --> End(["Конец"])
    RecDebt --> End
```

### 3.4. Class-диаграмма (Доменная модель и сервисы)

```mermaid
classDiagram
    class Role {
        +int id
        +str code
        +str name
        +str description
    }

    class User {
        +int id
        +str full_name
        +str email
        +str password_hash
        +int role_id
        +datetime created_at
    }

    class TeacherStudent {
        +int id
        +int teacher_id
        +int student_id
        +datetime assigned_at
    }

    class Semester {
        +int id
        +int number
        +str title
        +str academic_year
    }

    class Course {
        +int id
        +str code
        +str title
        +str category
        +int credits
        +str description
    }

    class StudyPlanItem {
        +int id
        +int student_id
        +int course_id
        +int semester_id
        +datetime created_at
    }

    class Grade {
        +int id
        +int study_plan_item_id
        +int score
        +int graded_by_id
        +str comment
        +datetime updated_at
    }

    class AnalyticsService {
        +is_passing_score(score) bool
        +is_academic_debt(score) bool
        +calculate_credits(items) tuple
        +calculate_average_score(scores) float
        +build_student_analytics(student, items) AnalyticsResponse
    }

    class RecommendationService {
        +generate_recommendations(student_id, items, courses) RecommendationsResponse
    }

    Role "1" --> "*" User
    User "1" --> "*" StudyPlanItem
    Course "1" --> "*" StudyPlanItem
    Semester "1" --> "*" StudyPlanItem
    StudyPlanItem "1" --> "0..1" Grade
    User "1" --> "*" TeacherStudent : teacher
    User "1" --> "*" TeacherStudent : student
    AnalyticsService ..> StudyPlanItem : анализирует
    RecommendationService ..> StudyPlanItem : анализирует
    RecommendationService ..> Course : подбирает
```

### 3.5. Component-диаграмма (Компоненты приложения)

```mermaid
flowchart TB
    subgraph Client["Браузер пользователя (Desktop / Mobile)"]
        UI["HTML5 + CSS3 + Vanilla JS SPA"]
        Chart["SVG-компонент графика успеваемости (chart.js)"]
        ApiJs["HTTP-клиент API с JWT (api.js)"]
        UI --> Chart
        UI --> ApiJs
    end

    subgraph Backend["Контейнер web (Python 3.12 + FastAPI + Uvicorn)"]
        Routers["API-маршруты: auth, courses, study_plan, grades, analytics, users"]
        AuthDeps["Зависимости JWT и RBAC (deps.py)"]
        Services["Сервисы: analytics.py, recommendations.py, seed.py"]
        ORM["SQLAlchemy 2.0 ORM (models.py)"]
        Static["Статические файлы (/static)"]

        Routers --> AuthDeps
        Routers --> Services
        AuthDeps --> ORM
        Services --> ORM
    end

    subgraph DB["Контейнер db (PostgreSQL 16)"]
        PG[("База данных trajectory_db")]
        Vol[("Docker Volume: postgres_data")]
        PG --- Vol
    end

    ApiJs -- "REST JSON / HTTPS(HTTP)" --> Routers
    UI -- "GET / и /static/*" --> Static
    ORM -- "TCP 5432 (psycopg2)" --> PG
```

### 3.6. Deployment-диаграмма (Развёртывание в Docker)

```mermaid
flowchart LR
    subgraph Host["Рабочая станция разработчика (macOS / Linux / Windows) + Docker Desktop"]
        Browser["Браузер / Postman\nhttp://localhost:8000"]

        subgraph DockerNet["Внутренняя сеть Docker Compose"]
            WebC["Контейнер trajectory_web\nОбраз: python:3.12-slim\nUvicorn :8000"]
            DbC["Контейнер trajectory_postgres\nОбраз: postgres:16-alpine\nPostgreSQL :5432"]
        end

        Volume[("Локальный Docker Volume\npostgres_data")]
    end

    subgraph GitHub["GitHub Cloud"]
        Repo["Репозиторий Git"]
        Actions["GitHub Actions Runner\nruff + pytest + postgres:16-alpine"]
        Repo --> Actions
    end

    Browser -- "порт 8000:8000" --> WebC
    WebC -- "db:5432" --> DbC
    DbC --- Volume
```
