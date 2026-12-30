from scripts.m5_slice import convert
from scripts.run_backtest import render
from stockcast.data import demo
from stockcast.evaluation import backtest


def test_m5_store_and_calendar(tmp_path):
    (tmp_path / "sales_train_validation.csv").write_text(
        "item_id,store_id,d_1,d_2,d_3\nA,CA_1,0,5,7\nA,TX_1,10,9,7\n"
    )
    (tmp_path / "calendar.csv").write_text(
        "date,d,wm_yr_wk\n2015-01-01,d_1,1\n2015-01-02,d_2,2\n2015-01-03,d_3,3\n"
    )
    (tmp_path / "sell_prices.csv").write_text(
        "item_id,store_id,wm_yr_wk,sell_price\nA,TX_1,1,7\nA,CA_1,2,2.99\n"
    )
    d = convert(tmp_path, "CA_1", 1, 3)
    assert d.units_sold.tolist() == [5, 7] and d.unit_price.tolist() == [2.99, 2.99]


def test_benchmark_null_scales():
    d = demo(130).query("sku=='SC-001'").assign(units_sold=0)
    data, bounds = backtest(d, 2, 7, 1)
    report = render(data.assign(pattern="zero"), bounds, "test")
    assert "| All | LightGBM | 14 | 0.0000 | n/a | n/a | 0 |" in report
    assert "| SC-001 | Seasonal naive |" in report
