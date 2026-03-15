"""Document ingestion for the Financial Analysis Tool."""

from __future__ import annotations

import io
from pathlib import Path

import pdfplumber
import requests

from .models import IngestionError, PageContent, StructuredDocument, Table


def ingest(source: str) -> StructuredDocument:
    """Ingest a PDF from a local file path or remote URL.

    Args:
        source: A local file path or an http(s) URL pointing to a PDF.

    Returns:
        A StructuredDocument with pages, raw_text, company_name=None, fiscal_year=None.

    Raises:
        IngestionError: If the source is unreachable, not a PDF, or corrupted.
    """
    if source.startswith("http://") or source.startswith("https://"):
        pdf_bytes = _download(source)
    else:
        pdf_bytes = _read_local(source)

    return _parse_pdf(source, pdf_bytes)


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _download(url: str) -> bytes:
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        return response.content
    except Exception:
        raise IngestionError(url, "unreachable_url")


def _read_local(path: str) -> bytes:
    p = Path(path)
    if p.suffix.lower() != ".pdf":
        raise IngestionError(path, "unsupported_format")
    try:
        return p.read_bytes()
    except OSError:
        raise IngestionError(path, "unsupported_format")


def _parse_pdf(source: str, pdf_bytes: bytes) -> StructuredDocument:
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            pages: list[PageContent] = []
            for i, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                raw_tables = page.extract_tables() or []
                tables = [_convert_table(t) for t in raw_tables if t]
                pages.append(PageContent(page_number=i, text=text, tables=tables))
    except Exception:
        raise IngestionError(source, "corrupted_document")

    raw_text = "\n".join(p.text for p in pages)
    return StructuredDocument(
        source=source,
        company_name=None,
        fiscal_year=None,
        pages=pages,
        raw_text=raw_text,
    )


def _convert_table(raw: list[list[str | None]]) -> Table:
    """Convert a pdfplumber raw table (list of rows) into a Table datamodel."""
    if not raw:
        return Table(headers=[], rows=[])
    headers = [str(cell) if cell is not None else "" for cell in raw[0]]
    rows = [
        [str(cell) if cell is not None else "" for cell in row]
        for row in raw[1:]
    ]
    return Table(headers=headers, rows=rows)
