import "./styles.css";
import {
  apiRequest,
  clearToken,
  formatDateTime,
  formatDuration,
  formatMoney,
  getToken,
  setToken,
} from "./api.js";

const authView = document.querySelector("#auth-view");
const dashboardView = document.querySelector("#dashboard-view");
const authStatusText = document.querySelector("#auth-status-text");
const authAlert = document.querySelector("#auth-alert");
const loginForm = document.querySelector("#login-form");
const loginButton = document.querySelector("#login-button");
const registerBlock = document.querySelector("#register-block");
const registerOpen = document.querySelector("#register-open");
const adminName = document.querySelector("#admin-name");
const adminError = document.querySelector("#admin-error");
const logoutButton = document.querySelector("#logout-button");

const servicesCount = document.querySelector("#services-count");
const requestsCount = document.querySelector("#requests-count");
const hotCount = document.querySelector("#hot-count");
const avgTime = document.querySelector("#avg-time");

const addServiceButton = document.querySelector("#add-service-button");
const emptyAddButton = document.querySelector("#empty-add-button");
const refreshButton = document.querySelector("#refresh-button");
const seedTestDataButton = document.querySelector("#seed-test-data");
const clearTestDataButton = document.querySelector("#clear-test-data");
const servicesBody = document.querySelector("#services-body");
const servicesEmpty = document.querySelector("#services-empty");
const requestsList = document.querySelector("#requests-list");
const requestsEmpty = document.querySelector("#requests-empty");
const requestsMeta = document.querySelector("#requests-meta");

const registerDialog = document.querySelector("#register-dialog");
const registerForm = document.querySelector("#register-form");
const registerError = document.querySelector("#register-error");
const registerSubmit = document.querySelector("#register-submit");

const serviceDialog = document.querySelector("#service-dialog");
const serviceDialogKicker = document.querySelector("#service-dialog-kicker");
const serviceDialogTitle = document.querySelector("#service-dialog-title");
const serviceForm = document.querySelector("#service-form");
const serviceError = document.querySelector("#service-error");
const serviceIdInput = document.querySelector("#service-id");
const serviceNameInput = document.querySelector("#service-name");
const serviceBudgetMin = document.querySelector("#service-budget-min");
const serviceBudgetMax = document.querySelector("#service-budget-max");
const serviceSubmit = document.querySelector("#service-submit");

const requestDialog = document.querySelector("#request-dialog");
const requestDialogTitle = document.querySelector("#request-dialog-title");
const requestDetail = document.querySelector("#request-detail");
const requestDialogFooter = document.querySelector("#request-dialog-footer");

const TEMPERATURE_LABELS = {
  hot: "Горячая",
  warm: "Тёплая",
  cold: "Холодная",
};

const URGENCY_LABELS = {
  high: "Срочно",
  normal: "В течение недели",
  low: "Не спешу",
};

let services = [];
let requests = [];
let currentAdmin = null;
let isBusy = false;

function showAlert(element, message, kind = "error") {
  if (!element) return;
  element.classList.toggle("alert--error", kind === "error");
  element.classList.toggle("alert--success", kind === "success");
  element.textContent = message;
  element.hidden = false;
}

function clearAlert(element) {
  if (!element) return;
  element.textContent = "";
  element.hidden = true;
}

function setButtonBusy(button, busy, busyLabel, idleLabel) {
  if (!button) return;
  button.disabled = busy;
  button.textContent = busy ? busyLabel : idleLabel;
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

function openDialog(dialog) {
  if (!dialog) return;
  if (typeof dialog.showModal === "function") {
    dialog.showModal();
  } else {
    dialog.setAttribute("open", "open");
  }
}

function closeDialog(dialog) {
  if (!dialog) return;
  if (typeof dialog.close === "function") {
    dialog.close();
  } else {
    dialog.removeAttribute("open");
  }
}

for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) {
      closeDialog(dialog);
    }
  });
  for (const closer of dialog.querySelectorAll("[data-close]")) {
    closer.addEventListener("click", () => closeDialog(dialog));
  }
}

/* ---------- Авторизация ---------- */

function showAuthView() {
  dashboardView.hidden = true;
  authView.hidden = false;
  currentAdmin = null;
  adminName.textContent = "—";
  clearAlert(adminError);
}

function showDashboard() {
  authView.hidden = true;
  dashboardView.hidden = false;
}

async function loadAuthStatus() {
  authStatusText.textContent = "Проверяем состояние системы…";
  registerBlock.hidden = true;

  try {
    const status = await apiRequest("/auth/check");
    if (status.has_admin) {
      authStatusText.textContent =
        "Система готова. Войдите, используя выданные учётные данные.";
    } else {
      authStatusText.textContent =
        "Администратор ещё не создан. Зарегистрируйте первый аккаунт.";
      registerBlock.hidden = false;
    }
  } catch (error) {
    authStatusText.textContent = "Не удалось проверить состояние авторизации.";
    showAlert(authAlert, error.message);
  }
}

async function completeLogin(payload) {
  setToken(payload.access_token);
  currentAdmin = payload.admin;
  adminName.textContent = payload.admin.username;
  showDashboard();
  await loadDashboard();
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAlert(authAlert);
  const formData = new FormData(loginForm);
  const username = String(formData.get("username") || "").trim();
  const password = String(formData.get("password") || "");

  if (!username || !password) {
    showAlert(authAlert, "Введите логин и пароль.");
    return;
  }

  setButtonBusy(loginButton, true, "Входим…", "Войти");
  try {
    const payload = await apiRequest("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    loginForm.reset();
    await completeLogin(payload);
  } catch (error) {
    showAlert(authAlert, error.message);
  } finally {
    setButtonBusy(loginButton, false, "Входим…", "Войти");
  }
});

registerOpen.addEventListener("click", () => {
  clearAlert(registerError);
  registerForm.reset();
  openDialog(registerDialog);
});

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAlert(registerError);

  const formData = new FormData(registerForm);
  const username = String(formData.get("username") || "").trim();
  const password = String(formData.get("password") || "");
  const confirm = String(formData.get("password_confirm") || "");

  if (password !== confirm) {
    showAlert(registerError, "Пароли не совпадают.");
    return;
  }

  setButtonBusy(registerSubmit, true, "Создаём…", "Создать администратора");
  try {
    const payload = await apiRequest("/auth/register", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    closeDialog(registerDialog);
    registerBlock.hidden = true;
    await completeLogin(payload);
  } catch (error) {
    showAlert(registerError, error.message);
  } finally {
    setButtonBusy(registerSubmit, false, "Создаём…", "Создать администратора");
  }
});

logoutButton.addEventListener("click", () => {
  clearToken();
  showAuthView();
  requestsList.replaceChildren();
  servicesBody.replaceChildren();
  void loadAuthStatus();
});

window.addEventListener("aurelia:unauthorized", () => {
  if (authView.hidden === false) return;
  showAuthView();
  showAlert(authAlert, "Сессия истекла. Войдите заново.");
  void loadAuthStatus();
});

/* ---------- Каталог услуг ---------- */

function renderServices() {
  servicesBody.replaceChildren();

  if (services.length === 0) {
    servicesEmpty.hidden = false;
    return;
  }

  servicesEmpty.hidden = true;
  const fragment = document.createDocumentFragment();

  for (const service of services) {
    const row = document.createElement("tr");

    const idCell = document.createElement("td");
    idCell.className = "data-table__id";
    idCell.textContent = `#${service.id}`;

    const nameCell = document.createElement("td");
    const name = document.createElement("span");
    name.className = "data-table__strong";
    name.textContent = service.service_name;
    nameCell.append(name);

    const rangeCell = document.createElement("td");
    rangeCell.textContent = service.budget_range || "—";

    const budgetCell = document.createElement("td");
    budgetCell.className = "data-table__budget";
    budgetCell.textContent = `${formatMoney(service.budget_min)} — ${formatMoney(service.budget_max)}`;

    const createdCell = document.createElement("td");
    createdCell.className = "data-table__muted";
    createdCell.textContent = formatDateTime(service.created_at);

    const actionsCell = document.createElement("td");
    actionsCell.className = "data-table__actions";

    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "table-button";
    editButton.textContent = "Изменить";
    editButton.addEventListener("click", () => openServiceDialog(service));

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "table-button table-button--danger";
    deleteButton.textContent = "Удалить";
    deleteButton.addEventListener("click", () =>
      deleteService(service, deleteButton),
    );

    actionsCell.append(editButton, deleteButton);
    row.append(idCell, nameCell, rangeCell, budgetCell, createdCell, actionsCell);
    fragment.append(row);
  }

  servicesBody.append(fragment);
}

function openServiceDialog(service = null) {
  clearAlert(serviceError);
  serviceForm.reset();

  if (service) {
    serviceIdInput.value = String(service.id);
    serviceNameInput.value = service.service_name;
    serviceBudgetMin.value = String(service.budget_min);
    serviceBudgetMax.value = String(service.budget_max);
    serviceDialogKicker.textContent = `Услуга #${service.id}`;
    serviceDialogTitle.textContent = "Редактирование услуги";
    serviceSubmit.textContent = "Сохранить изменения";
  } else {
    serviceIdInput.value = "";
    serviceDialogKicker.textContent = "Новый элемент каталога";
    serviceDialogTitle.textContent = "Новый тип услуги";
    serviceSubmit.textContent = "Создать услугу";
  }

  openDialog(serviceDialog);
}

async function deleteService(service, button) {
  const confirmed = window.confirm(
    `Удалить тип услуги «${service.service_name}»? Это действие необратимо.`,
  );
  if (!confirmed) return;

  clearAlert(adminError);
  button.disabled = true;
  button.textContent = "Удаляем…";

  try {
    await apiRequest(`/service-types/${service.id}`, { method: "DELETE" });
    await loadDashboard();
  } catch (error) {
    showAlert(adminError, error.message);
    button.disabled = false;
    button.textContent = "Удалить";
  }
}

serviceForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAlert(serviceError);

  const formData = new FormData(serviceForm);
  const serviceName = String(formData.get("service_name") || "").trim();
  const budgetMin = Number(formData.get("budget_min"));
  const budgetMax = Number(formData.get("budget_max"));

  if (!serviceName) {
    showAlert(serviceError, "Укажите название услуги.");
    return;
  }
  if (!Number.isFinite(budgetMin) || !Number.isFinite(budgetMax)) {
    showAlert(serviceError, "Укажите бюджетные границы.");
    return;
  }
  if (budgetMax < budgetMin) {
    showAlert(serviceError, "Максимальный бюджет не может быть меньше минимального.");
    return;
  }

  const payload = {
    service_name: serviceName,
    budget_min: budgetMin,
    budget_max: budgetMax,
  };
  const id = serviceIdInput.value;

  setButtonBusy(serviceSubmit, true, "Сохраняем…", id ? "Сохранить изменения" : "Создать услугу");
  try {
    if (id) {
      await apiRequest(`/service-types/${id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    } else {
      await apiRequest("/service-types/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    }
    closeDialog(serviceDialog);
    await loadDashboard();
  } catch (error) {
    showAlert(serviceError, error.message);
  } finally {
    setButtonBusy(serviceSubmit, false, "Сохраняем…", id ? "Сохранить изменения" : "Создать услугу");
  }
});

/* ---------- Заявки и лиды ---------- */

function metricSummary(metric) {
  const parts = [];
  if (metric) {
    parts.push(formatDuration(metric.time_on_page));
    parts.push(pluralize(metric.button_clicks, "клик", "клика", "кликов"));
    parts.push(
      pluralize(metric.return_count, "возврат", "возврата", "возвратов"),
    );
  } else {
    parts.push("метрик нет");
  }
  return parts.join(" · ");
}

function renderRequests() {
  requestsList.replaceChildren();
  if (requestsMeta) {
    requestsMeta.textContent = `Всего заявок: ${requests.length}`;
  }

  if (requests.length === 0) {
    requestsEmpty.hidden = false;
    return;
  }

  requestsEmpty.hidden = true;
  const fragment = document.createDocumentFragment();

  requests.forEach((request, index) => {
    const card = document.createElement("article");
    card.className = "request-card";

    const temperature = request.lead_temperature || "cold";
    const score = document.createElement("div");
    score.className = `request-card__score temperature-tone--${temperature}`;
    score.innerHTML = `
      <span class="request-card__score-value">${request.lead_score}</span>
      <span class="request-card__score-label">${TEMPERATURE_LABELS[temperature]}</span>
    `;

    const body = document.createElement("div");
    body.className = "request-card__body";

    const title = document.createElement("h3");
    title.className = "request-card__title";
    title.textContent = request.client_name;

    const meta = document.createElement("p");
    meta.className = "request-card__meta";
    meta.textContent = `${request.service_name} · ${URGENCY_LABELS[request.urgency] || "В течение недели"}`;

    const contact = document.createElement("p");
    contact.className = "request-card__contact";
    contact.textContent = request.contact;

    const tags = document.createElement("div");
    tags.className = "request-card__tags";

    const orderTag = document.createElement("span");
    orderTag.className = "tag tag--soft";
    orderTag.textContent = `№${index + 1}`;

    const budgetTag = document.createElement("span");
    budgetTag.className = "tag";
    budgetTag.textContent = request.budget;

    const metricTag = document.createElement("span");
    metricTag.className = "tag tag--soft";
    metricTag.textContent = metricSummary(request.behavior_metric);

    const dateTag = document.createElement("span");
    dateTag.className = "tag tag--soft";
    dateTag.textContent = formatDateTime(request.created_at);

    tags.append(orderTag, budgetTag, metricTag, dateTag);
    body.append(title, meta, contact, tags);

    const actions = document.createElement("div");
    actions.className = "request-card__actions";

    const viewButton = document.createElement("button");
    viewButton.type = "button";
    viewButton.className = "button-ghost button-ghost--accent";
    viewButton.textContent = "Просмотр";
    viewButton.addEventListener("click", () => openRequestDialog(request));

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "table-button table-button--danger";
    deleteButton.textContent = "Удалить";
    deleteButton.addEventListener("click", () =>
      deleteRequest(request, deleteButton),
    );

    actions.append(viewButton, deleteButton);
    card.append(score, body, actions);
    fragment.append(card);
  });

  requestsList.append(fragment);
}

function detailRow(label, value) {
  const row = document.createElement("div");
  row.className = "detail-row";
  const dt = document.createElement("span");
  dt.className = "detail-row__label";
  dt.textContent = label;
  const dd = document.createElement("span");
  dd.className = "detail-row__value";
  dd.textContent = value ?? "—";
  row.append(dt, dd);
  return row;
}

function openRequestDialog(request) {
  const temperature = request.lead_temperature || "cold";
  requestDialogTitle.textContent = `Заявка №${request.id}`;
  requestDetail.replaceChildren();

  const header = document.createElement("div");
  header.className = `request-detail__header temperature-tone--${temperature}`;
  header.innerHTML = `
    <span class="request-detail__score">${request.lead_score}</span>
    <div>
      <strong>${TEMPERATURE_LABELS[temperature]} лид</strong>
      <p>Оценка по срочности, бюджету, активности и полноте данных</p>
    </div>
  `;

  const info = document.createElement("div");
  info.className = "detail-grid";
  info.append(
    detailRow("Клиент", request.client_name),
    detailRow("Контакт", request.contact),
    detailRow("Услуга", request.service_name),
    detailRow("Бюджет", request.budget),
    detailRow("Срочность", URGENCY_LABELS[request.urgency] || "В течение недели"),
    detailRow("Создана", formatDateTime(request.created_at)),
    detailRow("Комментарий", request.comment || "Не указан"),
  );

  const reasonsTitle = document.createElement("h3");
  reasonsTitle.className = "request-detail__subtitle";
  reasonsTitle.textContent = "Как получился балл";

  const reasons = document.createElement("ul");
  reasons.className = "reasons-list";
  for (const reason of request.lead_reasons || []) {
    const item = document.createElement("li");
    item.textContent = reason;
    reasons.append(item);
  }

  const metricsTitle = document.createElement("h3");
  metricsTitle.className = "request-detail__subtitle";
  metricsTitle.textContent = "Поведение на сайте";

  const metric = request.behavior_metric;
  const metrics = document.createElement("div");
  metrics.className = "detail-grid";
  metrics.append(
    detailRow("Время на странице", metric ? formatDuration(metric.time_on_page) : "Нет данных"),
    detailRow("Клики", metric ? String(metric.button_clicks) : "Нет данных"),
    detailRow("Возвраты", metric ? String(metric.return_count) : "Нет данных"),
    detailRow(
      "Точки курсора",
      metric ? String((metric.cursor_positions || []).length) : "Нет данных",
    ),
  );

  const targetsTitle = document.createElement("h3");
  targetsTitle.className = "request-detail__subtitle";
  targetsTitle.textContent = "Клики по элементам";
  const targets = document.createElement("div");
  targets.className = "tag-cloud";
  const targetList = metric?.click_targets || [];
  if (targetList.length === 0) {
    const empty = document.createElement("span");
    empty.className = "tag tag--soft";
    empty.textContent = "Нет данных";
    targets.append(empty);
  } else {
    const counts = new Map();
    for (const target of targetList) {
      counts.set(target, (counts.get(target) || 0) + 1);
    }
    for (const [target, count] of counts) {
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = `${target} ×${count}`;
      targets.append(tag);
    }
  }

  requestDetail.append(header, info, reasonsTitle, reasons, metricsTitle, metrics, targetsTitle, targets);

  requestDialogFooter.replaceChildren();
  const closeButton = document.createElement("button");
  closeButton.type = "button";
  closeButton.className = "button-ghost";
  closeButton.textContent = "Закрыть";
  closeButton.addEventListener("click", () => closeDialog(requestDialog));

  const deleteButton = document.createElement("button");
  deleteButton.type = "button";
  deleteButton.className = "button-ghost button-ghost--danger";
  deleteButton.textContent = "Удалить заявку";
  deleteButton.addEventListener("click", () => {
    closeDialog(requestDialog);
    void deleteRequest(request);
  });

  requestDialogFooter.append(closeButton, deleteButton);
  openDialog(requestDialog);
}

async function deleteRequest(request, button = null) {
  const confirmed = window.confirm(
    `Удалить заявку №${request.id} от ${request.client_name}? Метрики будут удалены вместе с ней.`,
  );
  if (!confirmed) return;

  if (button) {
    button.disabled = true;
    button.textContent = "Удаляем…";
  }

  try {
    await apiRequest(`/service-requests/${request.id}`, { method: "DELETE" });
    await loadDashboard();
  } catch (error) {
    showAlert(adminError, error.message);
    if (button) {
      button.disabled = false;
      button.textContent = "Удалить";
    }
  }
}

/* ---------- Сводка ---------- */

async function loadDashboard() {
  if (isBusy) return;
  isBusy = true;
  refreshButton.disabled = true;
  clearAlert(adminError);

  try {
    const [servicesData, requestsData, stats] = await Promise.all([
      apiRequest("/service-types/"),
      apiRequest("/service-requests/"),
      apiRequest("/stats/overview").catch(() => null),
    ]);

    services = Array.isArray(servicesData) ? servicesData : [];
    requests = Array.isArray(requestsData) ? requestsData : [];

    renderServices();
    renderRequests();

    servicesCount.textContent = String(services.length);
    requestsCount.textContent = String(requests.length);
    hotCount.textContent = String(
      requests.filter((item) => item.lead_temperature === "hot").length,
    );
    avgTime.textContent = stats?.periods?.day
      ? formatDuration(stats.periods.day.average_time_seconds)
      : "—";
  } catch (error) {
    showAlert(adminError, error.message);
    servicesBody.replaceChildren();
    requestsList.replaceChildren();
    servicesEmpty.hidden = false;
    requestsEmpty.hidden = false;
  } finally {
    isBusy = false;
    refreshButton.disabled = false;
  }
}

/* ---------- Тестовые данные ---------- */

async function seedTestData() {
  const confirmed = window.confirm(
    "Создать 10 тестовых заявок (4 горячих, 3 тёплых, 3 холодных)?",
  );
  if (!confirmed) return;

  clearAlert(adminError);
  setButtonBusy(seedTestDataButton, true, "Создаём…", "Прогрузить тестовые данные");
  try {
    const result = await apiRequest("/service-requests/test-data", { method: "POST" });
    await loadDashboard();
    showAlert(adminError, `Тестовые данные добавлены: ${result.created} заявок.`, "success");
  } catch (error) {
    showAlert(adminError, error.message, "error");
  } finally {
    setButtonBusy(seedTestDataButton, false, "Создаём…", "Прогрузить тестовые данные");
  }
}

async function clearTestData() {
  const confirmed = window.confirm(
    "Удалить только тестовые заявки? Обычные заявки не будут затронуты.",
  );
  if (!confirmed) return;

  clearAlert(adminError);
  setButtonBusy(clearTestDataButton, true, "Удаляем…", "Удалить тестовые данные");
  try {
    const result = await apiRequest("/service-requests/test-data", { method: "DELETE" });
    await loadDashboard();
    showAlert(adminError, `Удалено тестовых заявок: ${result.deleted}.`, "success");
  } catch (error) {
    showAlert(adminError, error.message, "error");
  } finally {
    setButtonBusy(clearTestDataButton, false, "Удаляем…", "Удалить тестовые данные");
  }
}

/* ---------- Инициализация ---------- */

refreshButton.addEventListener("click", () => void loadDashboard());
addServiceButton.addEventListener("click", () => openServiceDialog());
emptyAddButton.addEventListener("click", () => openServiceDialog());
seedTestDataButton.addEventListener("click", () => void seedTestData());
clearTestDataButton.addEventListener("click", () => void clearTestData());

const yearElement = document.querySelector("#current-year");
if (yearElement) {
  yearElement.textContent = String(new Date().getFullYear());
}

async function bootstrap() {
  showAuthView();

  if (getToken()) {
    try {
      const admin = await apiRequest("/auth/me");
      currentAdmin = admin;
      adminName.textContent = admin.username;
      showDashboard();
      await loadDashboard();
      return;
    } catch {
      clearToken();
    }
  }

  await loadAuthStatus();
}

void bootstrap();
