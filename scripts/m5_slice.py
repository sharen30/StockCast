"""Turn a bounded, single-store M5 daily sales sample into StockCast CSV."""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stockcast.data import validate


def convert(folder, store, limit, days):
    if not 1 <= limit <= 100 or not 1 <= days <= 4000 or days * limit > 150000:
        raise ValueError("Select 1 to 100 SKUs and at most 150,000 SKU-days.")
    sales = folder / "sales_train_evaluation.csv"
    if not sales.exists():
        sales = folder / "sales_train_validation.csv"
    columns = [c for c in pd.read_csv(sales, nrows=0).columns if c.startswith("d_")][
        -days:
    ]
    blocks = []
    for chunk in pd.read_csv(
        sales, usecols=["item_id", "store_id", *columns], chunksize=250
    ):
        blocks.append(chunk[chunk.store_id == store].copy())
        if sum(map(len, blocks)) >= limit:
            break
    selected = pd.concat(blocks).head(limit)
    if selected.empty:
        raise ValueError("No products for this store.")
    cal = pd.read_csv(folder / "calendar.csv", usecols=["date", "d", "wm_yr_wk"])
    prices = []
    for chunk in pd.read_csv(folder / "sell_prices.csv", chunksize=100000):
        prices.append(
            chunk[
                (chunk.store_id == store) & chunk.item_id.isin(selected.item_id)
            ].copy()
        )
    d = selected.melt(
        id_vars=["item_id", "store_id"], var_name="d", value_name="units_sold"
    )
    d = d.merge(cal, on="d", how="left", validate="many_to_one").merge(
        pd.concat(prices),
        on=["store_id", "item_id", "wm_yr_wk"],
        how="left",
        validate="many_to_one",
    )
    d = d.sort_values(["item_id", "date"])
    d["unit_price"] = d.groupby("item_id").sell_price.ffill()
    # No price before launch. Never use a later week's price to fill it.
    d = d.dropna(subset=["unit_price"]).rename(columns={"item_id": "sku"})
    return validate(d.assign(promo_flag=0, stockout_flag=0))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--store", default="CA_1")
    p.add_argument("--limit", type=int, default=15)
    p.add_argument("--days", type=int, default=610)
    p.add_argument("--output", type=Path, default=Path("m5.csv"))
    a = p.parse_args()
    convert(a.folder, a.store, a.limit, a.days).to_csv(a.output, index=False)
