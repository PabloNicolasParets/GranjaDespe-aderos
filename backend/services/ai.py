import json
import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any

from config import (
    get_gemini_api_key,
    get_gemini_fallback_model,
    get_gemini_model,
)
from services.animals import list_animals
from services.dashboard import get_dashboard
from services.foods import list_foods
from services import rag


logger = logging.getLogger(__name__)


SYSTEM_INSTRUCTION = (
    "Sos el asistente de gestión productiva de Granja Oberlin (Despeñaderos, Córdoba, Argentina). "
    "Respondé siempre en español claro, directo y práctico, orientado a la toma de decisiones en una "
    "granja porcina.\n"
    "Reglas estrictas:\n"
    "- Basá todas las cifras, alertas y conclusiones únicamente en los datos JSON entregados.\n"
    "- No inventes pesos, fechas, existencias ni eventos que no figuren en los datos.\n"
    "- Si falta información para responder algo, indicalo explícitamente.\n"
    "- Trabajás en modo de solo lectura: nunca afirmes haber guardado ni modificado registros.\n"
    "- Mantené respuestas ordenadas y concisas, con viñetas breves cuando convenga."
)


class AiNotConfiguredError(Exception):
    pass


class AiServiceError(Exception):
    pass


class AiModelUnavailableError(AiServiceError):
    pass


def get_ai_status() -> dict[str, Any]:
    return {
        "configured": bool(get_gemini_api_key()),
        "provider": "gemini",
        "model": get_gemini_model(),
    }


def _round_value(value: float | None, digits: int = 3) -> float | None:
    return round(value, digits) if isinstance(value, (int, float)) else value


def build_farm_context(db: sqlite3.Connection) -> dict[str, Any]:
    dashboard = get_dashboard(db)
    foods = list_foods(db)
    animals = list_animals(db, None, None, None)

    categories_summary = [
        {
            "category": row["category"],
            "active_animals": row["active_animals"],
            "average_weight_kg": _round_value(row["average_weight"], 2),
            "target_weight_kg": row["target_weight"],
            "average_daily_gain_kg_day": _round_value(row["average_daily_gain"], 3),
            "max_weight_kg": _round_value(row["max_weight"], 2),
            "deaths_or_losses": row["deaths_or_losses"],
            "exits": row["exits"],
        }
        for row in dashboard["categories"]
    ]

    foods_summary = [
        {
            "name": food["name"],
            "category": food["category"] or "Uso general",
            "bags": _round_value(food["bags"], 2),
            "kg_per_bag": _round_value(food["kg_per_bag"], 2),
            "total_stock_kg": _round_value(food["total_stock_kg"], 2),
            "active_animals": food["active_animals"],
            "daily_consumption_kg": _round_value(food["daily_consumption_kg"], 2),
            "autonomy_days": _round_value(food["autonomy_days"], 1),
            "estimated_depletion": food["estimated_depletion"],
            "stock_status": food["stock_status"],
        }
        for food in foods
    ]

    animals_summary = [
        {
            "identifier": animal["identifier"],
            "category": animal["category"],
            "status": animal["status"],
            "birth_date": animal["birth_date"],
            "latest_weight_kg": _round_value(animal["latest_weight"], 2),
            "latest_weight_date": animal["latest_weight_date"],
            "average_daily_gain_kg_day": _round_value(animal["average_daily_gain"], 3),
            "weights_count": len(animal["weights"]),
            "notes": animal["notes"],
            "recent_events": [
                {
                    "date": event["event_date"],
                    "type": event["event_type"],
                    "notes": event["notes"],
                }
                for event in animal["events"][:3]
            ],
        }
        for animal in animals[:150]
    ]

    return {
        "generated_date": datetime.now(timezone.utc).date().isoformat(),
        "summary": {
            "active_animals": dashboard["active_animals"],
            "total_animals_records": len(animals),
            "included_animals_records": len(animals_summary),
            "average_weight_kg": _round_value(dashboard["average_weight"], 2),
            "average_daily_gain_kg_day": _round_value(dashboard["average_daily_gain"], 3),
            "minimum_food_autonomy_days": _round_value(
                dashboard["minimum_food_autonomy_days"], 1
            ),
            "food_alerts_count": len(dashboard["food_alerts"]),
        },
        "categories": categories_summary,
        "foods": foods_summary,
        "animals": animals_summary,
    }


def _format_gemini_error(exc: Exception, model: str) -> str:
    detail = str(exc)
    upper = detail.upper()
    if "503" in upper or "UNAVAILABLE" in upper:
        return (
            f"El modelo {model} está saturado temporalmente (503 UNAVAILABLE). "
            "Probá de nuevo en unos segundos o cambiá GEMINI_MODEL en backend/.env "
            "(por ejemplo a gemini-3.5-flash-lite)."
        )
    if "429" in upper or "RESOURCE_EXHAUSTED" in upper or "QUOTA" in upper:
        return (
            f"Se alcanzó el límite de cuota/solicitudes para {model} (429). "
            "Esperá un momento o revisá tu cuota en Google AI Studio."
        )
    if "401" in upper or "403" in upper or "API_KEY_INVALID" in upper or "PERMISSION_DENIED" in upper:
        return (
            "La API key de Gemini fue rechazada o no tiene permisos. "
            "Revisá GEMINI_API_KEY en backend/.env."
        )
    if "404" in upper or "NOT_FOUND" in upper:
        return (
            f"El modelo {model} no existe o no está disponible para tu cuenta (404). "
            "Revisá GEMINI_MODEL en backend/.env."
        )
    return (
        "No se pudo obtener respuesta de Gemini. "
        "Verificá la API key, el modelo configurado y la conexión."
    )


def _is_unavailable_error(exc: Exception) -> bool:
    upper = str(exc).upper()
    return "503" in upper or "UNAVAILABLE" in upper


def _generate_with_gemini(prompt: str, model: str, api_key: str) -> str:
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise AiServiceError(
            "El paquete google-genai no está instalado en el backend."
        ) from exc

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.3,
                max_output_tokens=4096,
                thinking_config=types.ThinkingConfig(
                    thinking_level=types.ThinkingLevel.LOW
                ),
            ),
        )
    except Exception as exc:
        logger.warning("Gemini API error (model=%s): %s", model, exc)
        message = _format_gemini_error(exc, model)
        if _is_unavailable_error(exc):
            raise AiModelUnavailableError(message) from exc
        raise AiServiceError(message) from exc

    candidates = getattr(response, "candidates", None) or []
    if candidates:
        finish_reason = getattr(candidates[0], "finish_reason", None)
        if finish_reason and "MAX_TOKENS" in str(finish_reason).upper():
            logger.warning(
                "Gemini response truncated by MAX_TOKENS (model=%s)", model
            )

    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise AiServiceError("Gemini devolvió una respuesta vacía.")
    return text


def _run_prompt(prompt: str) -> dict[str, str]:
    api_key = get_gemini_api_key()
    if not api_key:
        raise AiNotConfiguredError(
            "Falta configurar GEMINI_API_KEY en backend/.env para usar el asistente de IA."
        )
    primary_model = get_gemini_model()
    fallback_model = get_gemini_fallback_model()
    models_to_try = [primary_model]
    if fallback_model and fallback_model != primary_model:
        models_to_try.append(fallback_model)

    last_error: AiServiceError | None = None
    for index, model in enumerate(models_to_try):
        try:
            answer = _generate_with_gemini(prompt=prompt, model=model, api_key=api_key)
            return {
                "answer": answer,
                "model": model,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        except AiModelUnavailableError as exc:
            last_error = exc
            has_next = index + 1 < len(models_to_try)
            if has_next:
                logger.warning(
                    "Modelo %s no disponible (503); reintentando con fallback %s",
                    model,
                    models_to_try[index + 1],
                )
                continue
            raise
    if last_error:
        raise last_error
    raise AiServiceError("No hay un modelo de Gemini configurado.")


def generate_dashboard_insights(db: sqlite3.Connection) -> dict[str, str]:
    context = build_farm_context(db)
    serialized = json.dumps(context, ensure_ascii=False)
    prompt = (
        "Analizá el estado actual de la granja y redactá un resumen ejecutivo claro en Markdown "
        "(usando títulos ###, viñetas y **negritas** para cifras clave) con tres secciones completas:\n"
        "1. Estado general del rodeo (existencias, peso promedio frente a objetivos y GDP).\n"
        "2. Alertas prioritarias de alimentos (stock crítico o bajo y días de autonomía).\n"
        "3. Próximas acciones recomendadas (hasta 3 puntos concretos basados en los datos).\n\n"
        f"Datos actuales de la granja (JSON):\n{serialized}"
    )
    return _run_prompt(prompt)


def answer_farm_question(db: sqlite3.Connection, question: str) -> dict[str, str]:
    context = build_farm_context(db)
    serialized = json.dumps(context, ensure_ascii=False)
    sources = rag.retrieve(db, question, limit=5)
    documents_context = "\n\n".join(
        f"[Documento: {item['filename']} | relevancia: {item['score']}]\n{item['content']}"
        for item in sources
    ) or "No se recuperaron fragmentos documentales relevantes."
    prompt = (
        f"Pregunta del usuario: {question.strip()}\n\n"
        "DATOS OPERATIVOS ACTUALES (fuente de verdad para cifras y existencias):\n"
        f"{serialized}\n\n"
        "CONTEXTO DOCUMENTAL RECUPERADO (fuente de procedimientos y conocimiento técnico):\n"
        f"{documents_context}\n\n"
        "Respondé combinando ambas fuentes cuando corresponda. Priorizá SQLite para cifras actuales; "
        "usá los documentos para explicar procedimientos. Si las fuentes no alcanzan, decilo. "
        "No presentes recomendaciones técnicas o sanitarias como diagnóstico veterinario."
    )
    result = _run_prompt(prompt)
    result["sources"] = [
        {"document_id": item["document_id"], "filename": item["filename"], "score": item["score"]}
        for item in sources
    ]
    result["retrieval_mode"] = "hybrid" if sources else "live_data"
    return result
