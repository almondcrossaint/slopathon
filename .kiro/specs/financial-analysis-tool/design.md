# Design Document: Financial Analysis Tool

## Overview

The Financial Analysis Tool is a pipeline-based system that ingests annual report documents (PDFs, URLs), extracts structured financial data, computes ratios and trends, and produces structured analysis outputs in JSON and Markdown formats.

The system is composed of four primary components that form a linear processing pipeline:

```
Input (PDF / URL)
      │
      ▼
Report_Ingester  ──► structured document representation
      │
      ▼
Financial_Extractor  ──► extracted metrics + qualitative sections
      │
      ▼
Analyzer  ──► ratios, trends, summaries, risk factors
      │
      ▼
Report_Generator  ──► JSON / Markdown Analysis_Result
```

Each component has a well-defined input/output contract, enabling independent testing and replacement.

---

## Architecture

### High-Level Design

The tool is designed as a stateless, functional pipeline. Each stage transforms its input into a richer data structure and passes it downstream. Batch processing runs each document through the full pipeline independently, with failures isolated per document.

```mermaid
flowchart TD
    A[User Input\nPDF path / URL / batch] --> B[Report_Ingester]
    B -->|StructuredDocument| C[Financial_Extractor]
    C -->|ExtractionResult| D[Analyzer]
    D -->|AnalysisResult| E[Report_Generator]
    E -->|JSON or Markdown| F[Output]

    B -->|IngestionError| G[Error Handler]
    C -->|ExtractionError| G
    D -->|AnalysisError| G
    G --> F
```

### Batch Processing

When multiple reports are provided, each document is processed independently through the full pipeline. A batch coordinator collects results and errors, then passes them to the Report_Generator for the comparative summary table.

```mermaid
flowchart TD
    Batch[Batch Input] --> Doc1[Document 1 Pipeline]
    Batch --> Doc2[Document 2 Pipeline]
    Batch --> DocN[Document N Pipeline]
    Doc1 --> Collector[Result Collector]
    Doc2 --> Collector
    DocN --> Collector
    Collector --> ReportGen[Report_Generator\ncomparative summary]
```

---

## Components and Interfaces

### Report_Ingester

Responsible for loading documents from disk or URL and converting them into a `StructuredDocument`.

```
ingest(source: FilePath | URL) -> Result<StructuredDocument, IngestionError>
```

- Accepts PDF files from local paths or remote URLs
- Downloads remote documents before parsing
- Returns a typed error on unsupported format, unreachable URL, or corrupted file
- Does not affect other documents in a batch on failure

### Financial_Extractor

Extracts financial metrics and qualitative sections from a `StructuredDocument`.

```
extract(doc: StructuredDocument) -> ExtractionResult
```

- Extracts income statement, balance sheet, cash flow, and per-share metrics
- Extracts MD&A and Risk Factors sections as raw text
- Marks any metric that cannot be located as `unavailable` with a reason string
- Never returns an incorrect value in place of a missing metric

### Analyzer

Computes ratios, trends, and qualitative summaries from an `ExtractionResult`.

```
analyze(extraction: ExtractionResult) -> AnalysisResult
analyze_batch(extractions: List<ExtractionResult>) -> List<AnalysisResult>
```

- Computes liquidity, profitability, and leverage ratios
- Marks ratios as `uncomputable` with a reason when required data is absent
- Computes year-over-year percentage changes when multiple years are provided
- Flags metrics with 3+ consecutive years of growth or decline
- Produces MD&A summary (≤500 words) and top-5 risk factors list

### Report_Generator

Formats `AnalysisResult` objects into JSON or Markdown output.

```
to_json(result: AnalysisResult) -> str
to_markdown(result: AnalysisResult) -> str
to_comparative_table(results: List<AnalysisResult>) -> str
```

- JSON output is machine-readable and schema-validated
- Markdown output is human-readable and round-trip stable (parse → regenerate → equivalent)
- Comparative table summarizes key metrics across all successfully analyzed companies

---

## Data Models

### StructuredDocument

```python
@dataclass
class StructuredDocument:
    source: str                    # original file path or URL
    company_name: str | None
    fiscal_year: int | None
    pages: list[PageContent]       # ordered page text/table content
    raw_text: str                  # full concatenated text
```

### PageContent

```python
@dataclass
class PageContent:
    page_number: int
    text: str
    tables: list[Table]
```

### Table

```python
@dataclass
class Table:
    headers: list[str]
    rows: list[list[str]]
```

### MetricValue

```python
@dataclass
class MetricValue:
    value: float | None
    unit: str | None               # e.g. "USD millions"
    available: bool
    unavailable_reason: str | None
```

### ExtractionResult

```python
@dataclass
class ExtractionResult:
    source: str
    company_name: str | None
    fiscal_year: int | None

    # Income statement
    revenue: MetricValue
    gross_profit: MetricValue
    operating_income: MetricValue
    net_income: MetricValue

    # Balance sheet
    total_assets: MetricValue
    total_liabilities: MetricValue
    shareholders_equity: MetricValue

    # Cash flow
    operating_cash_flow: MetricValue
    investing_cash_flow: MetricValue
    financing_cash_flow: MetricValue

    # Per-share
    eps: MetricValue
    dividends_per_share: MetricValue

    # Qualitative
    mda_text: str | None
    risk_factors_text: str | None
```

### RatioValue

```python
@dataclass
class RatioValue:
    value: float | None
    computable: bool
    uncomputable_reason: str | None
```

### TrendFlag

```python
@dataclass
class TrendFlag:
    metric_name: str
    direction: Literal["growth", "decline"]
    consecutive_years: int
```

### YoYChange

```python
@dataclass
class YoYChange:
    metric_name: str
    from_year: int
    to_year: int
    percentage_change: float | None
```

### AnalysisResult

```python
@dataclass
class AnalysisResult:
    company_name: str | None
    fiscal_year: int | None
    source: str

    # Extracted metrics (pass-through)
    metrics: ExtractionResult

    # Computed ratios
    current_ratio: RatioValue
    quick_ratio: RatioValue
    roe: RatioValue
    roa: RatioValue
    net_profit_margin: RatioValue
    debt_to_equity: RatioValue
    interest_coverage: RatioValue

    # Trend analysis (populated when multi-year data provided)
    yoy_changes: list[YoYChange]
    trend_flags: list[TrendFlag]

    # Qualitative
    mda_summary: str | None        # ≤500 words
    top_risk_factors: list[str]    # top 5

    # Processing metadata
    errors: list[str]
```

### BatchResult

```python
@dataclass
class BatchResult:
    successful: list[AnalysisResult]
    failed: list[FailedDocument]
    comparative_table: str | None  # Markdown table

@dataclass
class FailedDocument:
    source: str
    error: str
```

### IngestionError

```python
class IngestionError(Exception):
    source: str
    reason: str   # "unsupported_format" | "unreachable_url" | "corrupted_document"
```

