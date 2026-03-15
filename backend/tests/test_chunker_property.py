"""
Property-based tests for Chunker.

Property 2: chunk_by_headings always returns at least one chunk for any non-empty text
Validates: Requirements 2.3
"""

import sys
import os

from hypothesis import given, settings
from hypothesis import strategies as st

# Ensure backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.modules.chunker import chunk_by_headings


# **Property 2: chunk_by_headings always returns at least one chunk for any non-empty text**
# **Validates: Requirements 2.3**
@given(text=st.text(min_size=1))
@settings(max_examples=100)
def test_chunk_by_headings_always_returns_at_least_one_chunk(text: str):
    """
    Property 2: For any non-empty text string, chunk_by_headings returns
    a list with at least one chunk, and each chunk is a dict with
    'heading' and 'content' keys.

    Validates: Requirements 2.3
    """
    result = chunk_by_headings(text)

    assert len(result) >= 1, (
        f"chunk_by_headings returned empty list for text: {text!r}"
    )

    for chunk in result:
        assert isinstance(chunk, dict), (
            f"Expected dict, got {type(chunk)} for chunk: {chunk!r}"
        )
        assert "heading" in chunk, f"Chunk missing 'heading' key: {chunk!r}"
        assert "content" in chunk, f"Chunk missing 'content' key: {chunk!r}"
