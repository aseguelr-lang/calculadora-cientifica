(() => {
  "use strict";

  const API = "/api";
  const $ = (sel) => document.querySelector(sel);

  const input = $("#expression");
  const resultEl = $("#result");
  const statusEl = $("#status");
  const historyEl = $("#history");
  const historyList = $("#historyList");
  const historyEmpty = $("#historyEmpty");
  const historyToggle = $("#historyToggle");

  const state = {
    angleMode: load("angleMode", "deg"),
    ans: null,
    justEvaluated: false,
    previewTimer: null,
    previewSeq: 0,
  };

  function load(key, fallback) {
    try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, value); } catch { /* almacenamiento no disponible */ }
  }

  // ------------------------------------------------------------------ API

  async function request(path, options = {}) {
    const res = await fetch(API + path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      let msg = data.detail;
      if (Array.isArray(msg)) msg = msg[0]?.msg ?? "Solicitud no válida";
      throw new Error(msg || `Error ${res.status}`);
    }
    return data;
  }

  const calculate = (expression, save = true) =>
    request("/calculate", {
      method: "POST",
      body: JSON.stringify({
        expression,
        angle_mode: state.angleMode,
        ans: state.ans,
        save,
      }),
    });

  // ------------------------------------------------------------ Pantalla

  function showResult(text, kind = "final") {
    resultEl.textContent = text;
    resultEl.classList.toggle("preview", kind === "preview");
    resultEl.classList.toggle("error", kind === "error");
    statusEl.textContent = "";
  }

  function clearResult() {
    resultEl.textContent = "";
    resultEl.className = "result";
    statusEl.textContent = "";
  }

  function insertAtCursor(text) {
    // Tras "=", un número empieza un cálculo nuevo; un operador continúa con ans
    if (state.justEvaluated) {
      const continues = /^[\s+\−×÷^!)]|^ mod |^\^/.test(text);
      input.value = continues ? "ans" : "";
      state.justEvaluated = false;
    }
    const start = input.selectionStart ?? input.value.length;
    const end = input.selectionEnd ?? input.value.length;
    input.setRangeText(text, start, end, "end");
    focusInput();
    onInputChanged();
  }

  function backspace() {
    state.justEvaluated = false;
    const start = input.selectionStart ?? input.value.length;
    const end = input.selectionEnd ?? input.value.length;
    if (start !== end) {
      input.setRangeText("", start, end, "end");
    } else if (start > 0) {
      // Borra funciones completas de una vez: "sin(" -> ""
      const before = input.value.slice(0, start);
      const m = before.match(/(asin|acos|atan|sin|cos|tan|log|ln|abs|ans|√)\($|ans$| mod $/);
      const len = m ? m[0].length : 1;
      input.setRangeText("", start - len, start, "end");
    }
    focusInput();
    onInputChanged();
  }

  function clearAll() {
    input.value = "";
    state.justEvaluated = false;
    clearResult();
    focusInput();
  }

  function focusInput() {
    // En móvil evitamos abrir el teclado del sistema
    if (window.matchMedia("(pointer: fine)").matches) input.focus();
  }

  function onInputChanged() {
    clearTimeout(state.previewTimer);
    const expr = input.value.trim();
    if (!expr) { clearResult(); return; }
    state.previewTimer = setTimeout(() => preview(expr), 250);
  }

  async function preview(expr) {
    const seq = ++state.previewSeq;
    try {
      const data = await calculate(expr, false);
      if (seq !== state.previewSeq || expr !== input.value.trim()) return;
      showResult("= " + data.formatted, "preview");
    } catch {
      // Una expresión a medio escribir no es un error: simplemente no mostramos vista previa
      if (seq === state.previewSeq) clearResult();
    }
  }

  async function equals() {
    const expr = input.value.trim();
    if (!expr) return;
    clearTimeout(state.previewTimer);
    state.previewSeq++;
    try {
      const data = await calculate(expr, true);
      state.ans = data.result;
      showResult(data.formatted);
      input.value = data.formatted;
      state.justEvaluated = true;
      refreshHistory();
    } catch (err) {
      showResult(err.message, "error");
    }
  }

  // ------------------------------------------------------------ Historial

  async function refreshHistory() {
    try {
      const items = await request("/history?limit=50");
      renderHistory(items);
    } catch { /* el historial no es crítico */ }
  }

  function renderHistory(items) {
    historyList.replaceChildren();
    historyEmpty.hidden = items.length > 0;
    for (const item of items) {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.title = "Usar esta expresión";

      const expr = document.createElement("span");
      expr.className = "h-expr";
      expr.textContent = item.expression;

      const res = document.createElement("span");
      res.className = "h-res";
      const mode = document.createElement("span");
      mode.className = "h-mode";
      mode.textContent = item.angle_mode.toUpperCase();
      res.append(mode, document.createTextNode("= " + item.formatted));

      btn.append(expr, res);
      btn.addEventListener("click", () => {
        input.value = item.expression;
        state.justEvaluated = false;
        state.ans = item.result;
        onInputChanged();
        focusInput();
        if (historyEl.classList.contains("open")) toggleHistory(false);
      });
      li.append(btn);
      historyList.append(li);
    }
  }

  function toggleHistory(force) {
    const open = force ?? !historyEl.classList.contains("open");
    historyEl.classList.toggle("open", open);
    historyToggle.setAttribute("aria-expanded", String(open));
  }

  // ------------------------------------------------------------ Modo ángulo

  function setAngleMode(mode) {
    state.angleMode = mode;
    save("angleMode", mode);
    document.querySelectorAll("[data-angle]").forEach((b) => {
      b.setAttribute("aria-checked", String(b.dataset.angle === mode));
    });
    if (input.value.trim() && !state.justEvaluated) onInputChanged();
  }

  // ------------------------------------------------------------ Eventos

  document.querySelectorAll(".keys button").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.insert !== undefined) insertAtCursor(btn.dataset.insert);
      else if (btn.dataset.action === "clear") clearAll();
      else if (btn.dataset.action === "backspace") backspace();
      else if (btn.dataset.action === "equals") equals();
    });
  });

  document.querySelectorAll("[data-angle]").forEach((b) =>
    b.addEventListener("click", () => setAngleMode(b.dataset.angle))
  );

  historyToggle.addEventListener("click", () => toggleHistory());

  $("#clearHistory").addEventListener("click", async () => {
    try {
      await request("/history", { method: "DELETE" });
      renderHistory([]);
    } catch (err) {
      statusEl.textContent = err.message;
    }
  });

  input.addEventListener("input", () => {
    state.justEvaluated = false;
    onInputChanged();
  });

  // Atajos de teclado (funcionan aunque el foco no esté en la pantalla)
  const keyMap = { "*": "×", "/": "÷", "-": "−" };

  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;

    if (e.key === "Enter" || (e.key === "=" )) {
      e.preventDefault();
      flash('[data-action="equals"]');
      equals();
      return;
    }
    if (e.key === "Escape") {
      e.preventDefault();
      flash('[data-action="clear"]');
      clearAll();
      return;
    }

    // Si el foco está en la pantalla, dejamos que el input maneje la escritura,
    // pero traducimos los operadores ASCII a sus símbolos.
    if (document.activeElement === input) {
      if (keyMap[e.key]) {
        e.preventDefault();
        insertAtCursor(keyMap[e.key]);
      }
      return;
    }

    if (e.key === "Backspace") {
      e.preventDefault();
      backspace();
      return;
    }
    if (/^[0-9.+()^!]$/.test(e.key)) {
      e.preventDefault();
      insertAtCursor(e.key);
      flash(`[data-insert="${CSS.escape(e.key)}"]`);
    } else if (keyMap[e.key]) {
      e.preventDefault();
      insertAtCursor(keyMap[e.key]);
      flash(`[data-insert="${keyMap[e.key]}"]`);
    }
  });

  function flash(selector) {
    const el = document.querySelector(selector);
    if (!el) return;
    el.classList.add("pressed");
    setTimeout(() => el.classList.remove("pressed"), 100);
  }

  // ------------------------------------------------------------ Inicio

  setAngleMode(state.angleMode);
  refreshHistory();
  focusInput();
})();
