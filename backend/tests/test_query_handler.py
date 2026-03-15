"""Unit tests for query_handler Cloud Function (Firestore).

Requirements: 6.2, 6.3
"""
import json
from unittest.mock import MagicMock, patch

import pytest

from backend.functions.query_handler.main import query_handler

SAMPLE_ANALYSIS = {
    "company_name": "Acme",
    "year": "2023",
    "overview": "Strong year overall.",
    "strengths": ["Revenue growth"],
    "risks": ["Supply chain issues"],
    "red_flags": [],
    "credibility_score": 8,
    "credibility_reason": "Narrative aligns with financials.",
    "created_at": "2024-01-01T00:00:00+00:00",
}


def _make_request(company="Acme", year="2023"):
    req = MagicMock()
    req.path = f"/analysis/{company}/{year}"
    return req


def _body(result):
    return json.loads(result.data)


@patch("backend.functions.query_handler.main.firestore.Client")
def test_200_returns_analysis_when_found(mock_firestore_cls):
    """Should return 200 with the Analysis JSON when the document exists. Requirements: 6.2"""
    mock_db = MagicMock()
    mock_firestore_cls.return_value = mock_db
    mock_doc = MagicMock()
    mock_doc.exists = True
    mock_doc.to_dict.return_value = SAMPLE_ANALYSIS
    mock_db.collection.return_value.document.return_value.get.return_value = mock_doc

    result = query_handler(_make_request())
    assert result.status_code == 200
    body = _body(result)
    assert body["company_name"] == "Acme"
    assert body["credibility_score"] == 8


@patch("backend.functions.query_handler.main.firestore.Client")
def test_404_when_analysis_not_found(mock_firestore_cls):
    """Should return 404 when no analysis exists for the given company/year. Requirements: 6.3"""
    mock_db = MagicMock()
    mock_firestore_cls.return_value = mock_db
    mock_doc = MagicMock()
    mock_doc.exists = False
    mock_db.collection.return_value.document.return_value.get.return_value = mock_doc

    result = query_handler(_make_request(company="Unknown", year="1999"))
    assert result.status_code == 404
    assert "error" in _body(result)
