/**
 * Интерактивный SVG-график успеваемости без внешних зависимостей.
 * Поддерживает два режима: по дисциплинам (столбчатая диаграмма) и по семестрам (средний балл).
 */
const PerformanceChart = (() => {
  function escapeXml(str) {
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function render(container, { mode = "courses", analytics }) {
    if (!container) return;

    const passingRule = analytics.passing_score_rule ?? 50;
    let items = [];

    if (mode === "semesters") {
      items = (analytics.by_semester || [])
        .filter((s) => s.average_score !== null && s.average_score !== undefined)
        .map((s) => ({
          shortLabel: `Сем. ${s.semester_number}`,
          fullTitle: `${s.semester_title} (дисциплин: ${s.courses_count})`,
          score: s.average_score,
          status: s.average_score >= passingRule ? "passed" : "debt",
        }));
    } else {
      items = (analytics.grade_points || []).map((pt) => ({
        shortLabel: pt.course_code,
        fullTitle: `${pt.course_title} (${pt.semester_title})`,
        score: pt.score,
        status: pt.status,
      }));
    }

    if (!items.length) {
      container.innerHTML = `
        <div class="empty-state">
          <h3>Недостаточно данных для графика</h3>
          <p>График успеваемости появится автоматически, как только преподаватель или администратор выставит хотя бы одну оценку.</p>
        </div>
      `;
      return;
    }

    const barWidth = 48;
    const gap = 26;
    const padLeft = 48;
    const padRight = 24;
    const padTop = 24;
    const padBottom = 56;
    const plotHeight = 220;
    const svgHeight = padTop + plotHeight + padBottom;
    const minPlotWidth = Math.max(520, items.length * (barWidth + gap) + gap);
    const svgWidth = padLeft + minPlotWidth + padRight;

    const yForScore = (score) => padTop + plotHeight - (Math.max(0, Math.min(100, score)) / 100) * plotHeight;

    const gridLines = [0, 25, 50, 75, 100]
      .map((val) => {
        const y = yForScore(val);
        const isPass = val === passingRule;
        const stroke = isPass ? "#dc2626" : "#e2e8f0";
        const dash = isPass ? 'stroke-dasharray="5 4"' : "";
        return `
          <line x1="${padLeft}" y1="${y}" x2="${svgWidth - padRight}" y2="${y}" stroke="${stroke}" stroke-width="${isPass ? 1.5 : 1}" ${dash} />
          <text x="${padLeft - 10}" y="${y + 4}" text-anchor="end" font-size="11" fill="${isPass ? "#b91c1c" : "#64748b"}" font-weight="${isPass ? "700" : "500"}">${val}</text>
        `;
      })
      .join("");

    const bars = items
      .map((item, idx) => {
        const x = padLeft + gap + idx * (barWidth + gap);
        const y = yForScore(item.score);
        const h = Math.max(4, padTop + plotHeight - y);
        let fill = "#2563eb";
        if (item.score < passingRule) {
          fill = "#dc2626";
        } else if (item.score >= 75) {
          fill = "#059669";
        }
        return `
          <g class="chart-bar-group" data-title="${escapeXml(item.fullTitle)}" data-score="${item.score}">
            <rect x="${x}" y="${y}" width="${barWidth}" height="${h}" rx="6" fill="${fill}" opacity="0.92" style="cursor:pointer;transition:opacity 140ms ease" />
            <text x="${x + barWidth / 2}" y="${y - 7}" text-anchor="middle" font-size="12" font-weight="700" fill="#0f233f">${item.score}</text>
            <text x="${x + barWidth / 2}" y="${padTop + plotHeight + 20}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#475569">${escapeXml(item.shortLabel)}</text>
          </g>
        `;
      })
      .join("");

    container.innerHTML = `
      <div class="chart-stage">
        <div class="chart-tooltip hidden" id="chart-tooltip"></div>
        <svg viewBox="0 0 ${svgWidth} ${svgHeight}" width="100%" style="min-width:${Math.min(svgWidth, 560)}px;max-height:310px;display:block" role="img" aria-label="График успеваемости">
          ${gridLines}
          ${bars}
        </svg>
      </div>
      <div class="chart-legend">
        <span><i class="legend-dot" style="background:#059669"></i>Высокий результат (≥ 75)</span>
        <span><i class="legend-dot" style="background:#2563eb"></i>Зачтено (${passingRule}–74)</span>
        <span><i class="legend-dot" style="background:#dc2626"></i>Задолженность (&lt; ${passingRule})</span>
      </div>
    `;

    const tooltip = container.querySelector("#chart-tooltip");
    const stage = container.querySelector(".chart-stage");
    container.querySelectorAll(".chart-bar-group").forEach((group) => {
      group.addEventListener("mouseenter", (evt) => {
        const title = group.getAttribute("data-title");
        const score = group.getAttribute("data-score");
        tooltip.textContent = `${title}: ${score} / 100`;
        tooltip.classList.remove("hidden");
        const rect = stage.getBoundingClientRect();
        tooltip.style.left = `${Math.max(8, evt.clientX - rect.left - 40)}px`;
        tooltip.style.top = `${Math.max(8, evt.clientY - rect.top - 42)}px`;
      });
      group.addEventListener("mousemove", (evt) => {
        const rect = stage.getBoundingClientRect();
        tooltip.style.left = `${Math.max(8, evt.clientX - rect.left - 40)}px`;
        tooltip.style.top = `${Math.max(8, evt.clientY - rect.top - 42)}px`;
      });
      group.addEventListener("mouseleave", () => {
        tooltip.classList.add("hidden");
      });
    });
  }

  return { render };
})();
