"""One kernel for training and recursive inference. No target column at t is accepted."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

LABELS = {
    "lag_1": "Yesterday's sales",
    "lag_7": "Sales last week",
    "lag_14": "Sales two weeks ago",
    "lag_28": "Sales four weeks ago",
    "mean_7": "7-day average",
    "std_7": "7-day variability",
    "mean_28": "28-day average",
    "std_28": "28-day variability",
    "weekday_mean": "Same weekday average",
    "regular_mean": "Non-promo average",
    "zero_streak": "Days without sales",
    "zero_share": "Zero-sales frequency",
    "weekday": "Day of week",
    "weekend": "Weekend",
    "month": "Month",
    "week_sin": "Weekly cycle (sin)",
    "week_cos": "Weekly cycle (cos)",
    "year_sin": "Annual cycle (sin)",
    "year_cos": "Annual cycle (cos)",
    "price_ratio": "Price vs. yesterday",
    "relative_price": "Price vs. 28-day high",
    "promo_flag": "Planned promotion",
    "recent_promo": "Recent promotions",
    "unit_price": "Planned price",
}
NAMES = list(LABELS)


def _moments(x):
    finite = np.isfinite(x)
    n = np.maximum(finite.sum(-1), 1)
    avg = np.where(finite, x, 0.0).sum(-1) / n
    std = np.sqrt(np.where(finite, (x - avg[..., None]) ** 2, 0.0).sum(-1) / n)
    return avg, std


def kernel(y, prices, promos, streak, days, price, promo):
    """Last axis of each history ends at t-1. Days, price and promo are plans."""
    avg7, std7 = _moments(y[..., -7:])
    avg, std = _moments(y)
    weekday_mean = _moments(y[..., ::7])[0]
    regular = _moments(np.where(promos == 0, y, np.nan))[0]
    seen = np.maximum(np.isfinite(y).sum(-1), 1)
    zero_share = (y == 0).sum(-1) / seen
    recent_promo = _moments(promos)[0]
    dow = np.asarray(days.dayofweek)[:, None]
    phase = np.asarray(days.dayofyear)[:, None] * (2 * np.pi / 365.25)
    high = np.max(np.where(np.isfinite(prices), prices, 0.0), -1)

    def ratio(reference):
        return np.divide(
            price,
            np.maximum(reference, 1e-12),
            out=np.ones_like(price, dtype=float),
            where=reference > 0,
        )

    values = [
        *(np.nan_to_num(y[..., -k], nan=0.0) for k in (1, 7, 14, 28)),
        avg7,
        std7,
        avg,
        std,
        weekday_mean,
        regular,
        streak,
        zero_share,
        dow,
        dow >= 5,
        np.asarray(days.month)[:, None],
        np.sin(2 * np.pi * dow / 7),
        np.cos(2 * np.pi * dow / 7),
        np.sin(phase),
        np.cos(phase),
        ratio(prices[..., -1]),
        ratio(high),
        promo,
        recent_promo,
        price,
    ]
    return np.stack(np.broadcast_arrays(*values), -1).astype(float)


def windows(x):
    padded = np.pad(x, ((28, 0), (0, 0)), constant_values=np.nan)
    return np.lib.stride_tricks.sliding_window_view(padded, 28, axis=0)


def streaks(y):
    # Leading zero makes position i count consecutive zero days strictly before i.
    index = np.arange(1, len(y) + 1)[:, None]
    last_nonzero = np.maximum.accumulate(np.where(y == 0, 0, index), axis=0)
    return np.vstack([np.zeros(y.shape[1]), index - last_nonzero])


@dataclass
class Panel:
    days: pd.DatetimeIndex
    skus: list
    y: np.ndarray
    price: np.ndarray
    promo: np.ndarray
    censored: np.ndarray

    @classmethod
    def from_frame(cls, d):
        days = pd.date_range(d.date.min(), d.date.max())
        skus = sorted(d.sku.unique().tolist())
        matrix = d.set_index(["date", "sku"])

        def col(k):
            return matrix[k].unstack().reindex(index=days, columns=skus).astype(float)

        return cls(
            days,
            skus,
            col("units_sold").to_numpy(),
            col("unit_price").ffill().fillna(0).to_numpy(),
            col("promo_flag").fillna(0).to_numpy(),
            col("stockout_flag").fillna(0).to_numpy().astype(bool),
        )

    def features(self):
        return kernel(
            *(windows(a)[:-1] for a in (self.y, self.price, self.promo)),
            streaks(self.y)[:-1],
            self.days,
            self.price,
            self.promo,
        )


def engineer(frame):
    panel = Panel.from_frame(frame)
    ix = pd.MultiIndex.from_product([panel.days, panel.skus], names=["date", "sku"])
    return pd.DataFrame(
        panel.features().reshape(-1, len(NAMES)), index=ix, columns=NAMES
    )
