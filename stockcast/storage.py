"""Single-machine SQLite store. Model artifacts are LightGBM text, never pickle."""

import json
import sqlite3
from contextlib import closing, contextmanager
from io import StringIO
from pathlib import Path

import pandas as pd

from .data import validate


def encode(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":"))


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS datasets(
                id INTEGER PRIMARY KEY, meta TEXT NOT NULL, csv TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(
                id INTEGER PRIMARY KEY, dataset_id INTEGER NOT NULL REFERENCES datasets(id),
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, result TEXT NOT NULL,
                model TEXT NOT NULL, predictions TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS metrics(
                run_id INTEGER NOT NULL REFERENCES runs(id), fold INTEGER, method TEXT,
                scores TEXT NOT NULL, PRIMARY KEY(run_id,fold,method));
            """)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=15)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db

    def add(self, data, name, is_demo=False):
        meta = {
            "name": name,
            "demo": is_demo,
            "rows": len(data),
            "skus": int(data.sku.nunique()),
            "start": str(data.date.min().date()),
            "end": str(data.date.max().date()),
            "days": (data.date.max() - data.date.min()).days + 1,
        }
        with self.connect() as db:
            i = db.execute(
                "INSERT INTO datasets(meta,csv) VALUES(?,?)",
                (encode(meta), data.to_csv(index=False)),
            ).lastrowid
        return dict(id=i, **meta)

    def dataset(self, i):
        with self.connect() as db:
            row = db.execute("SELECT * FROM datasets WHERE id=?", (i,)).fetchone()
        if not row:
            raise KeyError("Dataset not found.")
        return json.loads(row["meta"]), validate(
            pd.read_csv(StringIO(row["csv"]), dtype=str, keep_default_na=False)
        )

    def save(self, i, result, engine, rows):
        with self.connect() as db:
            rid = db.execute(
                "INSERT INTO runs(dataset_id,result,model,predictions) VALUES(?,?,?,?)",
                (
                    i,
                    encode(result),
                    encode(engine.serialize()),
                    rows.to_csv(index=False),
                ),
            ).lastrowid
            for batch in [{"fold": 0, "metrics": result["metrics"]}, *result["folds"]]:
                db.executemany(
                    "INSERT INTO metrics VALUES(?,?,?,?)",
                    [
                        (rid, batch["fold"], method, encode(m))
                        for method, m in batch["metrics"].items()
                    ],
                )
        return rid

    def state(self, dataset_id=None):
        with self.connect() as db:
            choices = [
                dict(id=r["id"], **json.loads(r["meta"]))
                for r in db.execute("SELECT id,meta FROM datasets ORDER BY id DESC")
            ]
            ds = next(
                (d for d in choices if dataset_id is None or d["id"] == dataset_id),
                None,
            )
            if dataset_id is not None and not ds:
                raise KeyError("Dataset not found.")
            latest = None
            if ds:
                row = db.execute(
                    "SELECT id,created,result FROM runs WHERE dataset_id=? ORDER BY id DESC LIMIT 1",
                    (ds["id"],),
                ).fetchone()
                if row:
                    latest = dict(
                        id=row["id"],
                        created=row["created"],
                        **json.loads(row["result"]),
                    )
        return {"datasets": choices, "dataset": ds, "run": latest}

    def artifact(self, rid, field):
        assert field in ("model", "predictions")
        with self.connect() as db:
            row = db.execute(
                "SELECT dataset_id," + field + " FROM runs WHERE id=?", (rid,)
            ).fetchone()
        if not row:
            raise KeyError("Run not found.")
        return row["dataset_id"], row[field]
