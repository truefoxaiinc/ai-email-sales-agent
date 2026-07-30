import hashlib
import re
from dataclasses import dataclass

from app.core.config import get_settings
from app.services.knowledge_extraction import ExtractedDocument

settings = get_settings()
CHUNKING_VERSION = "structure-words-v1"


@dataclass(frozen=True)
class ChunkData:
    index: int
    content: str
    content_hash: str
    token_count: int
    heading_path: list[str]
    page_number: int | None
    source_row_number: int | None


def estimate_tokens(text: str) -> int:
    return max(1, (len(re.findall(r"\S+", text)) * 4 + 2) // 3)


def chunk_document(document: ExtractedDocument) -> list[ChunkData]:
    chunks: list[ChunkData] = []
    for section in document.sections:
        words = section.text.split()
        target_words = max(1, settings.knowledge_chunk_target_tokens * 3 // 4)
        overlap_words = settings.knowledge_chunk_overlap_tokens * 3 // 4
        start = 0
        while start < len(words):
            end = min(len(words), start + target_words)
            content = " ".join(words[start:end]).strip()
            token_count = estimate_tokens(content)
            if token_count > settings.knowledge_chunk_max_tokens:
                raise ValueError("Chunk exceeds configured maximum")
            digest = hashlib.sha256(
                f"{CHUNKING_VERSION}\0{section.page_number}\0{section.source_row_number}\0{content}".encode()
            ).hexdigest()
            chunks.append(ChunkData(len(chunks), content, digest, token_count, section.heading_path, section.page_number, section.source_row_number))
            if end >= len(words):
                break
            start = max(start + 1, end - overlap_words)
    return chunks
