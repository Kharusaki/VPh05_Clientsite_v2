import { apiRequest } from "./api.js";

const SESSION_KEY = "aurelia_session_id";
const VISITS_KEY = "aurelia_visits";

function createSessionId() {
  if (window.crypto?.randomUUID) {
    return window.crypto.randomUUID();
  }
  return `sess-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function readStorage(key) {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key, value) {
  try {
    sessionStorage.setItem(key, value);
  } catch {
    // sessionStorage может быть недоступен — метрики всё равно отправятся.
  }
}

function nextVisitCount() {
  const previous = Number(readStorage(VISITS_KEY) || "0");
  writeStorage(VISITS_KEY, String(previous + 1));
  return Math.max(0, previous);
}

function describeTarget(element) {
  if (!element) {
    return "";
  }
  const label =
    element.dataset?.track ||
    element.getAttribute?.("aria-label") ||
    element.id ||
    element.getAttribute?.("name") ||
    element.textContent?.trim().slice(0, 48) ||
    element.tagName;
  return String(label || element.tagName).slice(0, 80);
}

/**
 * Собирает метрики сессии без блокировки интерфейса.
 * Данные отправляются раз в минуту, при уходе со страницы и после заявки.
 */
export function createBehaviorTracker() {
  let sessionId = readStorage(SESSION_KEY) || createSessionId();
  writeStorage(SESSION_KEY, sessionId);

  let activeSince = performance.now();
  let accumulatedMs = 0;
  let buttonClicks = 0;
  let clickTargets = [];
  let cursorPositions = [];
  let returnCount = nextVisitCount();
  let applicationId = null;
  let lastSampleAt = 0;
  let lastSentAt = 0;
  let hidden = document.visibilityState === "hidden";

  function activeSeconds() {
    const live = hidden ? 0 : performance.now() - activeSince;
    return Number(((accumulatedMs + live) / 1000).toFixed(2));
  }

  function snapshot() {
    return {
      session_id: sessionId,
      application_id: applicationId,
      time_on_page: activeSeconds(),
      button_clicks: buttonClicks,
      click_targets: clickTargets.slice(-100),
      cursor_positions: cursorPositions.slice(-400),
      return_count: returnCount,
    };
  }

  async function persist({ beacon = false } = {}) {
    const payload = snapshot();
    if (
      payload.time_on_page < 2 &&
      buttonClicks === 0 &&
      cursorPositions.length === 0
    ) {
      return;
    }
    lastSentAt = performance.now();

    if (beacon && navigator.sendBeacon) {
      const blob = new Blob([JSON.stringify(payload)], {
        type: "application/json",
      });
      if (navigator.sendBeacon("/api/behavior-metrics/", blob)) {
        return;
      }
    }

    try {
      await apiRequest("/behavior-metrics/", {
        method: "POST",
        body: JSON.stringify(payload),
        keepalive: beacon,
      });
    } catch (error) {
      console.warn("Не удалось сохранить поведенческие метрики:", error);
    }
  }

  document.addEventListener(
    "click",
    (event) => {
      const target = event.target.closest(
        "button, a, input, select, textarea, [data-track]",
      );
      if (!target) {
        return;
      }
      buttonClicks += 1;
      clickTargets.push(describeTarget(target));
      if (clickTargets.length > 100) {
        clickTargets = clickTargets.slice(-100);
      }
    },
    { passive: true },
  );

  document.addEventListener(
    "mousemove",
    (event) => {
      const now = performance.now();
      // 300 мс достаточно для heatmap и почти не влияет на ввод.
      if (now - lastSampleAt < 300) {
        return;
      }
      lastSampleAt = now;
      cursorPositions.push({
        x: Math.round(event.clientX),
        y: Math.round(event.clientY + window.scrollY),
        t: Math.round(now),
      });
      if (cursorPositions.length > 400) {
        cursorPositions.shift();
      }
    },
    { passive: true },
  );

  document.addEventListener("visibilitychange", () => {
    const now = performance.now();
    if (document.visibilityState === "hidden") {
      if (!hidden) {
        accumulatedMs += now - activeSince;
      }
      hidden = true;
      void persist({ beacon: true });
      return;
    }

    if (hidden) {
      hidden = false;
      activeSince = now;
      // Возврат к вкладке после паузы считаем дополнительным визитом.
      returnCount += 1;
    }
  });

  window.addEventListener("pagehide", () => {
    void persist({ beacon: true });
  });

  const timer = window.setInterval(() => {
    if (performance.now() - lastSentAt > 55_000) {
      void persist();
    }
  }, 60_000);

  return {
    async attachApplication(id) {
      applicationId = id;
      await persist();
    },
    restart() {
      sessionId = createSessionId();
      writeStorage(SESSION_KEY, sessionId);
      activeSince = performance.now();
      accumulatedMs = 0;
      buttonClicks = 0;
      clickTargets = [];
      cursorPositions = [];
      returnCount = 0;
      applicationId = null;
      lastSampleAt = 0;
      lastSentAt = 0;
    },
    stop() {
      window.clearInterval(timer);
    },
  };
}
