"""Repeat the same benchmark across new sales draws, with and without a gap."""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stockcast.data import demo
from stockcast.evaluation import backtest, summarize


def main():
    out = Path("benchmarks")
    out.mkdir(exist_ok=True)
    records = []
    for seed in range(101, 106):
        data = demo(seed=seed)
        for gap in (0, 3):
            predictions, _ = backtest(data, folds=3, horizon=14, gap=gap)
            for method, scores in summarize(predictions).items():
                records.append(dict(seed=seed, gap=gap, method=method, **scores))
    data = pd.DataFrame(records)
    data.to_csv(out / "robustness.csv", index=False)
    lines = [
        "# Repeated synthetic benchmarks",
        "",
        "Five new draws from the same generator. Each uses 15 products, three 14-day test folds and 630 held-out SKU-days per method. The two gap settings reuse the same sales for each seed. Averages give each run equal weight. The range shows variation across the five seeds. These are simulation checks, not a study of real stores.",
        "",
        "| Gap days | Method | MAE | WAPE | MASE | Mean pinball | Coverage | Coverage range |",
        "|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for (gap, method), g in data.groupby(["gap", "method"], sort=False):
        avg = g.mean(numeric_only=True)
        lines.append(
            f"| {gap} | {method} | {avg.mae:.3f} | {avg.wape:.2%} | {avg.mase:.3f} | {avg.pinball:.3f} | {avg.coverage:.2%} | {g.coverage.min():.2%} to {g.coverage.max():.2%} |"
        )
    lines.extend(
        [
            "",
            "## LightGBM against seasonal naive",
            "",
            "| Seed | Gap | MAE reduction | WAPE reduction | MASE reduction | Pinball reduction | Coverage |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for (seed, gap), g in data.groupby(["seed", "gap"]):
        model = g.loc[g.method == "LightGBM"].iloc[0]
        ref = g.loc[g.method == "Seasonal naive"].iloc[0]
        gains = [
            f"{1 - model[k] / ref[k]:.2%}" if ref[k] else "n/a"
            for k in ("mae", "wape", "mase", "pinball")
        ]
        lines.append(
            f"| {seed} | {gap} | " + " | ".join(gains) + f" | {model.coverage:.2%} |"
        )
    report = "\n".join([*lines, ""])
    (out / "robustness.md").write_text(report, encoding="utf8")
    print(report)


if __name__ == "__main__":
    main()
