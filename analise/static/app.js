const form = document.querySelector("#analysis-form");
const contentInput = document.querySelector("#conteudo");
const button = document.querySelector("#analyze-button");
const errorBox = document.querySelector("#form-error");
const resultCard = document.querySelector("#result-card");
const charCount = document.querySelector("#char-count");

const emptyState = document.querySelector("#empty-state");
const riskBadge = document.querySelector("#risk-badge");
const categoryOutput = document.querySelector("#category");
const alertsList = document.querySelector("#alerts-list");
const recommendationsList = document.querySelector("#recommendations-list");
const highlightBox = document.querySelector("#highlight-box");
const highlightedText = document.querySelector("#highlighted-text");

function updateCharCount() {
  charCount.textContent = `${contentInput.value.length} / 5000`;
}

contentInput.addEventListener("input", updateCharCount);

document.querySelectorAll(".example").forEach((exampleButton) => {
  exampleButton.addEventListener("click", () => {
    contentInput.value = exampleButton.dataset.example;
    updateCharCount();
    form.requestSubmit();
  });
});

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function toJsIndex(content, pos) {
  return Array.from(content).slice(0, pos).join("").length;
}

function findAlertRange(content, alert) {
  if (Number.isInteger(alert.inicio) && Number.isInteger(alert.fim)) {
    const start = toJsIndex(content, alert.inicio);
    const end = toJsIndex(content, alert.fim);
    if (start >= 0 && end > start && end <= content.length) {
      return { start, end };
    }
  }

  if (alert.trecho) {
    const start = content.toLocaleLowerCase("pt-BR")
      .indexOf(alert.trecho.toLocaleLowerCase("pt-BR"));
    if (start >= 0) {
      return { start, end: start + alert.trecho.length };
    }
  }

  return null;
}

function groupAlerts(content, alerts) {
  const groups = [];
  const loose = [];

  for (const alert of alerts) {
    const range = findAlertRange(content, alert);
    if (!range) {
      loose.push({ range: null, trecho: alert.trecho, motivos: [alert.motivo] });
      continue;
    }

    const same = groups.find(
      (group) => group.range.start === range.start && group.range.end === range.end
    );
    if (same) {
      same.motivos.push(alert.motivo);
    } else {
      groups.push({ range, trecho: content.slice(range.start, range.end), motivos: [alert.motivo] });
    }
  }

  groups.sort((a, b) => a.range.start - b.range.start);

  let cursor = 0;
  for (const group of groups) {
    if (group.range.start < cursor) {
      group.range = null;
    } else {
      cursor = group.range.end;
    }
  }

  let number = 0;
  for (const group of groups) {
    if (group.range) group.number = ++number;
  }

  return [...groups, ...loose];
}

function numberBadge(className, number) {
  const badge = document.createElement("span");
  badge.className = className;
  badge.textContent = number;
  badge.setAttribute("aria-hidden", "true");
  return badge;
}

function showHighlightedContent(content, groups) {
  highlightedText.replaceChildren();
  const marked = groups.filter((group) => group.range);
  let cursor = 0;

  for (const group of marked) {
    highlightedText.append(content.slice(cursor, group.range.start));

    const mark = document.createElement("mark");
    mark.textContent = content.slice(group.range.start, group.range.end);
    highlightedText.append(mark, numberBadge("mark-number", group.number));

    cursor = group.range.end;
  }

  highlightedText.append(content.slice(cursor));
  highlightBox.hidden = marked.length === 0;
}

function showAlerts(groups) {
  alertsList.replaceChildren();

  if (groups.length === 0) {
    const item = document.createElement("li");
    item.append(document.createElement("span"));
    const text = document.createElement("span");
    text.className = "alert-reason";
    text.textContent = "Nenhum sinal conhecido foi encontrado.";
    item.append(text);
    alertsList.append(item);
    return;
  }

  for (const group of groups) {
    const item = document.createElement("li");
    item.append(
      group.number ? numberBadge("alert-number", group.number) : document.createElement("span")
    );

    const body = document.createElement("div");
    if (group.trecho) {
      const quote = document.createElement("span");
      quote.className = "alert-quote";
      quote.textContent = `“${group.trecho}”`;
      body.append(quote);
    }
    for (const motivo of group.motivos) {
      const reason = document.createElement("span");
      reason.className = "alert-reason";
      reason.textContent = motivo || "Sinal suspeito identificado.";
      body.append(reason);
    }

    item.append(body);
    alertsList.append(item);
  }
}

function showRecommendations(recommendations) {
  recommendationsList.replaceChildren();
  const items = recommendations.length
    ? recommendations
    : ["Confirme a informação pelo aplicativo ou site oficial da empresa."];

  for (const text of items) {
    const item = document.createElement("li");
    item.textContent = String(text);
    recommendationsList.append(item);
  }
}

function renderResult(data, submittedContent) {
  const risk = String(data.risco || "baixo").toLocaleLowerCase("pt-BR");

  resultCard.dataset.risk = risk;
  riskBadge.textContent = `Risco ${risk}`;
  categoryOutput.textContent = data.categoria || "Tipo não identificado";

  const alerts = (Array.isArray(data.alertas) ? data.alertas : []).map((alert) =>
    typeof alert === "string" ? { motivo: alert } : alert || {}
  );
  const groups = groupAlerts(submittedContent, alerts);

  showHighlightedContent(submittedContent, groups);
  showAlerts(groups);
  showRecommendations(Array.isArray(data.recomendacoes) ? data.recomendacoes : []);

  emptyState.hidden = true;
  resultCard.hidden = false;

  if (window.matchMedia("(max-width: 860px)").matches) {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    resultCard.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  }
}

function showEmptyState() {
  resultCard.hidden = true;
  emptyState.hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.hidden = true;

  const conteudo = contentInput.value.trim();

  if (!conteudo) {
    showEmptyState();
    showError("Cole uma mensagem ou link antes de verificar.");
    contentInput.focus();
    return;
  }

  button.disabled = true;
  button.textContent = "Verificando...";

  const csrfToken = form.querySelector("[name=csrfmiddlewaretoken]").value;

  try {
    const response = await fetch("/api/analisar", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
      },
      body: JSON.stringify({ conteudo }),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.erro || "Não foi possível verificar esse conteúdo.");
    }

    renderResult(data, conteudo);
  } catch (error) {
    showEmptyState();
    showError(
      error instanceof SyntaxError || error instanceof TypeError
        ? "Não foi possível conectar ao servidor. Confira se ele está rodando."
        : error.message
    );
  } finally {
    button.disabled = false;
    button.textContent = "Verificar";
  }
});