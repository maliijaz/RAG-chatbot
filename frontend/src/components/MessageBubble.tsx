import type { ChatMessage, CitationSpan } from "../types";

interface Props {
  message: ChatMessage;
  onShowSource: (citation: CitationSpan) => void;
}

export default function MessageBubble({ message, onShowSource }: Props) {
  const bubbleClass = [
    "bubble",
    message.role === "assistant" && message.refused ? "refusal" : "",
    message.isError ? "error" : "",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={`message ${message.role}`}>
      <div className="avatar">{message.role === "user" ? "U" : "AI"}</div>
      <div className="bubble-wrap">
        <div className={bubbleClass}>{message.content}</div>
        {message.citations && message.citations.length > 0 && (
          <div className="citation-bar">
            {message.citations.map(cit => (
              <button key={cit.citation_index} className="cit-badge" onClick={() => onShowSource(cit)}>
                [{cit.citation_index}] {cit.filename}
                {cit.page_or_section ? ` — ${cit.page_or_section}` : ""}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
