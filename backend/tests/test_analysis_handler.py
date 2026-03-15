"""Unit tests for analysis_handler Cloud Function (GCS + Firestore + Vertex AI).

Requirements: 5.2, 5.3, 7.1, 7.2, 7.3
"""
import json
from unittest.mock import MagicMock, patch

import pytest

from backend.functions.analysis_handler.main import analysis_handler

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


def _make_request(body=None):
    req = MagicMock()
    req.get_json.return_value = body or {
        "gcs_key": "reports/Acme_2023.pdf",
        "company_name": "Acme",
        "year": "2023",
    }
    return req


def _body(result):
    return json.loads(result.data)


def _mock_firestore(exists=False, data=None):
    mock_db = MagicMock()
    mock_doc = MagicMock()
    mock_doc.exists = exists
    if data:
        mock_doc.to_dict.return_value = data
    mock_db.collection.return_value.document.return_value.get.return_value = mock_doc
    return mock_db


def _mock_storage(blob_exists=True, pdf_bytes=b"%PDF fake"):
    mock_client = MagicMock()
    mock_blob = MagicMock()
    mock_client.bucket.return_value.blob.return_value = mock_blob
    mock_blob.exists.return_value = blob_exists
    mock_blob.download_as_bytes.return_value = pdf_bytes
    return mock_client


# ---------------------------------------------------------------------------
# Test 1: Cache hit returns stored Analysis without calling GCS or Vertex AI
# ---------------------------------------------------------------------------

@patch("backend.functions.analysis_handler.main.storage.Client")
@patch("backend.functions.analysis_handler.main.firestore.Client")
def test_cache_hit_skips_pipeline(mock_firestore_cls, mock_storage_cls):
    """Cache hit should return 200 without touching GCS or Vertex AI. Requirements: 5.2"""
    mock_firestore_cls.return_value = _mock_firestore(exists=True, data=SAMPLE_ANALYSIS)

    result = analysis_handler(_make_request())

    assert result.status_code == 200
    assert _body(result)["company_name"] == "Acme"
    mock_storage_cls.assert_not_called()


# ---------------------------------------------------------------------------
# Test 2: 404 when gcs_key does not exist
# ---------------------------------------------------------------------------

@patch("backend.functions.analysis_handler.main.storage.Client")
@patch("backend.functions.analysis_handler.main.firestore.Client")
def test_404_when_gcs_key_missing(mock_firestore_cls, mock_storage_cls):
    """Should return 404 when the GCS object does not exist. Requirements: 5.3"""
    mock_firestore_cls.return_value = _mock_firestore(exists=False)
    mock_storage_cls.return_value = _mock_storage(blob_exists=False)

    result = analysis_handler(_make_request())
    assert result.status_code == 404
    assert "error" in _body(result)


# ---------------------------------------------------------------------------
# Test 3: 422 when PDF text extraction fails
# ---------------------------------------------------------------------------

@patch("backend.functions.analysis_handler.main.extract_text")
@patch("backend.functions.analysis_handler.main.storage.Client")
@patch("backend.functions.analysis_handler.main.firestore.Client")
def test_422_on_extraction_failure(mock_firestore_cls, mock_storage_cls, mock_extract):
    """Should return 422 when ExtractionError is raised. Requirements: 7.2"""
    from backend.modules.pdf_extractor import ExtractionError
    mock_firestore_cls.return_value = _mock_firestore(exists=False)
    mock_storage_cls.return_value = _mock_storage(blob_exists=True)
    mock_extract.side_effect = ExtractionError("no text")

    result = analysis_handler(_make_request())
    assert result.status_code == 422
    assert "error" in _body(result)


# ---------------------------------------------------------------------------
# Test 4: Full pipeline success path
# ---------------------------------------------------------------------------

@patch("backend.functions.analysis_handler.main.consolidate")
@patch("backend.functions.analysis_handler.main.summarize_section")
@patch("backend.functions.analysis_handler.main.chunk_by_headings")
@patch("backend.functions.analysis_handler.main.extract_text")
@patch("backend.functions.analysis_handler.main.storage.Client")
@patch("backend.functions.analysis_handler.main.firestore.Client")
def test_full_pipeline_success(mock_firestore_cls, mock_storage_cls, mock_extract,
                                mock_chunk, mock_summarize, mock_consolidate):
    """Full pipeline should return 200 with Analysis JSON. Requirements: 7.1"""
    mock_db = _mock_firestore(exists=False)
    mock_firestore_cls.return_value = mock_db
    mock_storage_cls.return_value = _mock_storage(blob_exists=True)

    mock_extract.return_value = "Some extracted text"
    mock_chunk.return_value = [{"heading": "Full Report", "content": "Some extracted text"}]
    mock_summarize.return_value = {"heading": "Full Report", "summary": "Summary text"}
    mock_consolidate.return_value = SAMPLE_ANALYSIS

    result = analysis_handler(_make_request())
    assert result.status_code == 200
    assert _body(result)["credibility_score"] == 8
    mock_db.collection.return_value.document.return_value.set.assert_called_once()


# ---------------------------------------------------------------------------
# Test 5: Firestore write failure still returns Analysis
# ---------------------------------------------------------------------------

@patch("backend.functions.analysis_handler.main.consolidate")
@patch("backend.functions.analysis_handler.main.summarize_section")
@patch("backend.functions.analysis_handler.main.chunk_by_headings")
@patch("backend.functions.analysis_handler.main.extract_text")
@patch("backend.functions.analysis_handler.main.storage.Client")
@patch("backend.functions.analysis_handler.main.firestore.Client")
def test_firestore_write_failure_still_returns_analysis(mock_firestore_cls, mock_storage_cls,
                                                         mock_extract, mock_chunk,
                                                         mock_summarize, mock_consolidate):
    """Firestore write failure should not prevent returning the Analysis. Requirements: 7.3"""
    mock_db = _mock_firestore(exists=False)
    mock_db.collection.return_value.document.return_value.set.side_effect = Exception("Firestore down")
    mock_firestore_cls.return_value = mock_db
    mock_storage_cls.return_value = _mock_storage(blob_exists=True)

    mock_extract.return_value = "Some text"
    mock_chunk.return_value = [{"heading": "Full Report", "content": "Some text"}]
    mock_summarize.return_value = {"heading": "Full Report", "summary": "Summary"}
    mock_consolidate.return_value = SAMPLE_ANALYSIS

    result = analysis_handler(_make_request())
    assert result.status_code == 200
    assert _body(result)["company_name"] == "Acme"
