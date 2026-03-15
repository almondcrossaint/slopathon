"""Unit tests for query_handler Lambda.

Requirements: 6.2, 6.3
"""
import json
from unittest.mock import MagicMock, patch

import pytest

from backend.lambdas.query_handler.handler import lambda_handler

SAMPLE_ANALYSIS = {
    "company_name": "Acme",
    "year": "2023",
    "overview": "Strong year overall.",
    "strengths": ["Revenue growth", "Market expansion"],
    "risks": ["Supply chain issues"],
    "red_flags": [],
    "credibility_score": 8,
    "credibility_reason": "Narrative aligns with financials.",
    "created_at": "2024-01-01T00:00:00+00:00",
}


def make_event(company="Acme", year="2023"):
    return {"pathParameters": {"company": company, "year": year}}


# ---------------------------------------------------------------------------
# Test 1: 200 with correct Analysis JSON when item exists
# ---------------------------------------------------------------------------

@patch("backend.lambdas.query_handler.handler.boto3.resource")
def test_200_returns_analysis_when_found(mock_boto_resource):
    """Should return 200 with the Analysis JSON when the item exists. Requirements: 6.2"""
    mock_ddb = MagicMock()
    mock_boto_resource.return_value = mock_ddb
    mock_table = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_table.get_item.return_value = {"Item": SAMPLE_ANALYSIS}

    result = lambda_handler(make_event(), None)

    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert body["company_name"] == "Acme"
    assert body["year"] == "2023"
    assert body["credibility_score"] == 8


# ---------------------------------------------------------------------------
# Test 2: 404 when item does not exist
# ---------------------------------------------------------------------------

@patch("backend.lambdas.query_handler.handler.boto3.resource")
def test_404_when_analysis_not_found(mock_boto_resource):
    """Should return 404 when no analysis exists for the given company/year. Requirements: 6.3"""
    mock_ddb = MagicMock()
    mock_boto_resource.return_value = mock_ddb
    mock_table = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_table.get_item.return_value = {}  # No "Item" key

    result = lambda_handler(make_event(company="Unknown", year="1999"), None)

    assert result["statusCode"] == 404
    body = json.loads(result["body"])
    assert "error" in body
