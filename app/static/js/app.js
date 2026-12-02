/**
 * Основная клиентская логика портала «Система управления индивидуальной учебной траекторией студента».
 * Все отображаемые данные загружаются напрямую из REST API и базы данных PostgreSQL.
 */
(() => {
  const state = {
    user: null,
    activePage: null,
    semesters: [],
    courses: [],
    myPlan: [],
    myAnalytics: null,
    myRecommendations: null,
    users: [],
    assignments: [],
    selectedStudentId: null,
    selectedStudentPlan: [],
    selectedStudentAnalytics: null,
    catalogSearch: "",
    catalogCategory: "",
    chartMode: "courses",
  };

  // ---------- Вспомогательные функции ----------
  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function getInitials(fullName) {
    const parts = String(fullName || "")
      .trim()
      .split(/\s+/)
      .filter(Boolean);
    if (!parts.length) return "УТ";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }

  function formatStatusBadge(status) {
    if (status === "passed") return '<span class="badge badge-passed">Зачтено</span>';
    if (status === "debt") return '<span class="badge badge-debt">Задолженность</span>';
    return '<span class="badge badge-planned">Запланировано</span>';
  }

  function formatAvg(avg) {
    return avg === null || avg === undefined ? "—" : `${avg}`;
  }

  function showToast(message, type = "info") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transition = "opacity 220ms ease";
      setTimeout(() => toast.remove(), 240);
    }, 4200);
  }

  function showAuthAlert(message, type = "error") {
    const box = document.getElementById("auth-alert");
    box.textContent = message;
    box.className = `alert alert-${type}`;
  }

  function hideAuthAlert() {
    const box = document.getElementById("auth-alert");
    box.className = "alert hidden";
    box.textContent = "";
  }

  function closeMobileSidebar() {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-backdrop").classList.add("hidden");
  }

  function openMobileSidebar() {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("sidebar-backdrop").classList.remove("hidden");
  }

  function handleApiError(error) {
    if (error && error.status === 401 && state.user) {
      logout("Срок действия сессии истёк. Пожалуйста, войдите снова.");
      return;
    }
    showToast(error?.message || "Произошла ошибка при обращении к серверу.", "error");
  }

  // ---------- Переключение вкладок авторизации ----------
  function switchAuthTab(mode) {
    const isLogin = mode === "login";
    document.getElementById("tab-login").classList.toggle("active", isLogin);
    document.getElementById("tab-register").classList.toggle("active", !isLogin);
    document.getElementById("tab-login").setAttribute("aria-selected", String(isLogin));
    document.getElementById("tab-register").setAttribute("aria-selected", String(!isLogin));
    document.getElementById("login-form").classList.toggle("hidden", !isLogin);
    document.getElementById("register-form").classList.toggle("hidden", isLogin);
  }

  function showAuthScreen(message = null, type = "info") {
    document.getElementById("portal-shell").classList.add("hidden");
    document.getElementById("auth-screen").classList.remove("hidden");
    if (message) {
      showAuthAlert(message, type);
    } else {
      hideAuthAlert();
    }
  }

  function showPortalShell() {
    document.getElementById("auth-screen").classList.add("hidden");
    document.getElementById("portal-shell").classList.remove("hidden");
  }

  function logout(message = null) {
    ApiClient.clearToken();
    state.user = null;
    state.activePage = null;
    state.selectedStudentId = null;
    closeMobileSidebar();
    switchAuthTab("login");
    showAuthScreen(message, "info");
  }

  // ---------- Навигация по ролям ----------
  function getNavConfigForRole(role) {
    if (role === "student") {
      return [
        { section: "Личный кабинет студента" },
        { id: "student-dashboard", label: "Главная" },
        { id: "student-catalog", label: "Каталог дисциплин" },
        { id: "student-plan", label: "Учебный план" },
        { id: "student-grades", label: "Оценки и график" },
        { id: "student-recommendations", label: "Рекомендации" },
      ];
    }
    if (role === "teacher") {
      return [
        { section: "Кабинет преподавателя" },
        { id: "teacher-students", label: "Мои студенты" },
        { id: "teacher-grading", label: "Учебный план и оценки" },
        { id: "shared-catalog-view", label: "Каталог дисциплин" },
      ];
    }
    return [
      { section: "Администрирование" },
      { id: "admin-users", label: "Пользователи и роли" },
      { id: "admin-assignments", label: "Закрепление преподавателей" },
      { id: "admin-courses", label: "Каталог дисциплин" },
      { id: "teacher-grading", label: "Оценивание студентов" },
    ];
  }

  function renderSidebar() {
    const user = state.user;
    document.getElementById("user-avatar").textContent = getInitials(user.full_name);
    document.getElementById("user-full-name").textContent = user.full_name;
    document.getElementById("user-role-badge").textContent = user.role_name;
    document.getElementById("topbar-email").textContent = user.email;

    const nav = document.getElementById("sidebar-nav");
    const items = getNavConfigForRole(user.role);
    const debtsCount = state.myAnalytics?.debts_count || 0;

    nav.innerHTML = items
      .map((item) => {
        if (item.section) {
          return `<div class="nav-section-label">${escapeHtml(item.section)}</div>`;
        }
        const activeClass = state.activePage === item.id ? "active" : "";
        const badge =
          item.id === "student-grades" && debtsCount > 0
            ? `<span class="nav-badge" title="Академические задолженности">${debtsCount}</span>`
            : "";
        return `
          <button class="nav-item ${activeClass}" data-page="${item.id}" type="button">
            <span>${escapeHtml(item.label)}</span>
            ${badge}
          </button>
        `;
      })
      .join("");

    nav.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        closeMobileSidebar();
        navigateTo(btn.getAttribute("data-page"));
      });
    });
  }

  function setPageHeader(title, subtitle) {
    document.getElementById("page-title").textContent = title;
    document.getElementById("page-subtitle").textContent = subtitle;
  }

  async function navigateTo(pageId) {
    state.activePage = pageId;
    renderSidebar();

    const container = document.getElementById("page-content");
    container.innerHTML = `<div class="card"><p style="margin:0;color:var(--text-muted)">Загрузка данных...</p></div>`;

    try {
      switch (pageId) {
        case "student-dashboard":
          await renderStudentDashboard();
          break;
        case "student-catalog":
          await renderStudentCatalog();
          break;
        case "student-plan":
          await renderStudentPlan();
          break;
        case "student-grades":
          await renderStudentGrades();
          break;
        case "student-recommendations":
          await renderStudentRecommendations();
          break;
        case "teacher-students":
          await renderTeacherStudents();
          break;
        case "teacher-grading":
          await renderGradingWorkspace();
          break;
        case "shared-catalog-view":
          await renderReadOnlyCatalog();
          break;
        case "admin-users":
          await renderAdminUsers();
          break;
        case "admin-assignments":
          await renderAdminAssignments();
          break;
        case "admin-courses":
          await renderAdminCourses();
          break;
        default:
          container.innerHTML = `<div class="card"><p>Раздел не найден.</p></div>`;
      }
    } catch (error) {
      handleApiError(error);
    }
  }

  // ==========================================================================
  // ЭКРАНЫ СТУДЕНТА
  // ==========================================================================
  async function loadStudentCoreData() {
    const [semesters, plan, analytics, recommendations] = await Promise.all([
      ApiClient.getSemesters(),
      ApiClient.getMyStudyPlan(),
      ApiClient.getMyAnalytics(),
      ApiClient.getMyRecommendations(),
    ]);
    state.semesters = semesters;
    state.myPlan = plan;
    state.myAnalytics = analytics;
    state.myRecommendations = recommendations;
    renderSidebar();
  }

  async function renderStudentDashboard() {
    setPageHeader(
      "Главная — Личный кабинет студента",
      "Сводка по индивидуальной учебной траектории, кредитам и успеваемости"
    );
    await loadStudentCoreData();

    const a = state.myAnalytics;
    const rec = state.myRecommendations;
    const progressPct =
      a.planned_credits > 0 ? Math.min(100, Math.round((a.earned_credits / a.planned_credits) * 100)) : 0;

    const topRecs = (rec.recommendations || []).slice(0, 3);

    const container = document.getElementById("page-content");
    container.innerHTML = `
      <section class="kpi-grid">
        <article class="kpi-card">
          <div class="kpi-label">Дисциплин в плане</div>
          <div class="kpi-value">${a.total_courses}</div>
          <div class="kpi-sub">Оценено: ${a.graded_courses}, зачтено: ${a.passed_courses}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Запланировано кредитов</div>
          <div class="kpi-value">${a.planned_credits}</div>
          <div class="kpi-sub">По всем выбранным семестрам</div>
        </article>
        <article class="kpi-card success">
          <div class="kpi-label">Получено кредитов</div>
          <div class="kpi-value">${a.earned_credits}</div>
          <div class="kpi-sub">За дисциплины с оценкой ≥ ${a.passing_score_rule}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Средний балл</div>
          <div class="kpi-value">${formatAvg(a.average_score)}</div>
          <div class="kpi-sub">${a.graded_courses > 0 ? "По выставленным оценкам" : "Оценки ещё не выставлены"}</div>
        </article>
        <article class="kpi-card ${a.debts_count > 0 ? "danger" : "success"}">
          <div class="kpi-label">Задолженности</div>
          <div class="kpi-value">${a.debts_count}</div>
          <div class="kpi-sub">${a.debts_count > 0 ? `Оценка ниже ${a.passing_score_rule} баллов` : "Академических долгов нет"}</div>
        </article>
      </section>

      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Прогресс освоения запланированных кредитов</h2>
            <p class="card-description">Освоено ${a.earned_credits} из ${a.planned_credits} запланированных кредитов (${progressPct}%)</p>
          </div>
          <div class="inline-controls">
            <button class="btn btn-primary btn-sm" id="dash-go-catalog" type="button">Выбрать дисциплины</button>
            <button class="btn btn-secondary btn-sm" id="dash-go-plan" type="button">Открыть учебный план</button>
          </div>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:${progressPct}%"></div>
        </div>
      </section>

      <div class="two-col-grid">
        <section class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Распределение по семестрам</h2>
              <p class="card-description">Нагрузка и средний балл по выбранным семестрам</p>
            </div>
          </div>
          ${
            a.by_semester.length
              ? `
                <div class="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Семестр</th>
                        <th>Дисциплин</th>
                        <th>Кредиты</th>
                        <th>Ср. балл</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${a.by_semester
                        .map(
                          (s) => `
                          <tr>
                            <td><strong>${escapeHtml(s.semester_title)}</strong></td>
                            <td>${s.courses_count}</td>
                            <td>${s.earned_credits} / ${s.planned_credits}</td>
                            <td>${formatAvg(s.average_score)}</td>
                          </tr>
                        `
                        )
                        .join("")}
                    </tbody>
                  </table>
                </div>
              `
              : `
                <div class="empty-state">
                  <h3>Учебный план пока пуст</h3>
                  <p>Вы ещё не выбрали ни одной дисциплины. Перейдите в каталог, чтобы сформировать траекторию.</p>
                </div>
              `
          }
        </section>

        <section class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Актуальные рекомендации</h2>
              <p class="card-description">${escapeHtml(rec.summary)}</p>
            </div>
            <button class="btn btn-secondary btn-sm" id="dash-go-recs" type="button">Все рекомендации</button>
          </div>
          ${
            topRecs.length
              ? `
                <div class="rec-list">
                  ${topRecs
                    .map(
                      (r) => `
                      <div class="rec-card ${r.type === "close_debt" ? "rec-debt" : r.type === "strong_category" ? "rec-strong" : ""}">
                        <div class="rec-body">
                          <div class="course-meta-row" style="margin-bottom:4px">
                            <span class="course-code">${escapeHtml(r.course.code)}</span>
                            <span class="badge ${r.type === "close_debt" ? "badge-debt" : r.priority === "high" ? "badge-passed" : "badge-primary"}">
                              ${r.type === "close_debt" ? "Закрыть долг" : r.priority === "high" ? "Высокий приоритет" : "Рекомендуется"}
                            </span>
                          </div>
                          <strong>${escapeHtml(r.course.title)}</strong>
                          <p class="rec-reason">${escapeHtml(r.reason)}</p>
                        </div>
                      </div>
                    `
                    )
                    .join("")}
                </div>
              `
              : `<div class="empty-state"><h3>Рекомендаций пока нет</h3><p>${escapeHtml(rec.summary)}</p></div>`
          }
        </section>
      </div>
    `;

    document.getElementById("dash-go-catalog").addEventListener("click", () => navigateTo("student-catalog"));
    document.getElementById("dash-go-plan").addEventListener("click", () => navigateTo("student-plan"));
    document.getElementById("dash-go-recs").addEventListener("click", () => navigateTo("student-recommendations"));
  }

  async function renderStudentCatalog() {
    setPageHeader(
      "Каталог учебных дисциплин",
      "Ищите дисциплины по названию или коду и добавляйте их в нужный семестр"
    );

    const [semesters, allCourses, plan] = await Promise.all([
      ApiClient.getSemesters(),
      ApiClient.getCourses(),
      ApiClient.getMyStudyPlan(),
    ]);
    state.semesters = semesters;
    state.courses = allCourses;
    state.myPlan = plan;

    const categories = [...new Set(allCourses.map((c) => c.category))].sort();

    const container = document.getElementById("page-content");
    container.innerHTML = `
      <section class="card">
        <div class="filter-bar">
          <input
            id="catalog-search-input"
            type="search"
            placeholder="Поиск по названию или коду дисциплины..."
            value="${escapeHtml(state.catalogSearch)}"
          >
          <select id="catalog-category-select">
            <option value="">Все категории</option>
            ${categories
              .map(
                (cat) =>
                  `<option value="${escapeHtml(cat)}" ${state.catalogCategory === cat ? "selected" : ""}>${escapeHtml(cat)}</option>`
              )
              .join("")}
          </select>
          <button id="catalog-reset-btn" class="btn btn-secondary" type="button">Сбросить</button>
        </div>
        <div id="catalog-results"></div>
      </section>
    `;

    async function refreshCatalogCards() {
      const resultsEl = document.getElementById("catalog-results");
      const filtered = await ApiClient.getCourses({
        search: state.catalogSearch,
        category: state.catalogCategory,
      });

      const planByCourseId = new Map(state.myPlan.map((p) => [p.course.id, p]));

      if (!filtered.length) {
        resultsEl.innerHTML = `
          <div class="empty-state">
            <h3>${allCourses.length ? "Ничего не найдено" : "Каталог дисциплин пока пуст"}</h3>
            <p>${
              allCourses.length
                ? "Попробуйте изменить поисковый запрос или выбрать другую категорию."
                : "Администратор ещё не добавил дисциплины в каталог."
            }</p>
          </div>
        `;
        return;
      }

      const semesterOptions = state.semesters
        .map((s) => `<option value="${s.id}">${escapeHtml(s.title)}</option>`)
        .join("");

      resultsEl.innerHTML = `
        <div class="catalog-grid">
          ${filtered
            .map((course) => {
              const existing = planByCourseId.get(course.id);
              return `
                <article class="course-card">
                  <div>
                    <div class="course-meta-row">
                      <span class="course-code">${escapeHtml(course.code)}</span>
                      <span class="badge badge-neutral">${course.credits} кр.</span>
                    </div>
                    <h3 class="course-title">${escapeHtml(course.title)}</h3>
                    <div style="margin-bottom:8px"><span class="badge badge-primary">${escapeHtml(course.category)}</span></div>
                    <p class="course-desc">${escapeHtml(course.description || "Описание дисциплины не указано.")}</p>
                  </div>
                  <div class="course-actions">
                    ${
                      existing
                        ? `<span class="badge badge-passed" style="width:100%;justify-content:center;padding:8px">В вашем плане (${escapeHtml(existing.semester.title)})</span>`
                        : `
                          <select class="semester-picker" data-course-id="${course.id}" aria-label="Выбор семестра">
                            ${semesterOptions}
                          </select>
                          <button class="btn btn-primary btn-sm add-plan-btn" data-course-id="${course.id}" type="button">
                            Добавить
                          </button>
                        `
                    }
                  </div>
                </article>
              `;
            })
            .join("")}
        </div>
      `;

      resultsEl.querySelectorAll(".add-plan-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const courseId = Number(btn.getAttribute("data-course-id"));
          const select = resultsEl.querySelector(`.semester-picker[data-course-id="${courseId}"]`);
          const semesterId = Number(select.value);
          btn.disabled = true;
          try {
            const added = await ApiClient.addToStudyPlan({
              course_id: courseId,
              semester_id: semesterId,
            });
            state.myPlan.push(added);
            showToast(`Дисциплина «${added.course.title}» добавлена в ${added.semester.title}.`, "success");
            await refreshCatalogCards();
          } catch (error) {
            btn.disabled = false;
            handleApiError(error);
          }
        });
      });
    }

    let debounceTimer = null;
    document.getElementById("catalog-search-input").addEventListener("input", (e) => {
      state.catalogSearch = e.target.value;
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(refreshCatalogCards, 220);
    });

    document.getElementById("catalog-category-select").addEventListener("change", (e) => {
      state.catalogCategory = e.target.value;
      refreshCatalogCards();
    });

    document.getElementById("catalog-reset-btn").addEventListener("click", () => {
      state.catalogSearch = "";
      state.catalogCategory = "";
      document.getElementById("catalog-search-input").value = "";
      document.getElementById("catalog-category-select").value = "";
      refreshCatalogCards();
    });

    await refreshCatalogCards();
  }

  async function renderStudentPlan() {
    setPageHeader(
      "Индивидуальный учебный план",
      "Выбранные дисциплины по семестрам, статусы прохождения и контроль кредитов"
    );
    await loadStudentCoreData();

    const a = state.myAnalytics;
    const items = state.myPlan;
    const container = document.getElementById("page-content");

    if (!items.length) {
      container.innerHTML = `
        <section class="card">
          <div class="empty-state">
            <h3>Ваш учебный план пока пуст</h3>
            <p>Вы ещё не выбрали ни одной дисциплины. Откройте каталог и добавьте дисциплины в нужные семестры.</p>
            <button id="empty-plan-go-catalog" class="btn btn-primary" type="button">Перейти в каталог дисциплин</button>
          </div>
        </section>
      `;
      document.getElementById("empty-plan-go-catalog").addEventListener("click", () => navigateTo("student-catalog"));
      return;
    }

    // Группируем по семестрам
    const bySemester = new Map();
    for (const item of items) {
      const key = item.semester.number;
      if (!bySemester.has(key)) {
        bySemester.set(key, { semester: item.semester, entries: [] });
      }
      bySemester.get(key).entries.push(item);
    }

    const semesterBlocks = [...bySemester.values()]
      .sort((x, y) => x.semester.number - y.semester.number)
      .map(({ semester, entries }) => {
        const semPlanned = entries.reduce((sum, e) => sum + e.course.credits, 0);
        const semEarned = entries.reduce((sum, e) => sum + (e.status === "passed" ? e.course.credits : 0), 0);
        return `
          <section class="card">
            <div class="card-header">
              <div>
                <h2 class="card-title">${escapeHtml(semester.title)}</h2>
                <p class="card-description">${escapeHtml(semester.academic_year)} · Запланировано кредитов: ${semPlanned}, получено: ${semEarned}</p>
              </div>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Код</th>
                    <th>Дисциплина</th>
                    <th>Категория</th>
                    <th>Кредиты</th>
                    <th>Оценка</th>
                    <th>Статус</th>
                    <th>Действие</th>
                  </tr>
                </thead>
                <tbody>
                  ${entries
                    .map(
                      (item) => `
                      <tr>
                        <td><span class="course-code">${escapeHtml(item.course.code)}</span></td>
                        <td><strong>${escapeHtml(item.course.title)}</strong></td>
                        <td>${escapeHtml(item.course.category)}</td>
                        <td>${item.course.credits}</td>
                        <td>${item.grade ? `<strong>${item.grade.score}</strong> / 100` : "Не выставлена"}</td>
                        <td>${formatStatusBadge(item.status)}</td>
                        <td>
                          ${
                            item.can_delete
                              ? `<button class="btn btn-danger-outline btn-sm delete-plan-btn" data-item-id="${item.id}" type="button">Удалить</button>`
                              : `<span class="field-hint">Оценка выставлена</span>`
                          }
                        </td>
                      </tr>
                    `
                    )
                    .join("")}
                </tbody>
              </table>
            </div>
          </section>
        `;
      })
      .join("");

    container.innerHTML = `
      <section class="kpi-grid">
        <article class="kpi-card">
          <div class="kpi-label">Всего дисциплин</div>
          <div class="kpi-value">${a.total_courses}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Запланировано кредитов</div>
          <div class="kpi-value">${a.planned_credits}</div>
        </article>
        <article class="kpi-card success">
          <div class="kpi-label">Получено кредитов</div>
          <div class="kpi-value">${a.earned_credits}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Средний балл</div>
          <div class="kpi-value">${formatAvg(a.average_score)}</div>
        </article>
      </section>
      ${semesterBlocks}
    `;

    container.querySelectorAll(".delete-plan-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const itemId = Number(btn.getAttribute("data-item-id"));
        btn.disabled = true;
        try {
          const res = await ApiClient.deleteFromStudyPlan(itemId);
          showToast(res.detail, "success");
          await renderStudentPlan();
        } catch (error) {
          btn.disabled = false;
          handleApiError(error);
        }
      });
    });
  }

  async function renderStudentGrades() {
    setPageHeader(
      "Оценки, задолженности и график успеваемости",
      "Анализ выставленных баллов (условный проходной порог учебного проекта — 50 баллов)"
    );
    await loadStudentCoreData();

    const a = state.myAnalytics;
    const gradedItems = state.myPlan.filter((i) => i.grade !== null);

    const container = document.getElementById("page-content");
    container.innerHTML = `
      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">График успеваемости</h2>
            <p class="card-description">Пунктирная красная линия отмечает условный проходной порог (${a.passing_score_rule} баллов)</p>
          </div>
          <div class="chart-toolbar">
            <button id="chart-mode-courses" class="btn btn-sm ${state.chartMode === "courses" ? "btn-primary" : "btn-secondary"}" type="button">
              По дисциплинам
            </button>
            <button id="chart-mode-semesters" class="btn btn-sm ${state.chartMode === "semesters" ? "btn-primary" : "btn-secondary"}" type="button">
              Средний по семестрам
            </button>
          </div>
        </div>
        <div id="performance-chart-root"></div>
      </section>

      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Академические задолженности</h2>
            <p class="card-description">Дисциплины с выставленной оценкой ниже ${a.passing_score_rule} баллов</p>
          </div>
          <span class="badge ${a.debts_count > 0 ? "badge-debt" : "badge-passed"}">
            ${a.debts_count > 0 ? `Задолженностей: ${a.debts_count}` : "Задолженностей нет"}
          </span>
        </div>
        ${
          a.debts.length
            ? `
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Код</th>
                      <th>Дисциплина</th>
                      <th>Семестр</th>
                      <th>Оценка</th>
                      <th>Комментарий преподавателя</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${a.debts
                      .map(
                        (d) => `
                        <tr>
                          <td><span class="course-code">${escapeHtml(d.course.code)}</span></td>
                          <td><strong>${escapeHtml(d.course.title)}</strong></td>
                          <td>${escapeHtml(d.semester.title)}</td>
                          <td><span class="badge badge-debt">${d.grade.score} / 100</span></td>
                          <td>${escapeHtml(d.grade.comment || "—")}</td>
                        </tr>
                      `
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            `
            : `<div class="alert alert-success" style="margin-bottom:0">Академических задолженностей нет. Все оценённые дисциплины сданы успешно или оценки ещё ожидаются.</div>`
        }
      </section>

      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Ведомость оценок</h2>
            <p class="card-description">Средний балл: ${formatAvg(a.average_score)} · Получено кредитов: ${a.earned_credits} из ${a.planned_credits}</p>
          </div>
        </div>
        ${
          gradedItems.length
            ? `
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Семестр</th>
                      <th>Дисциплина</th>
                      <th>Кредиты</th>
                      <th>Оценка</th>
                      <th>Статус</th>
                      <th>Преподаватель</th>
                      <th>Комментарий</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${gradedItems
                      .map(
                        (item) => `
                        <tr>
                          <td>${escapeHtml(item.semester.title)}</td>
                          <td><strong>${escapeHtml(item.course.title)}</strong></td>
                          <td>${item.course.credits}</td>
                          <td><strong>${item.grade.score}</strong> / 100</td>
                          <td>${formatStatusBadge(item.status)}</td>
                          <td>${escapeHtml(item.grade.graded_by_name || "—")}</td>
                          <td>${escapeHtml(item.grade.comment || "—")}</td>
                        </tr>
                      `
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            `
            : `
              <div class="empty-state">
                <h3>Оценки пока не выставлены</h3>
                <p>Как только преподаватель или администратор выставит оценки по дисциплинам вашего плана, они появятся в ведомости.</p>
              </div>
            `
        }
      </section>
    `;

    const chartRoot = document.getElementById("performance-chart-root");
    PerformanceChart.render(chartRoot, { mode: state.chartMode, analytics: a });

    document.getElementById("chart-mode-courses").addEventListener("click", () => {
      state.chartMode = "courses";
      renderStudentGrades();
    });
    document.getElementById("chart-mode-semesters").addEventListener("click", () => {
      state.chartMode = "semesters";
      renderStudentGrades();
    });
  }

  async function renderStudentRecommendations() {
    setPageHeader(
      "Рекомендации дисциплин",
      "Подбор на основе прозрачного набора учебных правил (без ИИ)"
    );
    await loadStudentCoreData();

    const rec = state.myRecommendations;
    const semesterOptions = state.semesters
      .map((s) => `<option value="${s.id}">${escapeHtml(s.title)}</option>`)
      .join("");

    const container = document.getElementById("page-content");
    container.innerHTML = `
      <div class="alert ${rec.has_debts ? "alert-warning" : "alert-info"}" style="margin-bottom:0">
        <strong>Принцип формирования:</strong> ${escapeHtml(rec.algorithm_note)}<br>
        ${escapeHtml(rec.summary)}
      </div>

      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Список рекомендаций</h2>
            <p class="card-description">${rec.has_debts ? "Приоритет отдан закрытию академических задолженностей" : "Дисциплины отсортированы с учётом ваших сильных категорий"}</p>
          </div>
        </div>
        ${
          rec.recommendations.length
            ? `
              <div class="rec-list">
                ${rec.recommendations
                  .map(
                    (item) => `
                    <article class="rec-card ${item.type === "close_debt" ? "rec-debt" : item.type === "strong_category" ? "rec-strong" : ""}">
                      <div class="rec-body">
                        <div class="course-meta-row" style="justify-content:flex-start;gap:8px;flex-wrap:wrap">
                          <span class="course-code">${escapeHtml(item.course.code)}</span>
                          <span class="badge badge-primary">${escapeHtml(item.course.category)}</span>
                          <span class="badge badge-neutral">${item.course.credits} кр.</span>
                          <span class="badge ${item.type === "close_debt" ? "badge-debt" : item.priority === "high" ? "badge-passed" : "badge-planned"}">
                            ${
                              item.type === "close_debt"
                                ? "Первоочередно: закрыть долг"
                                : item.priority === "high"
                                ? "Высокий приоритет"
                                : "Расширение профиля"
                            }
                          </span>
                        </div>
                        <h3 class="course-title" style="margin-top:6px">${escapeHtml(item.course.title)}</h3>
                        <p class="rec-reason">${escapeHtml(item.reason)}</p>
                      </div>
                      <div class="rec-action-box">
                        ${
                          item.type === "close_debt"
                            ? `<span class="badge badge-debt">Оценка: ${item.current_score} / 100 (${escapeHtml(item.semester_title || "")})</span>`
                            : `
                              <select class="rec-sem-select" data-course-id="${item.course.id}" style="width:145px" aria-label="Семестр">
                                ${semesterOptions}
                              </select>
                              <button class="btn btn-primary btn-sm rec-add-btn" data-course-id="${item.course.id}" type="button">
                                Добавить в план
                              </button>
                            `
                        }
                      </div>
                    </article>
                  `
                  )
                  .join("")}
              </div>
            `
            : `
              <div class="empty-state">
                <h3>Рекомендаций к добавлению нет</h3>
                <p>${escapeHtml(rec.summary)}</p>
              </div>
            `
        }
      </section>
    `;

    container.querySelectorAll(".rec-add-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const courseId = Number(btn.getAttribute("data-course-id"));
        const sel = container.querySelector(`.rec-sem-select[data-course-id="${courseId}"]`);
        const semesterId = Number(sel.value);
        btn.disabled = true;
        try {
          const added = await ApiClient.addToStudyPlan({
            course_id: courseId,
            semester_id: semesterId,
          });
          showToast(`Дисциплина «${added.course.title}» добавлена в ${added.semester.title}.`, "success");
          await renderStudentRecommendations();
        } catch (error) {
          btn.disabled = false;
          handleApiError(error);
        }
      });
    });
  }

  // ==========================================================================
  // ЭКРАНЫ ПРЕПОДАВАТЕЛЯ (и общий просмотр каталога)
  // ==========================================================================
  async function renderTeacherStudents() {
    setPageHeader(
      "Мои студенты",
      "Список студентов, закреплённых за вами администратором"
    );

    const students = await ApiClient.getUsers();
    state.users = students;

    const container = document.getElementById("page-content");
    if (!students.length) {
      container.innerHTML = `
        <section class="card">
          <div class="empty-state">
            <h3>За вами пока не закреплено ни одного студента</h3>
            <p>В соответствии с моделью разграничения доступа преподаватель видит только закреплённых за ним студентов. Обратитесь к администратору для назначения.</p>
          </div>
        </section>
      `;
      return;
    }

    container.innerHTML = `
      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Закреплённые студенты (${students.length})</h2>
            <p class="card-description">Откройте учебный план студента, чтобы просмотреть выбранные дисциплины и выставить оценки</p>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Студент</th>
                <th>Email</th>
                <th>Дисциплин</th>
                <th>Кредиты (получ./план)</th>
                <th>Средний балл</th>
                <th>Задолженности</th>
                <th>Действие</th>
              </tr>
            </thead>
            <tbody>
              ${students
                .map(
                  (s) => `
                  <tr>
                    <td><strong>${escapeHtml(s.full_name)}</strong></td>
                    <td>${escapeHtml(s.email)}</td>
                    <td>${s.courses_count}</td>
                    <td>${s.earned_credits} / ${s.planned_credits}</td>
                    <td>${formatAvg(s.average_score)}</td>
                    <td>
                      <span class="badge ${s.debts_count > 0 ? "badge-debt" : "badge-passed"}">
                        ${s.debts_count}
                      </span>
                    </td>
                    <td>
                      <button class="btn btn-primary btn-sm open-student-btn" data-student-id="${s.id}" type="button">
                        Открыть план
                      </button>
                    </td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </section>
    `;

    container.querySelectorAll(".open-student-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedStudentId = Number(btn.getAttribute("data-student-id"));
        navigateTo("teacher-grading");
      });
    });
  }

  async function renderGradingWorkspace() {
    const isAdmin = state.user.role === "admin";
    setPageHeader(
      isAdmin ? "Оценивание студентов" : "Учебный план и выставление оценок",
      "Выставляйте и корректируйте оценки от 0 до 100 баллов (≥ 50 — зачтено, < 50 — задолженность)"
    );

    const allAccessibleUsers = await ApiClient.getUsers();
    const students = allAccessibleUsers.filter((u) => u.role === "student");
    state.users = allAccessibleUsers;

    const container = document.getElementById("page-content");
    if (!students.length) {
      container.innerHTML = `
        <section class="card">
          <div class="empty-state">
            <h3>Нет доступных студентов</h3>
            <p>${
              isAdmin
                ? "В системе пока нет зарегистрированных студентов."
                : "Администратор ещё не закрепил за вами студентов."
            }</p>
          </div>
        </section>
      `;
      return;
    }

    if (!state.selectedStudentId || !students.some((s) => s.id === state.selectedStudentId)) {
      state.selectedStudentId = students[0].id;
    }

    const [plan, analytics] = await Promise.all([
      ApiClient.getStudentStudyPlan(state.selectedStudentId),
      ApiClient.getStudentAnalytics(state.selectedStudentId),
    ]);
    state.selectedStudentPlan = plan;
    state.selectedStudentAnalytics = analytics;

    container.innerHTML = `
      <section class="card">
        <div class="card-header" style="margin-bottom:0;align-items:center">
          <div style="flex:1;min-width:220px">
            <label for="grading-student-select" style="display:block;font-size:13px;font-weight:600;margin-bottom:6px">
              Выберите студента
            </label>
            <select id="grading-student-select">
              ${students
                .map(
                  (s) =>
                    `<option value="${s.id}" ${s.id === state.selectedStudentId ? "selected" : ""}>${escapeHtml(s.full_name)} (${escapeHtml(s.email)})</option>`
                )
                .join("")}
            </select>
          </div>
        </div>
      </section>

      <section class="kpi-grid">
        <article class="kpi-card">
          <div class="kpi-label">Дисциплин в плане</div>
          <div class="kpi-value">${analytics.total_courses}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Запланировано кредитов</div>
          <div class="kpi-value">${analytics.planned_credits}</div>
        </article>
        <article class="kpi-card success">
          <div class="kpi-label">Получено кредитов</div>
          <div class="kpi-value">${analytics.earned_credits}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Средний балл</div>
          <div class="kpi-value">${formatAvg(analytics.average_score)}</div>
        </article>
        <article class="kpi-card ${analytics.debts_count > 0 ? "danger" : "success"}">
          <div class="kpi-label">Задолженности</div>
          <div class="kpi-value">${analytics.debts_count}</div>
        </article>
      </section>

      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Учебный план студента: ${escapeHtml(analytics.student_name)}</h2>
            <p class="card-description">Введите балл от 0 до 100 и нажмите «Сохранить» для немедленного пересчёта кредитов и статуса</p>
          </div>
        </div>
        ${
          plan.length
            ? `
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Семестр</th>
                      <th>Дисциплина</th>
                      <th>Кредиты</th>
                      <th>Статус</th>
                      <th>Оценка (0–100)</th>
                      <th>Комментарий</th>
                      <th>Действие</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${plan
                      .map(
                        (item) => `
                        <tr>
                          <td>${escapeHtml(item.semester.title)}</td>
                          <td>
                            <span class="course-code">${escapeHtml(item.course.code)}</span>
                            <div style="margin-top:4px"><strong>${escapeHtml(item.course.title)}</strong></div>
                          </td>
                          <td>${item.course.credits}</td>
                          <td>${formatStatusBadge(item.status)}</td>
                          <td>
                            <input
                              type="number"
                              min="0"
                              max="100"
                              step="1"
                              class="score-input"
                              id="score-input-${item.id}"
                              value="${item.grade ? item.grade.score : ""}"
                              placeholder="0–100"
                            >
                          </td>
                          <td>
                            <input
                              type="text"
                              class="comment-input"
                              id="comment-input-${item.id}"
                              value="${escapeHtml(item.grade?.comment || "")}"
                              placeholder="Комментарий (необязательно)"
                            >
                          </td>
                          <td>
                            <button class="btn btn-primary btn-sm save-grade-btn" data-item-id="${item.id}" type="button">
                              Сохранить
                            </button>
                          </td>
                        </tr>
                      `
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            `
            : `
              <div class="empty-state">
                <h3>Студент ещё не выбрал дисциплины</h3>
                <p>Учебный план этого студента пока пуст. После выбора дисциплин студентом здесь появится возможность выставлять оценки.</p>
              </div>
            `
        }
      </section>
    `;

    document.getElementById("grading-student-select").addEventListener("change", (e) => {
      state.selectedStudentId = Number(e.target.value);
      renderGradingWorkspace();
    });

    container.querySelectorAll(".save-grade-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const itemId = Number(btn.getAttribute("data-item-id"));
        const scoreRaw = document.getElementById(`score-input-${itemId}`).value.trim();
        const comment = document.getElementById(`comment-input-${itemId}`).value.trim();

        if (scoreRaw === "" || Number.isNaN(Number(scoreRaw))) {
          showToast("Введите оценку от 0 до 100.", "warning");
          return;
        }
        const score = Number(scoreRaw);
        if (!Number.isInteger(score) || score < 0 || score > 100) {
          showToast("Оценка должна быть целым числом от 0 до 100.", "warning");
          return;
        }

        btn.disabled = true;
        try {
          const updated = await ApiClient.upsertGrade(itemId, { score, comment });
          showToast(
            `Оценка ${updated.grade.score} по дисциплине «${updated.course.title}» сохранена.`,
            "success"
          );
          await renderGradingWorkspace();
        } catch (error) {
          btn.disabled = false;
          handleApiError(error);
        }
      });
    });
  }

  async function renderReadOnlyCatalog() {
    setPageHeader("Каталог учебных дисциплин", "Справочный просмотр всех доступных дисциплин");
    const courses = await ApiClient.getCourses();
    const container = document.getElementById("page-content");

    if (!courses.length) {
      container.innerHTML = `
        <section class="card">
          <div class="empty-state">
            <h3>Каталог дисциплин пуст</h3>
            <p>Администратор ещё не добавил дисциплины в систему.</p>
          </div>
        </section>
      `;
      return;
    }

    container.innerHTML = `
      <section class="card">
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Код</th>
                <th>Название</th>
                <th>Категория</th>
                <th>Кредиты</th>
                <th>Описание</th>
              </tr>
            </thead>
            <tbody>
              ${courses
                .map(
                  (c) => `
                  <tr>
                    <td><span class="course-code">${escapeHtml(c.code)}</span></td>
                    <td><strong>${escapeHtml(c.title)}</strong></td>
                    <td>${escapeHtml(c.category)}</td>
                    <td>${c.credits}</td>
                    <td>${escapeHtml(c.description || "—")}</td>
                  </tr>
                `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </section>
    `;
  }

  // ==========================================================================
  // ЭКРАНЫ АДМИНИСТРАТОРА
  // ==========================================================================
  async function renderAdminUsers() {
    setPageHeader(
      "Пользователи и управление ролями",
      "Назначайте роли преподавателей и администраторов, просматривайте учебные планы студентов"
    );

    const users = await ApiClient.getUsers();
    state.users = users;

    const studentsCount = users.filter((u) => u.role === "student").length;
    const teachersCount = users.filter((u) => u.role === "teacher").length;
    const adminsCount = users.filter((u) => u.role === "admin").length;

    const container = document.getElementById("page-content");
    container.innerHTML = `
      <section class="kpi-grid">
        <article class="kpi-card">
          <div class="kpi-label">Всего пользователей</div>
          <div class="kpi-value">${users.length}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Студентов</div>
          <div class="kpi-value">${studentsCount}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Преподавателей</div>
          <div class="kpi-value">${teachersCount}</div>
        </article>
        <article class="kpi-card">
          <div class="kpi-label">Администраторов</div>
          <div class="kpi-value">${adminsCount}</div>
        </article>
      </section>

      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Список пользователей</h2>
            <p class="card-description">Преподаватель получает доступ к студентам после закрепления в разделе «Закрепление преподавателей»</p>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Пользователь</th>
                <th>Email</th>
                <th>Текущая роль</th>
                <th>Сводка (для студентов)</th>
                <th>Назначить роль</th>
                <th>План / Оценки</th>
              </tr>
            </thead>
            <tbody>
              ${users
                .map((u) => {
                  const isSelf = u.id === state.user.id;
                  return `
                    <tr>
                      <td><strong>${escapeHtml(u.full_name)}</strong>${isSelf ? ' <span class="badge badge-primary">Вы</span>' : ""}</td>
                      <td>${escapeHtml(u.email)}</td>
                      <td><span class="badge badge-neutral">${escapeHtml(u.role_name)}</span></td>
                      <td>
                        ${
                          u.role === "student"
                            ? `Дисц.: ${u.courses_count} · Кр.: ${u.earned_credits}/${u.planned_credits} · Ср.: ${formatAvg(u.average_score)}`
                            : "—"
                        }
                      </td>
                      <td>
                        <div class="inline-controls">
                          <select id="role-select-${u.id}" ${isSelf ? "disabled" : ""} style="width:155px">
                            <option value="student" ${u.role === "student" ? "selected" : ""}>Студент</option>
                            <option value="teacher" ${u.role === "teacher" ? "selected" : ""}>Преподаватель</option>
                            <option value="admin" ${u.role === "admin" ? "selected" : ""}>Администратор</option>
                          </select>
                          <button class="btn btn-secondary btn-sm save-role-btn" data-user-id="${u.id}" ${isSelf ? "disabled" : ""} type="button">
                            Применить
                          </button>
                        </div>
                      </td>
                      <td>
                        ${
                          u.role === "student"
                            ? `<button class="btn btn-primary btn-sm admin-open-plan-btn" data-student-id="${u.id}" type="button">Открыть</button>`
                            : "—"
                        }
                      </td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      </section>
    `;

    container.querySelectorAll(".save-role-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const userId = Number(btn.getAttribute("data-user-id"));
        const roleCode = document.getElementById(`role-select-${userId}`).value;
        btn.disabled = true;
        try {
          const updated = await ApiClient.updateUserRole(userId, roleCode);
          showToast(`Пользователю ${updated.full_name} назначена роль «${updated.role_name}».`, "success");
          await renderAdminUsers();
        } catch (error) {
          btn.disabled = false;
          handleApiError(error);
        }
      });
    });

    container.querySelectorAll(".admin-open-plan-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedStudentId = Number(btn.getAttribute("data-student-id"));
        navigateTo("teacher-grading");
      });
    });
  }

  async function renderAdminAssignments() {
    setPageHeader(
      "Закрепление студентов за преподавателями",
      "Управление правами доступа преподавателей к учебным планам и оценкам студентов"
    );

    const [users, assignments] = await Promise.all([
      ApiClient.getUsers(),
      ApiClient.getTeacherAssignments(),
    ]);
    state.users = users;
    state.assignments = assignments;

    const teachers = users.filter((u) => u.role === "teacher");
    const students = users.filter((u) => u.role === "student");

    const container = document.getElementById("page-content");
    container.innerHTML = `
      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Новое закрепление</h2>
            <p class="card-description">Выберите преподавателя и студента, к учебному плану которого нужно открыть доступ</p>
          </div>
        </div>
        ${
          teachers.length && students.length
            ? `
              <form id="assignment-form" class="form-grid" style="align-items:end">
                <div class="form-group">
                  <label for="assign-teacher">Преподаватель</label>
                  <select id="assign-teacher" required>
                    ${teachers
                      .map((t) => `<option value="${t.id}">${escapeHtml(t.full_name)} (${escapeHtml(t.email)})</option>`)
                      .join("")}
                  </select>
                </div>
                <div class="form-group">
                  <label for="assign-student">Студент</label>
                  <select id="assign-student" required>
                    ${students
                      .map((s) => `<option value="${s.id}">${escapeHtml(s.full_name)} (${escapeHtml(s.email)})</option>`)
                      .join("")}
                  </select>
                </div>
                <div>
                  <button class="btn btn-primary btn-full" type="submit">Закрепить студента</button>
                </div>
              </form>
            `
            : `
              <div class="alert alert-info" style="margin-bottom:0">
                Для создания закрепления в системе должен быть хотя бы один пользователь с ролью «Преподаватель» и один с ролью «Студент». Назначьте роль преподавателя в разделе «Пользователи и роли».
              </div>
            `
        }
      </section>

      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Активные закрепления (${assignments.length})</h2>
          </div>
        </div>
        ${
          assignments.length
            ? `
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Преподаватель</th>
                      <th>Студент</th>
                      <th>Действие</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${assignments
                      .map(
                        (a) => `
                        <tr>
                          <td><strong>${escapeHtml(a.teacher_name)}</strong><div class="field-hint">${escapeHtml(a.teacher_email)}</div></td>
                          <td><strong>${escapeHtml(a.student_name)}</strong><div class="field-hint">${escapeHtml(a.student_email)}</div></td>
                          <td>
                            <button class="btn btn-danger-outline btn-sm delete-assign-btn" data-id="${a.id}" type="button">
                              Открепить
                            </button>
                          </td>
                        </tr>
                      `
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            `
            : `<div class="empty-state"><h3>Закреплений пока нет</h3><p>Закрепите студента за преподавателем с помощью формы выше.</p></div>`
        }
      </section>
    `;

    const form = document.getElementById("assignment-form");
    if (form) {
      form.addEventListener("submit", async (e) => {
        e.preventDefault();
        const teacherId = Number(document.getElementById("assign-teacher").value);
        const studentId = Number(document.getElementById("assign-student").value);
        try {
          const created = await ApiClient.createTeacherAssignment(teacherId, studentId);
          showToast(
            `Студент ${created.student_name} закреплён за преподавателем ${created.teacher_name}.`,
            "success"
          );
          await renderAdminAssignments();
        } catch (error) {
          handleApiError(error);
        }
      });
    }

    container.querySelectorAll(".delete-assign-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-id"));
        btn.disabled = true;
        try {
          const res = await ApiClient.deleteTeacherAssignment(id);
          showToast(res.detail, "success");
          await renderAdminAssignments();
        } catch (error) {
          btn.disabled = false;
          handleApiError(error);
        }
      });
    });
  }

  async function renderAdminCourses() {
    setPageHeader(
      "Управление каталогом дисциплин",
      "Добавляйте новые дисциплины вручную или загрузите демонстрационный набор"
    );

    const courses = await ApiClient.getCourses();
    state.courses = courses;

    const container = document.getElementById("page-content");
    container.innerHTML = `
      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Добавить дисциплину</h2>
            <p class="card-description">Заполните параметры новой учебной дисциплины для каталога</p>
          </div>
          <button id="seed-demo-btn" class="btn btn-secondary" type="button">
            Загрузить демонстрационный набор дисциплин
          </button>
        </div>

        <form id="create-course-form">
          <div class="form-grid">
            <div class="form-group">
              <label for="course-code">Код дисциплины</label>
              <input id="course-code" type="text" placeholder="SE-510" required>
            </div>
            <div class="form-group">
              <label for="course-title">Название дисциплины</label>
              <input id="course-title" type="text" placeholder="Микросервисная архитектура" required>
            </div>
            <div class="form-group">
              <label for="course-category">Категория</label>
              <input id="course-category" type="text" placeholder="Программная инженерия" required>
            </div>
            <div class="form-group">
              <label for="course-credits">Кредиты (1–15)</label>
              <input id="course-credits" type="number" min="1" max="15" value="5" required>
            </div>
          </div>
          <div class="form-group" style="margin-top:14px">
            <label for="course-description">Краткое описание</label>
            <textarea id="course-description" placeholder="Основные темы и результаты обучения..."></textarea>
          </div>
          <div style="margin-top:16px">
            <button id="create-course-submit" class="btn btn-primary" type="submit">Добавить в каталог</button>
          </div>
        </form>
      </section>

      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Текущий каталог (${courses.length})</h2>
          </div>
        </div>
        ${
          courses.length
            ? `
              <div class="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Код</th>
                      <th>Название</th>
                      <th>Категория</th>
                      <th>Кредиты</th>
                      <th>Описание</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${courses
                      .map(
                        (c) => `
                        <tr>
                          <td><span class="course-code">${escapeHtml(c.code)}</span></td>
                          <td><strong>${escapeHtml(c.title)}</strong></td>
                          <td><span class="badge badge-primary">${escapeHtml(c.category)}</span></td>
                          <td>${c.credits}</td>
                          <td>${escapeHtml(c.description || "—")}</td>
                        </tr>
                      `
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            `
            : `<div class="empty-state"><h3>Каталог дисциплин пуст</h3><p>Добавьте первую дисциплину вручную или нажмите «Загрузить демонстрационный набор дисциплин».</p></div>`
        }
      </section>
    `;

    document.getElementById("seed-demo-btn").addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      try {
        const res = await ApiClient.seedDemoCourses();
        showToast(res.detail, "success");
        await renderAdminCourses();
      } catch (error) {
        btn.disabled = false;
        handleApiError(error);
      }
    });

    document.getElementById("create-course-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        code: document.getElementById("course-code").value.trim(),
        title: document.getElementById("course-title").value.trim(),
        category: document.getElementById("course-category").value.trim(),
        credits: Number(document.getElementById("course-credits").value),
        description: document.getElementById("course-description").value.trim(),
      };
      if (!payload.code || !payload.title || !payload.category) {
        showToast("Заполните код, название и категорию дисциплины.", "warning");
        return;
      }
      if (!Number.isInteger(payload.credits) || payload.credits < 1 || payload.credits > 15) {
        showToast("Количество кредитов должно быть целым числом от 1 до 15.", "warning");
        return;
      }
      try {
        const created = await ApiClient.createCourse(payload);
        showToast(`Дисциплина «${created.title}» добавлена в каталог.`, "success");
        await renderAdminCourses();
      } catch (error) {
        handleApiError(error);
      }
    });
  }

  // ==========================================================================
  // ИНИЦИАЛИЗАЦИЯ И ОБРАБОТЧИКИ ФОРМ ВХОДА / РЕГИСТРАЦИИ
  // ==========================================================================
  async function enterPortal(user) {
    state.user = user;
    showPortalShell();
    const defaultPage =
      user.role === "student"
        ? "student-dashboard"
        : user.role === "teacher"
        ? "teacher-students"
        : "admin-users";
    await navigateTo(defaultPage);
  }

  function bindAuthEvents() {
    document.getElementById("tab-login").addEventListener("click", () => {
      hideAuthAlert();
      switchAuthTab("login");
    });
    document.getElementById("tab-register").addEventListener("click", () => {
      hideAuthAlert();
      switchAuthTab("register");
    });
    document.getElementById("switch-to-register").addEventListener("click", () => {
      hideAuthAlert();
      switchAuthTab("register");
    });

    document.getElementById("login-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideAuthAlert();
      const email = document.getElementById("login-email").value.trim();
      const password = document.getElementById("login-password").value;

      if (!email || !password) {
        showAuthAlert("Введите электронную почту и пароль.", "error");
        return;
      }

      const submitBtn = document.getElementById("login-submit");
      submitBtn.disabled = true;
      try {
        const result = await ApiClient.login({ email, password });
        ApiClient.setToken(result.access_token);
        document.getElementById("login-form").reset();
        await enterPortal(result.user);
      } catch (error) {
        showAuthAlert(error.message, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });

    document.getElementById("register-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      hideAuthAlert();

      const full_name = document.getElementById("reg-full-name").value.trim();
      const email = document.getElementById("reg-email").value.trim();
      const password = document.getElementById("reg-password").value;
      const confirm_password = document.getElementById("reg-confirm-password").value;

      if (full_name.length < 2) {
        showAuthAlert("Укажите имя и фамилию (не менее 2 символов).", "error");
        return;
      }
      if (!email || !email.includes("@")) {
        showAuthAlert("Укажите корректный адрес электронной почты.", "error");
        return;
      }
      if (password.length < 8) {
        showAuthAlert("Пароль должен содержать не менее 8 символов.", "error");
        return;
      }
      if (password !== confirm_password) {
        showAuthAlert("Пароль и повтор пароля не совпадают.", "error");
        return;
      }

      const submitBtn = document.getElementById("register-submit");
      submitBtn.disabled = true;
      try {
        const created = await ApiClient.register({
          full_name,
          email,
          password,
          confirm_password,
        });
        document.getElementById("register-form").reset();
        switchAuthTab("login");
        document.getElementById("login-email").value = created.email;
        showAuthAlert(
          `Аккаунт «${created.full_name}» успешно создан! Теперь войдите в систему с указанным email и паролем.`,
          "success"
        );
      } catch (error) {
        showAuthAlert(error.message, "error");
      } finally {
        submitBtn.disabled = false;
      }
    });

    document.getElementById("logout-btn").addEventListener("click", () => {
      logout("Вы успешно вышли из аккаунта.");
    });

    document.getElementById("open-sidebar-btn").addEventListener("click", openMobileSidebar);
    document.getElementById("close-sidebar-btn").addEventListener("click", closeMobileSidebar);
    document.getElementById("sidebar-backdrop").addEventListener("click", closeMobileSidebar);
  }

  async function bootstrap() {
    bindAuthEvents();
    const token = ApiClient.getToken();
    if (!token) {
      showAuthScreen();
      return;
    }
    try {
      const me = await ApiClient.getMe();
      await enterPortal(me);
    } catch {
      ApiClient.clearToken();
      showAuthScreen();
    }
  }

  document.addEventListener("DOMContentLoaded", bootstrap);
})();
