import "./styles.css";
import {
  apiRequest,
  formatDateTime,
  formatDuration,
  getToken,
} from "./api.js";

const statsError = document.querySelector("#stats-error");
const refreshButton = document.querySelector("#stats-refresh");
const dailyChart = document.querySelector("#daily-chart");
const dailyAxis = document.querySelector("#daily-axis");
const heatmapCanvas = document.querySelector("#heatmap-canvas");
const heatmapWrap = document.querySelector("#heatmap-wrap");
const heatmapEmpty = document.querySelector("#heatmap-empty");
const heatmapMeta = document.querySelector("#heatmap-meta");
const temperatureSplit = document.querySelector("#temperature-split");
const servicesMeta = document.querySelector("#services-meta");
const metricsBody = document.querySelector("#metrics-body");
const metricsEmpty = document.querySelector("#metrics-empty");
const requestsMeta = document.querySelector("#requests-meta");

const TEMPERATURE_LABELS = {
  hot: "Горячие",
  warm: "Тёплые",
  cold: "Холодные",
};

let isLoading = false;
let lastHeatmap = [];

function showError(message) {
  statsError.textContent = message;
  statsError.hidden = false;
}

function clearError() {
  statsError.textContent = "";
  statsError.hidden = true;
}

function pluralize(count, one, few, many) {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return `${count} ${one}`;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) {
    return `${count} ${few}`;
  }
  return `${count} ${many}`;
}

function renderPeriods(periods, requests) {
  for (const card of document.querySelectorAll(".period-card[data-period]")) {
    const key = card.dataset.period;
    const value = card.querySelector("[data-value]");
    const meta = card.querySelector("[data-sessions]");

    if (key === "requests") {
      value.textContent = String(requests.total);
      card.querySelector("[data-hot]").textContent = `${requests.hot} ${pluralize(requests.hot, "горячая", "горячие", "горячих")}`;
      continue;
    }

    const period = periods?.[key];
    if (!period) {
      value.textContent = "—";
      meta.textContent = "Нет данных";
      continue;
    }

    value.textContent = formatDuration(period.average_time_seconds);
    meta.textContent = `${pluralize(period.sessions, "сессия", "сессии", "сессий")} · ${pluralize(
      period.button_clicks,
      "клик",
      "клика",
      "кликов",
    )}`;
  }
}

function renderDaily(daily) {
  dailyChart.replaceChildren();
  dailyAxis.replaceChildren();

  if (!Array.isArray(daily) || daily.length === 0) {
    return;
  }

  const max = Math.max(...daily.map((item) => item.average_time_seconds), 1);
  const fragment = document.createDocumentFragment();
  const axis = document.createDocumentFragment();

  daily.forEach((item, index) => {
    const bar = document.createElement("div");
    bar.className = "chart__bar";
    const height = Math.max(2, (item.average_time_seconds / max) * 100);
    bar.style.setProperty("--bar-height", `${height}%`);
    bar.title = `${item.date}: ${formatDuration(item.average_time_seconds)}, ${pluralize(
      item.sessions,
      "сессия",
      "сессии",
      "сессий",
    )}`;

    const fill = document.createElement("span");
    fill.className = "chart__fill";
    const label = document.createElement("span");
    label.className = "chart__value";
    label.textContent =
      item.average_time_seconds > 0
        ? formatDuration(item.average_time_seconds)
        : "";
    bar.append(fill, label);
    fragment.append(bar);

    const tick = document.createElement("span");
    tick.className = "chart-axis__tick";
    if (index % 2 === 0 || index === daily.length - 1) {
      const date = new Date(`${item.date}T00:00:00`);
      tick.textContent = new Intl.DateTimeFormat("ru-RU", {
        day: "2-digit",
        month: "2-digit",
      }).format(date);
    }
    axis.append(tick);
  });

  dailyChart.append(fragment);
  dailyAxis.append(axis);
}

function drawHeatmap(points) {
  const context = heatmapCanvas.getContext("2d");
  const ratio = window.devicePixelRatio || 1;
  const width = heatmapWrap.clientWidth || 960;
  const height = Math.min(600, Math.max(360, Math.round(width * 0.58)));

  heatmapCanvas.width = Math.round(width * ratio);
  heatmapCanvas.height = Math.round(height * ratio);
  heatmapCanvas.style.width = `${width}px`;
  heatmapCanvas.style.height = `${height}px`;
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  context.clearRect(0, 0, width, height);

  if (!points || points.length === 0) {
    heatmapEmpty.hidden = false;
    return;
  }

  heatmapEmpty.hidden = true;

  const maxX = Math.max(1280, ...points.map((point) => point.x));
  const maxY = Math.max(900, ...points.map((point) => point.y));
  const scaleX = width / (maxX + 1);
  const scaleY = height / (maxY + 1);

  context.globalCompositeOperation = "lighter";

  for (const point of points) {
    const x = point.x * scaleX;
    const y = point.y * scaleY;
    const radius = Math.max(16, Math.min(width, height) * 0.06);
    const gradient = context.createRadialGradient(x, y, 0, x, y, radius);
    gradient.addColorStop(0, "rgba(201, 162, 39, 0.55)");
    gradient.addColorStop(0.45, "rgba(184, 132, 52, 0.28)");
    gradient.addColorStop(1, "rgba(184, 132, 52, 0)");
    context.fillStyle = gradient;
    context.beginPath();
    context.arc(x, y, radius, 0, Math.PI * 2);
    context.fill();
  }

  context.globalCompositeOperation = "source-over";
}

function renderHeatmap(points) {
  lastHeatmap = Array.isArray(points) ? points : [];
  const total = lastHeatmap.length;
  heatmapMeta.textContent =
    total > 0
      ? `${pluralize(total, "точка", "точки", "точек")} курсора`
      : "Нет данных";
  drawHeatmap(lastHeatmap);
}

function renderSplit(requests) {
  temperatureSplit.replaceChildren();
  const total = Math.max(1, requests.total);

  for (const key of ["hot", "warm", "cold"]) {
    const value = requests[key] || 0;
    const row = document.createElement("div");
    row.className = `split-row temperature-tone--${key}`;
    row.innerHTML = `
      <div class="split-row__head">
        <span class="split-row__label">${TEMPERATURE_LABELS[key]}</span>
        <span class="split-row__value">${value}</span>
      </div>
      <div class="split-row__track">
        <span class="split-row__fill" style="width: ${(value / total) * 100}%"></span>
      </div>
    `;
    temperatureSplit.append(row);
  }
}

function renderRequests(requests) {
  metricsBody.replaceChildren();
  requestsMeta.textContent = pluralize(
    requests.length,
    "заявка",
    "заявки",
    "заявок",
  );

  if (requests.length === 0) {
    metricsEmpty.hidden = false;
    return;
  }

  metricsEmpty.hidden = true;
  const fragment = document.createDocumentFragment();

  for (const request of requests) {
    const row = document.createElement("tr");

    const clientCell = document.createElement("td");
    const name = document.createElement("span");
    name.className = "data-table__strong";
    name.textContent = request.client_name;
    const date = document.createElement("span");
    date.className = "data-table__muted data-table__block";
    date.textContent = formatDateTime(request.created_at);
    clientCell.append(name, date);

    const serviceCell = document.createElement("td");
    serviceCell.textContent = request.service_name;

    const metric = request.behavior_metric;
    const timeCell = document.createElement("td");
    timeCell.textContent = metric ? formatDuration(metric.time_on_page) : "—";

    const clicksCell = document.createElement("td");
    clicksCell.textContent = metric ? String(metric.button_clicks) : "—";

    const returnsCell = document.createElement("td");
    returnsCell.textContent = metric ? String(metric.return_count) : "—";

    const scoreCell = document.createElement("td");
    const score = document.createElement("span");
    score.className = `score-badge temperature-tone--${request.lead_temperature}`;
    score.textContent = String(request.lead_score);
    score.title = TEMPERATURE_LABELS[request.lead_temperature] || "";
    scoreCell.append(score);

    row.append(clientCell, serviceCell, timeCell, clicksCell, returnsCell, scoreCell);
    fragment.append(row);
  }

  metricsBody.append(fragment);
}

async function loadStats() {
  if (isLoading) return;
  isLoading = true;
  clearError();
  refreshButton.disabled = true;

  try {
    const [overview, requestsData] = await Promise.all([
      apiRequest("/stats/overview"),
      apiRequest("/service-requests/"),
    ]);

    const requests = Array.isArray(requestsData) ? requestsData : [];

    renderPeriods(overview.periods, overview.requests);
    renderDaily(overview.daily);
    renderHeatmap(overview.heatmap);
    renderSplit(overview.requests);
    renderRequests(requests);

    servicesMeta.textContent = pluralize(
      overview.services,
      "услуга",
      "услуги",
      "услуг",
    );
  } catch (error) {
    showError(error.message);
  } finally {
    isLoading = false;
    refreshButton.disabled = false;
  }
}

window.addEventListener("aurelia:unauthorized", () => {
  window.location.href = "/admin";
});

window.addEventListener("resize", () => {
  // Перерисовываем canvas с актуальной шириной без нового запроса.
  if (lastHeatmap.length > 0) {
    drawHeatmap(lastHeatmap);
  }
});

refreshButton.addEventListener("click", () => void loadStats());

const yearElement = document.querySelector("#current-year");
if (yearElement) {
  yearElement.textContent = String(new Date().getFullYear());
}

if (!getToken()) {
  window.location.replace("/admin");
} else {
  void loadStats();
}
