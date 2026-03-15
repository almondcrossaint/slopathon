import json
import os

import boto3
from botocore.exceptions import ClientError

ANALYSES_TABLE = os.environ.get("ANALYSES_TABLE", "analyses")


def response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def lambda_handler(event: dict, context) -> dict:
    path_params = event.get("pathParameters") or {}
    company = path_params.get("company")
    year = path_params.get("year")

    if not company or not year:
        return response(400, {"error": "Missing path parameters: company and year are required"})

    ddb = boto3.resource("dynamodb")
    table = ddb.Table(ANALYSES_TABLE)

    try:
        result = table.get_item(Key={"company_name": company, "year": year})
    except ClientError as exc:
        return response(500, {"error": f"DynamoDB error: {exc}"})

    item = result.get("Item")
    if item is None:
        return response(404, {"error": "Analysis not found"})

    return response(200, item)
