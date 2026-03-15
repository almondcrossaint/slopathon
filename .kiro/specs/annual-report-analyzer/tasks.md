# Implementation Plan: Annual Report Analyzer

## Overview

Incremental build of the serverless annual report analyzer: Python Lambda backends first, then the React frontend, wired together via API Gateway. Each step integrates with the previous so there is no orphaned code.

## Tasks

- [x] 1. Set up project structure and shared types
  - Create directory layout: `backend/lambdas/upload_handler`, `backend/lambdas/analysis_handler`, `backend/lambdas/query_handler`, `backend/modules/`, `frontend/src/`
  - Define the `Analysis` dataclass in `backend/modules/models.py` with all fields: `company_name`, `year`, `overview`, `strengths`, `risks`, `red_flags`, `credibility_score`, `credibility_reason`, `created_at`
  - Add `requirements.txt` with `pdfplumber`, `boto3`
  - _Requirements: 4.2_

- [ ] 2. Implement PDF_Extractor module
  - [x] 2.1 Write `backend/modules/pdf_extractor.py` with `extract_text(pdf_bytes: bytes) -> str`
    - Use pdfplumber to open PDF from bytes and concatenate page text
    - Raise `ExtractionError` if no text is extracted
    - _Requirements: 2.1, 2.4_

  - [x] 2.2 Write property test for PDF_Extractor
    - **Property 1: extract_text never returns an empty string for a valid PDF with text content**
    - **Validates: Requirements 2.1**

- [ ] 3. Implement Chunker module
  - [x] 3.1 Write `backend/modules/chunker.py` with `chunk_by_headings(text: str) -> list[dict]`
    - Detect known headings case-insensitively: "Business Overview", "Risk Factors", "Management Discussion and Analysis", "Financial Highlights"
    - Return `[{"heading": str, "content": str}]`
    - Fall back to `[{"heading": "Full Report", "content": text}]` when no headings found
    - _Requirements: 2.2, 2.3_

  - [x] 3.2 Write property test for Chunker
    - **Property 2: chunk_by_headings always returns at least one chunk for any non-empty text**
    - **Validates: Requirements 2.3**

  - [x] 3.3 Write unit tests for Chunker
    - Test heading detection with mixed casing
    - Test fallback when no headings present
    - _Requirements: 2.2, 2.3_

- [ ] 4. Implement Section_Summarizer module
  - [x] 4.1 Write `backend/modules/section_summarizer.py` with `summarize_section(chunk: dict, bedrock_client) -> dict`
    - Call Bedrock with `SECTION_PROMPT` for the chunk content
    - Retry once on failure; mark section unavailable after second failure
    - Return `{"heading": str, "summary": str}`
    - _Requirements: 3.1, 3.2, 3.3, 3.4_

  - [x] 4.2 Write unit tests for Section_Summarizer
    - Test retry logic: mock Bedrock to fail once then succeed
    - Test unavailable marking after two failures
    - _Requirements: 3.3, 3.4_

- [ ] 5. Implement Consolidator module
  - [x] 5.1 Write `backend/modules/consolidator.py` with `consolidate(summaries: list[dict], company_name: str, year: str, bedrock_client) -> dict`
    - Call Bedrock with `CONSOLIDATION_PROMPT`
    - Parse response into `Analysis` dataclass; retry once with explicit JSON schema instruction if parsing fails
    - Validate `credibility_score` is 1–10; ensure `credibility_reason` describes discrepancy when score < 5
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

  - [x] 5.2 Write property test for Consolidator
    - **Property 3: credibility_score is always an integer in range [1, 10]**
    - **Validates: Requirements 4.2**

  - [x] 5.3 Write unit tests for Consolidator
    - Test JSON parse retry when first response is malformed
    - Test that credibility_reason is non-empty when score < 5
    - _Requirements: 4.3, 4.5_

- [x] 6. Checkpoint — Ensure all module tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 7. Implement upload_handler Lambda
  - [x] 7.1 Write `backend/lambdas/upload_handler/handler.py`
    - Parse multipart/form-data to extract `file`, `company_name`, `year`
    - Validate content-type is `application/pdf` and size ≤ 50 MB; return 400 otherwise
    - Upload PDF bytes to S3 at `reports/{company_name}_{year}.pdf`
    - Write report metadata record to DynamoDB `reports` table with `company_name`, `year`, `s3_key`, `uploaded_at`
    - Return `{"s3_key": "reports/{company_name}_{year}.pdf"}` with 200
    - Return 500 if S3 write fails
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6_

  - [x] 7.2 Write unit tests for upload_handler
    - Test 400 on non-PDF content-type
    - Test 400 on missing fields
    - Test 500 on S3 failure (mock boto3)
    - Test successful upload returns correct s3_key
    - _Requirements: 1.1, 1.3, 1.4, 1.5_

- [x] 8. Implement query_handler Lambda
  - [x] 8.1 Write `backend/lambdas/query_handler/handler.py`
    - Extract `company` and `year` from API Gateway path parameters
    - Query DynamoDB `analyses` table by `company_name` (partition key) and `year` (sort key)
    - Return Analysis JSON with 200 if found; return 404 with descriptive message if not found
    - _Requirements: 6.1, 6.2, 6.3_

  - [x] 8.2 Write unit tests for query_handler
    - Test 200 with correct Analysis JSON when item exists
    - Test 404 when item does not exist
    - _Requirements: 6.2, 6.3_

- [x] 9. Implement analysis_handler Lambda
  - [x] 9.1 Write `backend/lambdas/analysis_handler/handler.py` — cache check and pipeline orchestration
    - Parse JSON body for `s3_key`, `company_name`, `year`
    - Check DynamoDB `analyses` table; return cached Analysis with 200 if present
    - If not cached: download PDF from S3 using `s3_key`; return 404 if object not found
    - Call `PDF_Extractor.extract_text`; return 422 if `ExtractionError` raised
    - Call `Chunker.chunk_by_headings`
    - Call `Section_Summarizer.summarize_section` for each chunk
    - Call `Consolidator.consolidate` with all summaries
    - Write Analysis to DynamoDB `analyses` table; log error but still return Analysis if write fails
    - Return Analysis JSON with 200
    - _Requirements: 5.1, 5.2, 5.3, 7.1, 7.2, 7.3_

  - [x] 9.2 Write unit tests for analysis_handler
    - Test cache hit returns stored Analysis without calling S3 or Bedrock
    - Test 404 when s3_key does not exist
    - Test 422 when PDF text extraction fails
    - Test full pipeline success path (mock all AWS clients)
    - Test DynamoDB write failure still returns Analysis
    - _Requirements: 5.2, 5.3, 7.1, 7.2, 7.3_

- [x] 10. Checkpoint — Ensure all Lambda tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 11. Implement React upload form
  - [x] 11.1 Create `frontend/src/components/UploadForm.jsx`
    - Form with file input (PDF only), company name text field, year text field, and submit button
    - On submit: POST multipart/form-data to `/upload-report`, then POST JSON to `/analyze-report` with returned `s3_key`
    - Show loading state during both requests; show error message on failure
    - On success: pass Analysis JSON to parent via callback
    - _Requirements: 1.1, 7.1_

- [x] 12. Implement React analysis dashboard
  - [x] 12.1 Create `frontend/src/components/AnalysisDashboard.jsx`
    - Accept Analysis object as prop
    - Render distinct sections for: overview, strengths (list), risks (list), red_flags (list), credibility score + reason
    - Visually distinguish red_flags section (e.g. warning color) when list is non-empty
    - Display credibility_score as numeric value 1–10 alongside credibility_reason
    - _Requirements: 8.1, 8.2, 8.3_

  - [x] 12.2 Write unit tests for AnalysisDashboard
    - Test all sections render with a full Analysis object
    - Test red_flags section applies distinct styling when non-empty
    - Test red_flags section renders normally when empty
    - _Requirements: 8.1, 8.2, 8.3_

- [x] 13. Wire frontend together in App
  - [x] 13.1 Update `frontend/src/App.jsx` to compose `UploadForm` and `AnalysisDashboard`
    - Hold `analysis` state; render `UploadForm` when null, render `AnalysisDashboard` when set
    - Configure API base URL via environment variable `REACT_APP_API_URL`
    - _Requirements: 8.1, 7.1_

- [x] 14. Final checkpoint — Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Property tests validate universal correctness properties; unit tests cover specific examples and edge cases
- Checkpoints ensure incremental validation before moving to the next layer
