import logging
import os
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.modules.analyzer import analyze_report_text, analyze_with_bedrock, extract_text_from_pdf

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

UPLOAD_DIR = Path(tempfile.gettempdir()) / "annual_reports"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
USE_MOCK = os.environ.get("USE_MOCK_ANALYZER", "false").lower() == "true"


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------
class AnalyzeRequest(BaseModel):
    file_id: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.post("/upload-report")
async def upload_report(file: UploadFile = File(...)):
    """Accept a PDF upload, save it locally, and return a file_id."""
    logger.info("Upload request received: filename=%s, content_type=%s", file.filename, file.content_type)

    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    contents = await file.read()

    if not contents.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF.")
    if len(contents) > 52_428_800:
        raise HTTPException(status_code=400, detail="File exceeds the 50 MB size limit.")

    file_id = str(uuid.uuid4())
    dest = UPLOAD_DIR / f"{file_id}.pdf"
    dest.write_bytes(contents)

    logger.info("File saved: file_id=%s, size=%d bytes, path=%s", file_id, len(contents), dest)
    return {"file_id": file_id, "filename": file.filename}


@app.post("/analyze-report")
async def analyze_report(body: AnalyzeRequest):
    """
    Analyze an uploaded PDF report and return structured AI insights.

    Steps:
      1. Locate the PDF by file_id.
      2. Extract text from the first 10 pages.
      3. Run AI analysis (mock or Bedrock depending on USE_MOCK_ANALYZER env var).
      4. Return structured JSON.
    """
    logger.info("Analyze request received: file_id=%s", body.file_id)

    # --- locate file ---
    pdf_path = UPLOAD_DIR / f"{body.file_id}.pdf"
    if not pdf_path.exists():
        logger.warning("File not found for file_id=%s", body.file_id)
        raise HTTPException(
            status_code=404,
            detail=f"No uploaded file found for file_id '{body.file_id}'. Please upload the PDF first.",
        )

    pdf_bytes = pdf_path.read_bytes()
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
