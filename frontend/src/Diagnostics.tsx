import { useState } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  ArrowUpDown,
  ChevronDown,
  Download,
  Info,
  Search,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Item, Metrics, Run, day, fmt, pct, downloadPath } from "./types";
import { Risk } from "./Forecast";

const labels = [
  ["mae", "MAE", "Average absolute error in units per SKU-day."],
  [
    "wape",
    "WAPE",
    "Absolute error divided by total actual sales. High-volume products dominate.",
  ],
  [
    "mase",
    "MASE",
    "Absolute error relative to seasonal training errors. Below one beats that reference.",
  ],
  [
    "pinball",
    "Pinball loss",
    "Average error across P10, P50 and P90 with different penalties for underestimates.",
  ],
  [
    "coverage",
    "80% coverage",
    "Share of actual sales from P10 through P90. Closer to 80% is better.",
  ],
] as const;
export function Strip({ metrics }: { metrics: Metrics }) {
  const [help, setHelp] = useState("");
  return (
    <section className="card metrics">
      <div className="metricGrid">
        {labels.map(([key, title, description]) => {
          const val = metrics.LightGBM[key],
            ref = metrics["Seasonal naive"][key];
          const gain = val === null || !ref ? null : (ref - val) / ref;
          const percent = key === "wape" || key === "coverage";
          return (
            <div key={key}>
              <button
                className="metricTitle"
                title={description}
                onClick={() => setHelp(help === description ? "" : description)}
              >
                {title}
                <Info size={13} />
              </button>
              <div className="value">
                {percent ? pct(val, 2) : fmt(val, key === "mae" ? 2 : 3)}
              </div>
              {key === "coverage" ? (
                <div className="delta">Target 80%</div>
              ) : (
                <div className="delta">
                  {gain !== null && (
                    <b className={gain >= 0 ? "positive" : "warn"}>
                      {gain >= 0 ? (
                        <ArrowDownRight size={14} />
                      ) : (
                        <ArrowUpRight size={14} />
                      )}
                      {pct(Math.abs(gain))}
                    </b>
                  )}{" "}
                  <span>
                    {gain !== null ? "vs" : "Baseline"}{" "}
                    {percent ? pct(ref, 2) : fmt(ref, key === "mae" ? 2 : 3)}
                  </span>
                </div>
              )}
            </div>
          );
        })}
      </div>
      {help && (
        <button onClick={() => setHelp("")} className="helper">
          {help}
        </button>
      )}
    </section>
  );
}

export function Products({
  items,
  active,
  choose,
  demo,
}: {
  items: Item[];
  active: string;
  choose: (s: string) => void;
  demo: boolean;
}) {
  const [query, filter] = useState("");
  const [sort, order] = useState({ field: "", asc: true });
  function toggle(key: string) {
    order({
      field: key,
      asc: sort.field === key ? !sort.asc : key === "product",
    });
  }
  const shown = items.filter((i) =>
    (i.product + " " + i.sku)
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  if (sort.field)
    shown.sort(
      (a, b) =>
        (sort.asc ? 1 : -1) *
        (sort.field === "product"
          ? a.product.localeCompare(b.product)
          : sort.field === "stock"
            ? a.on_hand - b.on_hand
            : a.plan.risk - b.plan.risk),
    );
  return (
    <aside className="card products">
      <div className="productTop">
        <div className="row">
          <h3>Products</h3>
          <span>{shown.length} SKUs</span>
        </div>
        <div className="search">
          <Search size={16} />
          <input
            type="search"
            aria-label="Search products"
            placeholder="Search products"
            value={query}
            onChange={(e) => filter(e.target.value)}
          />
        </div>
      </div>
      <div className="productScroll">
        <table className="skuTable">
          <thead>
            <tr>
              {[
                ["product", "Product"],
                ["stock", "On hand"],
                ["risk", "Risk"],
              ].map(([k, v]) => (
                <th
                  key={k}
                  aria-sort={
                    sort.field === k
                      ? sort.asc
                        ? "ascending"
                        : "descending"
                      : "none"
                  }
                >
                  <button onClick={() => toggle(k)}>
                    {v}
                    <ArrowUpDown size={12} />
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((i) => (
              <tr
                key={i.sku}
                onClick={() => choose(i.sku)}
                className={active === i.sku ? "selected" : ""}
              >
                <td>
                  <button
                    aria-pressed={active === i.sku}
                    onClick={() => choose(i.sku)}
                  >
                    {i.product}
                    <small>{i.sku}</small>
                  </button>
                </td>
                <td>{fmt(i.on_hand, 0)}</td>
                <td>
                  <Risk tier={i.plan.tier} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!shown.length && <p className="p-5 muted">No matching products.</p>}
      </div>
      <div className="footnote">
        {demo ? "Demo inventory" : "Stock assumed zero until entered"}. Table
        uses the original 7-day plan.
      </div>
    </aside>
  );
}

const colors = ["#087460", "#465d78", "#c58c39"];
function Compare({ metrics }: { metrics: Metrics }) {
  return (
    <div className="overflow-x-auto">
      <table className="compare">
        <thead>
          <tr>
            {[
              "Method",
              "MAE",
              "WAPE",
              "MASE",
              "P10 loss",
              "P50 loss",
              "P90 loss",
              "Mean loss",
              "Coverage",
            ].map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(metrics).map(([name, m], i) => (
            <tr key={name}>
              <td>
                <i style={{ background: colors[i] }} />
                {name}
              </td>
              <td>{fmt(m.mae, 3)}</td>
              <td>{pct(m.wape, 2)}</td>
              <td>{fmt(m.mase, 3)}</td>
              <td>{fmt(m.pinball10, 3)}</td>
              <td>{fmt(m.pinball50, 3)}</td>
              <td>{fmt(m.pinball90, 3)}</td>
              <td>{fmt(m.pinball, 3)}</td>
              <td>{pct(m.coverage, 2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Backtests({ run }: { run: Run }) {
  const [key, select] = useState<"mae" | "mase" | "pinball">("mae");
  const rows = run.folds.map((f) => ({
    name: "Fold " + f.fold,
    ...Object.fromEntries(
      Object.entries(f.metrics).map(([k, v]) => [k, v[key]]),
    ),
  }));
  return (
    <div className="flex flex-col gap-5">
      <section className="card padded">
        <div className="row flex-wrap gap-2 mb-4">
          <h3>Held-out performance</h3>
          <a className="btn" href={downloadPath(run.id)} download>
            <Download size={15} />
            Predictions CSV
          </a>
        </div>
        <Compare metrics={run.metrics} />
        <p className="muted mt-4">
          These scores use {fmt(run.metrics.LightGBM.n, 0)} held-out SKU-days.
          MASE uses {fmt(run.metrics.LightGBM.scaled_n, 0)} rows with a nonzero
          scale. Lower errors are better. Coverage targets 80%.
        </p>
      </section>
      <section className="card padded">
        <div className="row mb-4">
          <h3>Errors by fold</h3>
          <div className="selectBox">
            <select
              aria-label="Fold comparison metric"
              value={key}
              onChange={(e) => select(e.target.value as typeof key)}
            >
              <option value="mae">MAE</option>
              <option value="mase">MASE</option>
              <option value="pinball">Pinball loss</option>
            </select>
            <ChevronDown size={14} />
          </div>
        </div>
        <div className="chart">
          <ResponsiveContainer
            initialDimension={{ width: 640, height: 225 }}
            width="100%"
            height="100%"
          >
            <BarChart
              data={rows}
              barGap={4}
              margin={{ top: 12, right: 12, bottom: 8, left: 0 }}
            >
              <CartesianGrid vertical={false} stroke="#e8edec" />
              <XAxis
                dataKey="name"
                axisLine={false}
                tickLine={false}
                fontSize={12}
              />
              <YAxis
                width={40}
                tickLine={false}
                axisLine={false}
                fontSize={12}
              />
              <Tooltip
                formatter={(v) => fmt(Number(v), 3)}
                isAnimationActive={false}
                cursor={{ fill: "#f7f9fa" }}
              />
              {Object.keys(run.metrics).map((name, i) => (
                <Bar
                  key={name}
                  dataKey={name}
                  fill={colors[i]}
                  maxBarSize={54}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="series">
          {Object.keys(run.metrics).map((k, i) => (
            <span key={k}>
              <i style={{ background: colors[i] }} />
              {k}
            </span>
          ))}
        </div>
      </section>
      <section className="card padded">
        <h3>Validation windows</h3>
        <p className="muted my-3">
          Each fold fits on earlier dates and reserves 56 days for calibration.
          The forecast skips {run.config.gap} days before scoring. No test sales
          are used to predict later days in the fold.
        </p>
        {run.folds.map((f) => (
          <details className="fold" key={f.fold}>
            <summary>
              Fold {f.fold}{" "}
              <span>
                {day(f.test_start, true)} to {day(f.test_end, true)}
              </span>
              <ChevronDown size={14} />
            </summary>
            <p className="muted mb-3">
              Fit through {day(f.fit_end, true)}. Calibration through{" "}
              {day(f.train_end, true)}.
            </p>
            <Compare metrics={f.metrics} />
          </details>
        ))}
      </section>
    </div>
  );
}
