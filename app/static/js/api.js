/**
 * Клиент REST API для взаимодействия с FastAPI-сервером.
 * Автоматически подставляет JWT-токен и преобразует ошибки в понятный русский текст.
 */
const ApiClient = (() => {
  const TOKEN_KEY = "trajectory_access_token";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  function setToken(token) {
    localStorage.setItem(TOKEN_KEY, token);
  }

  function clearToken() {
    localStorage.removeItem(TOKEN_KEY);
  }

  async function request(path, options = {}) {
    const headers = {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {}),
    };

    const token = getToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    let response;
    try {
      response = await fetch(path, {
        method: options.method || "GET",
        headers,
        body: options.body ? JSON.stringify(options.body) : undefined,
      });
    } catch {
      throw new Error("Не удалось связаться с сервером. Проверьте, запущен ли проект.");
    }

    let data = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        data = await response.json();
      } catch {
        data = null;
      }
    }

    if (!response.ok) {
      const message =
        data && typeof data.detail === "string"
          ? data.detail
          : `Ошибка запроса (код ${response.status}). Повторите попытку.`;

      const err = new Error(message);
      err.status = response.status;
      throw err;
    }

    return data;
  }

  return {
    getToken,
    setToken,
    clearToken,
    register: (payload) => request("/api/auth/register", { method: "POST", body: payload }),
    login: (payload) => request("/api/auth/login", { method: "POST", body: payload }),
    getMe: () => request("/api/auth/me"),
    getSemesters: () => request("/api/semesters"),
    getCourses: (params = {}) => {
      const qs = new URLSearchParams();
      if (params.search) qs.set("search", params.search);
      if (params.category) qs.set("category", params.category);
      const suffix = qs.toString() ? `?${qs.toString()}` : "";
      return request(`/api/courses${suffix}`);
    },
    createCourse: (payload) => request("/api/courses", { method: "POST", body: payload }),
    seedDemoCourses: () => request("/api/courses/seed-demo", { method: "POST" }),
    getMyStudyPlan: () => request("/api/study-plan"),
    addToStudyPlan: (payload) => request("/api/study-plan", { method: "POST", body: payload }),
    deleteFromStudyPlan: (itemId) =>
      request(`/api/study-plan/${itemId}`, { method: "DELETE" }),
    getStudentStudyPlan: (studentId) => request(`/api/students/${studentId}/study-plan`),
    getMyAnalytics: () => request("/api/analytics/me"),
    getStudentAnalytics: (studentId) => request(`/api/students/${studentId}/analytics`),
    getMyRecommendations: () => request("/api/recommendations/me"),
    getStudentRecommendations: (studentId) =>
      request(`/api/students/${studentId}/recommendations`),
    upsertGrade: (studyPlanItemId, payload) =>
      request(`/api/grades/${studyPlanItemId}`, { method: "PUT", body: payload }),
    getUsers: () => request("/api/users"),
    updateUserRole: (userId, roleCode) =>
      request(`/api/users/${userId}/role`, {
        method: "PATCH",
        body: { role_code: roleCode },
      }),
    getTeacherAssignments: () => request("/api/teacher-assignments"),
    createTeacherAssignment: (teacherId, studentId) =>
      request("/api/teacher-assignments", {
        method: "POST",
        body: { teacher_id: teacherId, student_id: studentId },
      }),
    deleteTeacherAssignment: (assignmentId) =>
      request(`/api/teacher-assignments/${assignmentId}`, { method: "DELETE" }),
  };
})();
