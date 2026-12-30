"""Browser acceptance test with a real API, fresh local DB and production web assets."""

import os
import socket
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import pytest
import uvicorn

from stockcast.api import create_app
from stockcast.data import demo


@pytest.fixture
def server(tmp_path):
    assert (
        Path(__file__).resolve().parents[1] / "frontend" / "dist" / "index.html"
    ).exists()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        api = create_app(tmp_path / "browser.db")
        srv = uvicorn.Server(
            uvicorn.Config(api, host="127.0.0.1", port=port, log_level="error")
        )
        thread = threading.Thread(
            target=srv.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        for _ in range(250):
            if srv.started:
                break
            time.sleep(0.02)
        assert srv.started
        try:
            yield f"http://127.0.0.1:{port}"
        finally:
            srv.should_exit = True
            thread.join(timeout=10)


@pytest.mark.skipif(
    not os.getenv("STOCKCAST_BROWSER_TESTS"),
    reason="Set STOCKCAST_BROWSER_TESTS=1 to launch Chromium",
)
def test_full_browser_flow(server):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH") or None, headless=True
        )
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        faults = []
        external = []
        page.on("pageerror", lambda err: faults.append(str(err)))
        page.on(
            "console",
            lambda msg: (
                faults.append(msg.text)
                if msg.type in ("warning", "error") and "422" not in msg.text
                else None
            ),
        )
        page.on(
            "request",
            lambda req: (
                external.append(req.url)
                if urlparse(req.url).hostname != "127.0.0.1"
                else None
            ),
        )
        page.set_default_timeout(12000)

        def button(text):
            return page.get_by_role("button", name=text, exact=True)

        def scenario(action):
            with page.expect_response(
                lambda r: r.url.endswith("/what-if") and r.status == 200, timeout=30000
            ) as result:
                action()
            value = result.value.json()
            expect(page.locator(".reorderNote")).to_contain_text("Target")
            return value

        page.goto(server)
        expect(page.get_by_role("heading", level=1)).to_contain_text("Know what to")
        page.get_by_role("link", name="Dashboard", exact=True).first.click()
        expect(button("Generate demo data")).to_be_visible()
        assert page.locator(".metrics").count() == 0
        first = scenario(lambda: button("Generate demo data").click())
        expect(page.locator(".barRow")).to_have_count(5)
        assert page.locator(".skuTable tbody tr").count() == 15
        assert page.locator(".metricGrid .value").count() == 5
        assert page.locator(".recharts-area-area").count() >= 1
        assert "tabular-nums" in page.locator("td").first.evaluate(
            "e=>getComputedStyle(e).fontVariantNumeric"
        )
        page.locator(".anomaly summary").click()
        expect(page.locator(".alertRow").first).to_be_visible()
        page.locator(".anomaly summary").click()
        page.locator(".dailyData summary").click()
        expect(page.locator(".dailyScroll tbody tr")).to_have_count(28)
        changed = scenario(lambda: page.locator(".dailyScroll button").nth(5).click())
        assert changed["explanation"]["date"] == first["forecast"][5]["date"]
        page.locator(".dailyData summary").click()
        page.get_by_label("History shown").select_option("14")
        expect(page.locator(".anomaly summary")).to_contain_text("14 test days")
        button("On hand").click()
        counts = page.locator(".skuTable td:nth-child(2)").all_inner_texts()
        assert list(map(int, counts)) == sorted(map(int, counts), reverse=True)
        search = page.get_by_label("Search products")
        search.fill("zzzzz")
        expect(page.get_by_text("No matching products.")).to_be_visible()
        search.fill("SC-011")
        new = scenario(lambda: page.locator(".skuTable td button").first.click())
        assert new["sku"] == "SC-011"
        promo = scenario(lambda: page.get_by_label("Promotion", exact=True).check())
        discount = scenario(
            lambda: page.locator('input[type="range"]').nth(1).press("End")
        )
        assert (
            new["forecast"] != discount["forecast"]
            and promo["price"] > discount["price"]
        )
        lead = scenario(lambda: page.locator('input[type="range"]').first.press("End"))
        assert lead["plan"]["order"] >= discount["plan"]["order"]
        high = scenario(lambda: page.get_by_label("On hand", exact=True).fill("999999"))
        assert high["plan"]["order"] == 0
        reset = scenario(lambda: button("Reset").click())
        assert reset["forecast"] == new["forecast"]
        for width in [1440, 1024, 768, 390, 360]:
            page.set_viewport_size({"width": width, "height": 900})
            page.wait_for_timeout(120)
            assert page.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            )
            assert page.locator(".recharts-surface").first.bounding_box()["width"] > 220
        button("Backtests").click()
        expect(page.locator(".fold")).to_have_count(3)
        page.get_by_label("Fold comparison metric").select_option("pinball")
        page.locator(".fold summary").first.click()
        expect(page.locator(".fold .compare").first).to_be_visible()
        with page.expect_download() as result:
            page.get_by_text("Predictions CSV").click()
        assert len(result.value.path().read_text().splitlines()) == 1891
        page.set_viewport_size({"width": 1280, "height": 900})
        button("How to use StockCast").click()
        expect(page.get_by_text("Read the demand band")).to_be_visible()
        page.keyboard.press("Escape")
        button("Load data").click()
        page.get_by_label("Sales CSV").set_input_files(
            {"name": "bad.csv", "mimeType": "text/csv", "buffer": b"bad"}
        )
        button("Import CSV").click()
        expect(page.get_by_role("alert")).to_contain_text("Missing columns")
        button("Load data").click()
        data = demo(165).query("sku < 'SC-004'").to_csv(index=False).encode()
        page.get_by_label("Sales CSV").set_input_files(
            {"name": "small.csv", "mimeType": "text/csv", "buffer": data}
        )
        button("Import CSV").click()
        expect(page.get_by_text("Sales data ready")).to_be_visible()
        assert page.locator(".metricGrid").count() == 0
        button("Run settings").click()
        page.get_by_label("Gap before test (days)").select_option("2")
        button("Done").click()
        scenario(lambda: button("Run forecast").click())
        expect(page.locator(".runInfo")).to_contain_text("2-day gap")
        page.reload()
        expect(page.locator(".skuTable tbody tr")).to_have_count(3)
        button("small.csv").click()
        page.locator(".datasetList button").last.click()
        expect(page.locator(".skuTable tbody tr")).to_have_count(15)
        browser.close()
        assert faults == [] and external == []


@pytest.mark.skipif(
    not os.getenv("STOCKCAST_BROWSER_TESTS"), reason="Run the local Chromium interface"
)
def test_landing_page_and_local_sessions(server):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH") or None, headless=True
        )
        context = browser.new_context()
        page = context.new_page()
        faults, remote = [], []
        page.on("pageerror", lambda e: faults.append(str(e)))
        context.on(
            "request",
            lambda req: (
                remote.append(req.url)
                if urlparse(req.url).hostname != "127.0.0.1"
                else None
            ),
        )
        page.set_default_timeout(10000)
        page.goto(server)
        home = page.get_by_role("link", name="StockCast home").first

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def sign_in(create=False):
            button("Sign in").click()
            dialog = page.get_by_role("dialog")
            if create:
                button("Create an account").click()
            dialog.get_by_label("Username", exact=True).fill("Shop.local_1")
            dialog.get_by_label("Password", exact=True).fill("test-local-pass")
            if create:
                dialog.get_by_label("Confirm password", exact=True).fill(
                    "mismatch pass"
                )
                button("Create account").click()
                expect(dialog.get_by_role("alert")).to_contain_text("do not match")
                dialog.get_by_label("Confirm password", exact=True).fill(
                    "test-local-pass"
                )
                button("Create account").click()
            else:
                dialog.get_by_role("button", name="Sign in", exact=True).click()
            expect(page.locator(".account summary")).to_contain_text("Shop.local_1")

        expect(page.locator(".hero")).to_be_visible()
        assert page.evaluate("document.querySelector('.groceries').naturalWidth") > 500
        assert page.evaluate(
            "document.fonts.ready.then(()=>document.fonts.check('italic 60px Fraunces'))"
        )
        for w in [1440, 1280, 1024, 850, 820, 768, 720, 414, 390, 360, 320]:
            page.set_viewport_size({"width": w, "height": 880})
            assert page.evaluate(
                "document.documentElement.scrollWidth<=window.innerWidth"
            ), w
        button("Open navigation").click()
        page.get_by_role("link", name="Order preview", exact=True).click()
        expect(page.locator("#preview")).to_be_in_viewport()
        expect(page.locator(".planOutput")).to_contain_text("229")
        page.get_by_label("Delivery time in days").press("End")
        expect(page.locator(".planOutput")).to_contain_text("703")
        page.get_by_label("Units on hand").fill("90000")
        expect(page.locator(".planOutput b").last).to_contain_text("0 units")
        button("Brown bread").click()
        expect(page.get_by_label("Units on hand")).to_have_value("294")
        page.get_by_text("Do I need to sign in?").click()
        expect(page.locator(".answers details p").first).to_be_visible()
        home.click()
        button("Upload CSV").click()
        expect(page.get_by_label("Sales CSV")).to_be_attached()
        page.keyboard.press("Escape")
        home.click()
        page.set_viewport_size({"width": 1280, "height": 900})
        button("Try the demo").click()
        expect(page.locator(".barRow")).to_have_count(5, timeout=60000)
        home.click()
        button("Try the demo").click()
        expect(page.locator(".skuTable tbody tr")).to_have_count(15)
        assert len(context.request.get(server + "/api/state").json()["datasets"]) == 1
        home.click()
        sign_in(True)
        expect(button("Generate demo data")).to_be_visible()
        page.reload()
        expect(page.locator(".account summary")).to_contain_text("Shop.local_1")
        page.set_viewport_size({"width": 360, "height": 830})
        button("Upload CSV").click()
        page.get_by_label("Sales CSV").set_input_files(
            {
                "name": "private.csv",
                "mimeType": "text/csv",
                "buffer": demo(165).query("sku=='SC-002'").to_csv(index=False).encode(),
            }
        )
        button("Import CSV").click()
        expect(button("private.csv")).to_be_visible()
        second = context.new_page()
        second.goto(server + "/#/dashboard")
        expect(second.get_by_text("private.csv", exact=True)).to_be_visible()
        page.locator(".account summary").click()
        button("Sign out").click()
        expect(page.locator(".landing")).to_be_visible()
        expect(second.locator(".landing")).to_be_visible()
        second.close()
        page.get_by_role("link", name="Dashboard", exact=True).first.click()
        expect(page.locator(".skuTable tbody tr")).to_have_count(15)
        home.click()
        sign_in()
        expect(button("private.csv")).to_be_visible()
        page.locator(".account summary").click()
        button("Sign out").click()
        assert not faults and not remote
        browser.close()
