"""Paired bootstrap 95% CI and exact two-sided binomial sign test for version comparisons."""
from __future__ import annotations

from typing import Any, Dict, Sequence, Tuple

import numpy as np
from scipy.stats import binomtest


def paired_bootstrap_ci(
    a: Sequence[float],
    b: Sequence[float],
    *,
    n_boot: int = 10_000,
    seed: int = 20261130,
    scale: float = 100.0,
) -> Tuple[float, float, float]:
    """Return (mean_diff, ci_lo, ci_hi) for (a - b) * scale using deterministic bootstrap."""
    arr_a = np.asarray(a, dtype=np.float64)
    arr_b = np.asarray(b, dtype=np.float64)
    assert len(arr_a) == len(arr_b) and len(arr_a) > 0, "Paired arrays must match and be non-empty"
    diff = (arr_a - arr_b) * scale
    mean_diff = float(diff.mean())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(diff), size=(n_boot, len(diff)))
    boot_means = diff[idx].mean(axis=1)
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    return round(mean_diff, 2), round(float(lo), 2), round(float(hi), 2)


def exact_sign_test(a: Sequence[bool | int], b: Sequence[bool | int]) -> Tuple[int, int, float]:
    """Two-sided exact binomial sign test for binary outcomes (a vs b).

    Returns (fixed, broken, p_value) where fixed = sum(a & ~b), broken = sum(~a & b).
    """
    ba = [bool(x) for x in a]
    bb = [bool(x) for x in b]
    assert len(ba) == len(bb)
    fixed = sum(1 for x, y in zip(ba, bb) if x and not y)
    broken = sum(1 for x, y in zip(ba, bb) if not x and y)
    n_disc = fixed + broken
    if n_disc == 0:
        return 0, 0, 1.0
    p_val = float(binomtest(fixed, n_disc, p=0.5, alternative="two-sided").pvalue)
    return fixed, broken, p_val


def compare_binary_runs(
    rows_new: Sequence[Dict[str, Any]],
    rows_base: Sequence[Dict[str, Any]],
    *,
    id_key: str = "id",
    metric_fn,
    n_boot: int = 10_000,
    seed: int = 20261130,
) -> Dict[str, Any]:
    """Paired statistical comparison between two per-question result lists."""
    map_new = {r[id_key]: bool(metric_fn(r)) for r in rows_new}
    map_base = {r[id_key]: bool(metric_fn(r)) for r in rows_base}
    common_ids = [r[id_key] for r in rows_base if r[id_key] in map_new]
    assert len(common_ids) == len(map_base) == len(map_new), "Question ID sets must match"
    a = [1 if map_new[i] else 0 for i in common_ids]
    b = [1 if map_base[i] else 0 for i in common_ids]
    diff, lo, hi = paired_bootstrap_ci(a, b, n_boot=n_boot, seed=seed, scale=100.0)
    fixed, broken, p_val = exact_sign_test(a, b)
    fixed_ids = [i for i in common_ids if map_new[i] and not map_base[i]]
    broken_ids = [i for i in common_ids if not map_new[i] and map_base[i]]
    return {
        "n": len(common_ids),
        "base_pct": round(100.0 * sum(b) / len(b), 2),
        "new_pct": round(100.0 * sum(a) / len(a), 2),
        "diff_pp": diff,
        "ci95": [lo, hi],
        "fixed": fixed,
        "broken": broken,
        "p_value": round(p_val, 6),
        "significant_p05": p_val < 0.05,
        "fixed_ids": fixed_ids,
        "broken_ids": broken_ids,
    }
