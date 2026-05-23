import { useEffect, useRef, useState } from "react";
import { useChat } from "../hooks/useChat";
import MessageBubble from "./MessageBubble";

const STARTERS = [
  "Summarise the key findings in my documents",
  "What are the main risks discussed?",
  "Compare the approaches across documents",
  "Extract all action items mentioned",
];

export default function ChatInterface({ sessionId, hasDocuments }) {
  const { messages, streaming, sendMessage, stopStreaming, clearMessages } = useChat(sessionId);
  const [input, setInput] = useState("");
  const [useRag, setUseRag] = useState(true);
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);

  // Auto-scroll to bottom on new tokens
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = (e) => {
    e?.preventDefault();
    if (!input.trim()) return;
    sendMessage(input.trim(), useRag && hasDocuments);
    setInput("");
    textareaRef.current?.focus();
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="chat-interface">
      {/* Empty state */}
      {messages.length === 0 && (
        <div className="empty-state">
          <div className="empty-icon">
            <span className="model-badge">claude</span>
          </div>
          <h2 className="empty-title">
            {hasDocuments ? "Ready to explore your documents" : "Ask me anything"}
          </h2>
          <p className="empty-sub">
            {hasDocuments
              ? "I've indexed your documents. Ask questions and I'll find relevant answers."
              : "Upload documents in the sidebar to enable RAG-powered Q&A."}
          </p>
          {hasDocuments && (
            <div className="starters">
              {STARTERS.map((s) => (
                <button key={s} className="starter-chip" onClick={() => { setInput(s); textareaRef.current?.focus(); }}>
                  {s}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Messages */}
      <div className="messages-list" role="log" aria-live="polite">
        {messages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div className="input-area">
        <div className="input-row">
          {hasDocuments && (
            <button
              className={`rag-toggle ${useRag ? "on" : "off"}`}
              onClick={() => setUseRag((r) => !r)}
              title={useRag ? "RAG enabled — using your documents" : "RAG disabled — general knowledge only"}
            >
              <span className="rag-dot" />
              {useRag ? "Docs" : "General"}
            </button>
          )}

          <textarea
            ref={textareaRef}
            className="chat-textarea"
            rows={1}
            placeholder={hasDocuments && useRag ? "Ask about your documents…" : "Ask anything…"}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={streaming}
          />

          {streaming ? (
            <button className="send-btn stop" onClick={stopStreaming} aria-label="Stop streaming">
              <span className="stop-icon" />
            </button>
          ) : (
            <button
              className="send-btn"
              onClick={handleSubmit}
              disabled={!input.trim()}
              aria-label="Send message"
            >
              <span className="send-icon" />
            </button>
          )}
        </div>

        <div className="input-footer">
          {messages.length > 0 && (
            <button className="clear-btn" onClick={clearMessages}>
              Clear conversation
            </button>
          )}
          <span className="model-label">claude-sonnet-4</span>
        </div>
      </div>
    </div>
  );
}
