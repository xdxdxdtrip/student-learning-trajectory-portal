# Студенттің жеке оқу траекториясын басқару жүйесі

**Қ. Жұбанов атындағы Ақтөбе өңірлік университеті**  
Физика-математика факультеті · Информатика және ақпараттық технологиялар кафедрасы  
Білім беру бағдарламасы: **7M06103 – «Есептеу техникасы және бағдарламалық қамтамасыз ету»** (1-курс, 2-семестр, магистратура)  
Пән: **«Программалық қамтамасыз етуді құру технологиясы»**  
Орындаған: **Душманов Артур** · Оқытушы: **Қадірбек А.**

---

## Жоба туралы

Бұл веб-портал студенттерге семестрлер бойынша жеке оқу жоспарын құруға, жоспарланған және игерілген кредиттерді, орташа балды, академиялық қарыздарды бақылауға, үлгерім графигін көруге және ашық ережелерге негізделген пән ұсыныстарын алуға мүмкіндік береді. Жүйеде үш рөлдің толыққанды кабинеттері іске асырылған: **Студент**, **Оқытушы** және **Әкімші**.

---

## Технологиялық стек

- **Серверлік бөлім (Backend):** Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt
- **Деректер қоры:** PostgreSQL 16 (Docker `postgres_data` тұрақты томында сақталады)
- **Пайдаланушы интерфейсі (Frontend):** HTML5, CSS3, Vanilla JavaScript (адаптивті дизайн және сыртқы кітапханасыз интерактивті SVG-график)
- **Тестілеу және код сапасы:** `pytest` (17 автотест), `httpx`, `ruff`, Postman коллекциясы
- **Контейнерлеу және CI/CD:** Docker, Docker Compose, GitHub Actions

---

## Жобаның құрылымы

```text
student-trajectory-portal/
├── app/
│   ├── main.py                  # FastAPI кіру нүктесі, статиканы тарату және /api/health
│   ├── core/                    # .env конфигурациясы, ДҚ, bcrypt/JWT, қателерді өңдеу
│   ├── models/                  # PostgreSQL ORM-модельдері (7 кесте)
│   ├── schemas/                 # Pydantic v2 сұрау және жауап схемалары
│   ├── services/                # Аналитика, ережелік ұсыныстар, бастапқы анықтамалықтар
│   ├── api/                     # RBAC тәуелділіктері және REST API бағыттары
│   ├── scripts/                 # Әкімші құру және демо-деректер жүктеу CLI-скриптері
│   └── static/                  # Фронтенд: index.html, styles.css, api.js, chart.js, app.js
├── db/
│   └── schema.sql               # PostgreSQL деректер қорының DDL-скрипті
├── tests/                       # Unit- және интеграциялық автотесттер (pytest)
├── postman/                     # Postman коллекциясы мен жергілікті орта файлы
├── docs/                        # 1–7 кезеңдердің толық құжаттамасы (қазақ тілінде)
├── .github/workflows/ci.yml     # GitHub Actions (PostgreSQL 16 + ruff + pytest)
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── pyproject.toml
└── requirements.txt
```

---

## MacBook-та іске қосу жөніндегі қадамдық нұсқаулық (VS Code + Docker Desktop)

### 1-қадам. Docker Desktop орнату және іске қосу
1. Ресми сайттан жүктеңіз: https://www.docker.com/products/docker-desktop/ (**Apple Silicon** — M1/M2/M3/M4 үшін немесе **Intel Chip**).
2. `Docker.dmg` файлын ашып, **Docker** белгішесін **Applications** қалтасына көшіріңіз.
3. **Docker Desktop** бағдарламасын іске қосып, төменгі сол бұрышта **Engine running** жасыл күйі шыққанын күтіңіз.

### 2-қадам. Жобаны VS Code-та ашу
1. `student-trajectory-portal.zip` мұрағатын ашыңыз.
2. VS Code → **File → Open Folder...** → `student-trajectory-portal` қалтасын таңдаңыз.
3. Кіріктірілген терминалды ашыңыз: **Terminal → New Terminal** (``Control + ` ``).

### 3-қадам. Қоршаған орта айнымалыларын баптау (`.env`)
```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_hex(32))"
```
`.env` файлын ашып, `SECRET_KEY` өрісіне жасалған кілтті, сондай-ақ `POSTGRES_PASSWORD`, `INITIAL_ADMIN_EMAIL` және `INITIAL_ADMIN_PASSWORD` мәндерін өз қалауыңызша жаңартып сақтаңыз (`⌘ + S`).  
> `.env` файлы `.gitignore` тізіміне енгізілген, сондықтан құпия кілттер GitHub-қа жүктелмейді.

### 4-қадам. Жобаны жинау және іске қосу
```bash
docker compose up -d --build
```
Контейнерлердің күйін тексеру:
```bash
docker compose ps
```

### 5-қадам. Порталды және Swagger құжаттамасын ашу
- **Веб-портал:** http://localhost:8000
- **Swagger OpenAPI құжаттамасы:** http://localhost:8000/docs
- **Сервис күйін тексеру:** http://localhost:8000/api/health

### 6-қадам. Қорғауға арналған дайын демо-деректерді жүктеу (қалауыңыз бойынша)
Бір командамен 12 пәнді, 2 оқытушыны, 4 студентті, бекітулерді, оқу жоспарларын және бағаларды қосу:
```bash
docker compose exec -T -e PYTHONPATH=/app web python - --password 'DemoUser123!' < app/scripts/seed_demo_data.py
```
*(Қайта іске қосқанда қайталанатын жазбалар жасалмайды.)*

### 7-қадам. Жобаны тоқтату және қайта іске қосу
- Тоқтату (PostgreSQL деректері `postgres_data` томында сақталады):
  ```bash
  docker compose down
  ```
- Қайта іске қосу:
  ```bash
  docker compose up -d
  ```

### 8-қадам. Автотесттер (`pytest`) мен код сапасын (`ruff`) тексеру
Тестілік деректер қорын бір рет құру:
```bash
docker compose exec db psql -U trajectory_user -d trajectory_db -c "CREATE DATABASE trajectory_test_db;"
```
Автотесттерді іске қосу:
```bash
docker compose exec \
  -e APP_ENV=test \
  -e TEST_DATABASE_URL="postgresql+psycopg2://trajectory_user:change_me_strong_db_password@db:5432/trajectory_test_db" \
  web pytest -v
```
Код сапасы мен пішімдеуін тексеру:
```bash
docker compose exec web ruff check app tests
docker compose exec web ruff format --check app tests
```

### 9-қадам. GitHub-қа жүктеу және GitHub Actions тексеру
```bash
git add .
git commit -m "docs: translate project documentation to Kazakh"
git push -u origin main
```
Осыдан кейін GitHub репозиторийіндегі **Actions** бөлімінде `CI — Проверка качества кода и автотесты` автоматты түрде іске қосылады.

---

## Жоба құжаттамасы (қазақ тілінде)

- [Жобаның толық жазбаша есебі (DOCX — әдістемелік нұсқаулық талаптары бойынша)](docs/Dushmanov_Artur_joba_2026.docx)
- [1–2 кезеңдер: Тақырып, өзектілік, функционалдық/функционалдық емес талаптар, User Stories, Backlog және MoSCoW](docs/01_problem_and_requirements.md)
- [3-кезең: Жүйе архитектурасы, PostgreSQL деректер қоры және 6 UML/ER диаграмма (Mermaid)](docs/02_architecture_and_diagrams.md)
- [4-кезең: Код құрылымы, бизнес-логика, REST API сипаттамасы және қауіпсіздік](docs/03_api_and_security.md)
- [5–6 кезеңдер: Тестілеу нәтижелері, Postman, Docker және GitHub Actions](docs/04_testing_and_ci.md)
- [7-кезең: Қорғау материалдары — презентация құрылымы, сөйлеу мәтіні, демонстрация сценарийі және сұрақ-жауап](docs/05_defense_materials.md)
- [PostgreSQL DDL схемасы](db/schema.sql)
- [Postman коллекциясы](postman/student_trajectory_api.postman_collection.json) және [орта файлы](postman/local.postman_environment.json)
