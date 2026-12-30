"""Reproducible CLI benchmark and per-observation audit file."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stockcast.data import demo, read_csv
from stockcast.evaluation import backtest, summarize


def safe(s):
    return (
        str(s)
        .replace("|", "\\|")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", " ")
    )


def render(rows, dates, source):
    def table(groups, label):
        columns = [
            "n",
            "mae",
            "wape",
            "mase",
            "scaled_n",
            "pinball10",
            "pinball50",
            "pinball90",
            "pinball",
            "coverage",
        ]
        lines = [
            f"| {label} | Method | N | MAE | WAPE | MASE | Scaled N | L10 | L50 | L90 | Mean loss | Coverage |",
            "|---|---|" + "---:|" * len(columns),
        ]
        for name, frame in groups:
            for method, metrics in summarize(frame).items():
                values = []
                for key in columns:
                    v = metrics[key]
                    if v is None:
                        values.append("n/a")
                    elif key in ("coverage", "wape"):
                        values.append(f"{v:.2%}")
                    elif key in ("n", "scaled_n"):
                        values.append(str(v))
                    else:
                        values.append(f"{v:.4f}")
                lines.append(
                    f"| {safe(name)} | {method} | " + " | ".join(values) + " |"
                )
        return "\n".join(lines)

    lines = [
        "# StockCast benchmark",
        "",
        f"Input **{safe(source)}**. All scores use held-out predictions only.",
        "",
        "Each forecast begins at the end of the training period. All models predict through the gap without observed test sales. Price and promotion schedules are assumed known. The last 56 training days provide out-of-sample calibration errors. Recorded stockout sales are included in evaluation.",
        "",
        "## Overall",
        "",
        table([("All", rows)], "Scope"),
        "",
        "## Chronology",
        "",
        "| Fold | Last fit date | Last calibration date | Gap days | Test start | Test end |",
        "|---:|---|---|---:|---|---|",
    ]
    for f in dates:
        lines.append(
            "| {fold} | {fit_end} | {train_end} | {gap} | {test_start} | {test_end} |".format(
                **f
            )
        )
    lines.extend(
        [
            "",
            "## By fold",
            "",
            table(rows.groupby("fold"), "Fold"),
            "",
            "## By pattern",
            "",
            table(rows.groupby("pattern"), "Pattern"),
            "",
            "## By product",
            "",
            table(rows.groupby("sku"), "SKU"),
            "",
            "L10, L50 and L90 are mean pinball loss at each quantile. Mean loss gives the three equal weight. Lower error is better. Coverage targets 80%. WAPE is undefined at zero total sales. Scaled N counts rows with positive seasonal training scale. MASE omits the others. Results on simulated sales do not establish accuracy at a real store.",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--adapter", choices=["daily", "transactions"], default="daily")
    parser.add_argument("--folds", type=int, choices=range(2, 7), default=3)
    parser.add_argument("--gap", type=int, choices=range(29), default=0)
    parser.add_argument("--horizon", type=int, choices=range(1, 29), default=14)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("benchmarks/demo.md"))
    args = parser.parse_args()
    if args.output.suffix != ".md":
        parser.error("Output must be a Markdown (.md) path.")
    if args.csv and args.csv.resolve() == args.output.with_suffix(".csv").resolve():
        parser.error("Select a different output stem to protect the input CSV.")
    data = (
        read_csv(args.csv.read_bytes(), args.adapter)
        if args.csv
        else demo(seed=args.seed)
    )
    rows, dates = backtest(data, args.folds, args.horizon, args.gap)
    rows["pattern"] = rows.sku.map(
        data.drop_duplicates("sku", keep="last").set_index("sku").pattern
    )
    report = render(
        rows, dates, args.csv.name if args.csv else f"synthetic demo, seed {args.seed}"
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf8")
    rows.to_csv(args.output.with_suffix(".csv"), index=False)
    print(report.split("## Chronology")[0])
    print("Saved", args.output, "and", args.output.with_suffix(".csv"))


if __name__ == "__main__":
    main()
