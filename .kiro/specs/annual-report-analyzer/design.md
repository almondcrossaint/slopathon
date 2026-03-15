# Design Document: Annual Report Analyzer

## Overview

The Annual Report Analyzer is a serverless web application that lets retail investors upload a company's annual report PDF and receive a structured AI-generated analysis within seconds. The backend is composed of AWS Lambda functions (Python) orchestrated via Amazon API Gateway. PDFs are stored in S3, metadata and analysis results are persisted in DynamoDB, and LLM inference is performed via Amazon Bedrock. The React frontend provides upload and dashboard views.

The core pipeline is:
1. User uploads PDF → stored in S3, metadata saved to DynamoDB
2. User triggers analysis → Lambda downloads PDF, extracts text, chunks by heading, calls Bedrock per section, consolidates into structured JSON, stores result
3. User retrieves analysis → Lambda queries DynamoDB and returns cached result

If an analysis already exists in DynamoDB for a given company/year, the pipeline is skipped and the cached result is returned immediately.

---

## Architecture

```mermaid
graph TD
    Browser["React Frontend"] -->|POST /upload-report| APIGW["API Gateway"]
    Browser -->|POST /analyze-report| APIGW
    Browser -->|GET /analysis/{company}/{year}| APIGW

    APIGW -->|invoke| UploadHandler["Lambda: upload_handler"]
    APIGW -->|invoke| AnalysisHandler["Lambda: analysis_handler"]
    APIGW -->|invoke| QueryHandler["Lambda: query_handler"]

    UploadHandler -->|PutObject| S3["S3: annual-reports bucket"]
    UploadHandler -->|PutItem| DDB["DynamoDB: reports table"]

    AnalysisHandler -->|GetObject| S3
    AnalysisHandler -->|GetItem / PutItem| DDB
    AnalysisHandler -->|InvokeModel| Bedrock["Amazon Bedrock (Claude)"]

    QueryHandler -->|GetItem| DDB
```

### Request Flow: Upload

```mermaid
sequenceDiagram
    participant FE as React Frontend
    participant GW as API Gateway
    participant UH as upload_handler Lambda
    participant S3
    participant DDB

    FE->>GW: POST /upload-report (multipart PDF)
    GW->>UH: invoke
    UH->>UH: validate content-type = application/pdf
    UH->>S3: PutObject reports/{company}_{year}.pdf
    UH->>DDB: PutItem (company, year, s3_key, uploaded_at)
    UH-->>GW: 200 { s3_key }
    GW-->>FE: 200 { s3_key }
```

### Request Flow: Analyze

```mermaid
sequenceDiagram
    participant FE as React Frontend
    participant GW as API Gateway
    participant AH as analysis_handler Lambda
    participant S3
    participant DDB
    participant BR as Bedrock

    FE->>GW: POST /analyze-report { s3_key, company, year }
    GW->>AH: invoke
    AH->>DDB: GetItem (company, year)
    alt cached analysis exists
        AH-->>GW: 200 cached Analysis JSON
    else no cache
        AH->>S3: GetObject s3_key
        AH->>AH: pdfplumber extract text
        AH->>AH: chunk by headings
        loop per chunk
            AH->>BR: InvokeModel (section summarize prompt)
            BR-->>AH: section summary
        end
        AH->>BR: InvokeModel (consolidation prompt)
        BR-->>AH: Analysis JSON
        AH->>DDB: PutItem Analysis
        AH-->>GW: 200 Analysis JSON
    end
    GW-->>FE: 200 Analysis JSON
```

---

## Components and Interfaces

### Lambda: upload_handler

**Trigger**: POST /upload-report (API Gateway, multipart/form-data)

**Responsibilities**:
- Validate that the uploaded file has content-type `application/pdf`
- Enforce 50 MB size limit
- Upload PDF bytes to S3 at key `reports/{company_name}_{year}.pdf`
- Write a report metadata record to DynamoDB
- Return `{ "s3_key": "reports/{company_name}_{year}.pdf" }`

**Error responses**:
- 400 if file is not a PDF or missing required fields
- 500 if S3 write fails

---

### Lambda: analysis_handler

**Trigger**: POST /analyze-report (API Gateway, JSON body)

**Request body**: `{ "s3_key": string, "company_name": string, "year": string }`

**Responsibilities**:
- Check DynamoDB cache; return cached Analysis if present
- Download PDF from S3 via `s3_key`
- Extract text using `PDF_Extractor` (pdfplumber)
- Split text into sections using `Chunker`
- Summarize each section using `Section_Summarizer` (Bedrock)
- Consolidate summaries using `Consolidator` (Bedrock)
- Store Analysis in DynamoDB
- Return Analysis JSON

**Error responses**:
- 404 if s3_key does not exist in S3
- 422 if text cannot be extracted from PDF
- 500 for unexpected failures

---

### Lambda: query_handler

**Trigger**: GET /analysis/{company}/{year} (API Gateway, path parameters)

**Responsibilities**:
- Query DynamoDB for Analysis by `company_name` and `year`
- Return Analysis JSON if found
- Return 404 if not found

---

### PDF_Extractor

Python module used inside `analysis_handler`.

```python
def extract_text(pdf_bytes: bytes) -> str:
    """Extract full text from PDF bytes using pdfplumber. Raises ExtractionError if unreadable."""
```

---

### Chunker

Python module used inside `analysis_handler`.

```python
KNOWN_HEADINGS = [
    "Business Overview",
    "Risk Factors",
    "Management Discussion and Analysis",
    "Financial Highlights",
]

def chunk_by_headings(text: str) -> list[dict]:
    """
    Split text into sections by detecting known headings (case-insensitive).
    Returns list of { "heading": str, "content": str }.
    Falls back to [{ "heading": "Full Report", "content": text }] if no headings found.
    """
```

---

### Section_Summarizer

Python module used inside `analysis_handler`.

```python
SECTION_PROMPT = (
    "Summarize this section in 4 lines. "
    "Extract explicit risks, opportunities, and financial numbers.\n\n{content}"
)

def summarize_section(chunk: dict, bedrock_client) -> dict:
    """
    Call Bedrock with SECTION_PROMPT for a single chunk.
    Retries once on failure. Returns { "heading": str, "summary": str } or marks unavailable.
    """
```

---

### Consolidator

Python module used inside `analysis_handler`.

```python
CONSOLIDATION_PROMPT = (
    "Given these section summaries, return a JSON with the following fields: "
    "overview (string), strengths (list of strings), risks (list of strings), "
    "red_flags (list of strings), credibility_score (integer 1-10), "
    "credibility_reason (string). "
    "Evaluate whether management's narrative aligns with reported financial data "
    "when computing credibility_score. "
    "If credibility_score is below 5, credibility_reason must explicitly describe "
    "the specific discrepancy.\n\nSection summaries:\n{summaries}"
)

def consolidate(summaries: list[dict], company_name: str, year: str, bedrock_client) -> dict:
    """
    Call Bedrock with CONSOLIDATION_PROMPT.
    Retries once with explicit JSON schema instruction if response cannot be parsed.
    Returns a validated Analysis dict.
    """
```

---

## Data Models

### DynamoDB: `reports` table

Stores report metadata written at upload time.

| Attribute    | Type   | Notes                              |
|--------------|--------|------------------------------------|
| company_name | String | Partition key                      |
| year         | String | Sort key                           |
| s3_key       | String | S3 object key for the PDF          |
| uploaded_at  | String | ISO 8601 timestamp                 |

---

### DynamoDB: `analyses` table

Stores completed Analysis objects.

| Attribute         | Type             | Notes                                      |
|-------------------|------------------|--------------------------------------------|
| company_name      | String           | Partition key                              |
| year              | String           | Sort key                                   |
| overview          | String           |                                            |
| strengths         | List\<String\>   |                                            |
| risks             | List\<String\>   |                                            |
| red_flags         | List\<String\>   |                                            |
| credibility_score | Number           | Integer 1–10                               |
| credibility_reason| String           |                                            |
| created_at        | String           | ISO 8601 timestamp                         |

---

### Analysis Python dataclass

```python
from dataclasses import dataclass, field
from typing import List

@dataclass
class Analysis:
    company_name: str
    year: str
    overview: str
    strengths: List[str]
    risks: List[str]
    red_flags: List[str]
    credibility_score: int          # 1–10 inclusive
    credibility_reason: str
    created_at: str                 # ISO 8601
```

---

### S3 Object Key Convention

```
reports/{company_name}_{year}.pdf
```

Example: `reports/Acme_Corp_2023.pdf`

---

### API Request / Response Shapes

**POST /upload-report** (multipart/form-data)
- Fields: `file` (PDF binary), `company_name` (string), `year` (string)
- Response 200: `{ "s3_key": "reports/{company_name}_{year}.pdf" }`
- Response 400: `{ "error": "<message>" }`
- Response 500: `{ "error": "<message>" }`

**POST /analyze-report** (application/json)
- Body: `{ "s3_key": string, "company_name": string, "year": string }`
- Response 200: Analysis JSON object
- Response 404: `{ "error": "Report not found in storage" }`
- Response 422: `{ "error": "Could not extract text from PDF" }`

**GET /analysis/{company}/{year}**
- Response 200: Analysis JSON object
- Response 404: `{ "error": "Analysis not found" }`

