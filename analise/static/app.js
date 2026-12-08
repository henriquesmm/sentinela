const form = document.querySelector("#analysis-form");
const contentInput = document.querySelector("#conteudo");
const button = document.querySelector("#analyze-button");
const errorBox = document.querySelector("#form-error");
const resultCard = document.querySelector("#result-card");
const charCount = document.querySelector("#char-count");

const riskBadge = document.querySelector("#risk-badge");
const categoryOutput = document.querySelector("#category");
const alertsList = document.querySelector("#alerts-list");
const recommendationsList = document.querySelector("#recommendations-list");
const highlightBox = document.querySelector("#highlight-box");
const highlightedText = document.querySelector("#highlighted-text");

contentInput.addEventListener("input", () => {
  charCount.textContent = `${contentInput.value.length} / 5000`;
});

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function addListItem(list, text) {
  const item = document.createElement("li");
  item.textContent = text;
  list.appendChild(item);
}

function findAlertRange(content, alert) {
  if (
    Number.isInteger(alert.inicio) &&
    Number.isInteger(alert.fim) &&
    alert.inicio >= 0 &&
    alert.fim > alert.inicio &&
    alert.fim <= content.length
  ) {
    return { start: alert.inicio, end: alert.fim };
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

function showHighlightedContent(content, alerts) {
  highlightedText.replaceChildren();

  const ranges = alerts
    .map(findAlertRange.bind(null, content))
    .filter(Boolean)
    .sort((a, b) => a.start - b.start);

  let cursor = 0;

  for (const range of ranges) {
    if (range.start < cursor) continue;

    highlightedText.appendChild(
      document.createTextNode(content.slice(cursor, range.start))
    );

    const mark = document.createElement("mark");
    mark.textContent = content.slice(range.start, range.end);
    highlightedText.appendChild(mark);

    cursor = range.end;
  }

  highlightedText.appendChild(document.createTextNode(content.slice(cursor)));
  highlightBox.hidden = ranges.length === 0;
}

function renderResult(data, submittedContent) {
  const risk = String(data.risco || "não identificado").toLocaleLowerCase("pt-BR");
  riskBadge.textContent = `Risco ${risk}`;
  riskBadge.dataset.risk = risk;
  categoryOutput.textContent = data.categoria || "Não identificada";

  const rawAlerts = Array.isArray(data.alertas) ? data.alertas : [];
  const alerts = rawAlerts.map((alert) => {
    if (typeof alert === "string") {
      return { motivo: alert };
    }
    return alert || {};
  });

  alertsList.replaceChildren();

  if (alerts.length === 0) {
    addListItem(alertsList, "Nenhum sinal conhecido foi identificado.");
  } else {
    for (const alert of alerts) {
      const reason = alert.motivo || alert.descricao || "Sinal suspeito identificado.";
      const excerpt = alert.trecho ? `Trecho: “${alert.trecho}”. ` : "";
      addListItem(alertsList, `${excerpt}${reason}`);
    }
  }

  const recommendations = Array.isArray(data.recomendacoes)
    ? data.recomendacoes
    : data.recomendacao
      ? [data.recomendacao]
      : [];

  recommendationsList.replaceChildren();

  if (recommendations.length === 0) {
    addListItem(
      recommendationsList,
      "Confirme a informação pelo aplicativo ou site oficial da empresa."
    );
  } else {
    recommendations.forEach((recommendation) => {
      addListItem(recommendationsList, String(recommendation));
    });
  }

  showHighlightedContent(submittedContent, alerts);
  resultCard.hidden = false;
  resultCard.scrollIntoView({ behavior: "smooth", block: "start" });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.hidden = true;
  resultCard.hidden = true;

  const conteudo = contentInput.value.trim();

  if (!conteudo) {
    showError("Cole uma mensagem ou link antes de analisar.");
    contentInput.focus();
    return;
  }

  button.disabled = true;
  button.lastChild.textContent = " Analisando...";

  const csrfToken = form.querySelector("[name=csrfmiddlewaretoken]").value;

  try {
    const response = await fetch("/api/analisar", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken
      },
      body: JSON.stringify({ conteudo })
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.erro || "Não foi possível analisar esse conteúdo.");
    }

    renderResult(data, conteudo);
  } catch (error) {
    showError(
      error.message ||
      "Não foi possível conectar à API. Confira se o servidor está em execução."
    );
  } finally {
    button.disabled = false;
    button.lastChild.textContent = " Analisar conteúdo";
  }
});
