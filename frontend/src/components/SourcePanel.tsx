import { useEffect, useState } from "react";
import { fetchSource } from "../api";
import type { CitationSpan, SourceResponse } from "../types";

interface Props {
  citation: CitationSpan | null;
  onClose: () => void;
}

function escapeHtml(str: string): string {
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

export default function SourcePanel({ citation, onClose }: Props) {
  const [data, setData] = useState<SourceResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!citation) return;
    setLoading(true);
    setError(null);
    setData(null);
    fetchSource(citation.chunk_id)
      .then(setData)
      .catch(e => setError(e instanceof Error ? e.message : "Failed to load source"))
      .finally(() => setLoading(false));
  }, [citation]);

  const isOpen = citation !== null;

  let highlighted = "";
  if (data) {
    highlighted = escapeHtml(data.text);
    const cited = citation?.cited_text?.trim();
    if (cited) {
      const escapedCited = escapeHtml(cited);
      if (escapedCited && highlighted.includes(escapedCited)) {
        highlighted = highlighted.replace(escapedCited, `<mark>${escapedCited}</mark>`);
      }
    }
  }

  return (
    <div className={`source-panel${isOpen ? " open" : ""}`}>
      <div className="source-header">
        <h3>{data?.filename ?? "Source"}</h3>
        <button className="source-close" onClick={onClose}>×</button>
      </div>
      <div className="source-body">
        {loading && <div style={{ color: "#94a3b8", fontSize: 13 }}>Loading…</div>}
        {error && <div style={{ color: "var(--error)", fontSize: 13 }}>Failed to load source: {error}</div>}
        {data && (
          <>
            {data.page_or_section && <div className="source-location">{data.page_or_section}</div>}
            <div className="source-text" dangerouslySetInnerHTML={{ __html: highlighted }} />
          </>
        )}
      </div>
    </div>
  );
}
