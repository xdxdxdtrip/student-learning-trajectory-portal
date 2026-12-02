# Система управления индивидуальной учебной траекторией студента

Учебный проект по дисциплине **«Технология разработки программного обеспечения»** (магистратура, 1 курс, специальность «Вычислительная техника и программное обеспечение»).

Веб-портал позволяет студентам формировать индивидуальный учебный план по семестрам, контролировать запланированные и полученные кредиты, средний балл, академические задолженности, график успеваемости и получать прозрачные рекомендации дисциплин; преподавателям — работать с закреплёнными студентами и выставлять оценки; администраторам — управлять ролями, закреплениями и каталогом дисциплин.

---

## Технологический стек

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt
- **База данных:** PostgreSQL 16 (с сохранением данных в Docker volume `postgres_data`)
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (адаптивный интерфейс + интерактивный SVG-график без внешних зависимостей)
- **Тестирование и качество кода:** `pytest`, `httpx`, `ruff`, коллекция Postman
- **Инфраструктура и CI:** Docker, Docker Compose, GitHub Actions

---

## Структура проекта

```text
student-trajectory-portal/
├── app/
│   ├── main.py                  # Точка входа FastAPI, раздача статики и /api/health
│   ├── core/                    # Конфигурация (.env), БД, bcrypt/JWT, обработка ошибок
│   ├── models/                  # ORM-модели PostgreSQL (7 таблиц)
│   ├── schemas/                 # Pydantic-схемы запросов и ответов
│   ├── services/                # Аналитика, рекомендации (rule-based), инициализация
│   ├── api/                     # Зависимости RBAC и маршруты REST API
│   ├── scripts/                 # CLI-скрипт создания администратора
│   └── static/                  # Фронтенд: index.html, styles.css, api.js, chart.js, app.js
├── db/
│   └── schema.sql               # DDL-схема базы данных PostgreSQL
├── tests/                       # Unit- и интеграционные тесты (pytest)
├── postman/                     # Коллекция и окружение Postman
├── docs/                        # Полная документация этапов 1–7 и материалы для защиты
├── .github/workflows/ci.yml     # GitHub Actions (ruff + pytest + PostgreSQL)
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── pyproject.toml
└── requirements.txt
```

---

## Пошаговая инструкция для MacBook (VS Code + Docker Desktop)

### Шаг 1. Установка и запуск Docker Desktop на Mac
1. Перейдите на официальный сайт [https://www.docker.com/products/docker-desktop/](https://www.docker.com/products/docker-desktop/).
2. Скачайте версию для вашего процессора:
   - **Apple Silicon** (M1 / M2 / M3 / M4), либо
   - **Intel Chip** (для Mac на процессорах Intel).
3. Откройте скачанный файл `Docker.dmg` и перетащите значок **Docker** в папку **Applications (Программы)**.
4. Запустите **Docker Desktop** из Launchpad или Applications и дождитесь, пока в верхней строке меню (Menu Bar) значок кита станет стабильным (статус `Engine running`).

### Шаг 2. Открытие проекта и терминала в VS Code
1. Распакуйте архив `student-trajectory-portal.zip` в удобную папку (например, `~/Projects/student-trajectory-portal`).
2. Откройте **VS Code** → **File → Open Folder...** → выберите папку `student-trajectory-portal`.
3. Откройте встроенный терминал в VS Code: меню **Terminal → New Terminal** (или сочетание клавиш ``Control + ` ``).
4. Убедитесь, что терминал открыт в корне проекта (команда `ls` должна показать `docker-compose.yml`, `Dockerfile`, `app`, `docs`).

### Шаг 3. Подготовка переменных окружения (`.env`)
В терминале выполните:
```bash
cp .env.example .env
```
Откройте созданный файл `.env` в VS Code и **обязательно замените** значения по умолчанию на свои:
- `POSTGRES_PASSWORD` — свой пароль для локальной БД;
- `SECRET_KEY` — случайная строка длиной не менее 32 символов (можно сгенерировать командой `python3 -c "import secrets; print(secrets.token_hex(32))"`);
- `INITIAL_ADMIN_EMAIL` и `INITIAL_ADMIN_PASSWORD` — логин и пароль начального администратора для первого входа.

> Файл `.env` внесён в `.gitignore`, поэтому ваши локальные секреты не попадут в GitHub.

### Шаг 4. Сборка и запуск проекта
Выполните команду в терминале VS Code:
```bash
docker compose up -d --build
```
- При первом запуске Docker скачает образы `postgres:16-alpine` и `python:3.12-slim`, установит зависимости и запустит оба контейнера.
- Проверить состояние контейнеров:
  ```bash
  docker compose ps
  ```
  Оба сервиса (`trajectory_postgres` и `trajectory_web`) должны быть в состоянии `Up` / `healthy`.

### Шаг 5. Открытие сайта и документации API в браузере
1. **Веб-портал:** откройте [http://localhost:8000](http://localhost:8000)
2. **Интерактивная документация Swagger UI:** откройте [http://localhost:8000/docs](http://localhost:8000/docs)
3. **Проверка состояния сервиса:** откройте [http://localhost:8000/api/health](http://localhost:8000/api/health) — должен вернуться ответ `{"status":"ok","database":"connected"}`.

#### Быстрый первый сценарий работы через сайт:
1. Войдите под администратором (данные из вашего `.env`).
2. Перейдите в раздел **«Каталог дисциплин»** и нажмите **«Загрузить демонстрационный набор дисциплин»** (добавятся 12 дисциплин).
3. Выйдите из аккаунта и на вкладке **«Регистрация»** создайте студента (например, **Артур Душманов**).
4. Войдите под студентом, выберите дисциплины в каталоге, сформируйте учебный план по семестрам.
5. Зарегистрируйте ещё одного пользователя, зайдите под администратором, назначьте ему роль **«Преподаватель»** и закрепите студента в разделе **«Закрепление преподавателей»**.
6. Войдите под преподавателем и выставьте оценки (например, 88 и 42), затем посмотрите обновлённый кабинет студента: кредиты, задолженность, график и рекомендации.

#### Как создать администратора вручную (альтернативный способ)
Если вы очистили поля `INITIAL_ADMIN_*` в `.env`, создайте администратора безопасной консольной командой:
```bash
docker compose exec web python -m app.scripts.create_admin \
  --email admin@university.edu \
  --name "Администратор Системы" \
  --password "ВашНадёжныйПароль123!"
```

### Шаг 6. Остановка проекта (с сохранением данных)
```bash
docker compose down
```
> Данные базы данных PostgreSQL сохраняются в именованном томе `postgres_data`.
> Если когда-нибудь понадобится полностью сбросить базу к пустому состоянию, выполните `docker compose down -v`.

### Шаг 7. Повторный запуск проекта
```bash
docker compose up -d
```
Все ранее созданные пользователи, дисциплины, учебные планы и оценки останутся на месте.

### Шаг 8. Проверка работы автоматизированных тестов и линтера
Создайте отдельную тестовую базу данных (один раз) и запустите `pytest` и `ruff` прямо внутри контейнера:
```bash
docker compose exec db psql -U trajectory_user -d trajectory_db -c "CREATE DATABASE trajectory_test_db;"
```
*(Если вы изменили `POSTGRES_USER` или `POSTGRES_DB` в `.env`, подставьте свои значения.)*

Запуск тестов (`pytest`):
```bash
docker compose exec \
  -e APP_ENV=test \
  -e TEST_DATABASE_URL="postgresql+psycopg2://trajectory_user:ВАШ_ПАРОЛЬ_БД@db:5432/trajectory_test_db" \
  web pytest -v
```
Запуск проверки качества и форматирования кода (`ruff`):
```bash
docker compose exec web ruff check app tests
docker compose exec web ruff format --check app tests
```

### Шаг 9. Загрузка проекта в GitHub и проверка GitHub Actions
1. Создайте новый пустой репозиторий на [https://github.com](https://github.com) (без README и `.gitignore`, так как они уже есть в проекте).
2. В терминале VS Code в папке проекта выполните:
   ```bash
   git init
   git branch -M main
   git add .
   git status
   ```
   Убедитесь по выводу `git status`, что файл `.env` **не** попал в список коммита.
3. Сделайте первый коммит и отправьте код в GitHub:
   ```bash
   git commit -m "feat: initial version of student learning trajectory portal"
   git remote add origin https://github.com/<ваш-логин>/<имя-репозитория>.git
   git push -u origin main
   ```
4. Откройте ваш репозиторий на GitHub → вкладка **Actions**. Автоматически запустится workflow **«CI — Проверка качества кода и автотесты»** (`.github/workflows/ci.yml`), который поднимет PostgreSQL 16, проверит стиль через `ruff` и выполнит все тесты `pytest`.

---

## Документация проекта и материалы к защите

- [Этапы 1–2: Тема, проблема, требования, User Stories, Product Backlog и MoSCoW](docs/01_problem_and_requirements.md)
- [Этап 3: Архитектура, схема БД PostgreSQL и 6 диаграмм UML/ER (Mermaid)](docs/02_architecture_and_diagrams.md)
- [Этап 4: Модули, бизнес-логика, описание REST API и безопасность](docs/03_api_and_security.md)
- [Этапы 5–6: Тестирование, фактические результаты, Postman, Docker и CI/CD](docs/04_testing_and_ci.md)
- [Этап 7: Презентация, текст выступления, сценарий демонстрации и вопросы к защите](docs/05_defense_materials.md)
- [DDL-скрипт базы данных PostgreSQL](db/schema.sql)
- [Коллекция Postman](postman/student_trajectory_api.postman_collection.json) и [окружение Postman](postman/local.postman_environment.json)
