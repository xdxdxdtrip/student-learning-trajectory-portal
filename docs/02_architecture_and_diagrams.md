# 3-кезең. Жүйені және деректер қорын жобалау

## 1. Архитектуралық шешім

Жүйе жауапкершілігі нақты бөлінген **үш деңгейлі клиент-серверлік архитектура** бойынша жобаланды:

1. **Көрсету деңгейі (Frontend):** таза `HTML5`, `CSS3` және `JavaScript (ES6+)` негізіндегі адаптивті веб-интерфейс. Серверлік FastAPI қосымшасы оны статикалық файлдар ретінде (`/` және `/static/*`) таратады, ал барлық деректер алмасуы JSON форматындағы REST API арқылы орындалады.
2. **Қолданбалы логика деңгейі (Backend — FastAPI):**
   - `app/api/routes/` — HTTP-маршруттар, Pydantic v2 валидациясы және `app/api/deps.py` арқылы рөлдік қолжетімділікті (RBAC) тексеру;
   - `app/services/` — оқшауланған бизнес-логика қабаты (кредиттерді, орташа балды, статустарды, академиялық қарыздарды және ережелік ұсыныстарды есептеу);
   - `app/core/` — `.env` баптаулары, PostgreSQL қосылымы, `bcrypt`/`PyJWT` қауіпсіздік утилиталары және қателерді бірыңғай өңдеу.
3. **Деректерді сақтау деңгейі (Database — PostgreSQL 16):** сыртқы кілттері, бірегейлік (`UNIQUE`) және мән ауқымы (`CHECK`) шектеулері бар реляциялық деректер қоры. Деректер Docker `postgres_data` тұрақты томында сақталады.

### Авторизация механизмін таңдау негіздемесі (JWT)
Авторизация үшін `Authorization: Bearer <token>` тақырыбымен берілетін **JWT (JSON Web Token, HS256 алгоритмі)** таңдалды:
- **Stateless тәсіл:** веб-браузермен де, Postman және Swagger UI (`/docs`) сияқты сыртқы клиенттермен де ыңғайлы үйлеседі.
- **Рөлдің өзектілігін сақтау:** әрбір қорғалған сұрауда сервер JWT-дан пайдаланушының `sub` идентификаторын алып, оның ағымдағы рөлін PostgreSQL базасынан қайта оқиды. Осының арқасында әкімші рөлді өзгерткен сәтте жаңа құқықтар бірден күшіне енеді.
- **Шектелген әрекет мерзімі (`exp`):** әдепкі бойынша токен 120 минутқа жарамды (`ACCESS_TOKEN_EXPIRE_MINUTES`).

### Оқытушылардың студенттерге қолжетімділігін шектеу моделі
Жүйеде **`teacher_students` (`teacher_id`, `student_id`) бекіту кестесі** іске асырылған:
- әкімші панель арқылы нақты студенттерді оқытушыға бекітеді;
- оқытушы тізімде тек өзіне бекітілген студенттерді көреді және соларға ғана баға қоя алады;
- бекітілмеген студенттің дерегіне жүгіну әрекеті `HTTP 403 Forbidden` жауабымен тоқтатылады.

> **Оқу прототипіне түсіндірме:** нақты ірі университетте оқытушының қолжетімділігі «Оқытушы → Семестрдегі пән ағымы → Академиялық топ → Студент» тізбегі арқылы анықталады. Бұл оқу прототипінде деректер қоры мен сервер деңгейінде нақты оқшаулауды қамтамасыз ететін, әрі қорғауда көрнекі көрсетілетін `teacher_students` тікелей бекіту моделі таңдалды.

---

## 2. PostgreSQL деректер қорын жобалау

Реляциялық схема **7 кестеден** тұрады (толық SQL DDL скрипті [`db/schema.sql`](../db/schema.sql) файлында орналасқан).

### Неліктен `study_plan_items` және `grades` кестелері бөлек жобаланды?
- `study_plan_items` жазбасын **студент** пән мен семестр таңдаған кезде құрады.
- `grades` жазбасын (`UNIQUE(study_plan_item_id)` арқылы `1:1` байланыс) **оқытушы немесе әкімші** баға қойғанда құрады.
- Бұлай бөлу:
  1. жоспарлау мен бағалау жауапкершілігін нақты ажыратады;
  2. бағаланбаған пәндерде артық `NULL` өрістерінсіз бағалау метадеректерін (`graded_by_id`, `comment`, `updated_at`) сақтауға мүмкіндік береді;
  3. «бағасы бар пәнді студент өшіре алмайды» деген ережені сенімді тексеруді жеңілдетеді.

### Кестелердің толық сипаттамасы

#### 1. `roles` — Пайдаланушы рөлдерінің анықтамалығы
| Өріс | PostgreSQL типі | Кілттер мен шектеулер | Мақсаты |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Рөл идентификаторы |
| `code` | `VARCHAR(32)` | `NOT NULL`, `UNIQUE` | Жүйелік код (`student`, `teacher`, `admin`) |
| `name` | `VARCHAR(64)` | `NOT NULL` | Рөлдің атауы |
| `description` | `VARCHAR(255)` | `NOT NULL`, `DEFAULT ''` | Құқықтардың қысқаша сипаттамасы |

#### 2. `users` — Жүйе пайдаланушылары
| Өріс | PostgreSQL типі | Кілттер мен шектеулер | Мақсаты |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Пайдаланушы идентификаторы |
| `full_name` | `VARCHAR(150)` | `NOT NULL` | Аты-жөні |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE`, индекс | Бірегей электрондық пошта |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Құпиясөздің `bcrypt` хеші |
| `role_id` | `INTEGER` | `NOT NULL`, `FK -> roles(id)` (`ON DELETE RESTRICT`) | Пайдаланушының ағымдағы рөлі |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Тіркелген уақыты |

#### 3. `teacher_students` — Студенттерді оқытушыларға бекіту
| Өріс | PostgreSQL типі | Кілттер мен шектеулер | Мақсаты |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Бекіту идентификаторы |
| `teacher_id` | `INTEGER` | `NOT NULL`, `FK -> users(id)` (`ON DELETE CASCADE`) | Оқытушы |
| `student_id` | `INTEGER` | `NOT NULL`, `FK -> users(id)` (`ON DELETE CASCADE`) | Студент |
| `assigned_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Бекітілген уақыты |
| *Шектеулер* | — | `UNIQUE(teacher_id, student_id)`, `CHECK(teacher_id <> student_id)` | Қайталанудан және өзін-өзі бекітуден қорғау |

#### 4. `semesters` — Оқу семестрлері
| Өріс | PostgreSQL типі | Кілттер мен шектеулер | Мақсаты |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Семестр идентификаторы |
| `number` | `INTEGER` | `NOT NULL`, `UNIQUE`, `CHECK(number BETWEEN 1 AND 12)` | Семестр нөмірі |
| `title` | `VARCHAR(64)` | `NOT NULL` | Атауы (`1 семестр`, `2 семестр`, ...) |
| `academic_year` | `VARCHAR(32)` | `NOT NULL`, `DEFAULT ''` | Оқу кезеңінің түсіндірмесі |

#### 5. `courses` — Оқу пәндерінің каталогы
| Өріс | PostgreSQL типі | Кілттер мен шектеулер | Мақсаты |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Пән идентификаторы |
| `code` | `VARCHAR(32)` | `NOT NULL`, `UNIQUE` | Пән коды (мысалы, `SE-501`) |
| `title` | `VARCHAR(200)` | `NOT NULL`, индекс | Пән атауы |
| `category` | `VARCHAR(100)` | `NOT NULL`, индекс | Тақырыптық санаты |
| `credits` | `INTEGER` | `NOT NULL`, `CHECK(credits BETWEEN 1 AND 15)` | Кредит саны |
| `description` | `TEXT` | `NOT NULL`, `DEFAULT ''` | Курстың қысқаша сипаттамасы |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Каталогқа қосылған уақыты |

#### 6. `study_plan_items` — Жеке оқу жоспары
| Өріс | PostgreSQL типі | Кілттер мен шектеулер | Мақсаты |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Жоспар жазбасының идентификаторы |
| `student_id` | `INTEGER` | `NOT NULL`, `FK -> users(id)` (`ON DELETE CASCADE`) | Студент |
| `course_id` | `INTEGER` | `NOT NULL`, `FK -> courses(id)` (`ON DELETE RESTRICT`) | Таңдалған пән |
| `semester_id` | `INTEGER` | `NOT NULL`, `FK -> semesters(id)` (`ON DELETE RESTRICT`) | Таңдалған семестр |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Қосылған уақыты |
| *Шектеу* | — | `UNIQUE(student_id, course_id)` | Бір пәнді қайта таңдауға тыйым |

#### 7. `grades` — Оқу жоспары пәндерінің бағалары
| Өріс | PostgreSQL типі | Кілттер мен шектеулер | Мақсаты |
| --- | --- | --- | --- |
| `id` | `SERIAL` | `PRIMARY KEY` | Баға идентификаторы |
| `study_plan_item_id` | `INTEGER` | `NOT NULL`, `UNIQUE`, `FK -> study_plan_items(id)` (`ON DELETE CASCADE`) | Жоспар жазбасымен `1:1` байланыс |
| `score` | `INTEGER` | `NOT NULL`, `CHECK(score BETWEEN 0 AND 100)` | 0–100 шкаласындағы балл |
| `graded_by_id` | `INTEGER` | `NULL`, `FK -> users(id)` (`ON DELETE SET NULL`) | Бағаны қойған қызметкер |
| `comment` | `VARCHAR(500)` | `NOT NULL`, `DEFAULT ''` | Оқытушының пікірі |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `DEFAULT NOW()` | Соңғы жаңарту уақыты |

---

## 3. UML және ER диаграммалары (Mermaid форматында)

Барлық диаграммалар GitHub-та тікелей бейнеленеді, ал есеп пен презентацияға қою үшін [mermaid.live](https://mermaid.live) сервисі арқылы PNG/SVG форматына экспорттауға болады.

### 3.1. Деректер қорының ER-диаграммасы

```mermaid
erDiagram
    ROLES ||--o{ USERS : "тағайындалады"
    USERS ||--o{ STUDY_PLAN_ITEMS : "құрастырады (студент)"
    COURSES ||--o{ STUDY_PLAN_ITEMS : "жоспарға енгізіледі"
    SEMESTERS ||--o{ STUDY_PLAN_ITEMS : "семестрге бекітіледі"
    STUDY_PLAN_ITEMS ||--o| GRADES : "бағаланады 0..1"
    USERS ||--o{ GRADES : "баға қояды (graded_by)"
    USERS ||--o{ TEACHER_STUDENTS : "оқытушы (teacher_id)"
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

### 3.2. Use Case диаграммасы (Пайдалану нұсқалары)

```mermaid
flowchart LR
    Guest(["Қонақ"])
    Student(["Студент"])
    Teacher(["Оқытушы"])
    Admin(["Әкімші"])

    subgraph System["Студенттің жеке оқу траекториясын басқару жүйесі"]
        UC1["Тіркелу (Студент рөлі)"]
        UC2["Жүйеге кіру (JWT) және шығу"]
        UC3["Пәндер каталогын қарау және іздеу"]
        UC4["Пәнді таңдалған семестр жоспарына қосу"]
        UC5["Бағаланбаған пәнді жоспардан өшіру"]
        UC6["Кредиттер, орташа балл, қарыздар және графикті көру"]
        UC7["Пән ұсыныстарын алу"]
        UC8["Бекітілген студенттер мен олардың жоспарын қарау"]
        UC9["Баға қою және өзгерту (0-100)"]
        UC10["Пайдаланушылар мен рөлдерді басқару"]
        UC11["Студенттерді оқытушыларға бекіту"]
        UC12["Пән қосу және демо-каталогты жүктеу"]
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

### 3.3. Activity диаграммасы (Оқу жоспарын құру, бағалау және ұсыныс беру)

```mermaid
flowchart TD
    Start(["Бастау"]) --> Auth["Студент тіркеліп, порталға кіреді"]
    Auth --> Search["Каталогтан пән іздеу"]
    Search --> Select["Пән мен семестрді таңдау"]
    Select --> DupCheck{"Пән жоспарда бұрыннан бар ма?"}
    DupCheck -- "Иә" --> DupErr["Қате көрсету: қайта қосуға болмайды"]
    DupErr --> Search
    DupCheck -- "Жоқ" --> SavePlan["study_plan_items кестесіне сақтау"]
    SavePlan --> WaitGrade["Күйі: Жоспарланған (өшіруге болады)"]
    WaitGrade --> TeacherAction["Бекітілген оқытушы немесе әкімші баға қояды (0-100)"]
    TeacherAction --> LockDel["Студенттің өшіру мүмкіндігі бұғатталады"]
    LockDel --> Threshold{"Баға >= 50 ме?"}
    Threshold -- "Иә" --> Passed["Күйі: Игерілді; кредиттер есептеледі"]
    Threshold -- "Жоқ" --> Debt["Күйі: Академиялық қарыз; кредиттер қосылмайды"]
    Passed --> RecCalc["Орташа балл, график және ұсыныстарды жаңарту"]
    Debt --> RecDebt["Ұсыныс модулі қарызды бірінші кезекте көрсетеді"]
    RecCalc --> End(["Аяқтау"])
    RecDebt --> End
```

### 3.4. Class диаграммасы (Домендік модельдер және сервистер)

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
    AnalyticsService ..> StudyPlanItem : талдайды
    RecommendationService ..> StudyPlanItem : талдайды
    RecommendationService ..> Course : іріктейді
```

### 3.5. Component диаграммасы (Қосымша компоненттері)

```mermaid
flowchart TB
    subgraph Client["Пайдаланушы браузері (ПК / Смартфон)"]
        UI["HTML5 + CSS3 + Vanilla JS SPA"]
        Chart["Интерактивті SVG үлгерім графигі (chart.js)"]
        ApiJs["JWT қолдайтын API клиенті (api.js)"]
        UI --> Chart
        UI --> ApiJs
    end

    subgraph Backend["web контейнері (Python 3.12 + FastAPI + Uvicorn)"]
        Routers["API бағыттары: auth, courses, study_plan, grades, analytics, users"]
        AuthDeps["JWT және RBAC тексеру (deps.py)"]
        Services["Сервистер: analytics.py, recommendations.py, seed.py"]
        ORM["SQLAlchemy 2.0 ORM (models.py)"]
        Static["Статикалық файлдар (/static)"]

        Routers --> AuthDeps
        Routers --> Services
        AuthDeps --> ORM
        Services --> ORM
    end

    subgraph DB["db контейнері (PostgreSQL 16)"]
        PG[("trajectory_db деректер қоры")]
        Vol[("Docker Volume: postgres_data")]
        PG --- Vol
    end

    ApiJs -- "REST JSON / HTTP" --> Routers
    UI -- "GET / және /static/*" --> Static
    ORM -- "TCP 5432 (psycopg2)" --> PG
```

### 3.6. Deployment диаграммасы (Орналастыру схемасы)

```mermaid
flowchart LR
    subgraph Host["Әзірлеуші компьютері (macOS / Linux / Windows) + Docker Desktop"]
        Browser["Браузер / Postman\nhttp://localhost:8000"]

        subgraph DockerNet["Docker Compose ішкі желісі"]
            WebC["trajectory_web контейнері\npython:3.12-slim · Uvicorn :8000"]
            DbC["trajectory_postgres контейнері\npostgres:16-alpine · PostgreSQL :5432"]
        end

        Volume[("Тұрақты Docker Volume\npostgres_data")]
    end

    subgraph GitHub["GitHub бұлты"]
        Repo["Git репозиторийі"]
        Actions["GitHub Actions Runner\nruff + pytest + postgres:16-alpine"]
        Repo --> Actions
    end

    Browser -- "порт 8000:8000" --> WebC
    WebC -- "db:5432" --> DbC
    DbC --- Volume
```
