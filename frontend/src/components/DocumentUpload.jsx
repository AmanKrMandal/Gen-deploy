import { useCallback, useRef, useState } from "react";
import { uploadDocument } from "../services/api";

const ACCEPT = ".pdf,.txt,.md,text/plain,text/markdown,application/pdf";

export default function DocumentUpload({ sessionId, onUploaded }) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const fileRef = useRef(null);

  const processFile = useCallback(async (file) => {
    if (!file) return;
    setError("");
    setUploading(true);
    try {
      const result = await uploadDocument(file, sessionId);
      onUploaded({ name: file.name, chunks: result.chunks_added, size: file.size });
    } catch (err) {
      setError(err.message || "Upload failed");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }, [sessionId, onUploaded]);

  const handleFileChange = (e) => processFile(e.target.files?.[0]);

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    setDragOver(false);
    processFile(e.dataTransfer.files?.[0]);
  }, [processFile]);

  return (
    <div className="upload-section">
      <div
        className={`drop-zone ${dragOver ? "drag-active" : ""} ${uploading ? "loading" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => fileRef.current?.click()}
        role="button"
        tabIndex={0}
        aria-label="Upload document"
      >
        <input
          ref={fileRef}
          type="file"
          accept={ACCEPT}
          onChange={handleFileChange}
          style={{ display: "none" }}
        />
        <div className="drop-icon">{uploading ? "⟳" : "↑"}</div>
        <div className="drop-label">{uploading ? "Indexing…" : "Upload document"}</div>
        <div className="drop-hint">PDF, TXT, MD — up to 20 MB</div>
      </div>

      {error && <div className="upload-error">{error}</div>}
    </div>
  );
}
