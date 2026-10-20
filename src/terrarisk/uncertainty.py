"""Conditional sensitivity simulations, deliberately distinct from confidence intervals."""

import numpy as np
import pandas as pd


def allocation_sensitivity(rows: pd.DataFrame, draws: int = 2000, concentration: float = 20,
                           stress_fraction: float = .1, seed: int = 42) -> dict:
    if not 100 <= draws <= 10000 or not 1 <= concentration <= 100 or not 0 <= stress_fraction <= 1:
        raise ValueError("Invalid simulation parameters")
    rng = np.random.default_rng(seed)
    proportions = rows.overlap_fraction.to_numpy(float)
    if not np.isfinite(proportions).all() or ((proportions < 0) | (proportions > 1)).any():
        raise ValueError("Overlap fractions must lie in [0, 1]")
    simulation = np.zeros(draws)
    for row, fraction in zip(rows.itertuples(), proportions, strict=True):
        if fraction == 0 or row.originations == 0:
            continue
        share = np.ones(draws) if fraction == 1 else rng.beta(
            fraction * concentration, (1 - fraction) * concentration, size=draws)
        # Conservative joint movement inside public rounding bounds, not independent loan noise.
        amount = rng.uniform(row.amount_lower, row.amount_upper, size=draws)
        simulation += share * amount
    q = np.quantile(simulation, [.05, .5, .95])
    return {
        "kind": "conditional_assumption_sensitivity", "seed": seed, "draws": draws,
        "concentration": concentration, "stress_fraction": stress_fraction,
        "allocated_lending_p05_p50_p95": q.tolist(),
        "illustrative_stress_amount_p05_p50_p95": (q * stress_fraction).tolist(),
        "interpretation": "Simulation quantiles conditional on assumptions; not a confidence interval or loss forecast",
        "assumptions": [
            "Mean within-tract lending share equals circular-buffer area share",
            "Beta dispersion concentration is user assumed, not fitted to collateral locations",
            "Tracts are simulated independently; this omits correlated spatial allocation error",
            "Aggregate public loan rounding moves jointly inside +/- $5,000 per origination",
            "Stress fraction is a hypothetical multiplier on a lending proxy, not PD, LGD, or a damage estimate",
            "Sensor miss rates, cloud effects, and true property locations remain unidentified",
        ],
    }
