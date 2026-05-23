"""
Chat router — SSE streaming endpoint for RAG-powered Q&A
"""

import json
import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.models.schemas import ChatRequest

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/stream")
async def stream_chat(request: Request, body: ChatRequest):
    """
    Stream a RAG-augmented response via Server-Sent Events.

    Flow:
    1. Retrieve relevant chunks from FAISS for this session
    2. Emit a 'sources' event with document names
    3. Stream Claude's answer as 'delta' events
    4. Emit 'done' event
    """
    rag = request.app.state.rag

    if not rag.ready:
        raise HTTPException(status_code=503, detail="RAG pipeline not ready")

    history = [{"role": m.role, "content": m.content} for m in body.conversation_history]

    async def event_stream():
        try:
            # ── Retrieval ─────────────────────────────────────────────────────
            if body.use_rag:
                contexts = await rag.retrieve(body.query, body.session_id)
            else:
                contexts = []

            # Emit sources so the frontend can show citations immediately
            sources = list({ctx.chunk.source for ctx in contexts})
            yield _sse("sources", {"sources": sources})

            # ── Generation ────────────────────────────────────────────────────
            if contexts:
                gen = rag.stream_answer(body.query, contexts, history)
            else:
                gen = rag.stream_answer_no_docs(body.query, history)

            async for delta in gen:
                yield _sse("delta", {"content": delta})

            yield _sse("done", {})

        except Exception as exc:
            logger.exception("Error during chat stream (session=%s)", body.session_id)
            yield _sse("error", {"error": str(exc)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disable nginx buffering
        },
    )


def _sse(event_type: str, data: dict) -> str:
    payload = json.dumps({"type": event_type, **data})
    return f"data: {payload}\n\n"
