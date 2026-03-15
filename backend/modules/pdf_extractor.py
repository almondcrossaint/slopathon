import io

import pdfplumber


class ExtractionError(Exception):
    """Raised when no text can be extracted from a PDF."""


def extract_text(pdf_bytes: bytes) -> str:
    """Extract full text from PDF bytes using pdfplumber. Raises ExtractionError if unreadable."""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        text = "".join(page.extract_text() or "" for page in pdf.pages)

    if not text:
        raise ExtractionError("No text could be extracted from the PDF.")

    return text
