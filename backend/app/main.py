"""
GenAI RAG Platform — FastAPI Backend
Streaming chat + document ingestion with Claude + FAISS
"""

import logging
import time
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.api.chat import router as chat_router
from app.api.documents import router as documents_router
from app.core.config import settings
from app.core.rag_pipeline import RAGPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: initialise RAG pipeline. Shutdown: flush resources."""
    logger.info("Initialising RAG pipeline...")
    app.state.rag = RAGPipeline()
    await app.state.rag.initialise()
    logger.info("RAG pipeline ready.")
    yield
    logger.info("Shutting down RAG pipeline...")
    await app.state.rag.shutdown()


app = FastAPI(
    title="GenAI RAG Platform",
    description="Streaming document Q&A powered by Claude + FAISS",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs" if settings.ENV != "production" else None,
    redoc_url=None,
)

# ── Middleware ────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)

if settings.ENV == "production":
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)


@app.middleware("http")
async def add_request_timing(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
    logger.info("%s %s → %d (%.1fms)", request.method, request.url.path, response.status_code, elapsed_ms)
    return response


# ── Routes ────────────────────────────────────────────────────────────────────

app.include_router(chat_router, prefix="/api/chat", tags=["chat"])
app.include_router(documents_router, prefix="/api/documents", tags=["documents"])


@app.get("/health", tags=["ops"])
async def health():
    return {"status": "ok", "env": settings.ENV}


@app.get("/api/health", tags=["ops"])
async def api_health(request: Request):
    rag_ready = hasattr(request.app.state, "rag") and request.app.state.rag.ready
    return {
        "status": "ok" if rag_ready else "degraded",
        "rag_ready": rag_ready,
        "env": settings.ENV,
    }


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.ENV == "development")
