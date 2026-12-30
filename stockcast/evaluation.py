"""Time splits on distinct dates, fold-local scales and held-out predictions only."""

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_pinball_loss
from sklearn.model_selection import TimeSeriesSplit

from .features import Panel
from .model import ALPHAS, CAL_DAYS, METHODS, calibrate


def scores(rows):
    y = rows.actual.to_numpy()
    point = rows.p50.to_numpy()
    error = np.abs(y - point)
    denominator = float(np.sum(np.abs(y)))
    scales = rows.scale.to_numpy()
    valid = np.isfinite(scales) & (scales > 0)
    losses = [
        float(mean_pinball_loss(y, rows[k], alpha=a))
        for k, a in zip(("p10", "p50", "p90"), ALPHAS)
    ]
    return {
        "n": len(rows),
        "mae": float(mean_absolute_error(y, point)),
        "wape": float(error.sum() / denominator) if denominator else None,
        "mase": float(np.mean(error[valid] / scales[valid])) if valid.any() else None,
        "scaled_n": int(valid.sum()),
        "pinball": float(np.mean(losses)),
        "pinball10": losses[0],
        "pinball50": losses[1],
        "pinball90": losses[2],
        "coverage": float(((rows.p10 <= y) & (y <= rows.p90)).mean()),
    }


def summarize(rows):
    return {name: scores(group) for name, group in rows.groupby("method", sort=False)}


def split_dates(days, folds, horizon, gap):
    need = 28 + CAL_DAYS + 2 * gap + folds * horizon
    if len(days) < need:
        raise ValueError(
            f"Need {need} calendar days for this configuration. Found {len(days)}."
        )
    yield from TimeSeriesSplit(n_splits=folds, test_size=horizon, gap=gap).split(days)


def backtest(data, folds=3, horizon=14, gap=0):
    panel = Panel.from_frame(data)
    x = panel.features()
    results, boundaries = [], []
    for fold, (train, test) in enumerate(
        split_dates(panel.days, folds, horizon, gap), 1
    ):
        stop, end = train[-1] + 1, test[-1] + 1
        engine = calibrate(panel, x, stop, horizon, gap)
        forecast, _ = engine.forecast(
            panel, stop, panel.price[stop:end], panel.promo[stop:end]
        )
        hist = panel.y[:stop]
        diffs = np.abs(hist[7:] - hist[:-7])
        counts = np.isfinite(diffs).sum(0)
        scales = np.nansum(diffs, 0) / np.maximum(counts, 1)
        ti, si = np.where(np.isfinite(panel.y[test]))
        if len(ti) == 0:
            raise ValueError(
                f"No sales records in test fold {fold}. Include zero-sales dates explicitly."
            )
        for m, method in enumerate(METHODS):
            lo, mid, hi = forecast[m, gap + ti, si].T
            actual = panel.y[test[ti], si]
            flags = np.where(
                actual > hi,
                "unexpected spike",
                np.where(actual < lo, "unexpected drop", ""),
            )
            results.append(
                pd.DataFrame(
                    {
                        "fold": fold,
                        "method": method,
                        "date": panel.days[test[ti]],
                        "sku": np.asarray(panel.skus)[si],
                        "actual": actual,
                        "p10": lo,
                        "p50": mid,
                        "p90": hi,
                        "scale": scales[si],
                        "anomaly": flags,
                        "stockout": panel.censored[test[ti], si],
                    }
                )
            )
        boundaries.append(
            {
                "fold": fold,
                "fit_end": str(panel.days[stop - CAL_DAYS - gap - 1].date()),
                "train_end": str(panel.days[stop - 1].date()),
                "test_start": str(panel.days[test[0]].date()),
                "test_end": str(panel.days[test[-1]].date()),
                "gap": gap,
            }
        )
    return pd.concat(results, ignore_index=True), boundaries
