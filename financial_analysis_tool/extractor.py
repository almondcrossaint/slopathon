"""Financial data extractor for structured documents."""

from __future__ import annotations

import re

from .models import ExtractionResult, MetricValue, StructuredDocument

_NOT_FOUND = MetricValue(value=None, unit=None, available=False, unavailable_reason="not found in document")

# USD → INR exchange rate (approximate mid-market rate as of March 15, 2026)
_USD_TO_INR = 85.50

# Regex to capture a number (with optional commas, parentheses for negatives, decimal)
_NUM = r"[\s:$]*([\(\-]?\s*[\d,]+(?:\.\d+)?\s*\)?)(?:\s*(million|billion|thousand))?"

_SECTION_HEADERS = (
    r"(?:item\s+\d|management|risk factors|quantitative|financial statements|"
    r"controls and procedures|legal proceedings|market for|selected financial)"
)


def _parse_number(raw: str) -> float | None:
    """Convert a raw matched string to float, handling commas and parentheses (negatives)."""
    raw = raw.strip().replace(",", "").replace(" ", "")
    negative = raw.startswith("(") and raw.endswith(")")
    raw = raw.strip("()")
    try:
        val = float(raw)
        return -val if negative else val
    except ValueError:
        return None


def _find_metric(text: str, patterns: list[str]) -> MetricValue:
    """Search for the first matching pattern and return a MetricValue."""
    for pat in patterns:
        m = re.search(pat + _NUM, text, re.IGNORECASE)
        if m:
            raw_val = m.group(1)
            multiplier_str = m.group(2)
            value = _parse_number(raw_val)
            if value is None:
                continue
            multiplier = 1.0
            unit = "INR"
            if multiplier_str:
                ms = multiplier_str.lower()
                if ms == "billion":
                    multiplier = 1_000_000_000
                    unit = "INR (converted from USD billions)"
                elif ms == "million":
                    multiplier = 1_000_000
                    unit = "INR (converted from USD millions)"
                elif ms == "thousand":
                    multiplier = 1_000
                    unit = "INR (converted from USD thousands)"
            return MetricValue(value=value * multiplier * _USD_TO_INR, unit=unit, available=True, unavailable_reason=None)
    return _NOT_FOUND


def _extract_section(text: str, start_patterns: list[str]) -> str | None:
    """Extract text from the first matching start pattern to the next major section header."""
    for pat in start_patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            start = m.start()
            # Find the next major section header after the match
            end_m = re.search(_SECTION_HEADERS, text[m.end():], re.IGNORECASE)
            end = m.end() + end_m.start() if end_m else len(text)
            return text[start:end].strip()
    return None


def extract(doc: StructuredDocument) -> ExtractionResult:
    """Extract financial metrics and qualitative sections from a StructuredDocument."""
    text = doc.raw_text

    revenue = _find_metric(text, [
        r"total\s+revenue",
        r"net\s+revenue",
        r"revenue",
    ])

    gross_profit = _find_metric(text, [r"gross\s+profit"])

    operating_income = _find_metric(text, [
        r"income\s+from\s+operations",
        r"operating\s+income",
    ])

    net_income = _find_metric(text, [
        r"net\s+earnings",
        r"net\s+income",
    ])

    total_assets = _find_metric(text, [r"total\s+assets"])

    total_liabilities = _find_metric(text, [r"total\s+liabilities"])

    shareholders_equity = _find_metric(text, [
        r"stockholders['\u2019]?\s+equity",
        r"shareholders['\u2019]?\s+equity",
        r"total\s+equity",
    ])

    operating_cash_flow = _find_metric(text, [
        r"cash\s+from\s+operations",
        r"operating\s+activities",
    ])

    investing_cash_flow = _find_metric(text, [r"investing\s+activities"])

    financing_cash_flow = _find_metric(text, [r"financing\s+activities"])

    eps = _find_metric(text, [
        r"basic\s+eps",
        r"diluted\s+eps",
        r"earnings\s+per\s+share",
    ])

    dividends_per_share = _find_metric(text, [r"dividends\s+per\s+share"])

    mda_text = _extract_section(text, [
        r"management['\u2019]?s\s+discussion\s+and\s+analysis",
        r"management['\u2019]?s\s+discussion",
    ])

    risk_factors_text = _extract_section(text, [r"risk\s+factors"])

    return ExtractionResult(
        source=doc.source,
        company_name=doc.company_name,
        fiscal_year=doc.fiscal_year,
        revenue=revenue,
        gross_profit=gross_profit,
        operating_income=operating_income,
        net_income=net_income,
        total_assets=total_assets,
        total_liabilities=total_liabilities,
        shareholders_equity=shareholders_equity,
        operating_cash_flow=operating_cash_flow,
        investing_cash_flow=investing_cash_flow,
        financing_cash_flow=financing_cash_flow,
        eps=eps,
        dividends_per_share=dividends_per_share,
        mda_text=mda_text,
        risk_factors_text=risk_factors_text,
    )
