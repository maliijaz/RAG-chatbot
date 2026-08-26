import re

from openai import AsyncOpenAI

from app.config import settings
from app.generation.prompt_builder import build_messages
from app.models import (
    CitationSpan,
    SSECitationsEvent,
    SSEDoneEvent,
    SSEErrorEvent,
    SSETextEvent,
)


class OllamaClient:
    """Streams answers from a local Ollama instance via the OpenAI-compatible API."""

    def __init__(self) -> None:
        self._client = AsyncOpenAI(
            base_url=settings.ollama_base_url,
            api_key="ollama",
            timeout=300.0,
        )

    async def condense_query(self, query: str, history: list[dict]) -> str:
        """
        Rewrite a follow-up question into a standalone search query using the
        conversation history, for retrieval only. Falls back to the raw query
        on any failure (should never break the main answer flow).
        """
        if not history:
            return query

        transcript = "\n".join(f"{turn['role']}: {turn['content']}" for turn in history)
        prompt = (
            "Given the conversation so far and a follow-up question, rewrite the "
            "follow-up as a standalone question that makes sense without the "
            "conversation. Reply with only the rewritten question, nothing else.\n\n"
            f"Conversation:\n{transcript}\n\nFollow-up question: {query}\n"
            "Standalone question:"
        )

        try:
            resp = await self._client.chat.completions.create(
                model=settings.ollama_model,
                messages=[{"role": "user", "content": prompt}],
                stream=False,
                temperature=0.0,
            )
            rewritten = resp.choices[0].message.content.strip()
            return rewritten or query
        except Exception:
            return query

    async def stream_answer(self, query: str, chunks: list[dict], history: list[dict] | None = None):
        """
        Async generator that yields SSE event dicts.

        Uses AsyncOpenAI so the Ollama stream is awaited directly on the
        event loop — no threads, no queues, no deadlock risk.
        Citations are extracted from [n] markers after the full text arrives.
        """
        messages = build_messages(query, chunks, history)
        full_parts: list[str] = []

        try:
            stream = await self._client.chat.completions.create(
                model=settings.ollama_model,
                messages=messages,
                stream=True,
                temperature=0.1,
            )

            async for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    full_parts.append(delta)
                    yield {"data": SSETextEvent(delta=delta).model_dump_json()}

        except Exception as exc:
            yield {"data": SSEErrorEvent(message=str(exc)).model_dump_json()}
            return

        answer = "".join(full_parts)
        citations = _extract_citations(answer, chunks)
        if citations:
            yield {"data": SSECitationsEvent(citations=citations).model_dump_json()}
        yield {"data": SSEDoneEvent().model_dump_json()}


def _extract_citations(answer: str, chunks: list[dict]) -> list[CitationSpan]:
    """Find all [n] markers in the answer and map them back to source chunks."""
    seen: set[int] = set()
    citations: list[CitationSpan] = []

    for match in re.finditer(r"\[(\d+)\]", answer):
        n = int(match.group(1))
        if n < 1 or n > len(chunks) or n in seen:
            continue
        seen.add(n)
        chunk = chunks[n - 1]
        meta = chunk.get("metadata", {})
        citations.append(CitationSpan(
            citation_index=n,
            chunk_id=chunk["chunk_id"],
            doc_id=meta.get("doc_id", ""),
            filename=meta.get("filename", ""),
            page_or_section=meta.get("page_or_section") or None,
            cited_text=chunk["text"][:300],
        ))

    return sorted(citations, key=lambda c: c.citation_index)
