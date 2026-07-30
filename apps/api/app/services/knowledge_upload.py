import hashlib
import re
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings

settings = get_settings()
ALLOWED = {
    ".pdf": {"application/pdf"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
    ".txt": {"text/plain"},
    ".md": {"text/markdown", "text/plain"},
    ".csv": {"text/csv", "application/csv", "text/plain"},
}


class UnsafeKnowledgeUpload(ValueError):
    pass


@dataclass(frozen=True)
class ValidatedUpload:
    source_type: str
    safe_filename: str
    mime_type: str
    file_hash: str
    size: int


def _safe_name(filename: str, suffix: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename.replace("\\", "/")).stem).strip("._")
    return f"{stem[:80] or 'document'}-{uuid.uuid4().hex}{suffix}"


def validate_upload(filename: str, declared_mime: str, data: bytes) -> ValidatedUpload:
    suffix = Path(filename.replace("\\", "/")).suffix.lower()
    if suffix not in ALLOWED:
        raise UnsafeKnowledgeUpload("Unsupported knowledge file type")
    mime = declared_mime.lower().split(";", 1)[0].strip()
    if mime not in ALLOWED[suffix]:
        raise UnsafeKnowledgeUpload("File extension and MIME type do not match")
    if not data or len(data) > settings.knowledge_max_file_size:
        raise UnsafeKnowledgeUpload("File is empty or exceeds the configured size limit")
    if data.startswith((b"MZ", b"\x7fELF")):
        raise UnsafeKnowledgeUpload("Executable content is not allowed")
    if suffix == ".pdf" and not data.startswith(b"%PDF-"):
        raise UnsafeKnowledgeUpload("Invalid PDF signature")
    if suffix == ".docx":
        if not data.startswith(b"PK\x03\x04"):
            raise UnsafeKnowledgeUpload("Invalid DOCX signature")
        _validate_docx_archive(data)
    if suffix in {".txt", ".md", ".csv"} and b"\x00" in data[:4096]:
        raise UnsafeKnowledgeUpload("Binary content is not allowed for text sources")
    return ValidatedUpload(
        source_type=suffix[1:],
        safe_filename=_safe_name(filename, suffix),
        mime_type=mime,
        file_hash=hashlib.sha256(data).hexdigest(),
        size=len(data),
    )


def _validate_docx_archive(data: bytes) -> None:
    from io import BytesIO

    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            total = sum(entry.file_size for entry in entries)
            if len(entries) > 5_000 or total > settings.knowledge_max_extracted_size:
                raise UnsafeKnowledgeUpload("DOCX decompressed content exceeds configured limits")
            if any(entry.file_size > max(1, entry.compress_size) * 200 for entry in entries):
                raise UnsafeKnowledgeUpload("Suspicious DOCX compression ratio")
            names = {entry.filename.lower() for entry in entries}
            if "word/document.xml" not in names or any("vbaproject.bin" in name for name in names):
                raise UnsafeKnowledgeUpload("Invalid or macro-enabled Office document")
            if any(name.startswith(("/", "\\")) or ".." in Path(name).parts for name in names):
                raise UnsafeKnowledgeUpload("Unsafe DOCX archive path")
    except zipfile.BadZipFile as error:
        raise UnsafeKnowledgeUpload("Malformed DOCX archive") from error


class KnowledgeStorage:
    def __init__(self) -> None:
        self.root = Path(settings.knowledge_storage_path).resolve()

    def save(self, organization_id: uuid.UUID, safe_filename: str, data: bytes) -> str:
        folder = (self.root / str(organization_id)).resolve()
        if self.root not in folder.parents:
            raise UnsafeKnowledgeUpload("Invalid storage scope")
        folder.mkdir(parents=True, exist_ok=True)
        path = (folder / safe_filename).resolve()
        if folder not in path.parents:
            raise UnsafeKnowledgeUpload("Invalid storage path")
        path.write_bytes(data)
        return str(path.relative_to(self.root))

    def open(self, storage_key: str, expected_hash: str) -> bytes:
        path = (self.root / storage_key).resolve()
        if self.root not in path.parents or not path.is_file():
            raise FileNotFoundError
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected_hash:
            raise UnsafeKnowledgeUpload("Knowledge file integrity check failed")
        return data

    def delete(self, storage_key: str) -> None:
        path = (self.root / storage_key).resolve()
        if self.root in path.parents and path.is_file():
            path.unlink()
