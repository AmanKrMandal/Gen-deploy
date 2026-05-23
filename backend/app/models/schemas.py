from typing import List, Optional
from pydantic import BaseModel, Field


# ── Domain models ─────────────────────────────────────────────────────────────

class DocumentChunk(BaseModel):
    idx: int
    text: str
    source: str
    session_id: str


class RetrievedContext(BaseModel):
    chunk: DocumentChunk
    score: float


# ── Chat API ─────────────────────────────────────────────────────────────────

class Message(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4096)
    session_id: str = Field(..., min_length=1, max_length=128)
    conversation_history: List[Message] = Field(default_factory=list, max_length=20)
    use_rag: bool = True


class ChatStreamEvent(BaseModel):
    """Server-sent event payload."""
    type: str           # "delta" | "sources" | "done" | "error"
    content: Optional[str] = None
    sources: Optional[List[str]] = None
    error: Optional[str] = None


# ── Documents API ─────────────────────────────────────────────────────────────

class IngestResponse(BaseModel):
    success: bool
    filename: str
    chunks_added: int
    total_docs: int
    session_id: str


class SessionInfoResponse(BaseModel):
    session_id: str
    doc_count: int
    total_chunks: int
