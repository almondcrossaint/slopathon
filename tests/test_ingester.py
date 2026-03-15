"""Unit tests for financial_analysis_tool.ingester — Requirements 1.1, 1.2, 1.4, 1.5, 7.4"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from financial_analysis_tool.ingester import ingest
from financial_analysis_tool.models import IngestionError, StructuredDocument


def _make_fake_pdf_context(text: str = "Hello world"):
    """Return a mock context manager that pdfplumber.open() can be patched with."""
    fake_page = MagicMock()
    fake_page.extract_text.return_value = text
    fake_page.extract_tables.return_value = []

    fake_pdf = MagicMock()
    fake_pdf.pages = [fake_page]
    fake_pdf.__enter__ = MagicMock(return_value=fake_pdf)
    fake_pdf.__exit__ = MagicMock(return_value=False)
    return fake_pdf


# ---------------------------------------------------------------------------
# 1. Local PDF ingestion
# ---------------------------------------------------------------------------

def test_ingest_local_pdf(tmp_path):
    """Req 1.1 — ingest() accepts a local PDF path and returns a StructuredDocument."""
    pdf_file = tmp_path / "report.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 fake")

    fake_pdf = _make_fake_pdf_context("Annual revenue: $1B")

    with patch("financial_analysis_tool.ingester.pdfplumber.open", return_value=fake_pdf):
        doc = ingest(str(pdf_file))

    assert isinstance(doc, StructuredDocument)
    assert doc.source == str(pdf_file)
    assert len(doc.pages) == 1
    assert doc.pages[0].text == "Annual revenue: $1B"


# ---------------------------------------------------------------------------
# 2. URL download and ingestion
# ---------------------------------------------------------------------------

def test_ingest_url():
    """Req 1.2 — ingest() downloads a PDF from an HTTPS URL and returns a StructuredDocument."""
    fake_response = MagicMock()
    fake_response.content = b"%PDF-1.4 fake"
    fake_response.raise_for_status = MagicMock()

    fake_pdf = _make_fake_pdf_context("Revenue data")

    with patch("financial_analysis_tool.ingester.requests.get", return_value=fake_response), \
         patch("financial_analysis_tool.ingester.pdfplumber.open", return_value=fake_pdf):
        doc = ingest("https://example.com/report.pdf")

    assert isinstance(doc, StructuredDocument)
    assert doc.source == "https://example.com/report.pdf"
    assert len(doc.pages) == 1


# ---------------------------------------------------------------------------
# 3. Unsupported format
# ---------------------------------------------------------------------------

def test_ingest_unsupported_format(tmp_path):
    """Req 1.4 — ingest() raises IngestionError(reason='unsupported_format') for non-PDF files."""
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("not a pdf")

    with pytest.raises(IngestionError) as exc_info:
        ingest(str(txt_file))

    assert exc_info.value.reason == "unsupported_format"


# ---------------------------------------------------------------------------
# 4. Unreachable URL
# ---------------------------------------------------------------------------

def test_ingest_unreachable_url():
    """Req 1.5 — ingest() raises IngestionError(reason='unreachable_url') when the URL is unreachable."""
    with patch("financial_analysis_tool.ingester.requests.get", side_effect=requests.ConnectionError):
        with pytest.raises(IngestionError) as exc_info:
            ingest("https://unreachable.example.com/report.pdf")

    assert exc_info.value.reason == "unreachable_url"


# ---------------------------------------------------------------------------
# 5. Corrupted document
# ---------------------------------------------------------------------------

def test_ingest_corrupted_document(tmp_path):
    """Req 7.4 — ingest() raises IngestionError(reason='corrupted_document') for unreadable PDFs."""
    pdf_file = tmp_path / "corrupt.pdf"
    pdf_file.write_bytes(b"not a real pdf")

    with patch("financial_analysis_tool.ingester.pdfplumber.open", side_effect=Exception("parse error")):
        with pytest.raises(IngestionError) as exc_info:
            ingest(str(pdf_file))

    assert exc_info.value.reason == "corrupted_document"
