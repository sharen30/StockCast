"""Local retail input contracts. All dates are store-local calendar days."""

import csv
from io import BytesIO

import numpy as np
import pandas as pd

COLUMNS = ["date", "sku", "units_sold", "unit_price", "promo_flag", "stockout_flag"]
MAX_BYTES = 8 * 1024 * 1024
MAX_SKUS = 100
MAX_CELLS = 150_000
PRODUCTS = [
    ("Whole milk", "steady", 54, 32),
    ("Brown bread", "steady", 36, 55),
    ("Farm eggs", "steady", 24, 84),
    ("Sea salt chips", "weekend", 33, 40),
    ("Cola", "weekend", 40, 45),
    ("Frozen pizza", "weekend", 13, 230),
    ("Mango juice", "seasonal", 26, 70),
    ("Cold brew", "seasonal", 18, 120),
    ("Green tea", "seasonal", 16, 160),
    ("Granola", "promo", 25, 190),
    ("Dark chocolate", "promo", 28, 99),
    ("Greek yogurt", "promo", 32, 75),
    ("Baking soda", "intermittent", 2, 35),
    ("Maple syrup", "intermittent", 1, 490),
    ("Clove oil", "intermittent", 1, 105),
]


def demo(days=610, seed=42, end="2026-11-30"):
    rng = np.random.default_rng(seed)
    dates = pd.date_range(end=end, periods=days)
    t = np.arange(days)
    frames = []
    for i, (name, kind, base, price) in enumerate(PRODUCTS, 1):
        promo = rng.random(days) < (0.24 if kind == "promo" else 0.09)
        discount = rng.choice([0.1, 0.15, 0.2, 0.25, 0.3], days) * promo
        weekly = np.where(
            dates.dayofweek >= 5, 1.95 if kind == "weekend" else 1.10, 1.0
        )
        cycle = np.sin(2 * np.pi * (dates.dayofyear - 65) / 365.25)
        season = 1 + (0.44 if kind == "seasonal" else 0.055) * cycle * (
            -1 if i == 9 else 1
        )
        lift = 1 + promo * (0.55 if kind == "promo" else 0.12) + discount * 1.8
        rate = base * weekly * season * lift * (1 + t * 0.0002)
        units = rng.poisson(rate)
        if kind == "intermittent":
            units *= rng.random(days) < (0.14 + 0.13 * promo)
        # Independent supply interruptions censor observed sales.
        out = rng.random(days) < 0.008
        units[out] = 0
        frames.append(
            pd.DataFrame(
                {
                    "date": dates,
                    "sku": f"SC-{i:03d}",
                    "units_sold": units,
                    "unit_price": (price * (1 - discount)).round(2),
                    "promo_flag": promo.astype(int),
                    "stockout_flag": out.astype(int),
                    "product": name,
                    "pattern": kind,
                }
            )
        )
    return validate(pd.concat(frames, ignore_index=True))


def _limit(skus, dates):
    if skus.nunique() > MAX_SKUS:
        raise ValueError(f"Select at most {MAX_SKUS} SKUs.")
    if dates.min().year < 1900 or dates.max().year > 2200:
        raise ValueError("Dates must be between 1900 and 2200.")
    size = (dates.max() - dates.min()).days + 1
    if size > 4000 or size * skus.nunique() > MAX_CELLS:
        raise ValueError(
            "Reduce the date range or number of SKUs (150,000 SKU-days maximum)."
        )


def validate(frame):
    missing = [k for k in COLUMNS if k not in frame]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    if frame.empty:
        raise ValueError("Include at least one sales row.")
    d = frame[COLUMNS + [k for k in ("product", "pattern") if k in frame]].copy()
    d["sku"] = d.sku.astype("string").str.strip()
    if d.sku.isna().any() or not d.sku.str.fullmatch(r"[^\x00-\x1f\x7f]{1,80}").all():
        raise ValueError("Each SKU needs a printable identifier of 1 to 80 characters.")
    d["date"] = pd.to_datetime(d.date, format="%Y-%m-%d", errors="coerce")
    if d.date.isna().any() or not d.date.eq(d.date.dt.normalize()).all():
        raise ValueError("Use a valid YYYY-MM-DD date for each row.")
    _limit(d.sku, d.date)
    if d.duplicated(["sku", "date"]).any():
        raise ValueError(
            "Duplicate SKU and date. Aggregate to one row per SKU per day."
        )
    for key in COLUMNS[2:]:
        x = pd.to_numeric(d[key], errors="coerce").astype(float)
        if not np.isfinite(x).all() or not x.between(0, 1e9).all():
            raise ValueError(f"{key} must be a finite number between 0 and 1 billion.")
        if key.endswith("_flag") and not x.isin([0, 1]).all():
            raise ValueError(f"{key} must be 0 or 1.")
        if key == "units_sold" and (x % 1 != 0).any():
            raise ValueError("units_sold must be a whole number.")
        d[key] = x if key == "unit_price" else x.astype("int64")
    for key, default in (("product", d.sku), ("pattern", "uploaded")):
        if key not in d:
            d[key] = default
        d[key] = d[key].astype("string").fillna("").str.strip().str.slice(0, 80)
    return d.sort_values(["sku", "date"]).reset_index(drop=True)


def transactions(frame):
    """UCI Online Retail II / Online Retail positive item sales, excluding returns."""
    d = frame.rename(columns={"Invoice": "InvoiceNo", "Price": "UnitPrice"}).copy()
    if d.columns.duplicated().any() or not {
        "StockCode",
        "InvoiceDate",
        "Quantity",
        "UnitPrice",
    }.issubset(d):
        raise ValueError(
            "Expected StockCode, InvoiceDate, Quantity and Price or UnitPrice."
        )
    if "InvoiceNo" in d:
        d = d[~d.InvoiceNo.astype(str).str.upper().str.startswith("C")].copy()
    d["date"] = pd.to_datetime(
        d.InvoiceDate, format="mixed", errors="coerce"
    ).dt.normalize()
    d["sku"] = d.StockCode.astype("string").str.strip()
    d["units_sold"] = pd.to_numeric(d.Quantity, errors="coerce")
    d["price"] = pd.to_numeric(d.UnitPrice, errors="coerce")
    if d[["date", "units_sold", "price", "sku"]].isna().any().any():
        raise ValueError("Invalid transaction date, SKU, quantity or price.")
    d = d[(d.units_sold > 0) & (d.price > 0)].copy()
    if d.empty:
        raise ValueError("No positive transactions found.")
    _limit(d.sku, d.date)
    d["value"] = d.units_sold * d.price
    sold = d.groupby(["sku", "date"])[["units_sold", "value"]].sum().reset_index()
    sold["unit_price"] = sold.value / sold.units_sold
    groups = []
    for sku, item in sold.groupby("sku"):
        days = pd.date_range(item.date.min(), sold.date.max(), name="date")
        daily = item.set_index("date").reindex(days)
        daily["sku"] = sku
        daily["unit_price"] = daily.unit_price.ffill()
        daily["units_sold"] = daily.units_sold.fillna(0)
        groups.append(daily.reset_index())
    return validate(pd.concat(groups).assign(promo_flag=0, stockout_flag=0))


def read_csv(raw: bytes, adapter="daily"):
    if len(raw) > MAX_BYTES:
        raise ValueError("The CSV exceeds 8 MiB.")
    if not raw.strip() or b"\x00" in raw:
        raise ValueError("Upload a non-empty UTF-8 CSV.")
    try:
        # Reject extra columns on individual rows (pandas may infer an index).
        reader = csv.reader(raw.decode("utf-8-sig").splitlines(), strict=True)
        header = next(reader)
        if (
            not header
            or len(set(header)) != len(header)
            or any(row and len(row) != len(header) for row in reader)
        ):
            raise ValueError(
                "Use unique headers and the same number of fields on every row."
            )
        d = pd.read_csv(
            BytesIO(raw), dtype=str, keep_default_na=False, encoding="utf-8-sig"
        )
    except (
        UnicodeError,
        csv.Error,
        StopIteration,
        pd.errors.ParserError,
        pd.errors.EmptyDataError,
    ) as exc:
        raise ValueError(
            "Cannot read this CSV. Check UTF-8 encoding and comma separators."
        ) from exc
    if adapter == "transactions":
        return transactions(d)
    if adapter != "daily":
        raise ValueError("Unknown data format.")
    return validate(d)
