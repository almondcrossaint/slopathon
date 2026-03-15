"""Unit tests for upload_handler Cloud Function (GCS + Firestore).

Requirements: 1.1, 1.3, 1.4, 1.5
"""
import json
from unittest.mock import MagicMock, patch

import pytest

from backend.functions.upload_handler.main import upload_handler

VALID_PDF = b"%PDF-1.4 fake pdf content"


def _make_request(file_bytes=None, company_name="Acme", year="2023",
                  omit_file=False, omit_company=False):
    req = MagicMock()
    req.files = {}
    req.form = {}
    if not omit_file and file_bytes is not None:
        mock_file = MagicMock()
        mock_file.read.return_value = file_bytes
        req.files["file"] = mock_file
    if not omit_company:
        req.form["company_name"] = company_name
    req.form["year"] = year
    return req


def _body(result):
    return json.loads(result.data)


def test_400_on_non_pdf_file():
    """File bytes that don't start with %PDF should return 400. Requirements: 1.3"""
    result = upload_handler(_make_request(file_bytes=b"not a pdf"))
    assert result.status_code == 400
    assert "error" in _body(result)


def test_400_on_missing_file_field():
    """Event with no file field should return 400. Requirements: 1.1"""
    result = upload_handler(_make_request(omit_file=True))
    assert result.status_code == 400
    assert "error" in _body(result)


def test_400_on_missing_company_name():
    """Event without company_name should return 400. Requirements: 1.1"""
    result = upload_handler(_make_request(file_bytes=VALID_PDF, omit_company=True))
    assert result.status_code == 400
    assert "error" in _body(result)


@patch("backend.functions.upload_handler.main.storage.Client")
def test_500_on_gcs_failure(mock_storage_cls):
    """GCS upload failure should return 500. Requirements: 1.5"""
    mock_client = MagicMock()
    mock_storage_cls.return_value = mock_client
    mock_client.bucket.return_value.blob.return_value.upload_from_string.side_effect = Exception("GCS is down")

    result = upload_handler(_make_request(file_bytes=VALID_PDF))
    assert result.status_code == 500
    assert "error" in _body(result)


@patch("backend.functions.upload_handler.main.firestore.Client")
@patch("backend.functions.upload_handler.main.storage.Client")
def test_successful_upload_returns_gcs_key(mock_storage_cls, mock_firestore_cls):
    """Valid PDF upload should return 200 with the correct gcs_key. Requirements: 1.4"""
    mock_storage_cls.return_value = MagicMock()
    mock_firestore_cls.return_value = MagicMock()

    result = upload_handler(_make_request(file_bytes=VALID_PDF))
    assert result.status_code == 200
    assert _body(result)["gcs_key"] == "reports/Acme_2023.pdf"
