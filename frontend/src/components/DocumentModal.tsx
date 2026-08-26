import { useEffect, useRef, useState } from "react";
import { deleteDocument, listDocuments, uploadDocument } from "../api";
import type { DocumentMeta } from "../types";

interface Props {
  onClose: () => void;
  onDocCountChange: (n: number) => void;
  onToast: (message: string) => void;
}

const ICONS: Record<string, string> = { pdf: "📄", docx: "📝", html: "🌐", htm: "🌐" };

export default function DocumentModal({ onClose, onDocCountChange, onToast }: Props) {
  const [docs, setDocs] = useState<DocumentMeta[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [uploadStatus, setUploadStatus] = useState<{ text: string; kind: "" | "success" | "error" }>({
    text: "",
    kind: "",
  });
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const refresh = async () => {
    try {
      const data = await listDocuments();
      setDocs(data.documents);
      onDocCountChange(data.total);
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : "Failed to load documents");
    }
  };

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const uploadFiles = async (files: FileList | File[]) => {
    for (const file of Array.from(files)) {
      setUploadStatus({ text: `Uploading ${file.name}…`, kind: "" });
      try {
        const data = await uploadDocument(file);
        setUploadStatus({ text: `✓ ${data.filename} — ${data.chunks_created} chunks created`, kind: "success" });
        onToast(`Ingested "${data.filename}"`);
        await refresh();
      } catch (e) {
        const message = e instanceof Error ? e.message : "Upload failed";
        setUploadStatus({ text: `✗ ${file.name}: ${message}`, kind: "error" });
      }
    }
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleDelete = async (doc: DocumentMeta) => {
    if (!confirm(`Delete "${doc.filename}"? This cannot be undone.`)) return;
    try {
      await deleteDocument(doc.doc_id);
      onToast(`Deleted "${doc.filename}"`);
      await refresh();
    } catch (e) {
      onToast(`Delete failed: ${e instanceof Error ? e.message : "Unknown error"}`);
    }
  };

  return (
    <div className="modal-overlay" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="modal">
        <div className="modal-header">
          <h2>Document Library</h2>
          <button className="modal-close" onClick={onClose}>×</button>
        </div>

        <div
          className={`drop-zone${dragging ? " dragging" : ""}`}
          onClick={() => fileInputRef.current?.click()}
          onDragOver={e => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={e => {
            e.preventDefault();
            setDragging(false);
            uploadFiles(e.dataTransfer.files);
          }}
        >
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="#93c5fd" strokeWidth={1.5}>
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="17 8 12 3 7 8" />
            <line x1="12" y1="3" x2="12" y2="15" />
          </svg>
          <p><strong>Drop files here</strong> or click to upload</p>
          <p className="hint">PDF, DOCX, HTML — max 50 MB each</p>
          <input
            ref={fileInputRef}
            id="file-input"
            type="file"
            accept=".pdf,.docx,.html,.htm"
            multiple
            onChange={e => e.target.files && uploadFiles(e.target.files)}
          />
        </div>

        <div className={`upload-progress${uploadStatus.kind ? ` ${uploadStatus.kind}` : ""}`}>
          {uploadStatus.text}
        </div>

        <div className="doc-list">
          <h4>Ingested Documents</h4>
          {loadError && <div className="no-docs">Error: {loadError}</div>}
          {!loadError && docs === null && <div className="no-docs">Loading…</div>}
          {!loadError && docs !== null && docs.length === 0 && <div className="no-docs">No documents yet.</div>}
          {!loadError &&
            docs?.map(doc => (
              <div className="doc-item" key={doc.doc_id}>
                <span className="doc-icon">{ICONS[doc.file_type] || "📁"}</span>
                <div className="doc-info">
                  <div className="doc-name" title={doc.filename}>{doc.filename}</div>
                  <div className="doc-meta">{doc.total_chunks} chunks · {doc.file_type.toUpperCase()}</div>
                </div>
                <button className="btn-delete" onClick={() => handleDelete(doc)}>Delete</button>
              </div>
            ))}
        </div>
      </div>
    </div>
  );
}
