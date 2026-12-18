import { useEffect, useState } from "react";
import { AlertCircle, RefreshCw, Send, Sparkles } from "lucide-react";
import MarkdownText from "./MarkdownText.jsx";

const SUGGESTED_QUESTIONS = [
  "¿Qué alimentos necesitan reposición primero?",
  "¿Qué categoría tiene mejor y peor ganancia diaria (GDP)?",
  "¿Hay animales con bajo peso o sin pesajes recientes?",
  "Dame un resumen de bajas y salidas registradas.",
];

export default function AiAssistant({ request }) {
  const [status, setStatus] = useState(null);
  const [statusError, setStatusError] = useState("");
  const [insight, setInsight] = useState(null);
  const [insightBusy, setInsightBusy] = useState(false);
  const [insightError, setInsightError] = useState("");

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [askBusy, setAskBusy] = useState(false);
  const [askError, setAskError] = useState("");

  useEffect(() => {
    let active = true;
    request("/api/ai/status")
      .then((data) => {
        if (active) setStatus(data);
      })
      .catch((reason) => {
        if (active) setStatusError(reason.message || "No se pudo consultar el estado de IA.");
      });
    return () => {
      active = false;
    };
  }, [request]);

  async function generateInsights() {
    setInsightBusy(true);
    setInsightError("");
    try {
      const data = await request("/api/ai/insights", { method: "POST" });
      setInsight(data);
    } catch (reason) {
      setInsightError(reason.message || "No se pudo generar el resumen.");
    } finally {
      setInsightBusy(false);
    }
  }

  async function askQuestion(event, presetText) {
    if (event) event.preventDefault();
    const prompt = (presetText ?? question).trim();
    if (prompt.length < 2 || askBusy) return;

    setAskBusy(true);
    setAskError("");
    setQuestion("");
    setMessages((prev) => [...prev, { role: "user", text: prompt }]);

    try {
      const data = await request("/api/ai/ask", {
        method: "POST",
        body: JSON.stringify({ question: prompt }),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: data.answer,
          model: data.model,
          generatedAt: data.generated_at,
        },
      ]);
    } catch (reason) {
      setAskError(reason.message || "No se pudo obtener respuesta del asistente.");
    } finally {
      setAskBusy(false);
    }
  }

  const configured = status?.configured ?? false;

  return (
    <>
      <div className="page-heading page-heading-row">
        <div>
          <div className="eyebrow">
            <span className="eyebrow-line" /> INTELIGENCIA ARTIFICIAL · GEMINI
          </div>
          <h1>Asistente IA</h1>
          <p>Resumen ejecutivo y consultas en lenguaje natural sobre los datos reales de la granja.</p>
        </div>
        {status && (
          <span className={`status-pill ai-status-pill ${configured ? "status-green" : "status-amber"}`}>
            {configured ? `Activo · ${status.model}` : "Sin GEMINI_API_KEY"}
          </span>
        )}
      </div>

      {statusError && (
        <div className="error-banner">
          <AlertCircle size={18} />
          <span>{statusError}</span>
        </div>
      )}

      {status && !configured && (
        <div className="method-note ai-config-note">
          <div className="note-icon">
            <AlertCircle size={17} />
          </div>
          <p>
            <b>Configuración pendiente en el backend</b>
            <span>
              Agregá <code>GEMINI_API_KEY</code> en <code>backend/.env</code> (podés guiarte con{" "}
              <code>backend/.env.example</code>) y reiniciá Uvicorn para habilitar las consultas con{" "}
              <code>{status.model}</code>.
            </span>
          </p>
        </div>
      )}

      <section className="ai-grid">
        <div className="panel ai-panel">
          <div className="panel-heading">
            <div>
              <h2>Resumen ejecutivo</h2>
              <p>Análisis de solo lectura basado en tablero, animales y alimentos</p>
            </div>
            <button
              className="button button-green"
              onClick={generateInsights}
              disabled={!configured || insightBusy}
            >
              <RefreshCw size={15} className={insightBusy ? "ai-spin" : ""} />
              {insightBusy ? "Analizando…" : insight ? "Regenerar" : "Generar resumen"}
            </button>
          </div>
          <div className="ai-panel-body">
            {insightError && (
              <div className="form-error ai-inline-error">
                <AlertCircle size={16} />
                <span>{insightError}</span>
              </div>
            )}
            {insight ? (
              <div className="ai-answer-box">
                <div className="ai-answer-scroll">
                  <MarkdownText content={insight.answer} />
                </div>
                <div className="ai-meta">
                  Modelo: {insight.model} ·{" "}
                  {new Date(insight.generated_at).toLocaleString("es-AR", {
                    day: "2-digit",
                    month: "short",
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </div>
              </div>
            ) : (
              <div className="ai-empty-state">
                <div className="ai-empty-icon">
                  <Sparkles size={20} />
                </div>
                <b>Sin resumen generado todavía</b>
                <span>
                  Tocá <b>Generar resumen</b> para obtener un diagnóstico breve del rodeo, alertas de
                  stock y próximos pasos recomendados.
                </span>
              </div>
            )}
          </div>
        </div>

        <div className="panel ai-panel">
          <div className="panel-heading">
            <div>
              <h2>Consultas sobre la granja</h2>
              <p>Hacé preguntas puntuales sobre categorías, pesajes, eventos o stock</p>
            </div>
          </div>
          <div className="ai-panel-body">
            <div className="ai-suggestions">
              {SUGGESTED_QUESTIONS.map((item) => (
                <button
                  key={item}
                  type="button"
                  className="ai-chip"
                  disabled={!configured || askBusy}
                  onClick={() => askQuestion(null, item)}
                >
                  {item}
                </button>
              ))}
            </div>

            <div className="ai-thread">
              {messages.length === 0 ? (
                <div className="ai-thread-empty">
                  Elegí una pregunta sugerida o escribí la tuya abajo.
                </div>
              ) : (
                messages.map((msg, index) => (
                  <div
                    key={`${msg.role}-${index}`}
                    className={`ai-message ${msg.role === "user" ? "ai-message-user" : "ai-message-bot"}`}
                  >
                    <span className="ai-message-role">
                      {msg.role === "user" ? "Vos" : `Gemini · ${msg.model || "Asistente"}`}
                    </span>
                    <div className="ai-message-text">
                      {msg.role === "assistant" ? <MarkdownText content={msg.text} /> : msg.text}
                    </div>
                  </div>
                ))
              )}
              {askBusy && (
                <div className="ai-message ai-message-bot">
                  <span className="ai-message-role">Gemini · Asistente</span>
                  <div className="ai-message-text ai-typing">Consultando los datos de la granja…</div>
                </div>
              )}
            </div>

            {askError && (
              <div className="form-error ai-inline-error">
                <AlertCircle size={16} />
                <span>{askError}</span>
              </div>
            )}

            <form className="ai-form" onSubmit={askQuestion}>
              <input
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="Ej. ¿Cuántos animales activos hay en Iniciación?"
                disabled={!configured || askBusy}
                maxLength={1000}
              />
              <button
                type="submit"
                className="button button-dark"
                disabled={!configured || askBusy || question.trim().length < 2}
              >
                <Send size={15} />
                Preguntar
              </button>
            </form>
          </div>
        </div>
      </section>

      <div className="method-note">
        <div className="note-icon">
          <Sparkles size={17} />
        </div>
        <p>
          <b>Modo de solo lectura</b>
          <span>
            El asistente analiza una foto actual de los datos en SQLite sin modificar registros. Si
            faltan datos en el sistema, te lo va a indicar en lugar de estimarlos.
          </span>
        </p>
      </div>
    </>
  );
}
