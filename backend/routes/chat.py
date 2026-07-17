"""
routes/chat.py — General chat endpoints.

Provides general-purpose chat with optional RAG context retrieval,
conversation history management, and session listing.
No longer depends on learning_service — uses llm_service + rag_service directly.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from services.auth_service import get_current_user
from services.db_service import get_db_service
from services.llm_service import get_llm_service
from services.rag_service import get_rag_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["Chat"])


# ── Request / Response Models ──────────────────────────────────────────────────


class ChatRequest(BaseModel):
    """Request body for sending a chat message."""

    message: str = Field(..., min_length=1, max_length=4000, description="User message")
    session_id: Optional[str] = Field(
        default=None, description="Session ID; auto-generated if omitted"
    )
    use_rag: bool = Field(
        default=True, description="Whether to use RAG context retrieval"
    )
    model: Optional[str] = Field(
        default=None, description="Ollama model override (e.g. qwen3.5:9b)"
    )
    # Kept for backwards-compat, unused
    topic: Optional[str] = Field(default="general", description="Topic hint (unused)")


class ChatResponse(BaseModel):
    """Response body for a completed chat response."""

    response: str
    session_id: str
    used_rag: bool
    context_found: bool


class MessageOut(BaseModel):
    """Single message in chat history."""

    role: str
    content: str
    timestamp: Optional[str] = None


# ── Internal chat logic ────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are Triple-A, an expert AI assistant specialising in Robot Framework
test automation for Embedded Automotive systems (CAN/UDS diagnostics, HIL, ADAS, AVN, Cluster, Telematics).
When relevant knowledge-base context is provided, use it to answer precisely.
If you don't know something, say so honestly rather than guessing."""


def _build_rag_context(query: str, oem: Optional[str] = None, project_type: Optional[str] = None) -> tuple[str, bool]:
    """Fetch RAG context for a query. Returns (context_text, context_found)."""
    rag = get_rag_service()
    if not rag.is_configured():
        return "", False
    try:
        hits = rag.search(query=query, top_k=5, oem=oem, project_type=project_type)
        if not hits:
            return "", False
        parts = []
        for h in hits:
            src = h.get("metadata", {}).get("source", "kb")
            doc = h.get("document", "")
            parts.append(f"[Source: {src}]\n{doc}")
        return "\n\n---\n\n".join(parts), True
    except Exception as exc:
        logger.warning("RAG retrieval failed: %s", exc)
        return "", False


async def _stream_llm(
    prompt: str,
    model: Optional[str] = None,
    usage: Optional[dict] = None
) -> AsyncGenerator[str, None]:
    """Stream LLM tokens via Ollama or Exacode (OpenAI compatible)."""
    import httpx
    from config import get_settings
    settings = get_settings()

    if settings.llm_provider == "exacode":
        target_model = model or settings.exacode_model
        base_url = settings.exacode_base_url.rstrip("/")
        headers = {}
        if settings.exacode_api_key:
            headers["Authorization"] = f"Bearer {settings.exacode_api_key}"

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST",
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json={
                        "model": target_model,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt}
                        ],
                        "stream": True,
                        "stream_options": {"include_usage": True},
                        "temperature": 0.3,
                    },
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        line = line.strip()
                        if not line or not line.startswith("data: "):
                            continue
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            usage_obj = data.get("usage")
                            if usage_obj and usage is not None:
                                usage["tokens"] = usage_obj.get("total_tokens", 0)

                            choices = data.get("choices", [])
                            if choices:
                                token = choices[0].get("delta", {}).get("content", "")
                                if token:
                                    yield token
                        except json.JSONDecodeError:
                            continue
        except Exception as exc:
            logger.error("Exacode stream error: %s", exc)
            raise
    else:
        # Ollama
        target_model = model or settings.ollama_model
        base_url = settings.ollama_base_url.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST",
                    f"{base_url}/api/generate",
                    json={
                        "model": target_model,
                        "prompt": prompt,
                        "system": SYSTEM_PROMPT,
                        "stream": True,
                        "options": {"temperature": 0.3, "top_p": 0.9},
                    },
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                            token = data.get("response", "")
                            if token:
                                yield token
                            if data.get("done"):
                                if usage is not None:
                                    prompt_tokens = data.get("prompt_eval_count", 0)
                                    eval_tokens = data.get("eval_count", 0)
                                    usage["tokens"] = prompt_tokens + eval_tokens
                                break
                        except json.JSONDecodeError:
                            continue
        except Exception as exc:
            logger.error("Ollama stream error: %s", exc)
            raise


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("/send", response_model=ChatResponse, summary="Send a chat message (blocking)")
async def send_message(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user),
) -> ChatResponse:
    """
    Send a message and receive a complete AI response.
    Uses optional RAG context retrieval from the knowledge base.
    """
    session_id = request.session_id or str(uuid.uuid4())

    # RAG context
    context_text, context_found = "", False
    if request.use_rag:
        context_text, context_found = _build_rag_context(request.message)

    # Build prompt
    prompt = request.message
    if context_text:
        prompt = (
            f"=== Knowledge Base Context ===\n{context_text}\n\n"
            f"=== User Question ===\n{request.message}"
        )

    # Collect full response
    full_response = ""
    usage_tracker = {"tokens": 0}
    try:
        async for token in _stream_llm(prompt, model=request.model, usage=usage_tracker):
            full_response += token
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"LLM unavailable: {exc}") from exc

    # Persist to DB
    try:
        db = get_db_service()
        db.save_message(session_id=session_id, role="user", content=request.message, user_id=current_user["id"])
        db.save_message(session_id=session_id, role="assistant", content=full_response, user_id=current_user["id"])
    except Exception as exc:
        logger.warning("DB persist failed: %s", exc)

    # Record stats
    try:
        from services.stats_service import get_stats_service
        tokens_count = usage_tracker.get("tokens", 0)
        if tokens_count <= 0:
            tokens_count = (len(prompt) // 4) + (len(full_response) // 4) + 100
        get_stats_service().record_usage(
            tokens=tokens_count,
            username=current_user["username"],
            is_chat=True,
            model=request.model
        )
    except Exception as stats_exc:
        logger.error("Failed to record chat stats: %s", stats_exc)

    return ChatResponse(
        response=full_response,
        session_id=session_id,
        used_rag=request.use_rag,
        context_found=context_found,
    )


@router.post("/stream", summary="Stream a chat response (SSE)")
async def stream_message(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Stream a chat response as Server-Sent Events.
    Each event contains a text chunk from the LLM.
    """
    session_id = request.session_id or str(uuid.uuid4())

    # RAG context (gathered before stream starts)
    context_text, context_found = "", False
    if request.use_rag:
        context_text, context_found = _build_rag_context(request.message)

    prompt = request.message
    if context_text:
        prompt = (
            f"=== Knowledge Base Context ===\n{context_text}\n\n"
            f"=== User Question ===\n{request.message}"
        )

    async def event_generator():
        full_response = ""
        usage_tracker = {"tokens": 0}
        try:
            # First event: session metadata
            yield f"data: {json.dumps({'session_id': session_id, 'type': 'start', 'context_found': context_found})}\n\n"

            async for token in _stream_llm(prompt, model=request.model, usage=usage_tracker):
                full_response += token
                yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as exc:
            logger.error("Stream error: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)[:200]})}\n\n"
            return

        # Persist to DB after stream ends
        try:
            db = get_db_service()
            db.save_message(session_id=session_id, role="user", content=request.message, user_id=current_user["id"])
            db.save_message(session_id=session_id, role="assistant", content=full_response, user_id=current_user["id"])
        except Exception as exc:
            logger.warning("DB persist failed after stream: %s", exc)

        # Record stats
        try:
            from services.stats_service import get_stats_service
            tokens_count = usage_tracker.get("tokens", 0)
            if tokens_count <= 0:
                tokens_count = (len(prompt) // 4) + (len(full_response) // 4) + 100
            get_stats_service().record_usage(
                tokens=tokens_count,
                username=current_user["username"],
                is_chat=True,
                model=request.model
            )
        except Exception as stats_exc:
            logger.error("Failed to record chat stats: %s", stats_exc)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get(
    "/history/{session_id}",
    response_model=List[MessageOut],
    summary="Get chat history for a session",
)
async def get_history(
    session_id: str,
    limit: int = 50,
    current_user: dict = Depends(get_current_user),
) -> List[MessageOut]:
    """Retrieve the conversation history for the given session ID."""
    db = get_db_service()
    messages = db.get_session_messages(session_id, limit=limit, user_id=current_user["id"])
    result = []
    for msg in messages:
        ts = msg.get("timestamp")
        result.append(
            MessageOut(
                role=msg.get("role", "user"),
                content=msg.get("content", ""),
                timestamp=ts.isoformat() if hasattr(ts, "isoformat") else str(ts) if ts else None,
            )
        )
    return result


@router.delete("/history/{session_id}", summary="Delete chat history for a session")
async def delete_history(
    session_id: str,
    current_user: dict = Depends(get_current_user),
) -> Dict[str, Any]:
    """Delete all messages for the given session ID."""
    db = get_db_service()
    deleted = db.delete_session(session_id, user_id=current_user["id"])
    return {
        "session_id": session_id,
        "deleted_count": deleted,
        "message": f"Deleted {deleted} message(s)",
    }


@router.get("/sessions", summary="List all chat sessions")
async def list_sessions(current_user: dict = Depends(get_current_user)) -> Dict[str, Any]:
    """Return a summary of all existing chat sessions."""
    db = get_db_service()
    sessions = db.list_sessions(user_id=current_user["id"])
    return {
        "total_sessions": len(sessions),
        "sessions": sessions,
    }
