import "./styles.css";
import { apiRequest, formatMoney } from "./api.js";

const form = document.querySelector("#application-form");
const serviceSelect = document.querySelector("#service-id");
const serviceHint = document.querySelector("#service-hint");
const submitButton = document.querySelector("#submit-button");
const submitLabel = submitButton.querySelector(".submit-button__label");
const formError = document.querySelector("#form-error");
const successPanel = document.querySelector("#success-panel");
const successMessage = document.querySelector("#success-message");
const newRequestButton = document.querySelector("#new-request-button");
const budgetSlider = document.querySelector("#budget-slider");
const budgetOutput = document.querySelector("#budget-output");
const budgetInput = document.querySelector("#budget");
const budgetMinLabel = document.querySelector("#budget-min-label");
const budgetMaxLabel = document.querySelector("#budget-max-label");
const budgetServiceRange = document.querySelector("#budget-service-range");

let services = [];
let isSubmitting = false;

function getVisitCount() {
  try {
    const nextVisit = Number(sessionStorage.getItem("aurelia_visits") || "0") + 1;
    sessionStorage.setItem("aurelia_visits", String(nextVisit));
    return Math.max(0, nextVisit - 1);
  } catch {
    return 0;
  }
}

const tracking = {
  startedAt: performance.now(),
  buttonClicks: 0,
  cursorPositions: [],
  returnCount: getVisitCount(),
  lastMouseSampleAt: 0,
};

document.addEventListener(
  "click",
  (event) => {
    if (event.target.closest("button, a, input[type='submit']")) {
      tracking.buttonClicks += 1;
    }
  },
  { passive: true },
);

document.addEventListener(
  "mousemove",
  (event) => {
    const now = performance.now();
    if (now - tracking.lastMouseSampleAt < 600) {
      return;
    }
    tracking.lastMouseSampleAt = now;
    tracking.cursorPositions.push({
      x: Math.round(event.clientX),
      y: Math.round(event.clientY),
      t: Math.round(now),
    });
    if (tracking.cursorPositions.length > 300) {
      tracking.cursorPositions.shift();
    }
  },
  { passive: true },
);

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    tracking.returnCount += 1;
  }
});

function showError(message) {
  formError.textContent = message;
  formError.hidden = false;
}

function clearError() {
  formError.textContent = "";
  formError.hidden = true;
}

function updateBudget() {
  const value = Number(budgetSlider.value);
  const min = Number(budgetSlider.min);
  const max = Number(budgetSlider.max);
  const progress =
    max > min ? Math.min(100, Math.max(0, ((value - min) / (max - min)) * 100)) : 100;

  budgetSlider.style.setProperty("--range-progress", `${progress}%`);
  budgetOutput.textContent = formatMoney(value);
  budgetInput.value = formatMoney(value);
}

function configureBudget(service) {
  if (!service) {
    budgetSlider.disabled = true;
    budgetSlider.min = "0";
    budgetSlider.max = "1000000";
    budgetSlider.step = "10000";
    budgetSlider.value = "500000";
    budgetMinLabel.textContent = formatMoney(0);
    budgetMaxLabel.textContent = formatMoney(1000000);
    budgetServiceRange.textContent = "Диапазон выбранной услуги";
    budgetOutput.textContent = "Выберите услугу";
    budgetInput.value = "";
    budgetSlider.style.setProperty("--range-progress", "50%");
    return;
  }

  const min = Math.max(0, Number(service.budget_min) || 0);
  const max = Math.max(min, Number(service.budget_max) || min);
  const span = max - min;
  const selected = min + span / 2;

  budgetSlider.disabled = span <= 0;
  budgetSlider.min = String(min);
  budgetSlider.max = String(max);
  budgetSlider.step = span > 0 ? String(Math.max(1, Math.floor(span / 100))) : "1";
  budgetSlider.value = String(Math.round(selected));

  budgetMinLabel.textContent = formatMoney(min);
  budgetMaxLabel.textContent = formatMoney(max);
  budgetServiceRange.textContent = service.budget_range
    ? `Диапазон услуги: ${service.budget_range}`
    : "Диапазон выбранной услуги";
  updateBudget();
}

function selectedService() {
  const serviceId = Number(serviceSelect.value);
  return services.find((service) => service.id === serviceId) || null;
}

function renderServices() {
  serviceSelect.replaceChildren();

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent =
    services.length > 0 ? "Выберите услугу" : "Услуги пока не добавлены";
  serviceSelect.append(placeholder);

  for (const service of services) {
    const option = document.createElement("option");
    option.value = String(service.id);
    option.textContent = `${service.service_name} · ${service.budget_range}`;
    serviceSelect.append(option);
  }

  const hasServices = services.length > 0;
  serviceSelect.disabled = !hasServices;
  submitButton.disabled = true;
  configureBudget(null);

  if (hasServices) {
    serviceHint.textContent = `Доступно услуг: ${services.length}. После выбора диапазон бюджета настроится автоматически.`;
  } else {
    serviceHint.textContent =
      "Список пуст. Администратор может добавить услуги через Swagger (/docs).";
  }
}

async function loadServices() {
  serviceSelect.disabled = true;
  submitButton.disabled = true;

  try {
    const data = await apiRequest("/admin-settings/");
    services = Array.isArray(data) ? data : [];
    renderServices();
  } catch (error) {
    services = [];
    renderServices();
    serviceHint.textContent =
      "Не удалось загрузить услуги. Обновите страницу или проверьте работу API.";
    showError(error.message);
  }
}

serviceSelect.addEventListener("change", () => {
  const service = selectedService();
  configureBudget(service);
  submitButton.disabled = !service || isSubmitting;
  if (service) {
    serviceHint.textContent = `Выбрано: ${service.service_name}. Диапазон бюджета: ${service.budget_range}.`;
    clearError();
  } else {
    serviceHint.textContent =
      "Выберите услугу — от этого зависит диапазон бюджета.";
  }
});

budgetSlider.addEventListener("input", updateBudget);

function collectPayload() {
  const values = Object.fromEntries(new FormData(form).entries());
  const optionalText = (value) => {
    const normalized = String(value || "").trim();
    return normalized.length > 0 ? normalized : null;
  };

  return {
    last_name: String(values.last_name || "").trim(),
    first_name: String(values.first_name || "").trim(),
    middle_name: optionalText(values.middle_name),
    niche: String(values.niche || "").trim(),
    company_size: String(values.company_size || "").trim(),
    task_volume: String(values.task_volume || "").trim(),
    client_role: String(values.client_role || "").trim(),
    business_size: String(values.business_size || "").trim(),
    need_volume: String(values.need_volume || "").trim(),
    deadline: String(values.deadline || "").trim(),
    task_type: String(values.task_type || "").trim(),
    product_interest: String(values.product_interest || "").trim(),
    budget: formatMoney(Number(budgetSlider.value)),
    preferred_contact_method: String(
      values.preferred_contact_method || "",
    ).trim(),
    preferred_contact_time: String(values.preferred_contact_time || "").trim(),
    comments: optionalText(values.comments),
    service_id: Number(values.service_id),
  };
}

async function sendBehaviorMetrics(applicationId) {
  const payload = {
    application_id: applicationId,
    time_on_page: Number(
      Math.max(0, (performance.now() - tracking.startedAt) / 1000).toFixed(2),
    ),
    button_clicks: tracking.buttonClicks,
    cursor_positions: tracking.cursorPositions.slice(-300),
    return_count: tracking.returnCount,
  };

  try {
    await apiRequest("/behavior-metrics/", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  } catch (error) {
    console.warn("Не удалось сохранить поведенческие метрики:", error);
  }
}

function setSubmittingState(active) {
  isSubmitting = active;
  submitButton.classList.toggle("is-loading", active);
  submitLabel.textContent = active ? "Отправляем…" : "Отправить заявку";
  submitButton.disabled = active || !serviceSelect.value;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError();

  if (!form.checkValidity()) {
    form.reportValidity();
    return;
  }

  if (!serviceSelect.value) {
    showError("Выберите услугу из списка.");
    serviceSelect.focus();
    return;
  }

  const payload = collectPayload();
  setSubmittingState(true);

  try {
    const application = await apiRequest("/applications/", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    form.hidden = true;
    successPanel.hidden = false;
    successMessage.textContent =
      "Мы свяжемся с вами в ближайшее время. Спасибо за доверие.";
    successPanel.scrollIntoView({ behavior: "smooth", block: "center" });

    if (application?.id) {
      void sendBehaviorMetrics(application.id);
    }
  } catch (error) {
    showError(error.message);
    formError.scrollIntoView({ behavior: "smooth", block: "center" });
  } finally {
    setSubmittingState(false);
  }
});

newRequestButton.addEventListener("click", () => {
  form.reset();
  clearError();
  successPanel.hidden = true;
  form.hidden = false;
  serviceSelect.selectedIndex = 0;
  configureBudget(null);
  submitButton.disabled = true;
  serviceHint.textContent =
    "Выберите услугу — от этого зависит диапазон бюджета.";
  tracking.startedAt = performance.now();
  tracking.buttonClicks = 0;
  tracking.cursorPositions = [];
  tracking.lastMouseSampleAt = 0;
  form.scrollIntoView({ behavior: "smooth", block: "start" });
});

const yearElement = document.querySelector("#current-year");
if (yearElement) {
  yearElement.textContent = String(new Date().getFullYear());
}

configureBudget(null);
loadServices();
