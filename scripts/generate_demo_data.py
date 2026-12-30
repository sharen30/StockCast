import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stockcast.data import demo

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate StockCast retail history.")
    parser.add_argument("--output", default="demo.csv")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--days", type=int, default=610)
    args = parser.parse_args()
    if not 550 <= args.days <= 4000:
        parser.error("Use 550 to 4000 days.")
    frame = demo(args.days, args.seed)
    frame.to_csv(args.output, index=False)
    print(
        f"Wrote {len(frame):,} rows across {frame.sku.nunique()} SKUs to {args.output}"
    )
