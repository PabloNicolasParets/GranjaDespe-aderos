from datetime import date

from pydantic import BaseModel, Field


class AnimalCreate(BaseModel):
    identifier: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=80)
    birth_date: date | None = None
    notes: str = ""


class AnimalUpdate(BaseModel):
    identifier: str | None = Field(default=None, min_length=1, max_length=80)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    birth_date: date | None = None
    notes: str | None = None
    status: str | None = Field(default=None, pattern="^(Activo|Inactivo)$")


class WeightCreate(BaseModel):
    weighed_on: date
    kg: float = Field(gt=0)


class EventCreate(BaseModel):
    event_date: date
    event_type: str = Field(min_length=1, max_length=80)
    notes: str = ""


class FoodCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str = ""
    bags: float = Field(ge=0)
    kg_per_bag: float = Field(ge=0)
    consumption_per_animal_day: float = Field(ge=0)
    untracked_animals: int = Field(default=0, ge=0)


class FoodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: str | None = None
    bags: float | None = Field(default=None, ge=0)
    kg_per_bag: float | None = Field(default=None, ge=0)
    consumption_per_animal_day: float | None = Field(default=None, ge=0)
    untracked_animals: int | None = Field(default=None, ge=0)


class AiStatusResponse(BaseModel):
    configured: bool
    provider: str = "gemini"
    model: str


class AiQuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)


class AiTextResponse(BaseModel):
    answer: str
    model: str
    generated_at: str
    sources: list[dict] = Field(default_factory=list)
    retrieval_mode: str = "live_data"
    tools_used: list[dict] = Field(default_factory=list)


class RagDocumentResponse(BaseModel):
    id: int
    filename: str
    content_type: str
    created_at: str
    chunks_count: int = 0


class RagDocumentListResponse(BaseModel):
    documents: list[RagDocumentResponse]
