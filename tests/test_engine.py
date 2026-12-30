import numpy as np
import pandas as pd
import pytest

from stockcast.data import demo
from stockcast.evaluation import backtest, scores, split_dates
from stockcast.features import Panel
from stockcast.inventory import reorder
from stockcast.model import calibrate, explain, ordered, plans


def test_inverted_and_nonfinite_quantiles():
    q = ordered([[25, 15, 11], [-4, -2, -1], [np.inf, 0, np.nan], [np.nan, 6, -np.inf]])
    np.testing.assert_array_equal(q, [[15, 15, 15], [0, 0, 0], [0, 0, 0], [0, 6, 6]])


@pytest.mark.parametrize("zero", [True, False])
def test_all_zero_and_cold_start(zero):
    d = demo(160)
    if zero:
        d["units_sold"] = 0
    else:
        d = d[(d.sku != "SC-004") | (d.date == d.date.max())]
    p = Panel.from_frame(d)
    model = calibrate(p, p.features(), len(p.days))
    q, x = model.forecast(p, len(p.days), *plans(p, len(p.days), 28))
    assert np.isfinite(q).all() and (q >= 0).all() and (np.diff(q, axis=-1) >= 0).all()
    if zero:
        assert not q.any()
        assert reorder(q[0, :, 0])["risk"] == 0
    e = explain(model.models[1], x[-1, 3], q[0, -1, 3, 1])
    assert (
        len(e["drivers"]) == 5
        and np.isfinite([d["impact"] for d in e["drivers"]]).all()
    )


def test_folds_and_gap_and_no_labels_after_origin():
    d = demo(160).query('sku < "SC-005"')
    a, meta = backtest(d, 2, 7, 3)
    for train, test in split_dates(sorted(d.date.unique()), 2, 7, 3):
        assert train.max() + 4 == test.min()
    assert len(a) == 2 * 7 * 4 * 3
    origin = pd.Timestamp(meta[-1]["train_end"])
    assert (pd.Timestamp(meta[-1]["test_start"]) - origin).days == 4
    d.loc[d.date > origin, "units_sold"] = 98765
    b, _ = backtest(d, 2, 7, 3)
    pd.testing.assert_frame_equal(
        a.drop(columns=["actual", "anomaly"]),
        b.drop(columns=["actual", "anomaly"]),
        check_exact=True,
    )
    assert b.loc[b.fold == 2, "anomaly"].eq("unexpected spike").all()
    assert (
        a.loc[a.method == "Seasonal naive", "p50"].iloc[0]
        == d.loc[
            (d.date == a.date.iloc[0] - pd.Timedelta(days=7))
            & (d.sku == a.sku.iloc[0]),
            "units_sold",
        ].iloc[0]
    )


def test_denominators_and_known_metrics():
    d = pd.DataFrame(
        {"actual": [0, 0], "p10": [0, 2], "p50": [1, 3], "p90": [2, 4], "scale": [0, 0]}
    )
    s = scores(d)
    assert s["wape"] is None and s["mase"] is None
    assert s["mae"] == 2 and s["coverage"] == 0.5 and s["pinball50"] == 1
    d["actual"] = [2, 6]
    d["scale"] = [2, 0]
    s = scores(d)
    assert s["wape"] == 0.5 and s["mase"] == 0.5 and s["scaled_n"] == 1


def test_reorder_monotone_all_leads_costs_and_overstock():
    bands = np.sort(np.random.default_rng(1).uniform(0, 20, (28, 3)), axis=1)
    grid = np.array(
        [
            [
                reorder(bands, n, on_hand=17, stockout_cost=c)["order"]
                for n in range(1, 29)
            ]
            for c in [0.01, 0.2, 1, 5, 25, 200]
        ]
    )
    assert (np.diff(grid, axis=0) >= 0).all() and (np.diff(grid, axis=1) >= 0).all()
    assert reorder(bands, 28, on_hand=1000000)["order"] == 0
    assert reorder([[5, 10, 20]], 1, 10, 1, 1)["risk"] == 0.5
