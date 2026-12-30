import json
import socket
from pathlib import Path

import numpy as np
import yaml
from fastapi.testclient import TestClient

from stockcast.__main__ import seed_if_empty
from stockcast.api import create_app
from stockcast.data import demo
from stockcast.features import Panel
from stockcast.model import calibrate
from stockcast.storage import Store


def test_first_launch_does_not_replace_existing_store(tmp_path):
    store = Store(tmp_path / "inventory.db")
    store.add(demo(140), "My inventory")
    seed_if_empty(store.path)
    assert len(store.state()["datasets"]) == 1 and store.state()["run"] is None


def test_inference_features_equal_training_at_origin():
    d = demo(185)
    panel = Panel.from_frame(d)
    x = panel.features()
    engine = calibrate(panel, x, 171)
    _, inputs = engine.forecast(panel, 171, panel.price[171:], panel.promo[171:])
    np.testing.assert_array_equal(x[171], inputs[0])


def test_offline_training_and_planning(tmp_path, monkeypatch):
    def reject(*args, **kwargs):
        raise AssertionError("External network access attempted")

    monkeypatch.setattr(socket, "create_connection", reject)
    monkeypatch.setattr(socket, "getaddrinfo", reject)
    monkeypatch.setattr(socket.socket, "connect", reject)
    db = tmp_path / "offline.db"
    seed_if_empty(db)
    with TestClient(create_app(db)) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        state = client.get("/api/state").json()
        assert len(state["run"]["items"]) == 15
        samples = json.loads(
            (
                Path(__file__).resolve().parents[1] / "frontend/src/sample.json"
            ).read_text()
        )
        live = {item["sku"]: item for item in state["run"]["items"]}
        for sample in samples:
            item = live[sample["sku"]]
            assert (
                item["product"] == sample["product"]
                and item["on_hand"] == sample["stock"]
            )
            np.testing.assert_allclose(
                sample["bands"],
                [[x[k] for k in ("p10", "p50", "p90")] for x in item["forecast"][:14]],
                rtol=0,
                atol=1e-5,
            )
        rid = state["run"]["id"]
        r = client.post(
            f"/api/runs/{rid}/what-if", json={"sku": "SC-010", "promo_flag": 1}
        )
        assert r.status_code == 200
        assert len(r.json()["explanation"]["drivers"]) == 5


def test_local_compose_and_prebuilt_assets():
    root = Path(__file__).resolve().parents[1]
    config = yaml.safe_load((root / "docker-compose.yml").read_text())
    service = config["services"]["stockcast"]
    assert service["ports"] == ["127.0.0.1:8000:8000"]
    assert service["volumes"] == ["stockcast-data:/app/data"]
    assert (root / service["build"]["context"] / "Dockerfile").is_file()
    index = (root / "frontend" / "dist" / "index.html").read_text()
    assert "https://" not in index and 'src="/assets/' in index


def test_transaction_endpoint_and_cross_origin_guard(tmp_path):
    with TestClient(create_app(tmp_path / "tx.db")) as c:
        body = b"StockCode,InvoiceDate,Quantity,UnitPrice\n007,2011-04-01,2,3\n007,2011-04-04,1,3\n"
        assert (
            c.post(
                "/api/datasets/demo", headers={"origin": "https://example.invalid"}
            ).status_code
            == 403
        )
        result = c.post(
            "/api/datasets/upload?adapter=transactions",
            files={"file": ("sales.csv", body)},
        )
        assert result.status_code == 201 and result.json()["rows"] == 4
        assert c.get("/api/state?dataset_id=5").status_code == 404
