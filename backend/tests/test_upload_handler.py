"""Unit tests for upload_handler Lambda.

Requirements: 1.1, 1.3, 1.4, 1.5
"""
import json
import uuid
from unittest.mock import MagicMock, patch

import botocore.exceptions
import pytest

from backend.lambdas.upload_handler.handler import lambda_handler

VALID_PDF = b"%PDF-1.4 fake pdf content"


def build_multipart_event(file_bytes, company_name, year, content_type="application/pdf"):
    boundary = uuid.uuid4().hex
    body = b""
    # file field
    body += f"--{boundary}\r\n".encode()
    body += f'Content-Disposition: form-data; name="file"; filename="report.pdf"\r\n'.encode()
    body += f"Content-Type: {content_type}\r\n\r\n".encode()
    body += file_bytes + b"\r\n"
    # company_name field
    body += f"--{boundary}\r\n".encode()
    body += b'Content-Disposition: form-data; name="company_name"\r\n\r\n'
    body += company_name.encode() + b"\r\n"
    # year field
    body += f"--{boundary}\r\n".encode()
    body += b'Content-Disposition: form-data; name="year"\r\n\r\n'
    body += year.encode() + b"\r\n"
    body += f"--{boundary}--\r\n".encode()

    return {
        "body": body,
        "isBase64Encoded": False,
        "headers": {"content-type": f"multipart/form-data; boundary={boundary}"},
    }


def build_multipart_event_no_file(company_name, year):
    """Build a multipart event that omits the file field."""
    boundary = uuid.uuid4().hex
    body = b""
    body += f"--{boundary}\r\n".encode()
    body += b'Content-Disposition: form-data; name="company_name"\r\n\r\n'
    body += company_name.encode() + b"\r\n"
    body += f"--{boundary}\r\n".encode()
    body += b'Content-Disposition: form-data; name="year"\r\n\r\n'
    body += year.encode() + b"\r\n"
    body += f"--{boundary}--\r\n".encode()

    return {
        "body": body,
        "isBase64Encoded": False,
        "headers": {"content-type": f"multipart/form-data; boundary={boundary}"},
    }


def build_multipart_event_no_company(file_bytes, year):
    """Build a multipart event that omits the company_name field."""
    boundary = uuid.uuid4().hex
    body = b""
    body += f"--{boundary}\r\n".encode()
    body += f'Content-Disposition: form-data; name="file"; filename="report.pdf"\r\n'.encode()
    body += b"Content-Type: application/pdf\r\n\r\n"
    body += file_bytes + b"\r\n"
    body += f"--{boundary}\r\n".encode()
    body += b'Content-Disposition: form-data; name="year"\r\n\r\n'
    body += year.encode() + b"\r\n"
    body += f"--{boundary}--\r\n".encode()

    return {
        "body": body,
        "isBase64Encoded": False,
        "headers": {"content-type": f"multipart/form-data; boundary={boundary}"},
    }


# ---------------------------------------------------------------------------
# Test 1: 400 on non-PDF file bytes
# ---------------------------------------------------------------------------

def test_400_on_non_pdf_file():
    """File bytes that don't start with %PDF should return 400. Requirements: 1.3"""
    event = build_multipart_event(b"not a pdf", "Acme", "2023")
    result = lambda_handler(event, None)
    assert result["statusCode"] == 400
    body = json.loads(result["body"])
    assert "error" in body


# ---------------------------------------------------------------------------
# Test 2: 400 on missing file field
# ---------------------------------------------------------------------------

def test_400_on_missing_file_field():
    """Event with no file field should return 400. Requirements: 1.1"""
    event = build_multipart_event_no_file("Acme", "2023")
    result = lambda_handler(event, None)
    assert result["statusCode"] == 400
    body = json.loads(result["body"])
    assert "error" in body


# ---------------------------------------------------------------------------
# Test 3: 400 on missing company_name
# ---------------------------------------------------------------------------

def test_400_on_missing_company_name():
    """Event without company_name should return 400. Requirements: 1.1"""
    event = build_multipart_event_no_company(VALID_PDF, "2023")
    result = lambda_handler(event, None)
    assert result["statusCode"] == 400
    body = json.loads(result["body"])
    assert "error" in body


# ---------------------------------------------------------------------------
# Test 4: 500 on S3 failure
# ---------------------------------------------------------------------------

@patch("backend.lambdas.upload_handler.handler.boto3.client")
def test_500_on_s3_failure(mock_boto_client):
    """S3 put_object failure should return 500. Requirements: 1.5"""
    mock_s3 = MagicMock()
    mock_boto_client.return_value = mock_s3
    mock_s3.put_object.side_effect = botocore.exceptions.ClientError(
        {"Error": {"Code": "InternalError", "Message": "S3 is down"}},
        "PutObject",
    )

    event = build_multipart_event(VALID_PDF, "Acme", "2023")
    result = lambda_handler(event, None)

    assert result["statusCode"] == 500
    body = json.loads(result["body"])
    assert "error" in body


# ---------------------------------------------------------------------------
# Test 5: Successful upload returns correct s3_key
# ---------------------------------------------------------------------------

@patch("backend.lambdas.upload_handler.handler.boto3.resource")
@patch("backend.lambdas.upload_handler.handler.boto3.client")
def test_successful_upload_returns_s3_key(mock_boto_client, mock_boto_resource):
    """Valid PDF upload should return 200 with the correct s3_key. Requirements: 1.4"""
    # Mock S3 client
    mock_s3 = MagicMock()
    mock_boto_client.return_value = mock_s3
    mock_s3.put_object.return_value = {}

    # Mock DynamoDB resource
    mock_ddb = MagicMock()
    mock_boto_resource.return_value = mock_ddb
    mock_table = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_table.put_item.return_value = {}

    event = build_multipart_event(VALID_PDF, "Acme", "2023")
    result = lambda_handler(event, None)

    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert body["s3_key"] == "reports/Acme_2023.pdf"
