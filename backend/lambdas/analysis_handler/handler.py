import json
import os

import boto3
from botocore.exceptions import ClientError

from backend.modules.chunker import chunk_by_headings
from backend.modules.consolidator import consolidate
from backend.modules.pdf_extractor import ExtractionError, extract_text
from backend.modules.section_summarizer import summarize_section

S3_BUCKET = os.environ.get("S3_BUCKET", "annual-reports")
ANALYSES_TABLE = os.environ.get("ANALYSES_TABLE", "analyses")
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")


def response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def lambda_handler(event: dict, context) -> dict:
    try:
        body = json.loads(event.get("body") or "{}")
    except (json.JSONDecodeError, ValueError):
        return response(400, {"error": "Invalid JSON body"})

    s3_key = body.get("s3_key")
    company_name = body.get("company_name")
    year = body.get("year")

    if not s3_key or not company_name or not year:
        return response(400, {"error": "Missing required fields: s3_key, company_name, year"})

    ddb = boto3.resource("dynamodb")
    analyses_table = ddb.Table(ANALYSES_TABLE)

    # Check cache
    try:
        cache_result = analyses_table.get_item(Key={"company_name": company_name, "year": year})
        cached = cache_result.get("Item")
        if cached:
            return response(200, cached)
    except ClientError as exc:
        print(f"WARNING: DynamoDB cache check failed: {exc}")

    # Download PDF from S3
    s3 = boto3.client("s3")
    try:
        s3_response = s3.get_object(Bucket=S3_BUCKET, Key=s3_key)
        pdf_bytes = s3_response["Body"].read()
    except ClientError as exc:
        error_code = exc.response["Error"]["Code"]
        if error_code in ("NoSuchKey", "404"):
            return response(404, {"error": "Report not found in storage"})
        return response(500, {"error": f"Failed to retrieve PDF from S3: {exc}"})

    # Extract text
    try:
        text = extract_text(pdf_bytes)
    except ExtractionError:
        return response(422, {"error": "Could not extract text from PDF"})

    # Chunk and summarize
    chunks = chunk_by_headings(text)
    bedrock = boto3.client("bedrock-runtime", region_name=BEDROCK_REGION)
    summaries = [summarize_section(chunk, bedrock) for chunk in chunks]

    # Consolidate
    analysis = consolidate(summaries, company_name, year, bedrock)

    # Persist to DynamoDB (best-effort)
    try:
        analyses_table.put_item(Item=analysis)
    except ClientError as exc:
        print(f"WARNING: Failed to write analysis to DynamoDB: {exc}")

    return response(200, analysis)
