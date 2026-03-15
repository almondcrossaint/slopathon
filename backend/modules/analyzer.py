"""
Annual report analysis pipeline.

Public API:
  extract_text_from_pdf(pdf_bytes, max_pages) -> str
  analyze_report_text(text)                  -> dict  (mock AI)
  analyze_pdf(pdf_bytes, bedrock_client)     -> dict  (real Bedrock AI)
"""

import io
import json
import logging

import pdfplumber

logger = logging.getLogger(__name__)

MAX_PAGES = 10  # prototype limit


# ---------------------------------------------------------------------------
# Step 1 — PDF text extraction
# ---------------------------------------------------------------------------

def extract_text_from_pdf(pdf_bytes: bytes, max_pages: int = MAX_PAGES) -> str:
    """
    Extract plain text from the first `max_pages` pages of a PDF.

    Args:
        pdf_bytes:  Raw PDF file content.
        max_pages:  Maximum number of pages to process (default 10).

    Returns:
        Concatenated text from all processed pages.

    Raises:
        ValueError: If no text could be extracted.
    """
    logger.info("Extracting text from PDF (max %d pages)", max_pages)

    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        total = len(pdf.pages)
        pages = pdf.pages[:max_pages]
        logger.info("PDF has %d pages; processing %d", total, len(pages))

        page_texts = []
        for i, page in enumerate(pages, start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                page_texts.append(page_text)
                logger.debug("Page %d: extracted %d chars", i, len(page_text))
            else:
                logger.debug("Page %d: no text found (possibly image-based)", i)

    combined = "\n\n".join(page_texts)

    if not combined.strip():
        raise ValueError("No text could be extracted from the PDF.")

    logger.info("Total extracted text: %d characters", len(combined))
    return combined


# ---------------------------------------------------------------------------
# Step 2a — Mock AI analyzer (no external dependencies)
# ---------------------------------------------------------------------------

def analyze_report_text(text: str) -> dict:
    """
    Mock AI analyzer that generates structured insights from report text.

    Performs simple keyword-based heuristics so the endpoint works end-to-end
    without AWS credentials. Replace or supplement with `analyze_pdf` for
    real Bedrock-powered analysis.

    Returns:
        {
            "company_overview": str,
            "strengths":        [str, ...],
            "risks":            [str, ...],
            "key_insights":     [str, ...]
        }
    """
    logger.info("Running mock AI analysis on %d characters of text", len(text))

    # --- company overview: grab the first non-empty paragraph ---
    paragraphs = [p.strip() for p in text.split("\n\n") if len(p.strip()) > 80]
    overview = paragraphs[0] if paragraphs else "Company overview not available in extracted text."

    # --- keyword-based heuristic signals ---
    lower = text.lower()

    strengths = []
    if any(w in lower for w in ["revenue growth", "revenue increased", "revenue grew"]):
        strengths.append("Revenue showed positive growth trajectory during the reported period.")
    if any(w in lower for w in ["market share", "market leadership", "market position"]):
        strengths.append("Company demonstrates strong or improving market position.")
    if any(w in lower for w in ["innovation", "r&d", "research and development"]):
        strengths.append("Active investment in R&D and innovation signals long-term competitiveness.")
    if any(w in lower for w in ["dividend", "shareholder return", "buyback"]):
        strengths.append("Consistent shareholder returns reflect financial confidence.")
    if not strengths:
        strengths.append("Stable operational performance noted across reported segments.")

    risks = []
    if any(w in lower for w in ["competition", "competitive", "competitors"]):
        risks.append("Competitive pressure from existing and emerging market players.")
    if any(w in lower for w in ["regulation", "regulatory", "compliance"]):
        risks.append("Regulatory and compliance risks may impact operations or costs.")
    if any(w in lower for w in ["inflation", "cost pressure", "rising costs"]):
        risks.append("Inflationary cost pressures could compress margins.")
    if any(w in lower for w in ["debt", "leverage", "borrowing"]):
        risks.append("Elevated debt levels warrant monitoring against cash flow generation.")
    if not risks:
        risks.append("Macro-economic uncertainty remains a general risk factor.")

    key_insights = []
    if any(w in lower for w in ["digital", "technology", "platform"]):
        key_insights.append("Digital transformation is a stated strategic priority.")
    if any(w in lower for w in ["sustainability", "esg", "environment", "carbon"]):
        key_insights.append("ESG and sustainability commitments are featured prominently.")
    if any(w in lower for w in ["acquisition", "merger", "partnership"]):
        key_insights.append("Inorganic growth through M&A or partnerships is part of the strategy.")
    if any(w in lower for w in ["guidance", "outlook", "forecast"]):
        key_insights.append("Management has provided forward-looking guidance for the next period.")
    if not key_insights:
        key_insights.append("Report text processed; detailed insights require full document analysis.")

    result = {
        "company_overview": overview,
        "strengths": strengths,
        "risks": risks,
        "key_insights": key_insights,
    }

    logger.info(
        "Mock analysis complete — %d strengths, %d risks, %d insights",
        len(strengths), len(risks), len(key_insights),
    )
    return result


# ---------------------------------------------------------------------------
# Step 2b — Bedrock analyzer (standalone, text-in / dict-out)
# ---------------------------------------------------------------------------

BEDROCK_PROMPT_TEMPLATE = """You are a financial analyst. Analyze the following company annual report text and generate:
- company overview
- strengths
- risks
- key insights

Return the result as a JSON object with exactly these keys:
{{
  "company_overview": "string",
  "strengths": ["string"],
  "risks": ["string"],
  "key_insights": ["string"]
}}

Return ONLY valid JSON. No markdown, no explanation.

ANNUAL REPORT TEXT:
{text}"""


def analyze_with_bedrock(text: str, region: str = "us-east-1") -> dict:
    """
    Send extracted report text to Amazon Bedrock (Claude 3 Haiku) and return
    structured analysis.

    Returns:
        {
            "company_overview": str,
            "strengths":        [str, ...],
            "risks":            [str, ...],
            "key_insights":     [str, ...]
        }

    Falls back to analyze_report_text() automatically if:
      - AWS credentials are missing or invalid
      - Bedrock model is unavailable
      - Response cannot be parsed as JSON
    """
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError

    prompt = BEDROCK_PROMPT_TEMPLATE.format(text=text[:6000])  # cap to ~token limit

    logger.info("Calling Amazon Bedrock for analysis")
    try:
        client = boto3.client("bedrock-runtime", region_name=region)
        raw = _call_claude(client, prompt)
    except (BotoCoreError, ClientError) as exc:
        logger.warning("Bedrock failed, falling back to mock analyzer (reason: %s)", exc)
        return analyze_report_text(text)
    except Exception as exc:
        logger.warning("Bedrock failed, falling back to mock analyzer (reason: %s)", exc)
        return analyze_report_text(text)

    logger.info("Bedrock response received successfully")

    result = _parse_json_response(raw)

    if result is None:
        # One retry with an even stricter instruction
        logger.warning("Failed to parse Bedrock response; retrying with stricter prompt")
        try:
            raw2 = _call_claude(client, prompt + "\n\nIMPORTANT: output raw JSON only, nothing else.")
            result = _parse_json_response(raw2)
        except Exception as exc:
            logger.warning("Bedrock failed, falling back to mock analyzer (reason: %s)", exc)

    if result is None:
        logger.warning("Bedrock failed, falling back to mock analyzer")
        return analyze_report_text(text)

    # Normalise to the required four-key shape
    normalised = {
        "company_overview": result.get("company_overview", ""),
        "strengths":        result.get("strengths", []),
        "risks":            result.get("risks", []),
        "key_insights":     result.get("key_insights", []),
    }

    logger.info(
        "analyze_with_bedrock complete — %d strengths, %d risks, %d insights",
        len(normalised["strengths"]),
        len(normalised["risks"]),
        len(normalised["key_insights"]),
    )
    return normalised


def _call_claude(client, prompt: str, max_tokens: int = 1024) -> str:
    """Invoke Claude 3 Haiku on Bedrock and return the raw text response."""
    import json as _json
    body = _json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    })
    response = client.invoke_model(
        modelId="anthropic.claude-3-haiku-20240307-v1:0",
        body=body,
    )
    response_body = _json.loads(response["body"].read())
    return response_body["content"][0]["text"]


# ---------------------------------------------------------------------------
# Step 2c — Full pipeline (extract + analyze_with_bedrock, kept for compat)
# ---------------------------------------------------------------------------

def analyze_pdf(pdf_bytes: bytes, bedrock_client) -> dict:
    """
    Full pipeline using Amazon Bedrock: extract → chunk → Claude → structured JSON.

    Falls back to mock analysis if Bedrock call fails, so the endpoint always
    returns a usable response during development.
    """
    from backend.modules.bedrock_client import invoke_bedrock
    from backend.modules.prompts import build_analysis_prompt

    text = extract_text_from_pdf(pdf_bytes)

    # Chunk and take first 2 chunks (~6 000 chars) to stay within token limits
    chunks = _chunk_text(text)
    combined = "\n\n---\n\n".join(chunks[:2])

    logger.info("Sending %d characters to Bedrock", len(combined))

    prompt = build_analysis_prompt(combined)

    try:
        raw = invoke_bedrock(bedrock_client, prompt)
    except Exception as exc:
        logger.warning("Bedrock call failed (%s); falling back to mock analysis", exc)
        return analyze_report_text(text)

    result = _parse_json_response(raw)

    if result is None:
        logger.warning("Could not parse Bedrock response as JSON; retrying with stricter prompt")
        retry_prompt = prompt + "\n\nReturn ONLY valid JSON. No markdown, no explanation."
        try:
            raw2 = invoke_bedrock(bedrock_client, retry_prompt)
            result = _parse_json_response(raw2)
        except Exception as exc:
            logger.warning("Bedrock retry failed (%s); falling back to mock analysis", exc)

    if result is None:
        logger.warning("Falling back to mock analysis after failed Bedrock parse")
        return analyze_report_text(text)

    logger.info("Bedrock analysis complete")
    return result


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _chunk_text(text: str, chunk_size: int = 3000, overlap: int = 200) -> list[str]:
    """Split text into overlapping fixed-size chunks."""
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start: start + chunk_size])
        start += chunk_size - overlap
    return chunks


def _parse_json_response(raw: str) -> dict | None:
    """Strip markdown fences and parse JSON; returns None on failure."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        cleaned = parts[1].lstrip("json").strip() if len(parts) > 1 else cleaned
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return None
