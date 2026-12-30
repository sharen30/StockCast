"""Check local login boundaries with real saved guest data and independent cookies."""

from fastapi.testclient import TestClient

from stockcast.accounts import COOKIE
from stockcast.api import create_app
from stockcast.data import demo

USER = {"username": "Store.Owner", "password": "test-only secret"}
SECOND = {"username": "SecondStore", "password": "another test secret"}


def test_guest_and_accounts_do_not_share_data_or_cached_forecasts(tmp_path):
    db = tmp_path / "guest.db"
    app = create_app(db)
    with TestClient(app) as client:
        sales = demo(165).query("sku == 'SC-001'").to_csv(index=False).encode()
        url = "/api/runs/1/what-if"
        csv_url = "/api/runs/1/predictions.csv"
        assert (
            client.post(
                "/api/datasets/upload", files={"file": ("milk.csv", sales)}
            ).status_code
            == 201
        )
        assert client.post("/api/datasets/1/runs").status_code == 201
        assert client.post(url, json={"sku": "SC-001"}).status_code == 200
        guest_rows = client.get(csv_url).content
        before = db.read_bytes()
        registered = client.post("/api/register", json=USER)
        assert registered.status_code == 201
        assert "httponly" in registered.headers["set-cookie"].lower()
        assert "samesite=strict" in registered.headers["set-cookie"].lower()
        assert client.get("/api/session").json() == {"username": USER["username"]}
        assert not client.get("/api/state").json()["datasets"]
        assert client.get(csv_url).status_code == 404
        assert client.post(url, json={"sku": "SC-001"}).status_code == 404
        assert (
            client.post(
                "/api/datasets/demo", headers={"X-StockCast-Workspace": "guest"}
            ).status_code
            == 401
        )
        assert client.get(csv_url + "?workspace=guest").status_code == 401
        sales = demo(165).query("sku == 'SC-002'").to_csv(index=False).encode()
        assert (
            client.post(
                "/api/datasets/upload", files={"file": ("bread.csv", sales)}
            ).json()["id"]
            == 1
        )
        assert client.post("/api/datasets/1/runs").json()["id"] == 1
        assert client.post(url, json={"sku": "SC-001"}).status_code == 404
        assert client.post(url, json={"sku": "SC-002"}).status_code == 200
        assert client.get(csv_url).content != guest_rows
        assert db.read_bytes() == before
        old = client.cookies.get(COOKIE)
        assert client.post("/api/logout").json() == {"username": None}
        assert client.get(csv_url).content == guest_rows
        assert client.get(
            "/api/session", headers={"cookie": COOKIE + "=" + old}
        ).json() == {"username": None}
        assert client.post("/api/register", json=SECOND).status_code == 201
        assert client.get("/api/state").json()["dataset"] is None
        assert client.get(csv_url).status_code == 404
        assert client.post("/api/logout").status_code == 200
    with TestClient(create_app(db)) as restarted:
        assert (
            restarted.post(
                "/api/login", json={**USER, "password": "wrong password"}
            ).status_code
            == 401
        )
        assert (
            restarted.post(
                "/api/login", json={**USER, "username": "store.owner"}
            ).status_code
            == 200
        )
        assert restarted.get("/api/state").json()["dataset"]["name"] == "bread.csv"
        assert restarted.post(url, json={"sku": "SC-002"}).status_code == 200
        assert restarted.post("/api/register", json=USER).status_code == 409
    assert all(
        USER["password"].encode() not in f.read_bytes() for f in tmp_path.rglob("*.db")
    )


def test_bad_accounts_and_origin(tmp_path):
    with TestClient(create_app(tmp_path / "shop.db")) as client:
        for bad in [
            {"username": "../test"},
            {"username": " "},
            {"password": "short"},
        ]:
            assert client.post("/api/register", json={**USER, **bad}).status_code == 422
        assert (
            client.post(
                "/api/register",
                json=USER,
                headers={"origin": "https://example.invalid"},
            ).status_code
            == 403
        )
        assert client.post("/api/login", json=USER).status_code == 401
        assert client.get("/api/session").json() == {"username": None}
