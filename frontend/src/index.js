import "./styles.css";
import { apiRequest, formatMoney } from "./api.js";
import { createBehaviorTracker } from "./tracker.js";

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
const budgetAmount = document.querySelector("#budget-amount");
const budgetInput = document.querySelector("#budget");
const budgetMinLabel = document.querySelector("#budget-min-label");
const budgetMaxLabel = document.querySelector("#budget-max-label");
const budgetServiceRange = document.querySelector("#budget-service-range");

const tracker = createBehaviorTracker();

let services = [];
let isSubmitting = false;

function showError(message) {
  formError.textContent = message;
  formError.hidden = false;
}

function clearError() {
  formError.textContent = "";
  formError.hidden = true;
}

function clampBudget(value) {
  const min = Number(budgetSlider.min) || 0;
  const max = Number(budgetSlider.max) || min;
  if (!Number.isFinite(value)) return min;
  return Math.round(Math.min(max, Math.max(min, value)));
}

function setBudget(value, formatAmount = true) {
  const amount = clampBudget(value);
  const min = Number(budgetSlider.min) || 0;
  const max = Number(budgetSlider.max) || min;
  const progress =
    max > min
      ? Math.min(100, Math.max(0, ((amount - min) / (max - min)) * 100))
      : 100;

  budgetSlider.style.setProperty("--range-progress", `${progress}%`);
  budgetSlider.value = String(amount);
  budgetInput.value = formatMoney(amount);
  if (formatAmount) {
    budgetAmount.value = formatMoney(amount);
  }
  return amount;
}

function parseBudgetAmount(value) {
  const digits = String(value || "").replace(/\D/g, "");
  return digits ? Number(digits) : NaN;
}

function configureBudget(service) {
  if (!service) {
    budgetSlider.disabled = true;
    budgetAmount.disabled = true;
    budgetSlider.min = "0";
    budgetSlider.max = "1000000";
    budgetSlider.step = "10000";
    budgetSlider.value = "500000";
    budgetMinLabel.textContent = formatMoney(0);
    budgetMaxLabel.textContent = formatMoney(1000000);
    budgetServiceRange.textContent = "Диапазон выбранной услуги";
    budgetAmount.value = "";
    budgetInput.value = "";
    budgetSlider.style.setProperty("--range-progress", "50%");
    return;
  }

  const min = Math.max(0, Number(service.budget_min) || 0);
  const max = Math.max(min, Number(service.budget_max) || min);
  const span = max - min;
  const selected = min + span / 2;

  budgetSlider.disabled = span <= 0;
  budgetAmount.disabled = false;
  budgetSlider.min = String(min);
  budgetSlider.max = String(max);
  budgetSlider.step = span > 0 ? String(Math.max(1, Math.floor(span / 100))) : "1";

  budgetMinLabel.textContent = formatMoney(min);
  budgetMaxLabel.textContent = formatMoney(max);
  budgetServiceRange.textContent = service.budget_range
    ? `Диапазон услуги: ${service.budget_range}`
    : "Диапазон выбранной услуги";
  setBudget(Math.round(selected));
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
      "Список пуст. Администратор может добавить услуги в кабинете.";
  }
}

async function loadServices() {
  serviceSelect.disabled = true;
  submitButton.disabled = true;

  try {
    const data = await apiRequest("/service-types/");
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

budgetSlider.addEventListener("input", () => {
  setBudget(Number(budgetSlider.value));
});

budgetAmount.addEventListener("focus", () => budgetAmount.select());

budgetAmount.addEventListener("input", () => {
  const typed = parseBudgetAmount(budgetAmount.value);
  if (Number.isFinite(typed)) {
    setBudget(typed, false);
  }
});

budgetAmount.addEventListener("blur", () => {
  const typed = parseBudgetAmount(budgetAmount.value);
  setBudget(Number.isFinite(typed) ? typed : Number(budgetSlider.value));
});

budgetAmount.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    budgetAmount.blur();
  }
});

function collectPayload() {
  const values = Object.fromEntries(new FormData(form).entries());
  const optionalText = (value) => {
    const normalized = String(value || "").trim();
    return normalized.length > 0 ? normalized : null;
  };

  return {
    client_name: String(values.client_name || "").trim(),
    contact: String(values.contact || "").trim(),
    budget: budgetInput.value || formatMoney(Number(budgetSlider.value)),
    comment: optionalText(values.comment),
    urgency: String(values.urgency || "normal"),
    service_id: Number(values.service_id),
  };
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
    const application = await apiRequest("/service-requests/", {
      method: "POST",
      body: JSON.stringify(payload),
    });

    form.hidden = true;
    successPanel.hidden = false;
    successMessage.textContent =
      "Мы свяжемся с вами в ближайшее время. Спасибо за доверие.";
    successPanel.scrollIntoView({ behavior: "smooth", block: "center" });

    if (application?.id) {
      void tracker.attachApplication(application.id);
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
  tracker.restart();
  form.scrollIntoView({ behavior: "smooth", block: "start" });
});

const yearElement = document.querySelector("#current-year");
if (yearElement) {
  yearElement.textContent = String(new Date().getFullYear());
}

configureBudget(null);
loadServices();
