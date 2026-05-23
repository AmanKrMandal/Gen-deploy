import { useState } from "react";

export default function MessageBubble({ message }) {
  const { role, content, sources, streaming, error } = message;
  const [sourcesExpanded, setSourcesExpanded] = useState(false);
  const isUser = role === "user";

  return (
    <div className={`message-wrap ${isUser ? "user" : "assistant"}`}>
      <div className={`avatar ${isUser ? "user-avatar" : "ai-avatar"}`}>
        {isUser ? "U" : "AI"}
      </div>

      <div className="bubble-col">
        <div className={`bubble ${isUser ? "user-bubble" : "ai-bubble"} ${error ? "error-bubble" : ""}`}>
          {/* Content with cursor while streaming */}
          <div className="bubble-text">
            {content}
            {streaming && <span className="cursor" aria-hidden="true" />}
          </div>
        </div>

        {/* Source citations (assistant only) */}
        {!isUser && sources && sources.length > 0 && (
          <div className="sources-row">
            <button
              className="sources-toggle"
              onClick={() => setSourcesExpanded((e) => !e)}
            >
              <span className="source-count">{sources.length}</span>
              source{sources.length > 1 ? "s" : ""}
              <span className={`chevron ${sourcesExpanded ? "up" : "down"}`} />
            </button>

            {sourcesExpanded && (
              <div className="sources-list">
                {sources.map((s) => (
                  <span key={s} className="source-chip">
                    <span className="source-icon" />
                    {s}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
