import { useCallback, useRef, useState } from "react";
import { streamChat } from "../services/api";

export function useChat(sessionId) {
  const [messages, setMessages] = useState([]);
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef(null);

  const sendMessage = useCallback(
    async (query, useRag = true) => {
      if (!query.trim() || streaming) return;

      const userMsg = { id: crypto.randomUUID(), role: "user", content: query, sources: [] };
      const assistantMsg = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: "",
        sources: [],
        streaming: true,
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setStreaming(true);

      // Build history excluding the placeholder assistant message
      const history = messages.map((m) => ({ role: m.role, content: m.content }));
      history.push({ role: "user", content: query });

      const assistantId = assistantMsg.id;

      const controller = streamChat({
        query,
        sessionId,
        history,
        useRag,
        onDelta: (text) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + text } : m))
          );
        },
        onSources: (sources) => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, sources } : m))
          );
        },
        onDone: () => {
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m))
          );
          setStreaming(false);
          abortRef.current = null;
        },
        onError: (err) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId
                ? { ...m, content: `Error: ${err}`, streaming: false, error: true }
                : m
            )
          );
          setStreaming(false);
          abortRef.current = null;
        },
      });

      abortRef.current = controller;
    },
    [messages, sessionId, streaming]
  );

  const stopStreaming = useCallback(() => {
    abortRef.current?.abort();
    setStreaming(false);
    setMessages((prev) =>
      prev.map((m) => (m.streaming ? { ...m, streaming: false } : m))
    );
  }, []);

  const clearMessages = useCallback(() => {
    abortRef.current?.abort();
    setMessages([]);
    setStreaming(false);
  }, []);

  return { messages, streaming, sendMessage, stopStreaming, clearMessages };
}
