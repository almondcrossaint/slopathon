"""Unit tests for consolidator module (Vertex AI).

Requirements: 4.3, 4.5
"""
import json
from unittest.mock import MagicMock, patch

import pytest

from backend.modules.consolidator import consolidate

SUMMARIES = [{"heading": "Risk Factors", "summary": "Supply chain risks."}]

VALID_RESPONSE = json.dumps({
    "overview": "Solid year.",
    "strengths": ["Revenue growth"],
    "risks": ["Supply chain"],
    "red_flags": [],
    "credibility_score": 7,
    "credibility_reason": "Narrative aligns with financials.",
})

LOW_SCORE_RESPONSE = json.dumps({
    "overview": "Difficult year.",
    "strengths": [],
    "risks": ["Debt increase"],
    "red_flags": ["Overstated revenue"],
    "credibility_score": 3,
    "credibility_reason": "Management overstated revenue by 40% vs audited figures.",
})

EMPTY_REASON_LOW_SCORE = json.dumps({
    "overview": "Difficult year.",
    "strengths": [],
    "risks": [],
    "red_flags": [],
    "credibility_score": 2,
    "credibility_reason": "",
})


def _make_response(text):
    r = MagicMock()
    r.text = text
    return r


@patch("backend.modules.consolidator.vertexai.init")
@patch("backend.modules.consolidator.GenerativeModel")
def test_json_parse_retry_on_malformed_first_response(mock_model_cls, mock_init):
    """Should retry once when first response is not valid JSON. Requirements: 4.3"""
    mock_model = MagicMock()
    mock_model_cls.return_value = mock_model
    mock_model.generate_content.side_effect = [
        _make_response("Here is the analysis: not json"),
        _make_response(VALID_RESPONSE),
    ]

    result = consolidate(SUMMARIES, "Acme", "2023", project="test-project")

    assert result["credibility_score"] == 7
    assert mock_model.generate_content.call_count == 2


@patch("backend.modules.consolidator.vertexai.init")
@patch("backend.modules.consolidator.GenerativeModel")
def test_credibility_reason_non_empty_when_score_below_5(mock_model_cls, mock_init):
    """credibility_reason must be non-empty when score < 5. Requirements: 4.5"""
    mock_model = MagicMock()
    mock_model_cls.return_value = mock_model
    mock_model.generate_content.return_value = _make_response(LOW_SCORE_RESPONSE)

    result = consolidate(SUMMARIES, "Acme", "2023", project="test-project")

    assert result["credibility_score"] == 3
    assert result["credibility_reason"] != ""


@patch("backend.modules.consolidator.vertexai.init")
@patch("backend.modules.consolidator.GenerativeModel")
def test_credibility_reason_fallback_when_score_below_5_and_reason_empty(mock_model_cls, mock_init):
    """Should provide fallback reason when score < 5 and reason is empty. Requirements: 4.5"""
    mock_model = MagicMock()
    mock_model_cls.return_value = mock_model
    mock_model.generate_content.return_value = _make_response(EMPTY_REASON_LOW_SCORE)

    result = consolidate(SUMMARIES, "Acme", "2023", project="test-project")

    assert result["credibility_score"] == 2
    assert result["credibility_reason"] != ""
