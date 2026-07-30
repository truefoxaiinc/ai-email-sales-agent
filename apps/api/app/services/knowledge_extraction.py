import csv
import io
import re
from dataclasses import dataclass, field

from docx import Document
from pypdf import PdfReader

from app.core.config import get_settings

settings = get_settings()
EXTRACTION_VERSION = "knowledge-extraction-v1"


class KnowledgeExtractionError(ValueError):
    pass


@dataclass(frozen=True)
class ExtractedSection:
    text: str
    heading_path: list[str] = field(default_factory=list)
    page_number: int | None = None
    source_row_number: int | None = None


@dataclass(frozen=True)
class ExtractedDocument:
    normalized_text: str
    sections: list[ExtractedSection]
    method: str
    quality_status: str = "good"


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise KnowledgeExtractionError("Only UTF-8 text sources are supported")


def _normalize(value: str) -> str:
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = "\n".join(line.rstrip() for line in value.splitlines())
    return re.sub(r"\n{3,}", "\n\n", value).strip()


def extract_document(source_type: str, data: bytes) -> ExtractedDocument:
    if source_type == "pdf":
        return _extract_pdf(data)
    if source_type == "docx":
        return _extract_docx(data)
    if source_type in {"txt", "md"}:
        return _extract_text(source_type, data)
    if source_type == "csv":
        return _extract_csv(data)
    raise KnowledgeExtractionError("Unsupported extraction type")


def _extract_pdf(data: bytes) -> ExtractedDocument:
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as error:
        raise KnowledgeExtractionError("Malformed PDF") from error
    if reader.is_encrypted:
        raise KnowledgeExtractionError("Encrypted PDFs are not supported")
    sections = []
    for number, page in enumerate(reader.pages, 1):
        text = _normalize(page.extract_text() or "")
        if text:
            sections.append(ExtractedSection(text=text, page_number=number))
    if not sections:
        raise KnowledgeExtractionError("PDF contains no extractable text; OCR is not enabled")
    normalized = "\n\n".join(section.text for section in sections)
    return _bounded(ExtractedDocument(normalized, sections, "pypdf-page-text"))


def _extract_docx(data: bytes) -> ExtractedDocument:
    try:
        document = Document(io.BytesIO(data))
    except Exception as error:
        raise KnowledgeExtractionError("Malformed DOCX") from error
    headings: list[str] = []
    sections: list[ExtractedSection] = []
    for paragraph in document.paragraphs:
        text = _normalize(paragraph.text)
        if not text:
            continue
        if paragraph.style and paragraph.style.name.startswith("Heading"):
            try:
                level = int(paragraph.style.name.split()[-1])
            except ValueError:
                level = 1
            headings = headings[: max(0, level - 1)] + [text]
        else:
            sections.append(ExtractedSection(text=text, heading_path=list(headings)))
    for table_index, table in enumerate(document.tables, 1):
        rows = [" | ".join(_normalize(cell.text) for cell in row.cells) for row in table.rows]
        sections.append(ExtractedSection(text=f"Table {table_index}\n" + "\n".join(rows), heading_path=list(headings)))
    if not sections:
        raise KnowledgeExtractionError("DOCX contains no extractable text")
    return _bounded(ExtractedDocument("\n\n".join(section.text for section in sections), sections, "python-docx-ordered"))


def _extract_text(source_type: str, data: bytes) -> ExtractedDocument:
    text = _normalize(_decode(data))
    if not text:
        raise KnowledgeExtractionError("Text source is empty")
    headings: list[str] = []
    sections: list[ExtractedSection] = []
    for block in re.split(r"\n\s*\n", text):
        first = block.splitlines()[0].strip()
        if source_type == "md" and first.startswith("#"):
            level = len(first) - len(first.lstrip("#"))
            title = first[level:].strip()
            headings = headings[: max(0, level - 1)] + [title]
            remainder = "\n".join(block.splitlines()[1:]).strip()
            if remainder:
                sections.append(ExtractedSection(remainder, list(headings)))
        else:
            sections.append(ExtractedSection(block, list(headings)))
    return _bounded(ExtractedDocument(text, sections, f"deterministic-{source_type}"))


def _extract_csv(data: bytes) -> ExtractedDocument:
    text = _decode(data)
    try:
        rows = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error as error:
        raise KnowledgeExtractionError("Malformed CSV") from error
    if not rows:
        raise KnowledgeExtractionError("CSV is empty")
    if len(rows) - 1 > settings.knowledge_max_csv_rows:
        raise KnowledgeExtractionError("CSV row limit exceeded")
    width = len(rows[0])
    if width == 0 or width > settings.knowledge_max_csv_columns or any(len(row) != width for row in rows):
        raise KnowledgeExtractionError("CSV has invalid or inconsistent columns")
    headers = [_normalize(value) or f"column_{index + 1}" for index, value in enumerate(rows[0])]
    sections = []
    for row_number, row in enumerate(rows[1:], 2):
        values = [f"{header}: {value}" for header, value in zip(headers, row, strict=True)]
        sections.append(ExtractedSection("; ".join(values), source_row_number=row_number))
    return _bounded(ExtractedDocument("\n".join(section.text for section in sections), sections, "python-csv-rows"))


def _bounded(document: ExtractedDocument) -> ExtractedDocument:
    if len(document.normalized_text.encode("utf-8")) > settings.knowledge_max_extracted_size:
        raise KnowledgeExtractionError("Extracted text exceeds configured limits")
    return document
