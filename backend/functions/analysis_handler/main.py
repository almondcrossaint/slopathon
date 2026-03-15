import json
import os

import functions_framework
from google.cloud import firestore, storage

from backend.modules.chunker import chunk_by_headings
from backend.modules.consolidator import consolidate
from backend.modules.pdf_extractor import ExtractionError, extract_text
from backend.modules.section_summarizer import summarize_section

GCS_BUCKET = os.environ.get("GCS_BUCKET", "annual-reports")
GCP_PROJECT = os.environ.get("GCP_PROJECT", "")
GCP_LOCATION = os.environ.get("GCP_LOCATION", "us-central1")


def _response(status_code: int, body: dict):
    from flask import Response
    return Response(
        response=json.dumps(body),
        status=status_code,
        mimetype="application/json",
    )


@functions_framework.http
def analysis_handler(request):
    try:
        body = request.get_json(force=True) or {}
    except Exception:
        return _response(400, {"error": "Invalid JSON body"})

    gcs_key = body.get("gcs_key")
    company_name = body.get("company_name")
    year = body.get("year")

    if not gcs_key or not company_name or not year:
        return _response(400, {"error": "Missing required fields: gcs_key, company_name, year"})

    db = firestore.Client()
    doc_ref = db.collection("analyses").document(f"{company_name}_{year}")

    # Check cache
    cached_doc = None
    try:
        cached_doc = doc_ref.get()
    except Exception as exc:
        print(f"WARNING: Firestore cache check failed: {exc}")

    if cached_doc is not None and cached_doc.exists:
        return _response(200, cached_doc.to_dict())

    # Download PDF from GCS
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(GCS_BUCKET)
        blob = bucket.blob(gcs_key)
        if not blob.exists(storage_client):
            return _response(404, {"error": "Report not found in storage"})
        pdf_bytes = blob.download_as_bytes()
    except Exception as exc:
        return _response(500, {"error": f"Failed to retrieve PDF from GCS: {exc}"})

    # Extract text
    try:
        text = extract_text(pdf_bytes)
    except ExtractionError:
        return _response(422, {"error": "Could not extract text from PDF"})

    # Chunk, summarize, consolidate
    chunks = chunk_by_headings(text)
    summaries = [summarize_section(chunk, GCP_PROJECT, GCP_LOCATION) for chunk in chunks]
    analysis = consolidate(summaries, company_name, year, GCP_PROJECT, GCP_LOCATION)

    # Persist to Firestore (best-effort)
    try:
        doc_ref.set(analysis)
    except Exception as exc:
        print(f"WARNING: Failed to write analysis to Firestore: {exc}")

    return _response(200, analysis)
