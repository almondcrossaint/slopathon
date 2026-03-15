"""Report generation for the Financial Analysis Tool."""

from __future__ import annotations

import dataclasses
import json

from financial_analysis_tool.models import AnalysisResult


def to_json(result: AnalysisResult) -> str:
    """Serialize an AnalysisResult to a JSON string.

    All nested dataclasses (MetricValue, RatioValue, ExtractionResult,
    YoYChange, TrendFlag) are fully serialized via dataclasses.asdict().
    """
    return json.dumps(dataclasses.asdict(result), indent=2)


def to_comparative_table(results: list[AnalysisResult]) -> str:
    """Produce a Markdown table summarizing key metrics across multiple companies.

    Columns: Company, Fiscal Year, Revenue, Net Income, Total Assets,
             ROE, ROA, Net Profit Margin, Debt/Equity

    MetricValue columns show the value if available, else "N/A".
    RatioValue columns show the value rounded to 4 decimal places if computable, else "N/A".
    """
    header = (
        "| Company | Fiscal Year | Revenue | Net Income | Total Assets | "
        "ROE | ROA | Net Profit Margin | Debt/Equity |"
    )
    separator = (
        "|---------|-------------|---------|------------|--------------|"
        "-----|-----|-------------------|-------------|"
    )
    lines = [header, separator]

    for result in results:
        company = result.company_name if result.company_name is not None else "Unknown"
        fiscal_year = str(result.fiscal_year) if result.fiscal_year is not None else "N/A"

        m = result.metrics
        revenue = str(m.revenue.value) if m.revenue.available and m.revenue.value is not None else "N/A"
        net_income = str(m.net_income.value) if m.net_income.available and m.net_income.value is not None else "N/A"
        total_assets = str(m.total_assets.value) if m.total_assets.available and m.total_assets.value is not None else "N/A"

        def _ratio(rv: "RatioValue") -> str:
            if rv.computable and rv.value is not None:
                return str(round(rv.value, 4))
            return "N/A"

        roe = _ratio(result.roe)
        roa = _ratio(result.roa)
        npm = _ratio(result.net_profit_margin)
        de = _ratio(result.debt_to_equity)

        lines.append(
            f"| {company} | {fiscal_year} | {revenue} | {net_income} | "
            f"{total_assets} | {roe} | {roa} | {npm} | {de} |"
        )

    return "\n".join(lines) + "\n"


def to_markdown(result: AnalysisResult) -> str:
    """Format an AnalysisResult as a structured Markdown report.

    Produces a deterministic, round-trip-stable Markdown document with
    sections for metrics, ratios, year-over-year changes, trend flags,
    MD&A summary, and risk factors.
    """
    lines: list[str] = []

    # Header
    lines.append("# Financial Analysis Report")
    lines.append("")
    lines.append(f"Company: {result.company_name}")
    lines.append(f"Fiscal Year: {result.fiscal_year}")

    # Financial Metrics
    lines.append("")
    lines.append("## Financial Metrics")
    lines.append("")
    lines.append("| Metric | Value | Unit | Available |")
    lines.append("|--------|-------|------|-----------|")
    m = result.metrics
    metric_fields = [
        "revenue", "gross_profit", "operating_income", "net_income",
        "total_assets", "total_liabilities", "shareholders_equity",
        "operating_cash_flow", "investing_cash_flow", "financing_cash_flow",
        "eps", "dividends_per_share",
    ]
    for field_name in metric_fields:
        mv = getattr(m, field_name)
        lines.append(f"| {field_name} | {mv.value} | {mv.unit} | {mv.available} |")

    # Financial Ratios
    lines.append("")
    lines.append("## Financial Ratios")
    lines.append("")
    lines.append("| Ratio | Value | Computable | Reason |")
    lines.append("|-------|-------|------------|--------|")
    ratio_fields = [
        "current_ratio", "quick_ratio", "roe", "roa",
        "net_profit_margin", "debt_to_equity", "interest_coverage",
    ]
    for field_name in ratio_fields:
        rv = getattr(result, field_name)
        reason = rv.uncomputable_reason if rv.uncomputable_reason is not None else ""
        lines.append(f"| {field_name} | {rv.value} | {rv.computable} | {reason} |")

    # Year-over-Year Changes (only if non-empty)
    if result.yoy_changes:
        lines.append("")
        lines.append("## Year-over-Year Changes")
        lines.append("")
        lines.append("| Metric | From Year | To Year | % Change |")
        lines.append("|--------|-----------|---------|----------|")
        for yoy in result.yoy_changes:
            lines.append(
                f"| {yoy.metric_name} | {yoy.from_year} | {yoy.to_year} | {yoy.percentage_change} |"
            )

    # Trend Flags (only if non-empty)
    if result.trend_flags:
        lines.append("")
        lines.append("## Trend Flags")
        lines.append("")
        for tf in result.trend_flags:
            lines.append(f"- {tf.metric_name}: {tf.direction} for {tf.consecutive_years} consecutive years")

    # MD&A Summary (only if present)
    if result.mda_summary is not None:
        lines.append("")
        lines.append("## MD&A Summary")
        lines.append("")
        lines.append(result.mda_summary)

    # Risk Factors (only if non-empty)
    if result.top_risk_factors:
        lines.append("")
        lines.append("## Risk Factors")
        lines.append("")
        for i, risk in enumerate(result.top_risk_factors, start=1):
            lines.append(f"{i}. {risk}")

    lines.append("")
    return "\n".join(lines)
