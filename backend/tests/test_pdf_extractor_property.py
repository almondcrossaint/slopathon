"""
Property-based tests for PDF_Extractor.

Property 1: extract_text never returns an empty string for a valid PDF with text content
Validates: Requirements 2.1
"""

import io
import sys
import os

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from fpdf import FPDF

# Ensure backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.modules.pdf_extractor import extract_text


def make_pdf_bytes(text: str) -> bytes:
    """Create a minimal in-memory PDF containing the given text using fpdf2."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    # Use multi_cell to handle long strings and special characters safely
    pdf.multi_cell(0, 10, text)
    return bytes(pdf.output())


# Latin-1 printable characters safe for Helvetica (built-in PDF font)
_LATIN1_PRINTABLE = st.text(
    alphabet=st.characters(
        min_codepoint=0x20,   # space
        max_codepoint=0x7E,   # ~  (basic ASCII printable)
    ),
    min_size=1,
    max_size=500,
).filter(lambda t: t.strip() != "")


# **Property 1: extract_text never returns an empty string for a valid PDF with text content**
# **Validates: Requirements 2.1**
@given(text=_LATIN1_PRINTABLE)
@settings(max_examples=50)
def test_extract_text_never_empty_for_valid_pdf(text: str):
    """
    Property 1: For any non-empty text string used to create a valid PDF,
    extract_text returns a non-empty string.

    Validates: Requirements 2.1
    """
    pdf_bytes = make_pdf_bytes(text)
    result = extract_text(pdf_bytes)
    assert isinstance(result, str)
    assert len(result.strip()) > 0, (
        f"extract_text returned empty string for PDF containing text: {text!r}"
    )
