const BASE_URL = import.meta.env.VITE_API_URL || "/api";

export function generateSessionId() {
  return crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2);
}

// ── Chat ─────────────────────────────────────────────────────────────────────

/**
 * Opens an SSE stream for a chat query.
 * Calls onDelta(text) for each streaming token,
 * onSources(string[]) once sources are known,
 * onDone() when the stream ends,
 * onError(message) on failure.
 *
 * Returns an AbortController so callers can cancel.
 */
export function streamChat({ query, sessionId, history, useRag = true, onDelta, onSources, onDone, onError }) {
  const controller = new AbortController();

  (async () => {
    try {
      const res = await fetch(`${BASE_URL}/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query,
          session_id: sessionId,
          conversation_history: history,
          use_rag: useRag,
        }),
        signal: controller.signal,
      });

      if (!res.ok) {
        const detail = await res.json().catch(() => ({ detail: res.statusText }));
        onError?.(detail.detail || "Request failed");
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // SSE lines: "data: {...}\n\n"
        const lines = buffer.split("\n\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const event = JSON.parse(line.slice(6));
            if (event.type === "delta") onDelta?.(event.content ?? "");
            else if (event.type === "sources") onSources?.(event.sources ?? []);
            else if (event.type === "done") onDone?.();
            else if (event.type === "error") onError?.(event.error ?? "Stream error");
          } catch {
            /* malformed SSE line — skip */
          }
        }
      }
    } catch (err) {
      if (err.name !== "AbortError") onError?.(err.message);
    }
  })();

  return controller;
}

// ── Documents ─────────────────────────────────────────────────────────────────

export async function uploadDocument(file, sessionId) {
  const form = new FormData();
  form.append("file", file);
  form.append("session_id", sessionId);

  const res = await fetch(`${BASE_URL}/documents/ingest`, {
    method: "POST",
    body: form,
  });

  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Upload failed");
  return data;
}

export async function clearSession(sessionId) {
  await fetch(`${BASE_URL}/documents/session/${sessionId}`, { method: "DELETE" });
}
