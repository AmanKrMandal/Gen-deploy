"""
Documents router — file upload, text extraction, RAG ingestion
Supports: PDF, TXT, MD
"""

import io
import logging

import pypdf
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.core.config import settings
from app.models.schemas import IngestResponse, SessionInfoResponse

logger = logging.getLogger(__name__)
router = APIRouter()

ALLOWED_TYPES = {
    "application/pdf": "pdf",
    "text/plain": "txt",
    "text/markdown": "md",
    "application/octet-stream": "unknown",  # some browsers send this for .md
}


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(
    request: Request,
    session_id: str = Form(...),
    file: UploadFile = File(...),
):
    """Upload a document (PDF / TXT / MD), extract text, and index into FAISS."""
    rag = request.app.state.rag

    # ── Validation ────────────────────────────────────────────────────────────
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail=f"Unsupported file type: {file.content_type}")

    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_FILE_SIZE_MB} MB limit")

    if rag.get_session_doc_count(session_id) >= settings.MAX_DOCS_PER_SESSION:
        raise HTTPException(status_code=400, detail="Session document limit reached")

    # ── Text extraction ───────────────────────────────────────────────────────
    text = _extract_text(raw, file.content_type, file.filename or "document")
    if not text.strip():
        raise HTTPException(status_code=422, detail="Could not extract text from document")

    # ── Index ─────────────────────────────────────────────────────────────────
    chunks_added = await rag.ingest_text(text, source=file.filename or "document", session_id=session_id)
    total_docs = rag.get_session_doc_count(session_id)

    return IngestResponse(
        success=True,
        filename=file.filename or "document",
        chunks_added=chunks_added,
        total_docs=total_docs,
        session_id=session_id,
    )


@router.get("/session/{session_id}", response_model=SessionInfoResponse)
async def session_info(request: Request, session_id: str):
    rag = request.app.state.rag
    doc_count = rag.get_session_doc_count(session_id)
    total_chunks = sum(1 for c in rag._chunks if c.session_id == session_id)
    return SessionInfoResponse(session_id=session_id, doc_count=doc_count, total_chunks=total_chunks)


@router.delete("/session/{session_id}")
async def clear_session(request: Request, session_id: str):
    """Remove all document chunks for a session (does not rebuild FAISS index in-place)."""
    rag = request.app.state.rag
    before = len(rag._chunks)
    rag._chunks = [c for c in rag._chunks if c.session_id != session_id]
    removed = before - len(rag._chunks)
    logger.info("Cleared %d chunks for session=%s", removed, session_id)
    return {"removed_chunks": removed, "session_id": session_id}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_text(raw: bytes, content_type: str, filename: str) -> str:
    if content_type == "application/pdf" or filename.lower().endswith(".pdf"):
        reader = pypdf.PdfReader(io.BytesIO(raw))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)
    # Plain text / markdown
    return raw.decode("utf-8", errors="replace")
