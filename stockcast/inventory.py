"""Cost-based single replenishment decision for cumulative lead-time demand."""

import math

import numpy as np

from .model import ordered


def reorder(bands, lead_time_days=7, on_hand=0, holding_cost=1.0, stockout_cost=5.0):
    if (
        not 1 <= lead_time_days <= len(bands)
        or on_hand < 0
        or min(holding_cost, stockout_cost) <= 0
    ):
        raise ValueError("Invalid lead time, stock or costs.")
    lo, mid, hi = ordered(bands[:lead_time_days]).sum(axis=0)
    # Piecewise-linear quantile function, truncated lower tail and nonnegative upper increment.
    # Multiplying hi by a constant preserves monotonicity under longer lead times.
    probability = [0.0, 0.1, 0.5, 0.9, 1.0]
    demand = [0.0, lo, mid, hi, hi * 1.25]
    service = stockout_cost / (holding_cost + stockout_cost)
    target = float(np.interp(service, probability, demand))
    # Invert the quantile curve, taking the upper end of flat segments for P(D <= stock).
    cdf = float(np.interp(on_hand, demand, probability))
    risk = max(0.0, 1 - cdf)
    return {
        "order": max(0, math.ceil(target) - on_hand),
        "target": math.ceil(target),
        "safety": max(0, math.ceil(target - mid)),
        "service": service,
        "risk": risk,
        "tier": "High" if risk >= 0.5 else "Medium" if risk >= 0.2 else "Low",
        "p10": float(lo),
        "p50": float(mid),
        "p90": float(hi),
    }
