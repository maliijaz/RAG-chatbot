from dataclasses import dataclass
from pathlib import Path


@dataclass
class RawPage:
    text: str
    page_or_section: str
    source_path: str


class PDFParser:
    def parse(self, file_path: Path) -> list[RawPage]:
        import fitz  # pymupdf

        pages = []
        doc = fitz.open(str(file_path))
        for page_num, page in enumerate(doc, start=1):
            blocks = page.get_text("blocks")
            text_parts = [b[4] for b in blocks if b[6] == 0 and b[4].strip()]
            text = "\n".join(text_parts).strip()
            if len(text) >= 20:
                pages.append(RawPage(
                    text=text,
                    page_or_section=f"page {page_num}",
                    source_path=str(file_path),
                ))
        doc.close()
        return pages


class DOCXParser:
    def parse(self, file_path: Path) -> list[RawPage]:
        from docx import Document

        doc = Document(str(file_path))
        sections: list[RawPage] = []
        current_heading = "Document"
        current_paragraphs: list[str] = []

        def flush():
            text = "\n".join(current_paragraphs).strip()
            if len(text) >= 20:
                sections.append(RawPage(
                    text=text,
                    page_or_section=current_heading,
                    source_path=str(file_path),
                ))

        for para in doc.paragraphs:
            if para.style.name.startswith("Heading 1"):
                flush()
                current_heading = para.text.strip() or "Section"
                current_paragraphs = []
            elif para.style.name.startswith("Heading"):
                current_paragraphs.append(f"\n{para.text.strip()}")
            else:
                text = para.text.strip()
                if text:
                    current_paragraphs.append(text)

        flush()
        return sections


class HTMLParser:
    def parse(self, file_path: Path) -> list[RawPage]:
        from bs4 import BeautifulSoup

        html = file_path.read_text(encoding="utf-8", errors="replace")
        soup = BeautifulSoup(html, "lxml")

        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        pages: list[RawPage] = []
        headings = soup.find_all(["h1", "h2", "h3", "h4"])

        if not headings:
            text = soup.get_text(separator=" ", strip=True)
            if len(text) >= 20:
                pages.append(RawPage(
                    text=text,
                    page_or_section="Main Content",
                    source_path=str(file_path),
                ))
            return pages

        heading_levels = {"h1": 1, "h2": 2, "h3": 3, "h4": 4}

        for i, heading in enumerate(headings):
            section_title = heading.get_text(strip=True) or "Section"
            siblings = []
            for sib in heading.next_siblings:
                if sib.name in heading_levels:
                    sib_level = heading_levels.get(sib.name, 5)
                    cur_level = heading_levels.get(heading.name, 5)
                    if sib_level <= cur_level:
                        break
                if hasattr(sib, "get_text"):
                    t = sib.get_text(separator=" ", strip=True)
                    if t:
                        siblings.append(t)
                elif str(sib).strip():
                    siblings.append(str(sib).strip())

            text = " ".join(siblings).strip()
            if len(text) >= 20:
                pages.append(RawPage(
                    text=text,
                    page_or_section=section_title,
                    source_path=str(file_path),
                ))

        return pages


def get_parser(file_path: Path) -> PDFParser | DOCXParser | HTMLParser:
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return PDFParser()
    if suffix == ".docx":
        return DOCXParser()
    if suffix in {".html", ".htm"}:
        return HTMLParser()
    raise ValueError(f"Unsupported file type: {suffix}. Supported: .pdf, .docx, .html, .htm")
