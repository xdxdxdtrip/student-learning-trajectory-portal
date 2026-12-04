# 5–6 кезеңдер. Тестілеу, контейнерлеу (Docker) және CI/CD

## 1. Автоматтандырылған тестілеу стратегиясы (5-кезең)

Тестілеу `pytest` фреймворкі арқылы екі деңгейде жүргізіледі:

1. **Модульдік (Unit) тесттер (`tests/test_unit_rules.py` — 6 тест):** деректер қорына жүгінбей, бағалау шектерін, кредит есептеуді, орташа балды, `bcrypt` хештеуді және ұсыныс ережелерін оқшаулап тексереді.
2. **Интеграциялық API тесттері (`tests/test_api_integration.py` — 11 тест):** `FastAPI → Pydantic → RBAC → SQLAlchemy → PostgreSQL 16` толық тізбегін әр тест алдында тазартылатын нақты PostgreSQL базасында тексереді.

### Іске асырылған 17 автотесттің тізімі

| № | Тест атауы | Тексерілетін сценарий |
| --- | --- | --- |
| 1 | `test_unit_rules.py::test_passing_score_and_debt_boundaries` | 50 балл шегінің шекаралық мәндері: `49` → қарыз (`debt`), `50` → игерілді (`passed`), `None` → `planned`. |
| 2 | `test_unit_rules.py::test_calculate_credits_counts_only_passed_courses` | Жоспарланған және игерілген кредиттерді есептеу (`≥ 50` пәндер ғана есептеледі). |
| 3 | `test_unit_rules.py::test_calculate_average_score_handles_empty_and_non_empty` | Бос тізімде `None` және бағалар бар кезде орташа балды 2 таңбаға дөңгелектеу. |
| 4 | `test_unit_rules.py::test_bcrypt_password_hashing_and_verification` | `bcrypt` хешінің ашық құпиясөзден ерекшеленуі және дұрыс/қате парольді тексеру. |
| 5 | `test_unit_rules.py::test_recommendations_prioritize_debts_first` | Академиялық қарыз болғанда ұсыныстарда ең алдымен қарыздың шығуы. |
| 6 | `test_unit_rules.py::test_recommendations_prioritize_strong_category_when_no_debts` | Қарыз болмағанда күшті санат (`≥ 75`) пәндерінің жоғары басымдық алуы. |
| 7 | `test_api_integration.py::test_01_register_student_success_and_role_cannot_be_escalated` | Студентті тіркеу (Артур Душманов) және клиенттен `"role": "admin"` жіберуді елемеу. |
| 8 | `test_api_integration.py::test_02_register_duplicate_email_and_validation_errors` | Сол email-мен қайта тіркелуге тыйым (`409`), қысқа құпиясөз бен сәйкессіздікті қабылдамау (`422`). |
| 9 | `test_api_integration.py::test_03_login_success_and_wrong_password` | Дұрыс парольмен JWT беру (`200`) және қате парольмен бас тарту (`401`). |
| 10 | `test_api_integration.py::test_04_access_without_authorization_rejected` | Авторизациясыз қорғалған маршруттарға кіруді бұғаттау (`401`). |
| 11 | `test_api_integration.py::test_05_admin_can_create_course_and_seed_demo` | Әкімшінің жаңа пән қосуы (`201`) және 12 демо-пәнді жүктеуі. |
| 12 | `test_api_integration.py::test_06_student_forbidden_from_creating_course` | Студенттің каталогқа пән қосуына тыйым (`403 Forbidden`). |
| 13 | `test_api_integration.py::test_07_08_add_course_prevent_duplicate_and_delete_ungraded` | Жоспарға пән қосу (`201`), қайталануға тыйым (`409`), бағаланбаған пәнді өшіру (`200`). |
| 14 | `test_api_integration.py::test_09_10_teacher_grading_student_forbidden_and_delete_locked_after_grade` | Бекітілген оқытушының баға қоюы (`200`), студентке және бекітілмеген оқытушыға тыйым (`403`), бағадан соң өшіруді бұғаттау (`400`). |
| 15 | `test_api_integration.py::test_11_12_13_credits_debt_analytics_and_recommendations_flow` | Кредиттер, қарыз (`< 50`), қайта тапсыру және ұсыныстардың динамикалық жаңаруы. |
| 16 | `test_api_integration.py::test_14_student_cannot_view_another_students_plan_or_analytics` | Студенттің басқа студенттің жоспарын, аналитикасын және ұсыныстарын көруіне тыйым (`403`). |
| 17 | `test_api_integration.py::test_15_admin_role_assignment_and_teacher_student_binding` | Әкімшінің оқытушы рөлін тағайындауы және `/api/teacher-assignments` арқылы бекітуі. |

---

## 2. Нақты орындалған тексерулердің нәтижелері

| Тексеру түрі | Орындалған команда | Нақты нәтиже |
| --- | --- | --- |
| `pytest` (PostgreSQL 16 базасында) | `docker compose exec -e APP_ENV=test ... web pytest -v` | **Өтті: 17 passed, 0 failed** (~11.46 с). |
| Python линтері (`ruff check`) | `ruff check app tests` | **Өтті:** `All checks passed!` (0 қате). |
| Пішімдеу (`ruff format --check`) | `ruff format --check app tests` | **Өтті:** `31 files already formatted`. |
| JavaScript синтаксисі | `node --check app/static/js/{api,chart,app}.js` | **Өтті:** `JS_SYNTAX_OK`. |
| PostgreSQL DDL скрипті | `psql ... < db/schema.sql` таза ДҚ-да | **Өтті:** барлық 7 кесте мен шектеулер қатесіз құрылды. |
| Демо-деректер скрипті | `python -m app.scripts.seed_demo_data` (екі рет іске қосу) | **Өтті:** 12 пән, 2 оқытушы, 4 студент, 5 бекіту, 16 жоспар жазбасы, 12 баға; 2-ші іске қосуда 0 дубликат. |
| Docker томында сақталу | `docker compose down` → `docker compose up -d` → API сұрауы | **Расталды:** барлық деректер `postgres_data` томында сақталды. |
| GitHub Actions CI | `.github/workflows/ci.yml` (`main` бұтағына push) | **Өтті:** GitHub Actions бөлімінде жасыл белгімен расталды. |

### Пайдаланушы тарапынан қосымша тексерілетін бөлік
- `postman/` қалтасындағы коллекцияны (`student_trajectory_api.postman_collection.json` және `local.postman_environment.json`) MacBook-тағы Postman бағдарламасына импорттап, **Run collection** арқылы 12 сұрауды қорғау алдында тексеру ұсынылады.

---

## 3. Контейнерлеу (Docker) және GitHub Actions (6-кезең)

### Docker Compose құрамы (`docker-compose.yml`)
1. **`db` (`postgres:16-alpine`, контейнер `trajectory_postgres`):**
   - деректерді `postgres_data:/var/lib/postgresql/data` тұрақты томында сақтайды;
   - `pg_isready` healthcheck арқылы `web` контейнерінің тек ДҚ дайын болған соң ғана іске қосылуын қамтамасыз етеді.
2. **`web` (`Dockerfile`, `python:3.12-slim` базасында, контейнер `trajectory_web`):**
   - `requirements.txt` кітапханаларын орнатады және `uvicorn app.main:app --host 0.0.0.0 --port 8000` командасын іске қосады;
   - құпия параметрлерді `.env` файлынан алады.

### GitHub Actions конвейері (`.github/workflows/ci.yml`)
`main` / `master` / `develop` бұтақтарына әрбір `push` және `pull_request` кезінде автоматты түрде орындалады:
1. `postgres:16-alpine` сервистік контейнерін көтереді.
2. Python 3.12 және барлық тәуелділіктерді орнатады.
3. `ruff check app tests` және `ruff format --check app tests` арқылы код сапасын тексереді.
4. Нақты PostgreSQL базасына қосылып `pytest -v` автотесттерін жүргізеді.
