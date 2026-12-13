import "./styles.css";
import { apiRequest, formatMoney } from "./api.js";

const servicesList = document.querySelector("#services-list");
const servicesCount = document.querySelector("#services-count");
const catalogMeta = document.querySelector("#catalog-meta");
const lastUpdated = document.querySelector("#last-updated");
const apiStatus = document.querySelector("#api-status");
const adminError = document.querySelector("#admin-error");
const refreshButton = document.querySelector("#refresh-button");

function showError(message) {
  adminError.textContent = message;
  adminError.hidden = false;
}

function clearError() {
  adminError.textContent = "";
  adminError.hidden = true;
}

function setStatus(kind, text) {
  apiStatus.className = `status-pill status-pill--${kind}`;
  apiStatus.textContent = text;
}

function pluralizeServices(count) {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) {
    return `${count} услуга`;
  }
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) {
    return `${count} услуги`;
  }
  return `${count} услуг`;
}

function formatDate(value) {
  if (!value) {
    return "Дата не указана";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "Дата не указана";
  }
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(date);
}

function createServiceCard(service) {
  const card = document.createElement("article");
  card.className = "service-card";

  const top = document.createElement("div");
  top.className = "service-card__top";

  const idBadge = document.createElement("span");
  idBadge.className = "service-card__id";
  idBadge.textContent = `#${service.id}`;

  const dot = document.createElement("span");
  dot.className = "service-card__dot";
  dot.setAttribute("aria-hidden", "true");

  top.append(idBadge, dot);

  const name = document.createElement("h3");
  name.className = "service-card__name";
  name.textContent = service.service_name;

  const range = document.createElement("p");
  range.className = "service-card__range";
  range.textContent = service.budget_range;

  const budget = document.createElement("div");
  budget.className = "service-card__budget";

  const min = document.createElement("span");
  min.textContent = `от ${formatMoney(service.budget_min)}`;
  const max = document.createElement("span");
  max.textContent = `до ${formatMoney(service.budget_max)}`;
  budget.append(min, max);

  const created = document.createElement("p");
  created.className = "service-card__date";
  created.textContent = `Добавлено: ${formatDate(service.created_at)}`;

  const deleteButton = document.createElement("button");
  deleteButton.type = "button";
  deleteButton.className = "service-card__delete";
  deleteButton.textContent = "Удалить";
  deleteButton.setAttribute(
    "aria-label",
    `Удалить тип услуги «${service.service_name}»`,
  );
  deleteButton.addEventListener("click", () => deleteService(service, deleteButton));

  const footer = document.createElement("div");
  footer.className = "service-card__footer";
  footer.append(created, deleteButton);

  card.append(top, name, range, budget, footer);
  return card;
}

async function deleteService(service, button) {
  const confirmed = window.confirm(
    `Удалить тип услуги «${service.service_name}»? Это действие необратимо.`,
  );
  if (!confirmed) {
    return;
  }

  clearError();
  button.disabled = true;
  button.textContent = "Удаляем…";

  try {
    await apiRequest(`/service-types/${service.id}`, { method: "DELETE" });
    await loadAdminSettings();
  } catch (error) {
    showError(error.message);
    button.disabled = false;
    button.textContent = "Удалить";
  }
}

function renderEmptyState() {
  const empty = document.createElement("div");
  empty.className = "empty-state";

  const mark = document.createElement("span");
  mark.className = "empty-state__mark";
  mark.textContent = "0";

  const title = document.createElement("h3");
  title.textContent = "Каталог пока пуст";

  const text = document.createElement("p");
  text.textContent =
    "Создайте первый тип услуги через Swagger — он сразу появится в форме на главной странице.";

  const link = document.createElement("a");
  link.className = "button-ghost button-ghost--accent";
  link.href = "/docs";
  link.target = "_blank";
  link.rel = "noreferrer";
  link.textContent = "Перейти в Swagger";

  empty.append(mark, title, text, link);
  servicesList.replaceChildren(empty);
}

function renderServices(services) {
  if (services.length === 0) {
    renderEmptyState();
    return;
  }

  const fragment = document.createDocumentFragment();
  for (const service of services) {
    fragment.append(createServiceCard(service));
  }
  servicesList.replaceChildren(fragment);
}

async function loadAdminSettings() {
  refreshButton.disabled = true;
  clearError();
  setStatus("pending", "Проверяем…");
  catalogMeta.textContent = "Загрузка…";

  try {
    const data = await apiRequest("/service-types/");
    const services = Array.isArray(data) ? data : [];

    servicesCount.textContent = String(services.length);
    catalogMeta.textContent = pluralizeServices(services.length);
    lastUpdated.textContent = new Intl.DateTimeFormat("ru-RU", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    }).format(new Date());
    setStatus("ok", "Доступен");
    renderServices(services);
  } catch (error) {
    servicesCount.textContent = "—";
    catalogMeta.textContent = "Нет данных";
    setStatus("error", "Недоступен");
    showError(error.message);
    renderEmptyState();
  } finally {
    refreshButton.disabled = false;
  }
}

refreshButton.addEventListener("click", loadAdminSettings);

const yearElement = document.querySelector("#current-year");
if (yearElement) {
  yearElement.textContent = String(new Date().getFullYear());
}

loadAdminSettings();
