"""Run the local workspace, optionally loading a demo on first use."""

import argparse
import os
import secrets
import time
import webbrowser
from threading import Thread

os.environ.setdefault("OMP_NUM_THREADS", "2")
import uvicorn

from .api import RunConfig, create_app
from .data import demo
from .service import run
from .storage import Store


def seed_if_empty(path):
    store = Store(path)
    if not store.state()["datasets"]:
        print("Preparing the first demo and scoring three folds locally...", flush=True)
        data = demo()
        result, engine, rows = run(data, RunConfig().model_dump(), True)
        dataset = store.add(data, "Demo retail store", True)
        store.save(dataset["id"], result, engine, rows)


def open_home(server, port):
    """Open the landing page on this server, even with an existing dashboard tab."""
    while not server.started:
        if server.should_exit:
            return
        time.sleep(0.1)
    # Give each startup a distinct document URL. The hash selects the React
    # home route, while the query forces a fresh request for this build.
    url = f"http://127.0.0.1:{port}/?start={secrets.token_hex(4)}#home"
    print(f"Open landing page: {url}", flush=True)
    try:
        if webbrowser.open_new_tab(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print("Paste the landing page link above into your browser.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Generate and train demo data only when there are no datasets",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the StockCast home page in your default browser",
    )
    args = parser.parse_args()
    path = os.getenv("STOCKCAST_DB", "data/stockcast.db")
    if args.demo:
        seed_if_empty(path)
    port = int(os.getenv("STOCKCAST_PORT", "8000"))
    host = os.getenv("STOCKCAST_HOST", "127.0.0.1")
    server = uvicorn.Server(uvicorn.Config(create_app(path), host=host, port=port))
    if args.open:
        Thread(target=open_home, args=(server, port), daemon=True).start()
    server.run()


if __name__ == "__main__":
    main()
