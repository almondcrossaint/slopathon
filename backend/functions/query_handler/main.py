import json
import os

import functions_framework
from google.cloud import firestore


def _response(status_code: int, body: dict):
    from flask import Response
    return Response(
        response=json.dumps(body),
        status=status_code,
        mimetype="application/json",
    )


@functions_framework.http
def query_handler(request):
    # Extract path params: /analysis/<company>/<year>
    path = request.path.rstrip("/")
    parts = path.split("/")
    try:
        idx = parts.index("analysis")
        company = parts[idx + 1]
        year = parts[idx + 2]
    except (ValueError, IndexError):
        return _response(400, {"error": "Missing path parameters: company and year"})

    db = firestore.Client()
    doc = db.collection("analyses").document(f"{company}_{year}").get()

    if not doc.exists:
        return _response(404, {"error": "Analysis not found"})

    return _response(200, doc.to_dict())
