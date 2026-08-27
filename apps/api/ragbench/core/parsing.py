from __future__ import annotations

import zipfile
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

ALLOWED_SUFFIXES = {".pdf", ".docx", ".txt", ".md"}
_MAX_DOCX_UNCOMPRESSED_BYTES = 80 * 1024 * 1024
_MAX_DOCX_ENTRIES = 5000
_MAX_COMPRESSION_RATIO = 200


def _validate_docx_archive(path: Path) -> None:
    if not zipfile.is_zipfile(path):
        raise ValueError("DOCX file is not a valid ZIP container")
    total_uncompressed = 0
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) > _MAX_DOCX_ENTRIES:
            raise ValueError("DOCX archive contains too many entries")
        names = {info.filename for info in infos}
        if "[Content_Types].xml" not in names or "word/document.xml" not in names:
            raise ValueError("DOCX archive is missing required document parts")
        for info in infos:
            name = info.filename.replace("\\", "/")
            parts = [part for part in name.split("/") if part]
            if name.startswith("/") or any(part == ".." for part in parts):
                raise ValueError("DOCX archive contains an unsafe path")
            total_uncompressed += info.file_size
            if total_uncompressed > _MAX_DOCX_UNCOMPRESSED_BYTES:
                raise ValueError("DOCX archive expands beyond the safe processing limit")
            if info.compress_size and info.file_size / info.compress_size > _MAX_COMPRESSION_RATIO:
                raise ValueError("DOCX archive has a suspicious compression ratio")


def validate_document_file(path: Path) -> None:
    suffix = path.suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise ValueError(f"unsupported document type: {suffix}")
    if not path.is_file():
        raise ValueError("document file does not exist")
    if path.stat().st_size <= 0:
        raise ValueError("document is empty")

    with path.open("rb") as stream:
        head = stream.read(8)

    if suffix == ".pdf" and not head.startswith(b"%PDF-"):
        raise ValueError("file extension says PDF but the file signature is invalid")
    if suffix == ".docx":
        _validate_docx_archive(path)
    if suffix in {".txt", ".md"}:
        raw = path.read_bytes()
        if b"\x00" in raw:
            raise ValueError("text document appears to contain binary data")
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("text documents must be UTF-8 encoded") from exc


def parse_document(path: Path) -> str:
    validate_document_file(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(path), strict=False)
        return "\n\n".join((page.extract_text() or "").strip() for page in reader.pages).strip()
    if suffix == ".docx":
        doc = DocxDocument(str(path))
        return "\n".join(paragraph.text for paragraph in doc.paragraphs if paragraph.text.strip()).strip()
    return path.read_text(encoding="utf-8").strip()
