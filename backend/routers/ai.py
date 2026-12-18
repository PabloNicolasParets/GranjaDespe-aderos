from fastapi import APIRouter, HTTPException

from models import AiQuestionRequest, AiStatusResponse, AiTextResponse
from repositories import database
from services import ai


router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.get("/status", response_model=AiStatusResponse)
def ai_status():
    return ai.get_ai_status()


@router.post("/insights", response_model=AiTextResponse)
def ai_insights():
    try:
        with database() as db:
            return ai.generate_dashboard_insights(db)
    except ai.AiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ai.AiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/ask", response_model=AiTextResponse)
def ai_ask(payload: AiQuestionRequest):
    try:
        with database() as db:
            return ai.answer_farm_question(db, payload.question)
    except ai.AiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ai.AiServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
