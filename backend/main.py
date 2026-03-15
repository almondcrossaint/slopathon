import logging
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.modules.analyzer import analyze_report_text, analyze_with_bedrock, extract_text_from_pdf
from backend.modules.s3_storage import S3Error, download_report_from_s3, upload_report_to_s3

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------
app = FastAPI(title="Annual Report Analyzer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Local fallback directory (used when S3 is unavailable)
UPLOAD_DIR = Path(tempfile.gettempdir()) / "annual_reports"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
USE_MOCK = os.environ.get("USE_MOCK_ANALYZER", "false").lower() == "true"

# Prefix that distinguishes S3 keys from local UUIDs
_S3_PREFIX = "s3:"


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------
class AnalyzeRequest(BaseModel):
    file_id: str


# ---------------------------------------------------------------------------
# Storage helpers
# ---------------------------------------------------------------------------

def _store_file(contents: bytes, filename: str) -> str:
    """
    Try S3 first; fall back to local temp storage.
    Returns a file_id that encodes which backend was used:
      - S3 key  → "s3:reports/<uuid>_<filename>"
      - Local   → plain UUID string
    """
    try:
        s3_key = upload_report_to_s3(contents, filename)
        return f"{_S3_PREFIX}{s3_key}"
    except S3Error as exc:
        logger.warning("S3 upload failed (%s); falling back to local storage", exc)

    local_id = str(uuid.uuid4())
    local_path = UPLOAD_DIR / f"{local_id}.pdf"
    local_path.write_bytes(contents)
    logger.info("File saved locally: path=%s", local_path)
    return local_id


def _load_file(file_id: str) -> bytes:
    """
    Retrieve PDF bytes using the file_id returned by _store_file.
    Handles both S3-backed and locally-stored files.
    """
    if file_id.startswith(_S3_PREFIX):
        s3_key = file_id[len(_S3_PREFIX):]
        try:
            return download_report_from_s3(s3_key)
        except S3Error as exc:
            logger.warning("S3 download failed (%s); checking local fallback", exc)
            # The file won't be local if it was originally stored in S3,
            # so re-raise as a 404-style error.
            raise FileNotFoundError(f"Could not retrieve file from S3: {exc}") from exc

    # Local storage path
    local_path = UPLOAD_DIR / f"{file_id}.pdf"
    if not local_path.exists():
        raise FileNotFoundError(f"No file found for file_id '{file_id}'.")
    return local_path.read_bytes()


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/upload-report")
async def upload_report(file: UploadFile = File(...)):
    """Accept a PDF upload, store it (S3 or local), and return a file_id."""
    logger.info("Upload request received: filename=%s, content_type=%s", file.filename, file.content_type)

    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    contents = await file.read()

    if not contents.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF.")
    if len(contents) > 52_428_800:
        raise HTTPException(status_code=400, detail="File exceeds the 50 MB size limit.")

    file_id = _store_file(contents, file.filename or "report.pdf")
    logger.info("File stored: file_id=%s, size=%d bytes", file_id, len(contents))
    return {"file_id": file_id, "filename": file.filename}


@app.post("/analyze-report")
async def analyze_report(body: AnalyzeRequest):
    """
    Analyze an uploaded PDF report and return structured AI insights.

    Steps:
      1. Retrieve PDF bytes (from S3 or local storage).
      2. Extract text from the first 10 pages.
      3. Run AI analysis (mock or Bedrock).
      4. Return structured JSON.
    """
    logger.info("Analyze request received: file_id=%s", body.file_id)

    # --- retrieve file ---
    try:
        pdf_bytes = _load_file(body.file_id)
    except FileNotFoundError as exc:
        logger.warning("File not found: %s", exc)
        raise HTTPException(status_code=404, detail=str(exc))

    logger.info("PDF loaded: %d bytes", len(pdf_bytes))

    # --- extract text ---
    try:
        text = extract_text_from_pdf(pdf_bytes)
    except ValueError as exc:
        logger.error("Text extraction failed: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc))

    # --- analyze ---
    try:
        if USE_MOCK:
            logger.info("Using mock analyzer (USE_MOCK_ANALYZER=true)")
            result = analyze_report_text(text)
        else:
            logger.info("Using Bedrock analyzer (region=%s)", BEDROCK_REGION)
            result = analyze_with_bedrock(text, region=BEDROCK_REGION)
    except Exception as exc:
        logger.exception("Analysis failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}")

    logger.info("Analysis complete for file_id=%s", body.file_id)
    return result
