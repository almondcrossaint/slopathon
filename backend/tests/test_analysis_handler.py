"""Unit tests for analysis_handler Lambda.

Requirements: 5.2, 5.3, 7.1, 7.2, 7.3
"""
import json
from io import BytesIO
from unittest.mock import MagicMock, patch

import botocore.exceptions
import pytest

from backend.lambdas.analysis_handler.handler import lambda_handler

SAMPLE_ANALYSIS = {
    "company_name": "Acme",
    "year": "2023",
    "overview": "Strong year.",
    "strengths": ["Revenue growth"],
    "risks": ["Supply chain"],
    "red_flags": [],
    "credibility_score": 8,
    "credibility_reason": "Narrative aligns with financials.",
    "created_at": "2024-01-01T00:00:00+00:00",
}

VALID_EVENT = {
    "body": json.dumps({"s3_key": "reports/Acme_2023.pdf", "company_name": "Acme", "year": "2023"})
}


def _client_error(code="InternalError"):
    return botocore.exceptions.ClientError(
        {"Error": {"Code": code, "Message": "error"}}, "Operation"
    )


# ---------------------------------------------------------------------------
# Test 1: Cache hit returns stored Analysis without calling S3 or Bedrock
# ---------------------------------------------------------------------------

@patch("backend.lambdas.analysis_handler.handler.boto3.client")
@patch("backend.lambdas.analysis_handler.handler.boto3.resource")
def test_cache_hit_skips_pipeline(mock_resource, mock_client):
    """Cache hit should return 200 without touching S3 or Bedrock. Requirements: 5.2"""
    mock_ddb = MagicMock()
    mock_resource.return_value = mock_ddb
    mock_table = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_table.get_item.return_value = {"Item": SAMPLE_ANALYSIS}

    result = lambda_handler(VALID_EVENT, None)

    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert body["company_name"] == "Acme"
    # S3 and Bedrock clients should never be called
    mock_client.assert_not_called()


# ---------------------------------------------------------------------------
# Test 2: 404 when s3_key does not exist
# ---------------------------------------------------------------------------

@patch("backend.lambdas.analysis_handler.handler.boto3.client")
@patch("backend.lambdas.analysis_handler.handler.boto3.resource")
def test_404_when_s3_key_missing(mock_resource, mock_client):
    """Should return 404 when the S3 object does not exist. Requirements: 5.3"""
    mock_ddb = MagicMock()
    mock_resource.return_value = mock_ddb
    mock_table = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_table.get_item.return_value = {}  # no cache

    mock_s3 = MagicMock()
    mock_client.return_value = mock_s3
    mock_s3.get_object.side_effect = _client_error("NoSuchKey")

    result = lambda_handler(VALID_EVENT, None)

    assert result["statusCode"] == 404
    body = json.loads(result["body"])
    assert "error" in body


# ---------------------------------------------------------------------------
# Test 3: 422 when PDF text extraction fails
# ---------------------------------------------------------------------------

@patch("backend.lambdas.analysis_handler.handler.extract_text")
@patch("backend.lambdas.analysis_handler.handler.boto3.client")
@patch("backend.lambdas.analysis_handler.handler.boto3.resource")
def test_422_on_extraction_failure(mock_resource, mock_client, mock_extract):
    """Should return 422 when ExtractionError is raised. Requirements: 7.2"""
    from backend.modules.pdf_extractor import ExtractionError

    mock_ddb = MagicMock()
    mock_resource.return_value = mock_ddb
    mock_table = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_table.get_item.return_value = {}

    mock_s3 = MagicMock()
    mock_client.return_value = mock_s3
    mock_s3.get_object.return_value = {"Body": BytesIO(b"%PDF fake")}

    mock_extract.side_effect = ExtractionError("no text")

    result = lambda_handler(VALID_EVENT, None)

    assert result["statusCode"] == 422
    body = json.loads(result["body"])
    assert "error" in body


# ---------------------------------------------------------------------------
# Test 4: Full pipeline success path
# ---------------------------------------------------------------------------

@patch("backend.lambdas.analysis_handler.handler.consolidate")
@patch("backend.lambdas.analysis_handler.handler.summarize_section")
@patch("backend.lambdas.analysis_handler.handler.chunk_by_headings")
@patch("backend.lambdas.analysis_handler.handler.extract_text")
@patch("backend.lambdas.analysis_handler.handler.boto3.client")
@patch("backend.lambdas.analysis_handler.handler.boto3.resource")
def test_full_pipeline_success(mock_resource, mock_client, mock_extract,
                                mock_chunk, mock_summarize, mock_consolidate):
    """Full pipeline should return 200 with Analysis JSON. Requirements: 7.1"""
    mock_ddb = MagicMock()
    mock_resource.return_value = mock_ddb
    mock_table = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_table.get_item.return_value = {}
    mock_table.put_item.return_value = {}

    mock_s3 = MagicMock()
    mock_client.return_value = mock_s3
    mock_s3.get_object.return_value = {"Body": BytesIO(b"%PDF fake")}

    mock_extract.return_value = "Some extracted text"
    mock_chunk.return_value = [{"heading": "Full Report", "content": "Some extracted text"}]
    mock_summarize.return_value = {"heading": "Full Report", "summary": "Summary text"}
    mock_consolidate.return_value = SAMPLE_ANALYSIS

    result = lambda_handler(VALID_EVENT, None)

    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert body["credibility_score"] == 8
    mock_table.put_item.assert_called_once()


# ---------------------------------------------------------------------------
# Test 5: DynamoDB write failure still returns Analysis
# ---------------------------------------------------------------------------

@patch("backend.lambdas.analysis_handler.handler.consolidate")
@patch("backend.lambdas.analysis_handler.handler.summarize_section")
@patch("backend.lambdas.analysis_handler.handler.chunk_by_headings")
@patch("backend.lambdas.analysis_handler.handler.extract_text")
@patch("backend.lambdas.analysis_handler.handler.boto3.client")
@patch("backend.lambdas.analysis_handler.handler.boto3.resource")
def test_ddb_write_failure_still_returns_analysis(mock_resource, mock_client, mock_extract,
                                                   mock_chunk, mock_summarize, mock_consolidate):
    """DynamoDB write failure should not prevent returning the Analysis. Requirements: 7.3"""
    mock_ddb = MagicMock()
    mock_resource.return_value = mock_ddb
    mock_table = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_table.get_item.return_value = {}
    mock_table.put_item.side_effect = _client_error("ProvisionedThroughputExceededException")

    mock_s3 = MagicMock()
    mock_client.return_value = mock_s3
    mock_s3.get_object.return_value = {"Body": BytesIO(b"%PDF fake")}

    mock_extract.return_value = "Some text"
    mock_chunk.return_value = [{"heading": "Full Report", "content": "Some text"}]
    mock_summarize.return_value = {"heading": "Full Report", "summary": "Summary"}
    mock_consolidate.return_value = SAMPLE_ANALYSIS

    result = lambda_handler(VALID_EVENT, None)

    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert body["company_name"] == "Acme"
