"""Train, package diagnostics and simulate changes without writing to the database."""

import pandas as pd

from .evaluation import backtest, summarize
from .features import Panel
from .inventory import reorder
from .model import HORIZON, calibrate, explain, plans


def forecast_rows(days, values):
    return [
        {"date": str(day.date()), "p10": float(lo), "p50": float(mid), "p90": float(hi)}
        for day, (lo, mid, hi) in zip(days, values)
    ]


def run(data, config, is_demo):
    rows, boundaries = backtest(data, **config)
    panel = Panel.from_frame(data)
    stop = len(panel.days)
    engine = calibrate(panel, panel.features(), stop, HORIZON)
    prices, promos = plans(panel, stop, HORIZON)
    q, _ = engine.forecast(panel, stop, prices, promos, False)
    future = pd.date_range(panel.days[-1] + pd.Timedelta(days=1), periods=HORIZON)
    items = []
    for k, sku in enumerate(panel.skus):
        history = rows[(rows.method == "LightGBM") & (rows.sku == sku)].copy()
        history["date"] = history.date.dt.strftime("%Y-%m-%d")
        history = history[
            ["date", "actual", "p10", "p50", "p90", "anomaly", "stockout"]
        ].to_dict("records")
        sample = data[data.sku == sku]
        # Inventory is not part of a daily sales file. Separate illustrative levels for demo SKUs.
        stock = (
            round(float(sample.units_sold.tail(28).mean()) * [4, 7, 9, 5, 8, 6][k % 6])
            if is_demo
            else 0
        )
        items.append(
            {
                "sku": sku,
                "product": sample["product"].iloc[-1] or sku,
                "pattern": sample.pattern.iloc[-1],
                "price": float(prices[0, k]),
                "on_hand": stock,
                "plan": reorder(q[0, :, k], on_hand=stock),
                "history": history,
                "forecast": forecast_rows(future, q[0, :, k]),
            }
        )
    return (
        {
            "items": items,
            "config": config,
            "metrics": summarize(rows),
            "folds": [
                {**f, "metrics": summarize(rows[rows.fold == f["fold"]])}
                for f in boundaries
            ],
        },
        engine,
        rows,
    )


def simulate(
    panel,
    engine,
    sku,
    unit_price_change_pct,
    promo_flag,
    forecast_date=None,
    **inventory,
):
    if sku not in panel.skus:
        raise KeyError("Unknown SKU.")
    k = panel.skus.index(sku)
    # One SKU at a time. Fitted models are shared, feature histories are independent.
    p = Panel(
        panel.days,
        [sku],
        *(a[:, k : k + 1] for a in (panel.y, panel.price, panel.promo, panel.censored)),
    )
    local = type(engine)(engine.models, engine.corrections[:, k : k + 1])
    start = len(p.days)
    prices, promos = plans(p, start, HORIZON, unit_price_change_pct, promo_flag)
    q, x = local.forecast(p, start, prices, promos, False)
    future = pd.date_range(p.days[-1] + pd.Timedelta(days=1), periods=HORIZON)
    idx = 0 if forecast_date is None else (pd.Timestamp(forecast_date) - future[0]).days
    if not 0 <= idx < HORIZON:
        raise ValueError("Choose a date within the forecast.")
    bands = q[0, :, 0]
    return {
        "sku": sku,
        "price": float(prices[0, 0]),
        "forecast": forecast_rows(future, bands),
        "plan": reorder(bands, **inventory),
        "explanation": dict(
            date=str(future[idx].date()),
            **explain(local.models[1], x[idx, 0], bands[idx, 1]),
        ),
    }
