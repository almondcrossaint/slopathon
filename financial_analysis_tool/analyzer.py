"""Analyzer component for the Financial Analysis Tool.

Computes financial ratios, trends, and qualitative summaries from ExtractionResult.
"""

from __future__ import annotations

from financial_analysis_tool.models import (
    AnalysisResult,
    BatchResult,
    ExtractionResult,
    FailedDocument,
    MetricValue,
    RatioValue,
    TrendFlag,
    YoYChange,
)


def _ratio(numerator: MetricValue, denominator: MetricValue, uncomputable_reason: str | None = None) -> RatioValue:
    """Compute a ratio from two MetricValues, handling unavailability and zero denominators."""
    if uncomputable_reason is not None:
        return RatioValue(value=None, computable=False, uncomputable_reason=uncomputable_reason)

    if not numerator.available or numerator.value is None:
        return RatioValue(value=None, computable=False, uncomputable_reason="numerator data not available")

    if not denominator.available or denominator.value is None:
        return RatioValue(value=None, computable=False, uncomputable_reason="denominator data not available")

    if denominator.value == 0:
        return RatioValue(value=None, computable=False, uncomputable_reason="denominator is zero")

    return RatioValue(value=numerator.value / denominator.value, computable=True, uncomputable_reason=None)


def _compute_ratios(extraction: ExtractionResult) -> dict[str, RatioValue]:
    """Compute all financial ratios from an ExtractionResult.

    Returns a dict mapping ratio name to RatioValue.
    """
    # Liquidity ratios
    # current_ratio: current assets / current liabilities — not available separately, use total as proxy
    current_ratio = _ratio(
        extraction.total_assets,
        extraction.total_liabilities,
        uncomputable_reason="current assets/liabilities not available, using total assets/liabilities",
    )

    # quick_ratio: (total_assets - inventories) / total_liabilities — no inventory data
    quick_ratio = RatioValue(
        value=None,
        computable=False,
        uncomputable_reason="inventory data not available",
    )

    # Profitability ratios
    roe = _ratio(extraction.net_income, extraction.shareholders_equity)
    roa = _ratio(extraction.net_income, extraction.total_assets)
    net_profit_margin = _ratio(extraction.net_income, extraction.revenue)

    # Leverage ratios
    debt_to_equity = _ratio(extraction.total_liabilities, extraction.shareholders_equity)

    # interest_coverage: operating_income / interest_expense — no interest_expense data
    interest_coverage = RatioValue(
        value=None,
        computable=False,
        uncomputable_reason="interest expense not available",
    )

    return {
        "current_ratio": current_ratio,
        "quick_ratio": quick_ratio,
        "roe": roe,
        "roa": roa,
        "net_profit_margin": net_profit_margin,
        "debt_to_equity": debt_to_equity,
        "interest_coverage": interest_coverage,
    }


def _summarize_mda(mda_text: str | None) -> str | None:
    """Return a summary of the MD&A section, truncated to 500 words if necessary."""
    if mda_text is None:
        return None
    words = mda_text.split()
    if len(words) <= 500:
        return mda_text
    return " ".join(words[:500]) + "..."


def _extract_risk_factors(risk_factors_text: str | None) -> list[str]:
    """Extract up to 5 risk factors from the Risk Factors section text."""
    import re

    if risk_factors_text is None:
        return []

    lines = risk_factors_text.splitlines()
    factors: list[str] = []
    current: list[str] = []

    numbered = re.compile(r"^\s*\d+\.\s+")
    bulleted = re.compile(r"^\s*[•\-\*]\s+")

    structured = any(numbered.match(l) or bulleted.match(l) for l in lines)

    if structured:
        for line in lines:
            if numbered.match(line) or bulleted.match(line):
                if current:
                    text = " ".join(current).strip()
                    if text:
                        factors.append(text)
                current = [re.sub(r"^\s*(\d+\.|[•\-\*])\s*", "", line).strip()]
            else:
                stripped = line.strip()
                if stripped:
                    current.append(stripped)
        if current:
            text = " ".join(current).strip()
            if text:
                factors.append(text)
    else:
        paragraphs = re.split(r"\n\s*\n", risk_factors_text)
        factors = [p.strip() for p in paragraphs if p.strip()]

    return factors[:5]


_METRIC_NAMES = [
    "revenue",
    "gross_profit",
    "operating_income",
    "net_income",
    "total_assets",
    "total_liabilities",
    "shareholders_equity",
    "operating_cash_flow",
    "investing_cash_flow",
    "financing_cash_flow",
    "eps",
    "dividends_per_share",
]


def compute_yoy_changes(extractions: list[ExtractionResult]) -> list[YoYChange]:
    """Compute year-over-year percentage changes for each financial metric.

    Takes a list of ExtractionResult objects (potentially from different fiscal years),
    sorts them by fiscal_year ascending (skipping any with fiscal_year=None), and for
    each consecutive pair computes the YoY percentage change for each metric.

    percentage_change = (to_value - from_value) / abs(from_value) * 100
    If from_value is 0 or either value is unavailable, percentage_change = None.
    """
    # Filter out extractions without a fiscal year and sort ascending
    dated = sorted(
        [e for e in extractions if e.fiscal_year is not None],
        key=lambda e: e.fiscal_year,  # type: ignore[arg-type]
    )

    changes: list[YoYChange] = []

    for from_ext, to_ext in zip(dated, dated[1:]):
        from_year: int = from_ext.fiscal_year  # type: ignore[assignment]
        to_year: int = to_ext.fiscal_year  # type: ignore[assignment]

        for metric_name in _METRIC_NAMES:
            from_metric: MetricValue = getattr(from_ext, metric_name)
            to_metric: MetricValue = getattr(to_ext, metric_name)

            if (
                not from_metric.available
                or from_metric.value is None
                or not to_metric.available
                or to_metric.value is None
                or from_metric.value == 0
            ):
                pct_change = None
            else:
                pct_change = (to_metric.value - from_metric.value) / abs(from_metric.value) * 100

            changes.append(
                YoYChange(
                    metric_name=metric_name,
                    from_year=from_year,
                    to_year=to_year,
                    percentage_change=pct_change,
                )
            )

    return changes


def compute_trend_flags(yoy_changes: list[YoYChange]) -> list[TrendFlag]:
    """Identify metrics with 3+ consecutive years of growth or decline.

    Groups YoYChange entries by metric_name, sorts by from_year, then walks through
    the changes tracking consecutive streaks of growth (percentage_change > 0) or
    decline (percentage_change < 0). None values break the streak.

    Emits a TrendFlag for each non-overlapping streak of 3+ consecutive changes.
    consecutive_years = number of consecutive YoY changes in the streak.
    """
    from collections import defaultdict

    by_metric: dict[str, list[YoYChange]] = defaultdict(list)
    for change in yoy_changes:
        by_metric[change.metric_name].append(change)

    flags: list[TrendFlag] = []

    for metric_name, changes in by_metric.items():
        sorted_changes = sorted(changes, key=lambda c: c.from_year)

        streak_len = 0
        streak_dir: str | None = None

        for change in sorted_changes:
            pct = change.percentage_change

            if pct is None:
                # Streak broken — emit if long enough
                if streak_len >= 3 and streak_dir is not None:
                    flags.append(TrendFlag(
                        metric_name=metric_name,
                        direction=streak_dir,  # type: ignore[arg-type]
                        consecutive_years=streak_len,
                    ))
                streak_len = 0
                streak_dir = None
            elif pct > 0:
                direction = "growth"
                if streak_dir == direction:
                    streak_len += 1
                else:
                    # Direction changed — emit previous streak if long enough
                    if streak_len >= 3 and streak_dir is not None:
                        flags.append(TrendFlag(
                            metric_name=metric_name,
                            direction=streak_dir,  # type: ignore[arg-type]
                            consecutive_years=streak_len,
                        ))
                    streak_len = 1
                    streak_dir = direction
            elif pct < 0:
                direction = "decline"
                if streak_dir == direction:
                    streak_len += 1
                else:
                    if streak_len >= 3 and streak_dir is not None:
                        flags.append(TrendFlag(
                            metric_name=metric_name,
                            direction=streak_dir,  # type: ignore[arg-type]
                            consecutive_years=streak_len,
                        ))
                    streak_len = 1
                    streak_dir = direction
            else:
                # pct == 0: no change — treat as breaking the streak
                if streak_len >= 3 and streak_dir is not None:
                    flags.append(TrendFlag(
                        metric_name=metric_name,
                        direction=streak_dir,  # type: ignore[arg-type]
                        consecutive_years=streak_len,
                    ))
                streak_len = 0
                streak_dir = None

        # End of changes — emit final streak if long enough
        if streak_len >= 3 and streak_dir is not None:
            flags.append(TrendFlag(
                metric_name=metric_name,
                direction=streak_dir,  # type: ignore[arg-type]
                consecutive_years=streak_len,
            ))

    return flags


def analyze(extraction: ExtractionResult, extractions: list[ExtractionResult] | None = None) -> AnalysisResult:
    """Analyze a single ExtractionResult and return an AnalysisResult.

    Args:
        extraction: The primary ExtractionResult to analyze.
        extractions: Optional list of ExtractionResult objects from multiple fiscal years
                     for the same company. When provided, year-over-year changes are computed
                     and populated in the returned AnalysisResult.
    """
    ratios = _compute_ratios(extraction)

    yoy_changes = compute_yoy_changes(extractions) if extractions is not None else []
    trend_flags = compute_trend_flags(yoy_changes)

    return AnalysisResult(
        company_name=extraction.company_name,
        fiscal_year=extraction.fiscal_year,
        source=extraction.source,
        metrics=extraction,
        current_ratio=ratios["current_ratio"],
        quick_ratio=ratios["quick_ratio"],
        roe=ratios["roe"],
        roa=ratios["roa"],
        net_profit_margin=ratios["net_profit_margin"],
        debt_to_equity=ratios["debt_to_equity"],
        interest_coverage=ratios["interest_coverage"],
        yoy_changes=yoy_changes,
        trend_flags=trend_flags,
        mda_summary=_summarize_mda(extraction.mda_text),
        top_risk_factors=_extract_risk_factors(extraction.risk_factors_text),
        errors=[],
    )


def analyze_batch(extractions: list[ExtractionResult]) -> BatchResult:
    """Analyze a batch of ExtractionResults independently.

    Each extraction is processed via analyze(). Failures are collected as
    FailedDocument entries without interrupting the remaining documents.
    comparative_table is left as None here; it is populated by Report_Generator.
    """
    successful: list[AnalysisResult] = []
    failed: list[FailedDocument] = []

    for extraction in extractions:
        try:
            result = analyze(extraction)
            successful.append(result)
        except Exception as e:
            failed.append(FailedDocument(source=extraction.source, error=str(e)))

    return BatchResult(successful=successful, failed=failed, comparative_table=None)
