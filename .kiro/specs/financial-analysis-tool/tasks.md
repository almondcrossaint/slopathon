# Implementation Plan: Financial Analysis Tool

## Overview

Implement the financial analysis pipeline in Python, building each component incrementally: data models → ingestion → extraction → analysis → report generation → batch processing.

## Tasks

- [x] 1. Define core data models and project structure
  - Create the package directory structure (`financial_analysis_tool/`)
  - Implement all dataclasses: `StructuredDocument`, `PageContent`, `Table`, `MetricValue`, `ExtractionResult`, `RatioValue`, `TrendFlag`, `YoYChange`, `AnalysisResult`, `BatchResult`, `FailedDocument`, `IngestionError`
  - Add `__init__.py` files and a top-level `models.py` module
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 4.1, 4.2, 4.3, 6.1, 8.1_

- [x] 2. Implement Report_Ingester
  - [x] 2.1 Implement `ingest(source)` in `ingester.py`
    - Accept local PDF file paths and remote URLs
    - Download remote documents before parsing using `requests` or `urllib`
    - Parse PDF bytes into `StructuredDocument` (pages, raw_text, tables) using `pdfplumber` or `pypdf`
    - Raise `IngestionError` with appropriate reason for unsupported format, unreachable URL, or corrupted file
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 7.1, 7.4_

  - [x] 2.2 Write property test for ingestion round-trip
    - **Property 1: Parse → format → parse produces equivalent StructuredDocument**
    - **Validates: Requirements 7.3**

  - [x] 2.3 Write unit tests for Report_Ingester
    - Test PDF ingestion from local path
    - Test URL download and ingestion
    - Test `IngestionError` raised for unsupported format
    - Test `IngestionError` raised for unreachable URL
    - Test `IngestionError` raised for corrupted document
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 7.4_

- [x] 3. Implement Financial_Extractor
  - [x] 3.1 Implement `extract(doc)` in `extractor.py`
    - Extract income statement metrics (revenue, gross profit, operating income, net income) from raw text and tables
    - Extract balance sheet metrics (total assets, total liabilities, shareholders' equity)
    - Extract cash flow metrics (operating, investing, financing)
    - Extract per-share metrics (EPS, dividends per share)
    - Extract MD&A and Risk Factors sections as raw text
    - Mark any metric not found as `MetricValue(value=None, available=False, unavailable_reason=...)`
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 5.1, 5.2_

  - [x] 3.2 Write unit tests for Financial_Extractor
    - Test each metric category is extracted when present
    - Test unavailable metrics are marked correctly (not filled with incorrect values)
    - Test MD&A and Risk Factors extraction
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 5.1, 5.2_

- [x] 4. Checkpoint — Ensure ingestion and extraction tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Implement Analyzer — ratios and qualitative summaries
  - [x] 5.1 Implement ratio computation in `analyzer.py`
    - Compute liquidity ratios: current ratio, quick ratio
    - Compute profitability ratios: ROE, ROA, net profit margin
    - Compute leverage ratios: debt-to-equity, interest coverage
    - Return `RatioValue(computable=False, uncomputable_reason=...)` when required data is unavailable
    - _Requirements: 3.1, 3.2, 3.3, 3.4_

  - [x] 5.2 Write property test for ratio computation
    - **Property 2: If all required inputs are available, ratio is computable; if any required input is unavailable, ratio is marked uncomputable**
    - **Validates: Requirements 3.4**

  - [x] 5.3 Implement qualitative summarization in `analyzer.py`
    - Produce MD&A summary of ≤500 words
    - Produce top-5 risk factors list from Risk Factors section
    - _Requirements: 5.3, 5.4_

  - [x] 5.4 Write unit tests for Analyzer ratios and qualitative summaries
    - Test each ratio formula with known inputs
    - Test uncomputable ratios when data is missing
    - Test MD&A summary word count ≤ 500
    - Test top-5 risk factors list length
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 5.3, 5.4_

- [x] 6. Implement Analyzer — trend analysis
  - [x] 6.1 Implement `analyze(extraction)` and year-over-year change computation
    - Compute YoY percentage changes for each `Financial_Metric` when multi-year data is provided
    - Associate each data point with its fiscal year
    - _Requirements: 4.1, 4.3_

  - [x] 6.2 Implement consecutive-trend flagging
    - Identify metrics with 3+ consecutive years of growth or decline
    - Populate `trend_flags` in `AnalysisResult`
    - _Requirements: 4.2_

  - [x] 6.3 Write property test for trend flagging
    - **Property 3: A metric flagged as trending must have ≥3 consecutive years of monotonic change in the same direction**
    - **Validates: Requirements 4.2**

  - [x] 6.4 Write unit tests for trend analysis
    - Test YoY percentage change calculation
    - Test trend flag detection at exactly 3 consecutive years
    - Test no flag when fewer than 3 consecutive years
    - _Requirements: 4.1, 4.2, 4.3_

- [x] 7. Checkpoint — Ensure all analyzer tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Implement Report_Generator
  - [x] 8.1 Implement `to_json(result)` in `report_generator.py`
    - Serialize `AnalysisResult` to a JSON string
    - Ensure output is schema-valid (all required fields present)
    - _Requirements: 6.1, 6.2_

  - [x] 8.2 Implement `to_markdown(result)` in `report_generator.py`
    - Format `AnalysisResult` as a structured Markdown report including metrics, ratios, trends, and qualitative summaries
    - _Requirements: 6.1, 6.3_

  - [x] 8.3 Write property test for Markdown round-trip
    - **Property 4: parse(to_markdown(result)) re-generated produces an equivalent Markdown document**
    - **Validates: Requirements 6.4, 7.3**

  - [x] 8.4 Implement `to_comparative_table(results)` in `report_generator.py`
    - Produce a Markdown table summarizing key metrics across all successfully analyzed companies
    - _Requirements: 6.5, 8.4_

  - [x] 8.5 Write unit tests for Report_Generator
    - Test JSON output contains all required fields
    - Test Markdown output contains sections for metrics, ratios, trends, and qualitative summaries
    - Test comparative table includes all companies
    - _Requirements: 6.1, 6.2, 6.3, 6.5, 8.4_

- [x] 9. Implement batch processing and pipeline wiring
  - [x] 9.1 Implement `analyze_batch(extractions)` in `analyzer.py`
    - Process each `ExtractionResult` independently
    - Collect `AnalysisResult` and `FailedDocument` entries into a `BatchResult`
    - Continue processing remaining documents when one fails
    - _Requirements: 8.1, 8.2, 8.3_

  - [x] 9.2 Wire the full pipeline in `pipeline.py`
    - Implement `run(sources: list[str]) -> BatchResult` that chains `Report_Ingester → Financial_Extractor → Analyzer → Report_Generator`
    - Isolate per-document failures so they do not affect other documents
    - Attach comparative summary table to `BatchResult` when multiple companies succeed
    - _Requirements: 6.5, 8.1, 8.2, 8.3, 8.4_

  - [x] 9.3 Write property test for batch isolation
    - **Property 5: A failure in one document's pipeline does not affect the results of other documents in the same batch**
    - **Validates: Requirements 8.3**

  - [x] 9.4 Write unit tests for batch processing
    - Test batch with all successful documents
    - Test batch where one document fails — others still produce results
    - Test comparative table is present when ≥2 companies succeed
    - _Requirements: 8.1, 8.2, 8.3, 8.4_

- [x] 10. Final checkpoint — Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation at key pipeline stages
- Property tests validate universal correctness properties (round-trip stability, ratio computability, trend monotonicity, batch isolation)
- Unit tests validate specific examples and edge cases
