import numpy as np
import pandas as pd
import pytest

from stockcast.data import demo, read_csv, validate
from stockcast.features import engineer


def test_reproducible_demo_and_csv_roundtrip():
    data = demo()
    assert len(data) == 9150 and data.pattern.nunique() == 5
    pd.testing.assert_frame_equal(data, demo(), check_exact=True)
    pd.testing.assert_frame_equal(read_csv(data.to_csv(index=False).encode()), data)


def test_future_targets_cannot_change_even_one_bit():
    d = demo(105)
    cutoff = d.date.min() + pd.Timedelta(days=68)
    first = engineer(d).loc[:cutoff]
    d.loc[d.date > cutoff, "units_sold"] += 78541
    second = engineer(d).loc[:cutoff]
    pd.testing.assert_frame_equal(first, second, check_exact=True)
    assert first.to_numpy().tobytes() == second.to_numpy().tobytes()
    d.loc[d.date == cutoff, "units_sold"] = 8765
    assert engineer(d).loc[:cutoff].to_numpy().tobytes() == first.to_numpy().tobytes()


def test_history_math_and_sku_isolation():
    d = demo(42)
    d.loc[d.sku == "SC-001", "units_sold"] = list(range(38)) + [0, 0, 0, 999]
    d.loc[d.sku == "SC-001", "unit_price"] = [10] * 41 + [8]
    x = engineer(d).xs("SC-001", level=1).iloc[-1]
    assert (x.lag_1, x.lag_7, x.lag_14, x.lag_28) == (0, 34, 27, 13)
    assert x.zero_streak == 3 and x.price_ratio == 0.8
    assert x.mean_7 == np.mean([34, 35, 36, 37, 0, 0, 0])
    assert x.std_28 == pytest.approx(np.std(list(range(13, 38)) + [0] * 3))
    assert np.isfinite(engineer(d)).all().all()


def test_missing_day_is_not_yesterday():
    d = demo(10).iloc[:10].drop(index=8)
    assert engineer(d).iloc[-1].lag_1 == 0


def test_uci_aggregates_fills_gaps_without_backfill():
    d = read_csv(
        b"""Invoice,StockCode,InvoiceDate,Quantity,Price
10,002,2011-12-01 09:10,2,4
11,002,2011-12-01 14:15,1,10
C12,002,2011-12-02 11:00,3,8
13,002,2011-12-02 12:10,-2,15
14,002,2011-12-03 18:10,1,32
""",
        "transactions",
    )
    assert d.sku.tolist() == ["002"] * 3 and d.units_sold.tolist() == [3, 0, 1]
    assert d.unit_price.tolist() == [6, 6, 32]


@pytest.mark.parametrize(
    "key,val",
    [
        ("date", "2026-02-31"),
        ("units_sold", -1),
        ("unit_price", np.inf),
        ("stockout_flag", 2),
        ("promo_flag", "y"),
        ("sku", " "),
    ],
)
def test_bad_input(key, val):
    with pytest.raises(ValueError):
        validate(demo(5).assign(**{key: val}))


def test_duplicate_rejected():
    with pytest.raises(ValueError, match="Duplicate"):
        validate(pd.concat([demo(2), demo(2)]))
