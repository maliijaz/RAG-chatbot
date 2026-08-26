import re
from app.ingestion.parsers import RawPage
from app.models import Chunk


class RecursiveCharacterTextSplitter:
    """
    Splits text at natural boundaries (paragraphs → lines → sentences → words)
    and merges pieces into chunks of approximately `chunk_size` tokens with
    `chunk_overlap` token overlap between consecutive chunks.

    Token count is approximated as len(text) / 4.
    """

    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 100) -> None:
        self._max_chars = chunk_size * 4
        self._overlap_chars = chunk_overlap * 4

    def split_text(self, text: str) -> list[str]:
        pieces = self._split_into_pieces(text)
        return self._merge_with_overlap(pieces)

    def _split_into_pieces(self, text: str) -> list[str]:
        """Break text down to sub-chunk-sized pieces using separator hierarchy."""
        result: list[str] = []

        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        for para in paragraphs:
            if len(para) <= self._max_chars:
                result.append(para)
                continue

            lines = [l.strip() for l in para.split("\n") if l.strip()]
            for line in lines:
                if len(line) <= self._max_chars:
                    result.append(line)
                    continue

                sentences = re.split(r'(?<=[.!?])\s+', line)
                for sent in sentences:
                    if len(sent) <= self._max_chars:
                        if sent:
                            result.append(sent)
                    else:
                        # Hard split at max_chars
                        for i in range(0, len(sent), self._max_chars - self._overlap_chars):
                            chunk = sent[i:i + self._max_chars].strip()
                            if chunk:
                                result.append(chunk)

        return result

    def _merge_with_overlap(self, pieces: list[str]) -> list[str]:
        """Greedily merge pieces into chunks; carry overlap from the previous chunk."""
        chunks: list[str] = []
        current = ""

        for piece in pieces:
            separator = "\n\n" if current else ""
            if len(current) + len(separator) + len(piece) <= self._max_chars:
                current = current + separator + piece
            else:
                if current:
                    chunks.append(current)
                    overlap = current[-self._overlap_chars:] if self._overlap_chars else ""
                    current = (overlap + "\n\n" + piece).strip() if overlap else piece
                else:
                    current = piece

        if current:
            chunks.append(current)

        return chunks


def build_chunks(
    raw_pages: list[RawPage],
    doc_id: str,
    filename: str,
    file_type: str,
    ingested_at: str,
    splitter: RecursiveCharacterTextSplitter,
) -> list[Chunk]:
    """Parse each RawPage into Chunks with sequential global indices."""
    chunks: list[Chunk] = []
    global_index = 0

    for raw_page in raw_pages:
        for text in splitter.split_text(raw_page.text):
            text = text.strip()
            if not text:
                continue
            chunks.append(Chunk(
                chunk_id=f"{doc_id}__chunk_{global_index:05d}",
                doc_id=doc_id,
                filename=filename,
                file_type=file_type,
                page_or_section=raw_page.page_or_section,
                text=text,
                chunk_index=global_index,
                ingested_at=ingested_at,
            ))
            global_index += 1

    return chunks
