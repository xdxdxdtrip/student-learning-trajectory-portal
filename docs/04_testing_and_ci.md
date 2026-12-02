# Этап 5–6. Тестирование, контейнеризация и CI/CD

## 1. Стратегия тестирования (Этап 5)

Автоматизированное тестирование разделено на два уровня и выполняется с помощью `pytest`:

1. **Unit-тесты (`tests/test_unit_rules.py` — 6 тестов):** проверяют изолированные функции бизнес-логики без обращения к БД.
2. **Интеграционные тесты REST API (`tests/test_api_integration.py` — 11 тестов):** проверяют полный стек `FastAPI → Pydantic → RBAC → SQLAlchemy → PostgreSQL 16` на изолированной тестовой БД (чистая схема перед каждым тестом).

### Перечень реализованных автоматизированных тестов (всего 17)

| № | Файл и имя теста | Что проверяется |
| --- | --- | --- |
| 1 | `test_unit_rules.py::test_passing_score_and_debt_boundaries` | Граничные значения порога 50: 49 → задолженность (`debt`), 50 → зачтено (`passed`), `None` → `planned`. |
| 2 | `test_unit_rules.py::test_calculate_credits_counts_only_passed_courses` | Подсчёт запланированных и полученных кредитов (кредиты засчитываются только при оценке ≥ 50). |
| 3 | `test_unit_rules.py::test_calculate_average_score_handles_empty_and_non_empty` | Средний балл при отсутствии оценок (`None`) и при нескольких оценках (округление до 2 знаков). |
| 4 | `test_unit_rules.py::test_bcrypt_password_hashing_and_verification` | Хеширование пароля через `bcrypt`, отличие от открытого пароля и проверка верного/неверного пароля. |
| 5 | `test_unit_rules.py::test_recommendations_prioritize_debts_first` | Приоритетный вывод академических задолженностей в модуле рекомендаций. |
| 6 | `test_unit_rules.py::test_recommendations_prioritize_strong_category_when_no_debts` | Приоритет невыбранных дисциплин из сильной категории (средний балл ≥ 75) при отсутствии долгов. |
| 7 | `test_api_integration.py::test_01_register_student_success_and_role_cannot_be_escalated` | Регистрация студента (Артур Душманов) и игнорирование попытки передать `"role": "admin"` с клиента. |
| 8 | `test_api_integration.py::test_02_register_duplicate_email_and_validation_errors` | Запрет повторной регистрации с тем же email (`409`), проверка несовпадения паролей и длины `< 8` (`422`). |
| 9 | `test_api_integration.py::test_03_login_success_and_wrong_password` | Успешный вход с выдачей JWT (`200`) и отказ при неверном пароле (`401`). |
| 10 | `test_api_integration.py::test_04_access_without_authorization_rejected` | Отклонение запросов без JWT-токена (`401`) на всех защищённых маршрутах. |
| 11 | `test_api_integration.py::test_05_admin_can_create_course_and_seed_demo` | Создание дисциплины администратором (`201`) и загрузка демо-набора из 12 дисциплин. |
| 12 | `test_api_integration.py::test_06_student_forbidden_from_creating_course` | Запрет создания дисциплины студентом (`403 Forbidden`). |
| 13 | `test_api_integration.py::test_07_08_add_course_prevent_duplicate_and_delete_ungraded` | Добавление дисциплины в план (`201`), запрет дубликата (`409`) и удаление неоценённой дисциплины (`200`). |
| 14 | `test_api_integration.py::test_09_10_teacher_grading_student_forbidden_and_delete_locked_after_grade` | Оценивание закреплённым преподавателем (`200`), запрет оценивания студентом (`403`) и незакреплённым преподавателем (`403`), блокировка удаления после оценки (`400`). |
| 15 | `test_api_integration.py::test_11_12_13_credits_debt_analytics_and_recommendations_flow` | Полный сквозной расчёт кредитов, определение задолженности (< 50), пересдача и перестроение рекомендаций. |
| 16 | `test_api_integration.py::test_14_student_cannot_view_another_students_plan_or_analytics` | Запрет просмотра чужого учебного плана, аналитики и рекомендаций студентом (`403 Forbidden`). |
| 17 | `test_api_integration.py::test_15_admin_role_assignment_and_teacher_student_binding` | Назначение роли преподавателя администратором и закрепление студента через `/api/teacher-assignments`. |

---

## 2. Фактически выполненные проверки и их результаты

В среде разработки с Docker и PostgreSQL 16 были выполнены следующие проверки:

| Проверка | Команда | Фактический результат |
| --- | --- | --- |
| Автотесты `pytest` на PostgreSQL 16 | `docker compose exec -e APP_ENV=test ... web pytest -v` | **Пройдено: 17 passed, 0 failed** (время выполнения ~13.35 с). |
| Линтер Python (`ruff check`) | `docker compose exec web ruff check app tests` | **Пройдено:** `All checks passed!` (0 ошибок). |
| Форматирование (`ruff format --check`) | `docker compose exec web ruff format --check app tests` | **Пройдено:** `30 files already formatted`. |
| Синтаксис JavaScript | `node --check app/static/js/{api,chart,app}.js` | **Пройдено:** `JS_SYNTAX_OK` (0 синтаксических ошибок). |
| DDL-скрипт PostgreSQL | `psql ... < db/schema.sql` на чистой БД | **Пройдено:** `SCHEMA_SQL_OK` (все 7 таблиц, ограничения и справочники созданы без ошибок). |
| HTTP smoke-тесты | `curl` на `/api/health`, `/`, `/docs`, `/static/*`, вход админа, демо-сид, регистрация | **Пройдено:** сервис вернул `{"status":"ok","database":"connected"}`, Swagger UI и статика отдаются корректно. |
| Сохранность данных в Docker volume | `docker compose down` → `docker compose up -d` → повторный вход и запрос `/api/courses` | **Пройдено:** зарегистрированный студент и 12 дисциплин сохранились после перезапуска контейнеров. |

### Что ещё НЕ запускалось и требует проверки пользователем
Для полной прозрачности отмечается, что следующие шаги не выполнялись автоматически, так как требуют вашего локального компьютера или личного аккаунта GitHub:
1. **Запуск коллекции Postman в приложении Postman на MacBook** — файлы `postman/student_trajectory_api.postman_collection.json` и `postman/local.postman_environment.json` подготовлены, но прогон в GUI Postman необходимо выполнить локально после запуска Docker Desktop.
2. **Публикация в личный репозиторий GitHub и первый запуск GitHub Actions в облаке** — файл `.github/workflows/ci.yml` подготовлен и локально протестирован аналогичными командами (`ruff` + `pytest` + PostgreSQL 16), но удалённый прогон в GitHub Actions произойдёт только после вашего `git push`.
3. **Ручная визуальная проверка интерфейса в браузерах на MacBook и смартфоне** — HTML/CSS/JS проверены синтаксически и через HTTP-выдачу, однако финальный визуальный осмотр в Chrome/Safari рекомендуется выполнить перед защитой.

---

## 3. Проверка API в Postman

В папке `postman/` находятся два файла:
- `student_trajectory_api.postman_collection.json` — 12 последовательных запросов с автопроверками (`pm.test`) и автоматическим сохранением JWT-токенов и ID;
- `local.postman_environment.json` — переменные окружения (`base_url = http://localhost:8000`, email и пароли).

**Как запустить:**
1. Запустите проект через `docker compose up -d --build`.
2. Откройте Postman → **Import** → выберите оба файла из папки `postman/`.
3. В правом верхнем углу Postman выберите окружение **Student Trajectory Local (Docker)** (при необходимости обновите `admin_password`, чтобы он совпадал с вашим `.env`).
4. Нажмите на коллекцию → **Run collection** → все 12 шагов выполнятся автоматически по цепочке.

---

## 4. Контейнеризация Docker и CI/CD в GitHub Actions (Этап 6)

### Состав контейнеров (`docker-compose.yml`)
1. **`db` (`postgres:16-alpine`, контейнер `trajectory_postgres`):**
   - хранит все таблицы и данные в именованном томе `postgres_data:/var/lib/postgresql/data`;
   - настроен `healthcheck` (`pg_isready`), благодаря которому сервис `web` запускается только после полной готовности PostgreSQL;
   - проброшен порт `5432:5432` для локального подключения (например, из DBeaver/pgAdmin при желании).
2. **`web` (сборка из `Dockerfile` на базе `python:3.12-slim`, контейнер `trajectory_web`):**
   - устанавливает зависимости из `requirements.txt`, копирует `app/`, `db/`, `tests/`, `pyproject.toml`;
   - запускает `uvicorn app.main:app --host 0.0.0.0 --port 8000`;
   - считывает секреты и параметры из `.env`.

### Как работает GitHub Actions (`.github/workflows/ci.yml`)
При каждом `push` в ветки `main`/`master`/`develop` и при каждом `pull_request` автоматически выполняются шаги:
1. Поднимается сервисный контейнер `postgres:16-alpine` с проверкой готовности (`pg_isready`).
2. Устанавливается Python 3.12 и зависимости из `requirements.txt`.
3. Выполняется проверка качества кода: `ruff check app tests`.
4. Выполняется проверка форматирования: `ruff format --check app tests`.
5. Запускается весь набор автоматизированных тестов: `pytest -v` с подключением к PostgreSQL.
