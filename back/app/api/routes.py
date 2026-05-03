"""Endpoints FastAPI."""
import json
import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agent.agent import agent_with_memory, responder
from app.agent.documentos import DatosCaso, generar_documento
from app.agent.guardrails import check_input

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


@router.post("/chat")
async def chat(req: ChatRequest):
    sid = req.session_id or str(uuid.uuid4())
    try:
        result = await responder(req.message, sid)
        return {"session_id": sid, **result}
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    """Streaming SSE de eventos del agente para que el front muestre tokens en vivo."""
    sid = req.session_id or str(uuid.uuid4())

    async def event_generator():
        yield f"data: {json.dumps({'event': 'session', 'session_id': sid})}\n\n"

        # Guardrail de entrada antes de gastar tokens del agente
        permitir, motivo = await check_input(req.message)
        if not permitir:
            yield f"data: {json.dumps({'event': 'blocked', 'reason': motivo})}\n\n"
            yield f"data: {json.dumps({'event': 'token', 'data': motivo})}\n\n"
            yield "data: {\"event\": \"done\"}\n\n"
            return

        async for ev in agent_with_memory.astream_events(
            {"input": req.message},
            config={"configurable": {"session_id": sid}},
            version="v2",
        ):
            kind = ev["event"]
            if kind == "on_chat_model_stream":
                chunk = ev["data"]["chunk"]
                content = getattr(chunk, "content", "")
                if content:
                    yield f"data: {json.dumps({'event': 'token', 'data': content})}\n\n"
            elif kind == "on_tool_start":
                yield f"data: {json.dumps({'event': 'tool_start', 'name': ev['name'], 'input': ev['data'].get('input')})}\n\n"
            elif kind == "on_tool_end":
                yield f"data: {json.dumps({'event': 'tool_end', 'name': ev['name']})}\n\n"
        yield "data: {\"event\": \"done\"}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/documento/draft")
async def documento_draft(datos: DatosCaso):
    try:
        return await generar_documento(datos)
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/health")
def health():
    return {"status": "ok"}
