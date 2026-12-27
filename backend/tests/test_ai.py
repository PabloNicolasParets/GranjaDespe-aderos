from services import ai


def test_ai_status_reports_unconfigured_without_key(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")

    response = client.get("/api/ai/status")
    assert response.status_code == 200
    assert response.json() == {
        "configured": False,
        "provider": "gemini",
        "model": "gemini-3.8-flash",
    }


def test_ai_endpoints_return_503_when_api_key_is_missing(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    assert client.post("/api/ai/insights").status_code == 503
    assert (
        client.post("/api/ai/ask", json={"question": "¿Cuántos animales hay?"}).status_code
        == 503
    )


def test_ai_insights_sends_farm_context_and_returns_answer(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")

    animal_response = client.post(
        "/api/animals",
        json={"identifier": "CERDO-900", "category": "Iniciación", "notes": "lote prueba"},
    )
    assert animal_response.status_code == 201
    food_response = client.post(
        "/api/foods",
        json={
            "name": "Iniciador Test",
            "category": "Iniciación",
            "bags": 1,
            "kg_per_bag": 25,
            "consumption_per_animal_day": 10,
            "untracked_animals": 0,
        },
    )
    assert food_response.status_code == 201

    captured = {}

    def fake_generate(prompt: str, model: str, api_key: str) -> str:
        captured["prompt"] = prompt
        captured["model"] = model
        captured["api_key"] = api_key
        return "Resumen de prueba generado."

    monkeypatch.setattr(ai, "_generate_with_gemini", fake_generate)

    status_response = client.get("/api/ai/status")
    assert status_response.status_code == 200
    assert status_response.json()["configured"] is True

    response = client.post("/api/ai/insights")
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Resumen de prueba generado."
    assert body["model"] == "gemini-3.8-flash"
    assert "generated_at" in body
    assert captured["model"] == "gemini-3.8-flash"
    assert captured["api_key"] == "test-key"
    assert "CERDO-900" in captured["prompt"]
    assert "Iniciador Test" in captured["prompt"]
    assert "COMPRAR URGENTE" in captured["prompt"]


def test_ai_ask_validates_input_and_maps_provider_errors(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    assert client.post("/api/ai/ask", json={"question": "a"}).status_code == 422

    def fake_fail(prompt: str, model: str, api_key: str) -> str:
        raise ai.AiServiceError("Fallo simulado de proveedor.")

    monkeypatch.setattr(ai, "_generate_with_gemini", fake_fail)

    response = client.post(
        "/api/ai/ask",
        json={"question": "¿Qué alimentos están en alerta?"},
    )
    assert response.status_code == 502
    assert "Fallo simulado" in response.json()["detail"]


def test_ai_ask_returns_answer_and_preserves_question(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    captured = {}

    def fake_generate(prompt: str, model: str, api_key: str) -> str:
        captured["prompt"] = prompt
        return "No hay alertas de stock en este momento."

    monkeypatch.setattr(ai, "_generate_with_gemini", fake_generate)

    response = client.post(
        "/api/ai/ask",
        json={"question": "¿Hay alertas de stock hoy?"},
    )
    assert response.status_code == 200
    assert response.json()["answer"] == "No hay alertas de stock en este momento."
    assert "¿Hay alertas de stock hoy?" in captured["prompt"]


def test_format_gemini_error_distinguishes_common_failures():
    assert "503 UNAVAILABLE" in ai._format_gemini_error(
        Exception("503 UNAVAILABLE. high demand"), "gemini-3.8-flash"
    )
    assert "429" in ai._format_gemini_error(
        Exception("429 RESOURCE_EXHAUSTED"), "gemini-3.8-flash"
    )
    assert "GEMINI_API_KEY" in ai._format_gemini_error(
        Exception("403 PERMISSION_DENIED"), "gemini-3.8-flash"
    )
    assert "404" in ai._format_gemini_error(
        Exception("404 NOT_FOUND"), "modelo-invalido"
    )


def test_ai_falls_back_on_503_unavailable(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

    attempts = []

    def fake_generate(prompt: str, model: str, api_key: str) -> str:
        attempts.append(model)
        if model == "gemini-3.8-flash":
            raise ai.AiModelUnavailableError("503 UNAVAILABLE")
        return "Respuesta generada con fallback."

    monkeypatch.setattr(ai, "_generate_with_gemini", fake_generate)

    response = client.post(
        "/api/ai/ask",
        json={"question": "¿Cómo está el stock?"},
    )
    assert response.status_code == 200
    assert response.json()["model"] == "gemini-3.5-flash-lite"
    assert response.json()["answer"] == "Respuesta generada con fallback."
    assert attempts == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_ai_does_not_fallback_on_non_503_error(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.setenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")

    attempts = []

    def fake_generate(prompt: str, model: str, api_key: str) -> str:
        attempts.append(model)
        raise ai.AiServiceError("API key rechazada.")

    monkeypatch.setattr(ai, "_generate_with_gemini", fake_generate)

    response = client.post(
        "/api/ai/ask",
        json={"question": "¿Cómo está el stock?"},
    )
    assert response.status_code == 502
    assert attempts == ["gemini-3.8-flash"]


def test_rag_document_upload_retrieval_and_delete(client, monkeypatch):
    from services import rag

    monkeypatch.setattr(rag, "_embed", lambda _text: None)
    content = (
        "PROTOCOLO DE BIOSEGURIDAD PORCINA\n\n"
        "El ingreso de visitantes requiere registro obligatorio, lavado de manos y cambio de calzado. "
        "Los vehículos deben desinfectarse antes de ingresar al establecimiento."
    ).encode("utf-8")
    response = client.post(
        "/api/ai/documents",
        files={"file": ("bioseguridad.txt", content, "text/plain")},
    )
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["chunks_count"] >= 1

    listed = client.get("/api/ai/documents")
    assert listed.status_code == 200
    assert listed.json()["documents"][0]["filename"] == "bioseguridad.txt"

    from repositories import database
    with database() as db:
        matches = rag.retrieve(db, "¿Qué se exige a los visitantes para ingresar?", limit=3)
    assert matches
    assert "lavado de manos" in matches[0]["content"]

    deleted = client.delete(f"/api/ai/documents/{document['id']}")
    assert deleted.status_code == 204
    assert client.get("/api/ai/documents").json()["documents"] == []


def test_rag_rejects_unsupported_file_and_duplicate(client, monkeypatch):
    from services import rag
    monkeypatch.setattr(rag, "_embed", lambda _text: None)
    unsupported = client.post("/api/ai/documents", files={"file": ("manual.docx", b"x" * 100, "application/octet-stream")})
    assert unsupported.status_code == 400
    payload = b"Este es un documento de prueba con contenido suficiente para indexar correctamente."
    first = client.post("/api/ai/documents", files={"file": ("manual.txt", payload, "text/plain")})
    second = client.post("/api/ai/documents", files={"file": ("manual.txt", payload, "text/plain")})
    assert first.status_code == 201
    assert second.status_code == 400


def test_ai_answer_includes_retrieved_document_sources(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    captured = {}

    def fake_retrieve(_db, _question, limit=5):
        return [{"document_id": 7, "filename": "manejo.md", "content": "Protocolo de manejo", "score": 0.91}]

    def fake_generate(prompt: str, model: str, api_key: str) -> str:
        captured["prompt"] = prompt
        return "Según el protocolo de manejo…"

    monkeypatch.setattr(ai.rag, "retrieve", fake_retrieve)
    monkeypatch.setattr(ai, "_generate_with_gemini", fake_generate)
    response = client.post("/api/ai/ask", json={"question": "¿Qué indica el protocolo?"})
    assert response.status_code == 200
    body = response.json()
    assert body["retrieval_mode"] == "hybrid"
    assert body["sources"][0]["filename"] == "manejo.md"
    assert "Protocolo de manejo" in captured["prompt"]
