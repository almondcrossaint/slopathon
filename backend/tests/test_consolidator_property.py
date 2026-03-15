"""
Property-based tests for Consolidator.

Property 3: credibility_score is always an integer in range [1, 10]
Validates: Requirements 4.2
"""

import io
import json
import sys
import os
from unittest.mock import MagicMock

from hypothesis import given, settings
from hypothesis import strategies as st

# Ensure backend package is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.modules.consolidator import consolidate


def make_bedrock_response(data: dict) -> MagicMock:
    """Build a mock bedrock_client that returns the given data as a JSON response."""
    mock_client = MagicMock()
    body = io.BytesIO(json.dumps({"content": [{"text": json.dumps(data)}]}).encode())
    mock_client.invoke_model.return_value = {"body": body}
    return mock_client


# **Property 3: credibility_score is always an integer in range [1, 10]**
# **Validates: Requirements 4.2**
@given(
    credibility_score=st.integers(min_value=1, max_value=10),
    overview=st.text(min_size=1, max_size=100),
    strengths=st.lists(st.text(min_size=1, max_size=50), max_size=3),
    risks=st.lists(st.text(min_size=1, max_size=50), max_size=3),
    red_flags=st.lists(st.text(min_size=1, max_size=50), max_size=3),
)
@settings(max_examples=100)
def test_credibility_score_always_in_range(
    credibility_score: int,
    overview: str,
    strengths: list,
    risks: list,
    red_flags: list,
):
    """
    Property 3: For any valid Bedrock response, consolidate() always returns
    a dict whose credibility_score is an integer in [1, 10].

    Validates: Requirements 4.2
    """
    data = {
        "overview": overview,
        "strengths": strengths,
        "risks": risks,
        "red_flags": red_flags,
        "credibility_score": credibility_score,
        "credibility_reason": "Test reason" if credibility_score < 5 else "",
    }

    # Recreate mock for each example so BytesIO can be read fresh
    mock_client = make_bedrock_response(data)

    summaries = [{"heading": "Full Report", "summary": "Test summary"}]
    result = consolidate(summaries, "TestCo", "2023", mock_client)

    assert isinstance(result["credibility_score"], int), (
        f"credibility_score should be int, got {type(result['credibility_score'])}"
    )
    assert 1 <= result["credibility_score"] <= 10, (
        f"credibility_score {result['credibility_score']} is out of range [1, 10]"
    )
