import io
import sqlite3
import tempfile

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from stockcast.api import create_app
from stockcast.data import MAX_BYTES, demo


@pytest.fixture(scope="module")
def completed(tmp_path_factory):
    db = tmp_path_factory.mktemp("stockcast") / "test.db"
    with TestClient(create_app(db)) as client:
        assert client.get("/api/state").json() == {
            "datasets": [],
            "dataset": None,
            "run": None,
        }
        d = client.post("/api/datasets/demo").json()
        assert client.get("/api/state").json()["run"] is None
        response = client.post(
            f"/api/datasets/{d['id']}/runs", json={"folds": 3, "horizon": 14}
        )
        assert response.status_code == 201, response.text[:200]
        yield client, db, response.json()


def test_persistence_and_heldout_scores(completed):
    client, db, run = completed
    with TestClient(create_app(db)) as restored:
        assert restored.get("/api/state").json()["run"]["metrics"] == run["metrics"]
    with sqlite3.connect(db) as sql:
        assert sql.execute("SELECT COUNT(*) FROM metrics").fetchone()[0] == 12
    predictions = pd.read_csv(
        io.BytesIO(client.get("/api/runs/1/predictions.csv").content)
    )
    source = demo().set_index(["date", "sku"])
    for method, rows in predictions.groupby("method"):
        assert len(rows) == 630
        for fold in run["folds"]:
            subset = rows[rows.fold == fold["fold"]]
            assert (
                subset.date.min() == fold["test_start"]
                and subset.date.max() == fold["test_end"]
            )
            assert fold["fit_end"] < fold["train_end"] < fold["test_start"]
        idx = pd.MultiIndex.from_arrays([pd.to_datetime(rows.date), rows.sku])
        actual = source.loc[idx].units_sold.to_numpy()
        np.testing.assert_array_equal(rows.actual, actual)
        m = run["metrics"][method]
        absolute = abs(actual - rows.p50)
        assert m["mae"] == pytest.approx(absolute.mean())
        assert m["wape"] == pytest.approx(absolute.sum() / actual.sum())
        assert m["mase"] == pytest.approx((absolute / rows.scale).mean())
        assert m["coverage"] == pytest.approx(
            ((actual >= rows.p10) & (actual <= rows.p90)).mean()
        )
        for a in (10, 50, 90):
            err = actual - rows[f"p{a}"]
            assert m[f"pinball{a}"] == pytest.approx(
                np.maximum(a / 100 * err, (a / 100 - 1) * err).mean()
            )
        assert (
            (rows.p10 >= 0).all()
            and (rows.p10 <= rows.p50).all()
            and (rows.p50 <= rows.p90).all()
        )
        assert (
            rows.anomaly.fillna("")
            == np.where(
                actual < rows.p10,
                "unexpected drop",
                np.where(actual > rows.p90, "unexpected spike", ""),
            )
        ).all()
    model, baseline = run["metrics"]["LightGBM"], run["metrics"]["Seasonal naive"]
    assert all(model[k] < baseline[k] for k in ("mae", "mase", "wape", "pinball"))
    assert abs(model["coverage"] - 0.8) < 0.06


def test_scenario_is_read_only_and_explanation_adds_up(completed):
    client, db, run = completed
    before = db.read_bytes()
    item = run["items"][10]
    base = {"sku": item["sku"], "on_hand": item["on_hand"]}
    url = "/api/runs/1/what-if"
    output = client.post(url, json=base).json()
    assert output["forecast"] == item["forecast"] and output["plan"] == item["plan"]
    override = client.post(
        url,
        json=dict(
            **base,
            promo_flag=1,
            unit_price_change_pct=-20,
            lead_time_days=12,
            forecast_date=item["forecast"][10]["date"],
        ),
    ).json()
    assert override["price"] == pytest.approx(0.8 * item["price"])
    assert (
        override["forecast"] != output["forecast"]
        and override["plan"] != output["plan"]
    )
    exp = override["explanation"]
    values = [d["impact"] for d in exp["drivers"]]
    assert (
        len(values) == 5
        and np.isfinite(values).all()
        and np.all(np.diff(np.abs(values)) <= 0)
    )
    assert exp["p50"] == pytest.approx(override["forecast"][10]["p50"])
    assert sum(values) + exp["other"] + exp["base"] + exp[
        "adjustment"
    ] == pytest.approx(exp["p50"])
    assert abs(exp["adjustment"]) < 1e-6
    assert client.post(url, json=dict(**base, lead_time_days=29)).status_code == 422
    assert client.post(url, json={"sku": "missing"}).status_code == 404
    assert db.read_bytes() == before


@pytest.mark.parametrize(
    "name,body,code",
    [
        ("x.csv", b"", 422),
        ("x.bin", b"abc", 415),
        ("x.csv", b"\xff", 422),
        ("x.csv", b"x,y\n1,2", 422),
        ("x.csv", b"x" * 1_500_000, 422),
        ("x.csv", b"x" * (MAX_BYTES + 5), 413),
        ("x.csv", b"x" * (MAX_BYTES + 70000), 413),
    ],
    ids=[
        "empty",
        "extension",
        "encoding",
        "columns",
        "spooled_invalid",
        "over_limit",
        "early_rejection",
    ],
)
def test_upload_cleanup(tmp_path, monkeypatch, name, body, code):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    import starlette.formparsers as parser

    opened = []
    spool = parser.SpooledTemporaryFile

    def track(*a, **kw):
        f = spool(*a, **kw)
        opened.append(f)
        return f

    monkeypatch.setattr(parser, "SpooledTemporaryFile", track)
    with TestClient(create_app(tmp_path / "test.db")) as c:
        assert (
            c.post("/api/datasets/upload", files={"file": (name, body)}).status_code
            == code
        )
        assert not c.get("/api/state").json()["datasets"]
    assert all(f.closed for f in opened)
    assert [p.name for p in tmp_path.iterdir()] == ["test.db"]


def test_valid_upload_and_inadequate_history(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as c:
        response = c.post(
            "/api/datasets/upload",
            files={"file": ("sales.csv", demo(10).to_csv(index=False))},
        )
        assert response.status_code == 201
        assert c.post("/api/datasets/1/runs").status_code == 422
        assert c.get("/api/state").json()["run"] is None
        assert c.post("/api/datasets/100/runs").status_code == 404
