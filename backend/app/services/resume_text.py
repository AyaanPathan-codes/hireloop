"""Turn an uploaded PDF or DOCX into plain text for the parser."""
import io

import docx
import pdfplumber

MAX_CHARS = 20_000

PDF, DOCX = "pdf", "docx"


class UnreadableResume(Exception):
    """Shown to the user as the reason parsing failed."""


def detect_kind(data: bytes, filename: str) -> str | None:
    """Check the file's real type by its first bytes, not just the name."""
    name = filename.lower()
    if data.startswith(b"%PDF") and name.endswith(".pdf"):
        return PDF
    if data.startswith(b"PK\x03\x04") and name.endswith(".docx"):
        return DOCX
    return None


def extract_text(data: bytes, kind: str) -> str:
    try:
        if kind == PDF:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                if len(pdf.pages) > 6:
                    raise UnreadableResume("Resume has more than 6 pages.")
                # x_tolerance 1.5: tightly set PDFs (LaTeX) otherwise lose their spaces ("ImplementedRediscaching")
                text = "\n".join(page.extract_text(x_tolerance=1.5) or "" for page in pdf.pages)
        else:
            d = docx.Document(io.BytesIO(data))
            parts = [p.text for p in d.paragraphs]
            for table in d.tables:
                for row in table.rows:
                    parts.append(" | ".join(c.text for c in row.cells))
            text = "\n".join(parts)
    except UnreadableResume:
        raise
    except Exception as e:  # noqa: BLE001  (corrupt files raise many different errors)
        raise UnreadableResume("The file could not be read. Is it a valid PDF or DOCX?") from e

    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if len(text) < 100:
        raise UnreadableResume("No text found. If this is a scanned PDF, upload a PDF exported from Word or Google Docs.")
    return text[:MAX_CHARS]
