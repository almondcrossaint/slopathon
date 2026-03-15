"""Property-based tests for trend flagging.

**Validates: Requirements 4.2**

Property 3: A metric flagged as trending must have ≥3 consecutive years of
monotonic change in the same direction.
"""

from __future__ import annotations

from collections import defaultdict

from hypothesis import given, settings
from hypothesis import strategies as st

from financial_analysis_tool.analyzer import compute_trend_flags
from financial_analysis_tool.models import TrendFlag, YoYChange


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# A small set of metric names to encourage collisions (same metric, multiple years)
st_metric_name = st.sampled_from([
    "revenue", "net_income", "total_assets", "eps", "operating_cash_flow"
])

# percentage_change can be positive, negative, zero, or None
st_pct_change = st.one_of(
    st.none(),
    st.just(0.0),
    st.floats(min_value=0.001, max_value=1000.0, allow_nan=False, allow_infinity=False),
    st.floats(min_value=-1000.0, max_value=-0.001, allow_nan=False, allow_infinity=False),
)

st_yoy_change = st.builds(
    YoYChange,
    metric_name=st_metric_name,
    from_year=st.integers(min_value=2000, max_value=2020),
    to_year=st.integers(min_value=2001, max_value=2021),
    percentage_change=st_pct_change,
)


def _build_consecutive_changes(metric: str, n: int, direction: str, start_year: int = 2000) -> list[YoYChange]:
    """Build n consecutive YoYChange entries for a metric in the given direction."""
    sign = 1.0 if direction == "growth" else -1.0
    return [
        YoYChange(
            metric_name=metric,
            from_year=start_year + i,
            to_year=start_year + i + 1,
            percentage_change=sign * (i + 1) * 5.0,
        )
        for i in range(n)
    ]


# ---------------------------------------------------------------------------
# Helper: reconstruct streaks from raw YoYChange list (mirrors analyzer logic)
# ---------------------------------------------------------------------------

def _compute_streaks(changes: list[YoYChange]) -> dict[str, list[tuple[str, int]]]:
    """Return {metric_name: [(direction, streak_len), ...]} for all completed streaks."""
    by_metric: dict[str, list[YoYChange]] = defaultdict(list)
    for c in changes:
        by_metric[c.metric_name].append(c)

    result: dict[str, list[tuple[str, int]]] = {}

    for metric, metric_changes in by_metric.items():
        sorted_changes = sorted(metric_changes, key=lambda c: c.from_year)
        streaks: list[tuple[str, int]] = []
        streak_len = 0
        streak_dir: str | None = None

        def _flush() -> None:
            nonlocal streak_len, streak_dir
            if streak_len >= 3 and streak_dir is not None:
                streaks.append((streak_dir, streak_len))
            streak_len = 0
            streak_dir = None

        for change in sorted_changes:
            pct = change.percentage_change
            if pct is None or pct == 0.0:
                _flush()
            elif pct > 0:
                if streak_dir == "growth":
                    streak_len += 1
                else:
                    _flush()
                    streak_len = 1
                    streak_dir = "growth"
            else:  # pct < 0
                if streak_dir == "decline":
                    streak_len += 1
                else:
                    _flush()
                    streak_len = 1
                    streak_dir = "decline"

        _flush()
        result[metric] = streaks

    return result


# ---------------------------------------------------------------------------
# Property tests
# ---------------------------------------------------------------------------

@given(st.lists(st_yoy_change, min_size=0, max_size=30))
@settings(max_examples=300)
def test_every_trend_flag_has_valid_streak(yoy_changes: list[YoYChange]) -> None:
    """Property 3a: Every TrendFlag must correspond to a streak of ≥3 consecutive
    same-direction changes, and consecutive_years must equal the actual streak length.

    **Validates: Requirements 4.2**
    """
    flags = compute_trend_flags(yoy_changes)
    expected_streaks = _compute_streaks(yoy_changes)

    for flag in flags:
        assert flag.consecutive_years >= 3, (
            f"TrendFlag for '{flag.metric_name}' has consecutive_years={flag.consecutive_years} < 3"
        )
        assert flag.direction in ("growth", "decline"), (
            f"TrendFlag direction must be 'growth' or 'decline', got '{flag.direction}'"
        )

        # The flag's (direction, consecutive_years) must appear in the expected streaks
        metric_streaks = expected_streaks.get(flag.metric_name, [])
        assert (flag.direction, flag.consecutive_years) in metric_streaks, (
            f"TrendFlag({flag.metric_name}, {flag.direction}, {flag.consecutive_years}) "
            f"not found in expected streaks {metric_streaks}"
        )


@given(st.lists(st_yoy_change, min_size=0, max_size=30))
@settings(max_examples=300)
def test_no_flag_for_fewer_than_3_consecutive(yoy_changes: list[YoYChange]) -> None:
    """Property 3b: No TrendFlag should be emitted for a metric with fewer than 3
    consecutive same-direction changes.

    **Validates: Requirements 4.2**
    """
    flags = compute_trend_flags(yoy_changes)
    expected_streaks = _compute_streaks(yoy_changes)

    # All flags must come from streaks of length >= 3
    for flag in flags:
        assert flag.consecutive_years >= 3, (
            f"Flag emitted with consecutive_years={flag.consecutive_years} < 3 "
            f"for metric '{flag.metric_name}'"
        )

    # Verify no extra flags exist beyond what the expected streaks dictate
    flag_counts: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for flag in flags:
        flag_counts[flag.metric_name].append((flag.direction, flag.consecutive_years))

    for metric, flag_list in flag_counts.items():
        expected = expected_streaks.get(metric, [])
        for item in flag_list:
            assert item in expected, (
                f"Unexpected flag {item} for metric '{metric}'; expected streaks: {expected}"
            )


@given(
    metric=st_metric_name,
    n=st.integers(min_value=3, max_value=10),
    direction=st.sampled_from(["growth", "decline"]),
    start_year=st.integers(min_value=2000, max_value=2015),
)
@settings(max_examples=200)
def test_n_consecutive_same_direction_produces_flag(
    metric: str, n: int, direction: str, start_year: int
) -> None:
    """Property 3c: A sequence of N consecutive same-direction changes (N >= 3) for a
    metric must produce at least one TrendFlag for that metric with the correct direction
    and consecutive_years >= 3.

    **Validates: Requirements 4.2**
    """
    changes = _build_consecutive_changes(metric, n, direction, start_year)
    flags = compute_trend_flags(changes)

    matching = [
        f for f in flags
        if f.metric_name == metric and f.direction == direction
    ]

    assert len(matching) >= 1, (
        f"Expected at least one TrendFlag for metric='{metric}', direction='{direction}' "
        f"with n={n} consecutive changes, but got none. flags={flags}"
    )

    best = max(matching, key=lambda f: f.consecutive_years)
    assert best.consecutive_years >= 3, (
        f"Best matching flag has consecutive_years={best.consecutive_years} < 3"
    )
    assert best.consecutive_years == n, (
        f"Expected consecutive_years={n}, got {best.consecutive_years}"
    )
