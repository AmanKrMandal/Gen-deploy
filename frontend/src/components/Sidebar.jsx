export default function Sidebar({ documents, sessionId }) {
  const formatSize = (bytes) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="sidebar-content">
      <div className="sidebar-header">
        <span className="sidebar-title">Documents</span>
        <span className="doc-count">{documents.length}</span>
      </div>

      {documents.length === 0 ? (
        <div className="sidebar-empty">No documents indexed yet</div>
      ) : (
        <ul className="doc-list">
          {documents.map((doc, i) => (
            <li key={i} className="doc-item">
              <div className="doc-icon">
                {doc.name.endsWith(".pdf") ? "📄" : "📝"}
              </div>
              <div className="doc-info">
                <div className="doc-name" title={doc.name}>{doc.name}</div>
                <div className="doc-meta">
                  {formatSize(doc.size)} · {doc.chunks} chunks
                </div>
              </div>
              <div className="doc-status" title="Indexed">✓</div>
            </li>
          ))}
        </ul>
      )}

      <div className="sidebar-footer">
        <div className="session-info">
          <span className="session-icon">🔑</span>
          <span className="session-text">Session</span>
          <code className="session-id">{sessionId.slice(0, 12)}…</code>
        </div>
      </div>
    </div>
  );
}
