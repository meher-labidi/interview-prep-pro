"""Extract text from an uploaded CV. The file is read in memory and never stored."""
import io
import logging
from pathlib import PurePath

from django.conf import settings

from .errors import CVError

logger = logging.getLogger(__name__)

MAX_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 15


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise CVError("This PDF is password-protected. Remove the password and upload it again.")
    return "\n".join((page.extract_text() or "") for page in reader.pages[:MAX_PDF_PAGES])


def _docx(data: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def extract_text(uploaded) -> str:
    name = PurePath(uploaded.name or "").name.lower()
    ext = PurePath(name).suffix
    if ext not in {".pdf", ".docx", ".txt", ".md"}:
        raise CVError("Upload a PDF, DOCX or TXT file, or paste your CV text instead.")
    if uploaded.size > MAX_BYTES:
        raise CVError("The file is larger than 5 MB.")
    data = uploaded.read()
    try:
        if ext == ".pdf":
            if not data.startswith(b"%PDF"):
                raise CVError("This file is not a valid PDF.")
            text = _pdf(data)
        elif ext == ".docx":
            text = _docx(data)
        else:
            text = data.decode("utf-8", errors="ignore")
    except CVError:
        raise
    except Exception:  # corrupt files raise many different exception types
        logger.warning("CV parsing failed for %s", ext, exc_info=True)
        raise CVError("We couldn't read this file. Try another format or paste the text.")
    return clean_text(text)


def clean_text(text: str) -> str:
    text = text.replace("\x00", "")
    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    if len(cleaned) < 50:
        raise CVError(
            "We found almost no text in this CV (scanned PDFs are images). "
            "Paste the text of your CV instead."
        )
    return cleaned[: settings.MAX_CV_CHARS]
