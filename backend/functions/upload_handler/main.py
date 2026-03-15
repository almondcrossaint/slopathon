import json
import os
from datetime import datetime, timezone

import functions_framework
from google.cloud import firestore, storage

GCS_BUCKET = os.environ.get("GCS_BUCKET", "annual-reports")
PROJECT_ID = os.environ.get("GCP_PROJECT", "")

MAX_SIZE = 52428800  # 50 MB


def _response(status_code: int, body: dict):
    from flask import Response
    return Response(
        response=json.dumps(body),
        status=status_code,
        mimetype="application/json",
    )


def parse_multipart(request) -> dict:
    """Parse multipart/form-data from a Flask request object."""
    fields = {}
    file_obj = request.files.get("file")
    if file_obj:
        fields["file"] = file_obj.read()
    for key in ("company_name", "year"):
        val = request.form.get(key)
        if val is not None:
            fields[key] = val
    return fields


@functions_framework.http
def upload_handler(request):
    try:
        fields = parse_multipart(request)
    except Exception as exc:
        return _response(400, {"error": f"Failed to parse request: {exc}"})

    file_bytes = fields.get("file")
    company_name = fields.get("company_name")
    year = fields.get("year")

    if file_bytes is None:
        return _response(400, {"error": "Missing required field: file"})
    if not company_name:
        return _response(400, {"error": "Missing required field: company_name"})
    if not year:
        return _response(400, {"error": "Missing required field: year"})

    if not file_bytes.startswith(b"%PDF"):
        return _response(400, {"error": "Uploaded file is not a valid PDF"})

    if len(file_bytes) > MAX_SIZE:
        return _response(400, {"error": "File exceeds the 50 MB size limit"})

    gcs_key = f"reports/{company_name}_{year}.pdf"

    # Upload to GCS
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(gcs_key)
        blob.upload_from_string(file_bytes, content_type="application/pdf")
    except Exception as exc:
        return _response(500, {"error": f"Failed to upload file to GCS: {exc}"})

    # Write metadata to Firestore
    uploaded_at = datetime.now(timezone.utc).isoformat()
    try:
        db = firestore.Client()
        db.collection("reports").document(f"{company_name}_{year}").set({
            "company_name": company_name,
            "year": year,
            "gcs_key": gcs_key,
            "uploaded_at": uploaded_at,
        })
    except Exception as exc:
        print(f"WARNING: Failed to write metadata to Firestore: {exc}")

    return _response(200, {"gcs_key": gcs_key})
