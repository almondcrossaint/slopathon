import base64
import email
import json
import os
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

S3_BUCKET = os.environ.get("S3_BUCKET", "annual-reports")
REPORTS_TABLE = os.environ.get("REPORTS_TABLE", "reports")

MAX_SIZE = 52428800  # 50 MB


def response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def parse_multipart(event: dict) -> dict:
    """Parse multipart/form-data from an API Gateway event.

    Returns a dict mapping field names to their raw bytes payload.
    """
    body = event.get("body", "")
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body)
    else:
        if isinstance(body, str):
            body = body.encode()

    headers = event.get("headers") or {}
    content_type = headers.get("content-type") or headers.get("Content-Type", "")

    msg = email.message_from_bytes(
        b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + body
    )

    fields = {}
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        name = part.get_param("name", header="content-disposition")
        if name:
            fields[name] = part.get_payload(decode=True)

    return fields


def lambda_handler(event: dict, context) -> dict:
    # Parse multipart body
    try:
        fields = parse_multipart(event)
    except Exception as exc:
        return response(400, {"error": f"Failed to parse multipart body: {exc}"})

    # Validate required fields
    file_bytes = fields.get("file")
    company_name = fields.get("company_name")
    year = fields.get("year")

    if file_bytes is None:
        return response(400, {"error": "Missing required field: file"})
    if not company_name:
        return response(400, {"error": "Missing required field: company_name"})
    if not year:
        return response(400, {"error": "Missing required field: year"})

    # Decode text fields if they came back as bytes
    if isinstance(company_name, bytes):
        company_name = company_name.decode()
    if isinstance(year, bytes):
        year = year.decode()

    # Validate PDF magic bytes
    if not file_bytes.startswith(b"%PDF"):
        return response(400, {"error": "Uploaded file is not a valid PDF"})

    # Validate size
    if len(file_bytes) > MAX_SIZE:
        return response(400, {"error": "File exceeds the 50 MB size limit"})

    s3_key = f"reports/{company_name}_{year}.pdf"

    # Upload to S3
    s3 = boto3.client("s3")
    try:
        s3.put_object(
            Bucket=S3_BUCKET,
            Key=s3_key,
            Body=file_bytes,
            ContentType="application/pdf",
        )
    except ClientError as exc:
        return response(500, {"error": f"Failed to upload file to S3: {exc}"})

    # Write metadata to DynamoDB
    uploaded_at = datetime.now(timezone.utc).isoformat()
    ddb = boto3.resource("dynamodb")
    table = ddb.Table(REPORTS_TABLE)
    try:
        table.put_item(
            Item={
                "company_name": company_name,
                "year": year,
                "s3_key": s3_key,
                "uploaded_at": uploaded_at,
            }
        )
    except ClientError as exc:
        # DynamoDB write failure is logged but we still return success
        # since the file was already uploaded to S3
        print(f"WARNING: Failed to write metadata to DynamoDB: {exc}")

    return response(200, {"s3_key": s3_key})
