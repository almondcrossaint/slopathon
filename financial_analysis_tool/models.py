"""Core data models for the Financial Analysis Tool."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class Table:
    headers: list[str]
    rows: list[list[str]]


@dataclass
class PageContent:
    page_number: int
    text: str
    tables: list[Table]


@dataclass
class StructuredDocument:
    source: str                  # original file path or URL
    company_name: str | None
    fiscal_year: int | None
    pages: list[PageContent]     # ordered page text/table content
    raw_text: str                # full concatenated text


@dataclass
class MetricValue:
    value: float | None
    unit: str | None             # e.g. "INR millions"
    available: bool
    unavailable_reason: str | None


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


@dataclass
class RatioValue:
    value: float | None
    computable: bool
    uncomputable_reason: str | None


@dataclass
class TrendFlag:
    metric_name: str
    direction: Literal["growth", "decline"]
    consecutive_years: int


@dataclass
class YoYChange:
    metric_name: str
    from_year: int
    to_year: int
    percentage_change: float | None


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


@dataclass
class FailedDocument:
    source: str
    error: str


@dataclass
class BatchResult:
    successful: list[AnalysisResult]
    failed: list[FailedDocument]
    comparative_table: str | None  # Markdown table


class IngestionError(Exception):
    """Raised when a document cannot be ingested."""

    def __init__(self, source: str, reason: Literal["unsupported_format", "unreachable_url", "corrupted_document"]):
        self.source = source
        self.reason = reason
        super().__init__(f"Ingestion failed for '{source}': {reason}")
