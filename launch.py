"""Start the bundled application with the user's existing Python environment."""

import os
import socket
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent
PROJECT = APP
# Isolated mode ignores the current directory and PYTHONPATH. Add the verified
# app root explicitly so this also works from outside the installation.
sys.path.insert(0, str(APP))
os.environ["STOCKCAST_HOST"] = "127.0.0.1"
os.environ.setdefault("STOCKCAST_DB", str(PROJECT / "data" / "stockcast.db"))
os.environ.setdefault("OMP_NUM_THREADS", "2")


def report(text):
    print(text, flush=True)
    print(text, file=sys.stderr, flush=True)


def available_port():
    for port in range(8000, 8021):
        try:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    raise OSError("No free local port from 8000 to 8020.")


def launch():
    for file in (
        "stockcast/__init__.py",
        "stockcast/__main__.py",
        "frontend/dist/index.html",
    ):
        if not (APP / file).is_file():
            raise FileNotFoundError(
                f"Missing {file}. Extract the entire repair ZIP first."
            )
    if not PROJECT.is_dir():
        raise FileNotFoundError("The original StockCast folder was not found.")
    report(f"Python {sys.version.split()[0]} | {64 if sys.maxsize > 2**32 else 32}-bit")
    report("Loading the bundled application and local ML packages...")
    # Make the bundled OpenMP libraries discoverable before LightGBM loads on Windows.
    dlls = Path(sys.prefix) / "Lib" / "site-packages" / "sklearn" / ".libs"
    if os.name == "nt" and dlls.is_dir():
        dll_directory = os.add_dll_directory(str(dlls))
    from stockcast import __main__ as entry

    if Path(entry.__file__).resolve().parent != APP / "stockcast":
        raise ImportError("StockCast loaded from an unexpected path.")
    port = available_port()
    os.environ["STOCKCAST_PORT"] = str(port)
    report("StockCast home: http://127.0.0.1:%d" % port)
    report(
        "The first run trains the demo before the browser opens. Press Ctrl+C to stop."
    )
    sys.argv = ["stockcast", "--demo"]
    if os.getenv("STOCKCAST_NO_BROWSER") != "1":
        sys.argv.append("--open")
    entry.main()


if __name__ == "__main__":
    try:
        launch()
    except KeyboardInterrupt:
        pass
