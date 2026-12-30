"""Pooled daily quantile models with chronological tail calibration."""

from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd

from .features import LABELS, NAMES, Panel, kernel, streaks, windows

ALPHAS = (0.1, 0.5, 0.9)
METHODS = ("LightGBM", "Seasonal naive", "28-day mean")
HORIZON = 28
CAL_DAYS = 56


def ordered(raw):
    q = np.array(raw, dtype=float, copy=True)
    if q.shape[-1] != 3:
        raise ValueError("Expected three quantiles.")
    q = np.maximum(np.nan_to_num(q, nan=0.0, posinf=0.0, neginf=0.0), 0.0)
    # Anchor the median so explanations still describe the point forecast.
    q[..., 0] = np.minimum(q[..., 0], q[..., 1])
    q[..., 2] = np.maximum(q[..., 2], q[..., 1])
    return q


def fit(panel, x, stop):
    usable = np.isfinite(panel.y[:stop]) & ~panel.censored[:stop]
    if not usable.any():
        raise ValueError("No uncensored training observations before calibration.")
    data = lgb.Dataset(
        x[:stop][usable], label=panel.y[:stop][usable], feature_name=NAMES
    )
    params = {
        "objective": "quantile",
        "learning_rate": 0.065,
        "num_leaves": 23,
        "min_data_in_leaf": 22,
        "num_threads": 2,
        "verbosity": -1,
        "deterministic": True,
        "force_col_wise": True,
        "seed": 42,
    }
    return [lgb.train(dict(params, alpha=a), data, num_boost_round=125) for a in ALPHAS]


def plans(panel, start, length, change=0.0, promo=0):
    price = np.broadcast_to(
        panel.price[start - 1] * (1 + change / 100), (length, len(panel.skus))
    ).copy()
    return price, np.full_like(price, promo)


def replay(panel, models, start, price, promo, baselines=True):
    """Recursive forecast. Never consume y[start:] or stockout information from that period."""
    n, count = price.shape
    days = pd.date_range(panel.days[start - 1] + pd.Timedelta(days=1), periods=n)
    y, prices, promos = (
        windows(a[:start])[-1].copy() for a in (panel.y, panel.price, panel.promo)
    )
    streak = streaks(panel.y[:start])[-1].copy()
    seen = np.isfinite(panel.y[:start]).any(axis=0)
    quiet = ~np.any(panel.y[:start] > 0, axis=0)
    seasonal, moving = y.copy(), y.copy()
    raw = np.zeros((3 if baselines else 1, n, count, 3))
    inputs = np.empty((n, count, len(NAMES)))
    for i in range(n):
        features = kernel(
            y[None],
            prices[None],
            promos[None],
            streak[None],
            days[i : i + 1],
            price[i : i + 1],
            promo[i : i + 1],
        )[0]
        inputs[i] = features
        for j, model in enumerate(models):
            raw[0, i, :, j] = model.predict(features, num_threads=1)
        raw[0, i, quiet & seen, :] = 0.0
        pred = np.rint(
            np.maximum(raw[0, i, :, 1], 0.0)
        )  # Match integer sales support in lag features.
        streak = np.where(pred == 0, streak + 1, 0)
        for buf, value in ((y, pred), (prices, price[i]), (promos, promo[i])):
            buf[:, :-1] = buf[:, 1:]
            buf[:, -1] = value
        if baselines:
            for j, buf in enumerate((seasonal, moving), 1):
                avg = np.nansum(buf, 1) / np.maximum(np.isfinite(buf).sum(1), 1)
                v = (
                    np.where(np.isfinite(buf[:, -7]), buf[:, -7], avg)
                    if j == 1
                    else avg
                )
                raw[j, i] = v[:, None]
                buf[:, :-1] = buf[:, 1:]
                buf[:, -1] = v
    return raw, inputs


@dataclass
class Forecaster:
    models: list
    corrections: np.ndarray  # [method, sku, lower/median/upper]

    def forecast(self, panel, start, price, promo, baselines=True):
        q, features = replay(panel, self.models, start, price, promo, baselines)
        full = ordered(q + self.corrections[: len(q), None, :, :])
        all_zero = np.any(np.isfinite(panel.y[:start]), axis=0) & ~np.any(
            panel.y[:start] > 0, axis=0
        )
        full[:, :, all_zero, :] = 0
        return full, features

    def serialize(self):
        return {
            "models": [m.model_to_string() for m in self.models],
            "adjust": self.corrections.tolist(),
        }

    @classmethod
    def restore(cls, payload):
        return cls(
            [lgb.Booster(model_str=s) for s in payload["models"]],
            np.array(payload["adjust"]),
        )


def calibrate(panel: Panel, x, stop, horizon=14, gap=0):
    # The proper fit ends BEFORE the calibration block (and its first embargo).
    first = stop - CAL_DAYS
    if first - gap < 28:
        raise ValueError(
            "Need at least 28 fit days, plus calibration, gap and validation dates."
        )
    models = fit(panel, x, first - gap)
    blocks = []
    for t in range(first, stop, horizon):
        last = min(t + horizon, stop)
        raw, _ = replay(
            panel,
            models,
            t - gap,
            panel.price[t - gap : last],
            panel.promo[t - gap : last],
        )
        blocks.append(raw[:, gap:])
    raw = np.concatenate(blocks, axis=1)
    target = np.where(panel.censored[first:stop], np.nan, panel.y[first:stop])
    residuals = target[None, :, :, None] - raw
    # Estimate each tail on earlier errors for the same SKU. Fallback for sparse histories.
    adjust = np.zeros((3, len(panel.skus), 3))
    for j, alpha in ((0, 0.1), (2, 0.9)):
        for m in range(3):
            pool = residuals[m, :, :, j]
            finite = pool[np.isfinite(pool)]
            for k in range(len(panel.skus)):
                sample = pool[:, k]
                sample = sample[np.isfinite(sample)]
                if len(sample) < 14:
                    sample = finite
                if len(sample):
                    adjust[m, k, j] = np.quantile(
                        sample, alpha, method="lower" if j == 0 else "higher"
                    )
    return Forecaster(models, adjust)


def explain(model, row, prediction):
    import shap

    x = np.asarray(row, dtype=float).reshape(1, -1)
    explainer = shap.TreeExplainer(model)
    phi = np.asarray(explainer.shap_values(x)).reshape(-1)
    base = float(np.asarray(explainer.expected_value).item())
    top = np.argsort(-np.abs(phi), kind="stable")[:5]
    return {
        "base": base,
        "raw": base + float(phi.sum()),
        "p50": float(prediction),
        "other": float(phi.sum() - phi[top].sum()),
        "adjustment": float(prediction - base - phi.sum()),
        "drivers": [
            {
                "key": NAMES[i],
                "name": LABELS[NAMES[i]],
                "value": float(x[0, i]),
                "impact": float(phi[i]),
            }
            for i in top
        ],
    }
