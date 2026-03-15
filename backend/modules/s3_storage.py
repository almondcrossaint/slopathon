"""
S3 storage helpers for uploaded PDF reports.

upload_report_to_s3(file_bytes, filename)  -> s3_key (str)
download_report_from_s3(s3_key)            -> bytes

Both functions raise S3Error on failure so callers can fall back to local storage.
Bucket name is read from the S3_BUCKET_NAME environment variable.
"""

import logging
import os

import boto3
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)

S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "")


class S3Error(Exception):
    """Raised when an S3 operation fails."""


def _get_bucket() -> str:
    """Return the configured bucket name, raising S3Error if unset."""
    bucket = S3_BUCKET_NAME
    if not bucket:
        raise S3Error("S3_BUCKET_NAME environment variable is not set.")
    return bucket


def upload_report_to_s3(file_bytes: bytes, filename: str) -> str:
    """
    Upload a PDF to S3 and return the object key.

    Args:
        file_bytes: Raw PDF content.
        filename:   Original filename (used to build the S3 key).

    Returns:
        S3 object key, e.g. "reports/abc123_report.pdf"

    Raises:
        S3Error: If the upload fails for any reason.
    """
    bucket = _get_bucket()
    # Sanitise filename and build a unique key
    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in filename)
    import uuid
    s3_key = f"reports/{uuid.uuid4()}_{safe_name}"

    logger.info("Uploading report to S3: bucket=%s, key=%s", bucket, s3_key)
    try:
        client = boto3.client("s3")
        client.put_object(
            Bucket=bucket,
            Key=s3_key,
            Body=file_bytes,
            ContentType="application/pdf",
        )
    except (BotoCoreError, ClientError) as exc:
        raise S3Error(f"S3 upload failed: {exc}") from exc

    logger.info("S3 upload complete: key=%s", s3_key)
    return s3_key


def download_report_from_s3(s3_key: str) -> bytes:
    """
    Download a PDF from S3 and return its raw bytes.

    Args:
        s3_key: The S3 object key returned by upload_report_to_s3.

    Returns:
        Raw PDF bytes.

    Raises:
        S3Error: If the download fails for any reason.
    """
    bucket = _get_bucket()

    logger.info("Downloading report from S3: bucket=%s, key=%s", bucket, s3_key)
    try:
        client = boto3.client("s3")
        response = client.get_object(Bucket=bucket, Key=s3_key)
        pdf_bytes = response["Body"].read()
    except (BotoCoreError, ClientError) as exc:
        raise S3Error(f"S3 download failed: {exc}") from exc

    logger.info("S3 download complete: %d bytes", len(pdf_bytes))
    return pdf_bytes
