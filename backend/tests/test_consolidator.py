"""Unit tests for Consolidator module.

Requirements: 4.3, 4.5
"""
import io
import json
from unittest.mock import MagicMock

from backend.modules.consolidator import consolidate


def make_response(text: str) -> dict:
    body = io.BytesIO(json.dumps({"content": [{"text": text}]}).encode())
    return {"body": body}


SUMMARIES = [{"heading": "Full Report", "summary": "Company performed well."}]

VALID_JSON = json.dumps({
    "overview": "Strong year overall.",
    "strengths": ["Revenue growth"],
    "risks": ["Market volatility"],
    "red_flags": [],
    "credibility_score": 7,
    "credibility_reason": "",
})


def test_json_parse_retry_on_malformed_first_response():
    """First invoke_model returns malformed JSON; second returns valid JSON — should succeed.

    Validates: Requirements 4.3
    """
    mock_client = MagicMock()
    mock_client.invoke_model.side_effect = [
        make_response("not valid json {{"),
        make_response(VALID_JSON),
    ]

    result = consolidate(SUMMARIES, "Acme Corp", "2023", mock_client)

    assert mock_client.invoke_model.call_count == 2
    assert result["overview"] == "Strong year overall."
    assert result["credibility_score"] == 7
    assert result["company_name"] == "Acme Corp"
    assert result["year"] == "2023"


def test_credibility_reason_non_empty_when_score_below_5():
    """credibility_reason is non-empty when credibility_score < 5.

    Validates: Requirements 4.5
    """
    payload = json.dumps({
        "overview": "Weak performance.",
        "strengths": [],
        "risks": ["Debt levels"],
        "red_flags": ["Revenue overstated"],
        "credibility_score": 3,
        "credibility_reason": "Management overstated revenue growth",
    })
    mock_client = MagicMock()
    mock_client.invoke_model.return_value = make_response(payload)

    result = consolidate(SUMMARIES, "BadCo", "2022", mock_client)

    assert result["credibility_score"] == 3
    assert result["credibility_reason"] != ""


def test_credibility_reason_fallback_when_score_below_5_and_reason_empty():
    """credibility_reason gets fallback text when score < 5 and reason is empty.

    Validates: Requirements 4.5
    """
    payload = json.dumps({
        "overview": "Poor year.",
        "strengths": [],
        "risks": ["Cash flow issues"],
        "red_flags": [],
        "credibility_score": 2,
        "credibility_reason": "",
    })
    mock_client = MagicMock()
    mock_client.invoke_model.return_value = make_response(payload)

    result = consolidate(SUMMARIES, "SketchyCo", "2021", mock_client)

    assert result["credibility_score"] == 2
    assert result["credibility_reason"] == "No discrepancy reason provided."
