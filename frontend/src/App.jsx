import { useState, useCallback } from "react";
import ChatInterface from "./components/ChatInterface";
import DocumentUpload from "./components/DocumentUpload";
import Sidebar from "./components/Sidebar";
import { generateSessionId } from "./services/api";
import "./App.css";

const SESSION_ID = generateSessionId();

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const handleDocumentUploaded = useCallback((doc) => {
    setDocuments((prev) => [...prev, doc]);
  }, []);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-left">
          <button
            className="icon-btn"
            onClick={() => setSidebarOpen((o) => !o)}
            aria-label="Toggle sidebar"
          >
            <span className="icon-menu" />
          </button>
          <span className="brand">
            <span className="brand-dot" />
            GenAI Platform
          </span>
        </div>
        <div className="topbar-right">
          <span className="session-badge">Session: {SESSION_ID.slice(0, 8)}</span>
          <span className={`status-dot ${documents.length > 0 ? "active" : ""}`} />
          <span className="status-label">
            {documents.length > 0 ? `${documents.length} doc${documents.length > 1 ? "s" : ""}` : "No docs"}
          </span>
        </div>
      </header>

      <div className="main-layout">
        {sidebarOpen && (
          <aside className="sidebar-panel">
            <Sidebar documents={documents} sessionId={SESSION_ID} />
            <DocumentUpload
              sessionId={SESSION_ID}
              onUploaded={handleDocumentUploaded}
            />
          </aside>
        )}

        <main className="chat-area">
          <ChatInterface sessionId={SESSION_ID} hasDocuments={documents.length > 0} />
        </main>
      </div>
    </div>
  );
}
