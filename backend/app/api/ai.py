from __future__ import annotations

import json
from typing import AsyncIterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.agents.runtime import runtime
from app.rag.index import index
from app.repositories.conversation_store import conversation_store
from app.schemas.agent import ConversationCreate, ConversationMessageRequest, CopilotContext, IndexRequest


router = APIRouter(prefix="/v1/ai", tags=["ai-copilot"])


def _conversation_or_404(conversation_id: str):
    conversation = conversation_store.get(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."})
    return conversation


@router.post("/conversations")
def create_conversation(request: ConversationCreate):
    return conversation_store.create(request.title, request.context.model_dump(mode="json"))


@router.get("/conversations")
def list_conversations():
    return {"conversations": conversation_store.list()}


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str):
    conversation = _conversation_or_404(conversation_id)
    return {**conversation, "messages": conversation_store.messages(conversation_id)}


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str):
    if not conversation_store.delete(conversation_id):
        raise HTTPException(status_code=404, detail={"code": "CONVERSATION_NOT_FOUND", "message": "Conversation not found."})


@router.post("/conversations/{conversation_id}/messages")
async def send_message(conversation_id: str, request: ConversationMessageRequest):
    _conversation_or_404(conversation_id)
    try:
        return await runtime.answer(conversation_id, request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "AI_CONTEXT_INVALID", "message": str(exc)}) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "AI_REQUEST_FAILED", "message": "The copilot could not complete this request safely."}) from exc


@router.post("/conversations/{conversation_id}/stream")
async def stream_message(conversation_id: str, request: ConversationMessageRequest):
    _conversation_or_404(conversation_id)

    async def events() -> AsyncIterator[str]:
        yield f"event: request_received\ndata: {json.dumps({'conversation_id': conversation_id})}\n\n"
        try:
            response = await runtime.answer(conversation_id, request)
            yield f"event: evidence_retrieved\ndata: {json.dumps({'count': len(response.citations)})}\n\n"
            for execution in response.tool_executions:
                yield f"event: tool_completed\ndata: {json.dumps(execution.model_dump(mode='json'))}\n\n"
            yield f"event: final_response\ndata: {json.dumps(response.model_dump(mode='json'))}\n\n"
        except Exception:
            yield f"event: error\ndata: {json.dumps({'code': 'AI_REQUEST_FAILED', 'message': 'The copilot stream stopped safely.'})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/index/policies/{policy_version_id}")
def index_policy(policy_version_id: str, request: IndexRequest):
    if policy_version_id != "demo" and not __import__("app.services.document_store", fromlist=["store"]).store.get_policy_version(policy_version_id):
        raise HTTPException(status_code=404, detail={"code": "POLICY_VERSION_NOT_FOUND", "message": "Only approved policy versions can be indexed."})
    try:
        return index.index(policy_version_id, use_embeddings=request.use_embeddings)
    except Exception as exc:
        raise HTTPException(status_code=422, detail={"code": "INDEX_FAILED", "message": "The policy could not be indexed safely."}) from exc


@router.get("/index/policies/{policy_version_id}/status")
def index_status(policy_version_id: str):
    return index.status(policy_version_id)


@router.get("/capabilities")
def capabilities():
    from app.core.config import settings

    return {"provider": "gemini", "configured": bool(settings.gemini_api_key), "model": settings.gemini_model, "adk": {"package": "google-adk", "supported": True, "orchestrator": "insuretwin_orchestrator"}, "embedding": {"model": "gemini-embedding-001", "dimensions": 3072, "provider": "google-genai", "lexical_fallback": True}, "structured_tools": True, "streaming": True, "languages": ["en", "te", "hi"], "deterministic_engine_authoritative": True, "billing_enabled": False, "notes": "Live AI is explicit; local lexical retrieval and deterministic tools remain available when Gemini is unavailable."}

