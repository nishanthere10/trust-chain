from __future__ import annotations

import pytest

from scripts.bench_scenarios import p50, p95


def test_p50_uses_arithmetic_median_for_even_and_odd_samples() -> None:
    assert p50([1, 3, 5]) == 3
    assert p50([1, 2, 3, 4]) == 2.5


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([7], 7),
        ([1, 2], 2),
        ([1, 2, 3, 4, 5], 5),
        (list(range(1, 11)), 10),
    ],
)
def test_p95_uses_nearest_rank_for_small_and_ten_samples(values, expected) -> None:
    assert p95(values) == expected


def test_percentiles_reject_empty_samples() -> None:
    with pytest.raises(ValueError, match="at least one observation"):
        p50([])
    with pytest.raises(ValueError, match="at least one observation"):
        p95([])
