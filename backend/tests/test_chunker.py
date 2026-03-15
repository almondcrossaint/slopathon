"""
Unit tests for the Chunker module.
Requirements: 2.2, 2.3
"""

import pytest
from backend.modules.chunker import chunk_by_headings


def test_lowercase_heading_returns_canonical_casing():
    """Known heading in lowercase → canonical casing returned."""
    text = "risk factors\nSome risk content here."
    chunks = chunk_by_headings(text)
    assert len(chunks) == 1
    assert chunks[0]["heading"] == "Risk Factors"
    assert "Some risk content here." in chunks[0]["content"]


def test_uppercase_heading_returns_canonical_casing():
    """Known heading in uppercase → canonical casing returned."""
    text = "BUSINESS OVERVIEW\nCompany does things."
    chunks = chunk_by_headings(text)
    assert len(chunks) == 1
    assert chunks[0]["heading"] == "Business Overview"
    assert "Company does things." in chunks[0]["content"]


def test_multiple_headings_returns_multiple_chunks():
    """Text with multiple known headings → one chunk per heading."""
    text = (
        "Business Overview\nWe sell widgets.\n"
        "Risk Factors\nMarket volatility is a concern.\n"
        "Financial Highlights\nRevenue grew 10%."
    )
    chunks = chunk_by_headings(text)
    headings = [c["heading"] for c in chunks]
    assert "Business Overview" in headings
    assert "Risk Factors" in headings
    assert "Financial Highlights" in headings
    assert len(chunks) == 3


def test_no_known_headings_returns_full_report_fallback():
    """Text with no known headings → single chunk with heading 'Full Report'."""
    text = "This document has no recognizable section headings at all."
    chunks = chunk_by_headings(text)
    assert chunks == [{"heading": "Full Report", "content": text}]


def test_heading_at_start_content_is_everything_after():
    """Heading at the very start → content is all text following the heading."""
    text = "Management Discussion and Analysis\nHere is the MD&A content."
    chunks = chunk_by_headings(text)
    assert len(chunks) == 1
    assert chunks[0]["heading"] == "Management Discussion and Analysis"
    assert chunks[0]["content"] == "Here is the MD&A content."
