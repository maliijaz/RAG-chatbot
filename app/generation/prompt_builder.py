import re

REFUSAL_MESSAGE = (
    "I cannot answer this question based on the provided documents."
)

_CITATION_MARKER = re.compile(r"\[\d+\]")

_SYSTEM_TEMPLATE = """\
You are a precise document assistant. You answer questions ONLY using the source documents provided below.

Rules:
1. Cite sources inline using [number] notation each time you use information from a document, e.g. "The policy states X [1] and Y [2]."
2. If the provided documents do not contain enough information to answer the question, respond with EXACTLY this phrase and nothing else: "{refusal}"
3. Never speculate, hallucinate, or use knowledge beyond what is explicitly stated in the provided documents.
4. Be concise and direct.

Source documents:
{context}"""


def build_messages(query: str, chunks: list[dict], history: list[dict] | None = None) -> list[dict]:
    """
    Return a chat `messages` list ready for the chat API: a system prompt
    carrying the freshly retrieved, numbered context, followed by prior
    conversation turns, followed by the current user query.

    Citation markers ([n]) are stripped from historical assistant turns so
    the model doesn't confuse this turn's fresh [1]..[n] numbering with
    stale numbers from earlier turns.
    """
    parts = []
    for i, chunk in enumerate(chunks, start=1):
        meta = chunk.get("metadata", {})
        label = meta.get("filename", "Document")
        section = meta.get("page_or_section", "")
        source = f"{label} — {section}".strip(" —")
        parts.append(f"[{i}] Source: {source}\n{chunk['text']}")

    context = "\n\n".join(parts)
    system_prompt = _SYSTEM_TEMPLATE.format(refusal=REFUSAL_MESSAGE, context=context)

    messages = [{"role": "system", "content": system_prompt}]
    for turn in history or []:
        content = turn["content"]
        if turn["role"] == "assistant":
            content = _CITATION_MARKER.sub("", content)
        messages.append({"role": turn["role"], "content": content})
    messages.append({"role": "user", "content": query})

    return messages
