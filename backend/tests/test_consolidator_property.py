"""Property-based tests for consolidator module (Vertex AI).

Property 3: credibility_score is always an integer in range [1, 10]
Validates: Requirements 4.2
"""
import json
from unittest.mock import MagicMock, patch

from hypothesis import given, settings
from hypothesis import strategies as st

from backend.modules.consolidator import consolidate

SUMMARIES = [{"heading": "Full Report", "summary": "Some summary."}]


def _make_response(text):
    r = MagicMock()
    r.text = text
    return r


@given(score=st.integers(min_value=1, max_value=10))
@settings(max_examples=20)
@patch("backend.modules.consolidator.vertexai.init")
@patch("backend.modules.consolidator.GenerativeModel")
def test_credibility_score_always_in_range(mock_model_cls, mock_init, score):
    """Property 3: credibility_score is always an integer in [1, 10]. Requirements: 4.2"""
    mock_model = MagicMock()
    mock_model_cls.return_value = mock_model
    mock_model.generate_content.return_value = _make_response(json.dumps({
        "overview": "Overview.",
        "strengths": [],
        "risks": [],
        "red_flags": [],
        "credibility_score": score,
        "credibility_reason": "Reason." if score < 5 else "",
    }))

    result = consolidate(SUMMARIES, "Acme", "2023", project="test-project")

    assert isinstance(result["credibility_score"], int)
    assert 1 <= result["credibility_score"] <= 10
