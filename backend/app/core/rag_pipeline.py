"""
RAG Pipeline
Handles: document ingestion → chunking → embedding → FAISS indexing
         query → retrieval → Claude streaming completion
"""

import asyncio
import logging
import os
import pickle
from pathlib import Path
from typing import AsyncIterator, List, Optional

import anthropic
import faiss
import numpy as np
from langchain.text_splitter import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer

from app.core.config import settings
from app.models.schemas import DocumentChunk, RetrievedContext

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert AI assistant with access to a set of retrieved document excerpts.
Answer the user's question using ONLY the information in the provided context.
If the context does not contain enough information, say so clearly — do not hallucinate.
Cite which document(s) your answer comes from when relevant.
Be concise, precise, and helpful."""


class RAGPipeline:
    """
    Manages the full retrieval-augmented generation lifecycle:
    - SentenceTransformer embeddings (local, no API cost)
    - FAISS flat L2 index (swap to IVF or HNSW for scale)
    - Anthropic Claude streaming completions
    """

    def __init__(self):
        self.ready = False
        self._embedder: Optional[SentenceTransformer] = None
        self._index: Optional[faiss.IndexFlatL2] = None
        self._chunks: List[DocumentChunk] = []
        self._client: Optional[anthropic.AsyncAnthropic] = None
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def initialise(self):
        """Load embedder and Anthropic client; restore persisted index if present."""
        loop = asyncio.get_event_loop()
        logger.info("Loading embedding model: %s", settings.EMBEDDING_MODEL)
        self._embedder = await loop.run_in_executor(
            None, lambda: SentenceTransformer(settings.EMBEDDING_MODEL)
        )
        dim = self._embedder.get_sentence_embedding_dimension()
        self._index = faiss.IndexFlatL2(dim)
        self._client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self._try_restore_index()
        self.ready = True
        logger.info("RAG pipeline initialised. Dim=%d chunks=%d", dim, len(self._chunks))

    async def shutdown(self):
        self._persist_index()
        if self._client:
            await self._client.close()

    # ── Document Ingestion ────────────────────────────────────────────────────

    async def ingest_text(self, text: str, source: str, session_id: str) -> int:
        """Chunk, embed, and index a raw text document. Returns chunk count added."""
        raw_chunks = self._splitter.split_text(text)
        if not raw_chunks:
            return 0

        loop = asyncio.get_event_loop()
        embeddings = await loop.run_in_executor(
            None, lambda: self._embedder.encode(raw_chunks, show_progress_bar=False)
        )
        embeddings_np = np.array(embeddings, dtype="float32")
        faiss.normalize_L2(embeddings_np)
        self._index.add(embeddings_np)

        start_idx = len(self._chunks)
        for i, chunk_text in enumerate(raw_chunks):
            self._chunks.append(
                DocumentChunk(
                    idx=start_idx + i,
                    text=chunk_text,
                    source=source,
                    session_id=session_id,
                )
            )

        logger.info("Ingested %d chunks from '%s' (session=%s)", len(raw_chunks), source, session_id)
        return len(raw_chunks)

    # ── Retrieval ─────────────────────────────────────────────────────────────

    async def retrieve(self, query: str, session_id: str, top_k: int = settings.TOP_K_RETRIEVAL) -> List[RetrievedContext]:
        """Embed query → FAISS nearest-neighbour search → return ranked chunks."""
        if self._index.ntotal == 0:
            return []

        loop = asyncio.get_event_loop()
        q_emb = await loop.run_in_executor(
            None, lambda: self._embedder.encode([query], show_progress_bar=False)
        )
        q_emb = np.array(q_emb, dtype="float32")
        faiss.normalize_L2(q_emb)

        distances, indices = self._index.search(q_emb, min(top_k * 2, self._index.ntotal))

        results: List[RetrievedContext] = []
        seen_sources: set = set()
        for dist, idx in zip(distances[0], indices[0]):
            if idx < 0 or idx >= len(self._chunks):
                continue
            chunk = self._chunks[idx]
            if chunk.session_id != session_id:
                continue
            score = float(1 / (1 + dist))  # convert L2 to similarity-ish score
            results.append(RetrievedContext(chunk=chunk, score=score))
            seen_sources.add(chunk.source)
            if len(results) >= top_k:
                break

        return sorted(results, key=lambda r: r.score, reverse=True)

    # ── Streaming Chat Completion ─────────────────────────────────────────────

    async def stream_answer(
        self,
        query: str,
        context_chunks: List[RetrievedContext],
        conversation_history: List[dict],
    ) -> AsyncIterator[str]:
        """
        Build prompt with retrieved context and stream Claude's response
        token-by-token via Server-Sent Events.
        """
        context_text = self._format_context(context_chunks)
        user_message = f"<context>\n{context_text}\n</context>\n\n<question>{query}</question>"

        messages = [
            *conversation_history[-6:],  # keep last 3 turns for context window efficiency
            {"role": "user", "content": user_message},
        ]

        async with self._client.messages.stream(
            model=settings.CLAUDE_MODEL,
            max_tokens=settings.MAX_TOKENS,
            temperature=settings.TEMPERATURE,
            system=SYSTEM_PROMPT,
            messages=messages,
        ) as stream:
            async for text_delta in stream.text_stream:
                yield text_delta

    async def stream_answer_no_docs(
        self,
        query: str,
        conversation_history: List[dict],
    ) -> AsyncIterator[str]:
        """Fallback: general assistant mode when no documents are ingested."""
        messages = [
            *conversation_history[-6:],
            {"role": "user", "content": query},
        ]
        system = "You are a helpful AI assistant. Be concise and accurate."
        async with self._client.messages.stream(
            model=settings.CLAUDE_MODEL,
            max_tokens=settings.MAX_TOKENS,
            temperature=settings.TEMPERATURE,
            system=system,
            messages=messages,
        ) as stream:
            async for delta in stream.text_stream:
                yield delta

    # ── Helpers ───────────────────────────────────────────────────────────────

    def get_session_doc_count(self, session_id: str) -> int:
        sources = {c.source for c in self._chunks if c.session_id == session_id}
        return len(sources)

    @staticmethod
    def _format_context(chunks: List[RetrievedContext]) -> str:
        parts = []
        for i, ctx in enumerate(chunks, 1):
            parts.append(
                f"[{i}] Source: {ctx.chunk.source} (relevance: {ctx.score:.2f})\n{ctx.chunk.text}"
            )
        return "\n\n---\n\n".join(parts)

    def _persist_index(self):
        path = Path(settings.VECTOR_DB_PATH)
        path.mkdir(parents=True, exist_ok=True)
        try:
            faiss.write_index(self._index, str(path / "index.faiss"))
            with open(path / "chunks.pkl", "wb") as f:
                pickle.dump(self._chunks, f)
            logger.info("Index persisted to %s", path)
        except Exception:
            logger.exception("Failed to persist FAISS index")

    def _try_restore_index(self):
        path = Path(settings.VECTOR_DB_PATH)
        idx_file = path / "index.faiss"
        chunks_file = path / "chunks.pkl"
        if idx_file.exists() and chunks_file.exists():
            try:
                self._index = faiss.read_index(str(idx_file))
                with open(chunks_file, "rb") as f:
                    self._chunks = pickle.load(f)
                logger.info("Restored index: %d vectors, %d chunks", self._index.ntotal, len(self._chunks))
            except Exception:
                logger.exception("Could not restore FAISS index — starting fresh")
