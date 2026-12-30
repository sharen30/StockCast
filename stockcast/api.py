"""Local-only HTTP API and optional prebuilt dashboard."""

import json
import os
from datetime import date
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .accounts import Profiles
from .data import MAX_BYTES, demo, read_csv
from .features import Panel
from .model import Forecaster
from .service import run, simulate
from .storage import Store


class RunConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    folds: int = Field(default=3, ge=2, le=6)
    horizon: int = Field(default=14, ge=1, le=28)
    gap: int = Field(default=0, ge=0, le=28)


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sku: str = Field(min_length=1, max_length=80)
    promo_flag: Literal[0, 1] = 0
    unit_price_change_pct: float = Field(default=0, ge=-95, le=100)
    lead_time_days: int = Field(default=7, ge=1, le=28)
    on_hand: int = Field(default=0, ge=0, le=100_000_000_000)
    holding_cost: float = Field(default=1, gt=0, le=1e9)
    stockout_cost: float = Field(default=5, gt=0, le=1e9)
    forecast_date: date | None = None


def create_app(db_path=None):
    api = FastAPI(title="StockCast", docs_url=None, redoc_url=None)
    profiles = Profiles(
        Store(db_path or os.getenv("STOCKCAST_DB", "data/stockcast.db"))
    )
    api.include_router(profiles.router)
    workspace = Depends(profiles.workspace)
    training = Lock()
    predicting = Lock()

    @api.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        if request.url.path in ("/api/login", "/api/register"):
            # Do not echo credential fields in a validation response.
            return JSONResponse(
                {"detail": "Use a valid username and an 8 to 128 character password."},
                status_code=422,
            )
        return await request_validation_exception_handler(request, exc)

    @api.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @api.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse(status_code=404, content={"detail": str(exc.args[0])})

    @api.middleware("http")
    async def guard(request: Request, call_next):
        if request.method == "POST":
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse(
                    {"detail": "Use the same local origin."}, status_code=403
                )
            origin = request.headers.get("origin")
            if origin and origin.split("://")[-1] != request.headers.get("host"):
                return JSONResponse(
                    {"detail": "Use the same local origin."}, status_code=403
                )
            size = request.headers.get("content-length")
            if size and size.isdigit() and int(size) > MAX_BYTES + 65536:
                return JSONResponse(
                    {"detail": "Maximum upload size is 8 MiB."}, status_code=413
                )
        res = await call_next(request)
        if request.url.path.startswith("/api/") or request.url.path in (
            "/",
            "/index.html",
        ):
            res.headers["Cache-Control"] = "no-store"
        res.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'"
        )
        res.headers["X-Content-Type-Options"] = "nosniff"
        return res

    @api.get("/api/health")
    def health():
        return {"status": "ok"}

    @api.get("/api/state")
    def state(dataset_id: int | None = None, store: Store = workspace):
        return store.state(dataset_id)

    @api.post("/api/datasets/demo", status_code=201)
    def generate(store: Store = workspace):
        return store.add(demo(), "Demo retail store", True)

    @api.post("/api/datasets/upload", status_code=201)
    def upload(
        file: UploadFile,
        adapter: Literal["daily", "transactions"] = "daily",
        store: Store = workspace,
    ):
        try:
            if not file.filename or not file.filename.lower().endswith(".csv"):
                raise HTTPException(415, "Choose a .csv file.")
            raw = file.file.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise HTTPException(413, "Maximum upload size is 8 MiB.")
            try:
                data = read_csv(raw, adapter)
            except (ValueError, TypeError, OverflowError, AttributeError) as exc:
                raise HTTPException(422, str(exc)[:240]) from exc
            return store.add(
                data, file.filename.replace(chr(92), "/").split("/")[-1][:128]
            )
        finally:
            file.file.close()

    @api.post("/api/datasets/{dataset_id}/runs", status_code=201)
    def train(
        dataset_id: int, config: RunConfig | None = None, store: Store = workspace
    ):
        if not training.acquire(blocking=False):
            raise HTTPException(409, "A model is already training. Please wait.")
        try:
            meta, data = store.dataset(dataset_id)
            result, engine, rows = run(
                data, (config or RunConfig()).model_dump(), meta["demo"]
            )
            rid = store.save(dataset_id, result, engine, rows)
            return {"id": rid, **result}
        finally:
            training.release()

    @lru_cache(maxsize=2)
    def load(path, run_id):
        store = Store(path)
        dataset_id, model = store.artifact(run_id, "model")
        _, data = store.dataset(dataset_id)
        return Panel.from_frame(data), Forecaster.restore(json.loads(model))

    @api.post("/api/runs/{run_id}/what-if")
    def what_if(run_id: int, scenario: Scenario, store: Store = workspace):
        with predicting:
            panel, engine = load(store.path, run_id)
            return simulate(panel, engine, **scenario.model_dump())

    @api.get("/api/runs/{run_id}/predictions.csv")
    def export(run_id: int, store: Store = workspace):
        _, csv = store.artifact(run_id, "predictions")
        return Response(
            csv,
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="stockcast-run-{run_id}.csv"'
            },
        )

    static = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if static.is_dir():
        api.mount("/", StaticFiles(directory=static, html=True), name="dashboard")
    return api
