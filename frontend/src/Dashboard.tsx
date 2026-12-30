import { useEffect, useState } from "react";
import { Dialog } from "./Dialog";
import { AccountControl, AccountProps } from "./Account";
import type { Entry } from "./main";
import {
  Activity,
  ChartColumn,
  ChevronDown,
  CircleHelp,
  Database,
  FileUp,
  LayoutDashboard,
  Play,
  SlidersHorizontal,
  Upload,
  X,
} from "lucide-react";

import { DataState, Dataset, Config, request, day, fmt, post } from "./types";
import { Backtests, Products, Strip } from "./Diagnostics";
import { Detail } from "./Forecast";

function Guide() {
  return (
    <div className="guide">
      <h4>Read the demand band</h4>
      <p>
        P10 is the low estimate. P50 is the middle estimate, or median. P90 is
        the high estimate. The shaded range aims to contain 80% of daily sales.
        Actual coverage varies by product.
      </p>
      <h4>Check the past</h4>
      <p>
        The dark line shows actual sales. Dashes show forecasts made for
        held-out dates. Orange dots mark sales outside the band. Stockouts can
        make sales look unexpectedly low.
      </p>
      <h4>Choose an order</h4>
      <p>
        Stockout risk estimates the chance of selling more than current stock
        before delivery. High starts at 50%, medium at 20%. Risk is estimated by
        adding daily quantiles and interpolating between them. It is an
        approximation.
      </p>
      <p>
        The target balances per-unit shortage and holding costs. Suggested order
        subtracts on-hand stock from this target. Safety stock is the buffer
        above median demand. No orders are placed.
      </p>
      <h4>Explore a scenario</h4>
      <p>
        Plans start with the latest price and no promotion. Price and promotion
        changes apply to all 28 forecast days. Lead time changes the totals used
        for purchasing. The product table keeps the original plan.
      </p>
      <h4>Compare models</h4>
      <p>
        Summary changes are relative to seasonal naive, which repeats last
        week’s sales. A zero denominator displays as N/A. See Backtests for both
        benchmarks and all folds.
      </p>
    </div>
  );
}

export default function Dashboard({
  account,
  entry,
}: {
  account: AccountProps;
  entry: Entry;
}) {
  const [state, setState] = useState<DataState>({
    dataset: null,
    datasets: [],
    run: null,
  });
  const [tab, selectTab] = useState("Overview");
  const [sku, setSku] = useState("");
  const [dialog, show] = useState("");
  const [error, fail] = useState("");
  const [busy, wait] = useState("Opening local data…");
  const [adapter, setAdapter] = useState("daily");
  const [file, setFile] = useState<File>();
  const [config, configure] = useState<Config>({
    folds: 3,
    horizon: 14,
    gap: 0,
  });
  const { dataset, run, datasets } = state;
  const item = run?.items.find((i) => i.sku === sku) || run?.items[0];
  async function refresh(id?: number) {
    const snapshot = await request<DataState>(
      "state" + (id ? "?dataset_id=" + id : ""),
    );
    setState(snapshot);
    setSku("");
    if (snapshot.run) configure(snapshot.run.config);
    return snapshot;
  }
  async function action(label: string, fn: () => Promise<unknown>) {
    fail("");
    show("");
    wait(label);
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait("");
    }
  }
  useEffect(() => {
    void action("Opening local data…", async () => {
      if (entry === "demo") {
        const initial = await request<DataState>("state");
        const sample = initial.datasets.find((d) => d.demo);
        if (!sample) {
          await createDemo();
          return;
        }
        const selected = await refresh(sample.id);
        if (!selected.run) await train(sample.id);
      } else {
        await refresh();
        if (entry === "upload") openData();
      }
    });
  }, []);
  async function train(id: number) {
    await request("datasets/" + id + "/runs", post(config));
    await refresh(id);
  }
  async function createDemo() {
    const d = await request<Dataset>("datasets/demo", { method: "POST" });
    await refresh(d.id);
    selectTab("Overview");
    wait("Training LightGBM and evaluating chronological folds…");
    await train(d.id);
  }
  function generate() {
    void action("Generating daily sales…", createDemo);
  }
  function upload() {
    if (!file) return;
    void action("Validating sales data…", async () => {
      const body = new FormData();
      body.set("file", file);
      const d = await request<Dataset>("datasets/upload?adapter=" + adapter, {
        method: "POST",
        body,
      });
      await refresh(d.id);
      selectTab("Overview");
      setFile(undefined);
    });
  }
  function openData() {
    setFile(undefined);
    show("Load data");
  }
  const runButton = (
    <div className="actionGroup">
      <button
        className="btn primary"
        disabled={!!busy || !dataset}
        onClick={() =>
          dataset &&
          void action(
            "Training LightGBM and evaluating chronological folds…",
            () => train(dataset.id),
          )
        }
      >
        <Play size={15} />
        Run forecast
      </button>
      <button
        className="btn primary"
        disabled={!!busy}
        aria-label="Run settings"
        title="Run settings"
        onClick={() => show("Run settings")}
      >
        <SlidersHorizontal size={16} />
      </button>
    </div>
  );
  return (
    <>
      <header>
        <div className="frame nav">
          <a href="#home" className="brand" aria-label="StockCast home">
            <img src="/mark.svg" alt="" />
            StockCast
          </a>
          <nav>
            {[
              ["Overview", LayoutDashboard],
              ["Backtests", ChartColumn],
            ].map(([name, Icon]) => (
              <button
                key={String(name)}
                className={tab === name ? "active" : ""}
                onClick={() => selectTab(String(name))}
              >
                <Icon size={16} />
                {String(name)}
              </button>
            ))}
          </nav>
          <div className="workspaceAccount">
            <AccountControl {...account} />
          </div>
          <button
            aria-label="How to use StockCast"
            title="How to use StockCast"
            className="icon"
            onClick={() => show("Reading StockCast")}
          >
            <CircleHelp size={19} />
          </button>
        </div>
      </header>
      <main className="frame">
        <div className="head flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1>
              {tab === "Overview" ? "Inventory forecast" : "Model backtests"}
            </h1>
            {dataset && (
              <div className="meta flex items-center flex-wrap gap-2">
                <button disabled={!!busy} onClick={() => show("Datasets")}>
                  <Database size={14} />
                  {dataset.name}
                  <ChevronDown size={13} />
                </button>
                <span>
                  {day(dataset.start, true)} to {day(dataset.end, true)}
                </span>
              </div>
            )}
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            {dataset && (
              <>
                <button className="btn" disabled={!!busy} onClick={openData}>
                  <Upload size={15} />
                  Load data
                </button>
                {runButton}
              </>
            )}
          </div>
        </div>
        {error && (
          <div className="error mb-4 row" role="alert">
            {error}
            <button
              className="icon"
              aria-label="Dismiss error"
              onClick={() => fail("")}
            >
              <X size={16} />
            </button>
          </div>
        )}
        {busy ? (
          <div role="status" className="card empty">
            <Activity size={28} />
            <h3>{busy}</h3>
            <p>All processing runs on this computer.</p>
          </div>
        ) : !run || !item || !dataset ? (
          <section className="card empty">
            <Database size={32} />
            <h2>
              {dataset
                ? "Sales data ready"
                : "Load daily sales to forecast demand"}
            </h2>
            <p>
              {dataset
                ? fmt(dataset.rows, 0) +
                  " rows across " +
                  dataset.skus +
                  " SKUs. Run a forecast to see held-out scores and reorder plans."
                : "Upload a CSV or generate 610 days of sales for 15 products. The demo trains locally and includes a backtest."}
            </p>
            {!dataset ? (
              <div className="flex gap-3 flex-wrap justify-center">
                <button className="btn" onClick={openData}>
                  <FileUp size={16} />
                  Upload CSV
                </button>
                <button className="btn primary" onClick={generate}>
                  Generate demo data
                </button>
              </div>
            ) : (
              <button
                className="textButton"
                onClick={() => show("Run settings")}
              >
                Review run settings
              </button>
            )}
          </section>
        ) : (
          <>
            {tab === "Overview" ? (
              <>
                <Strip metrics={run.metrics} />
                <div className="runInfo">
                  <span>LightGBM vs seasonal naive</span>
                  <span>
                    {run.config.folds} folds of {run.config.horizon} days ·{" "}
                    {run.config.gap}-day gap
                  </span>
                </div>
                <div className="workspace">
                  <Products
                    key={run.id}
                    demo={dataset.demo}
                    items={run.items}
                    active={item.sku}
                    choose={setSku}
                  />
                  <Detail
                    key={run.id + ":" + item.sku}
                    item={item}
                    example={dataset.demo}
                    runId={run.id}
                  />
                </div>
              </>
            ) : (
              <Backtests run={run} />
            )}
          </>
        )}
      </main>
      {dialog && (
        <Dialog title={dialog} close={() => show("")}>
          {dialog === "Reading StockCast" && <Guide />}
          {dialog === "Datasets" && (
            <>
              <div className="datasetList">
                {datasets.map((d) => (
                  <button
                    key={d.id}
                    onClick={() =>
                      void action("Loading dataset…", () => refresh(d.id))
                    }
                  >
                    <b>
                      #{d.id} {d.name}
                    </b>
                    <span>
                      {fmt(d.rows, 0)} rows · {d.skus} SKUs
                    </span>
                  </button>
                ))}
              </div>
              <button className="btn" onClick={openData}>
                Load new data
              </button>
            </>
          )}
          {dialog === "Load data" && (
            <div className="guide">
              <h4>Upload CSV</h4>
              <label>
                Input format
                <select
                  value={adapter}
                  onChange={(e) => setAdapter(e.target.value)}
                >
                  <option value="daily">Daily SKU sales</option>
                  <option value="transactions">UCI transactions</option>
                </select>
              </label>
              <p>
                {adapter === "daily"
                  ? "date, sku, units_sold, unit_price, promo_flag, stockout_flag"
                  : "StockCode, InvoiceDate, Quantity and Price or UnitPrice. Positive transactions only. Missing days after first sale count as zero."}
              </p>
              <input
                type="file"
                aria-label="Sales CSV"
                accept=".csv,text/csv"
                onChange={(e) => setFile(e.target.files?.[0])}
              />
              <p>
                UTF-8 CSV up to 8 MiB. The current run settings need at least{" "}
                {84 + config.folds * config.horizon + 2 * config.gap} calendar
                days.
              </p>
              <button className="btn primary" disabled={!file} onClick={upload}>
                Import CSV
              </button>
              <hr />
              <h4>Sample inventory</h4>
              <p>
                Generate 15 products and run the forecast locally. Your saved
                datasets stay available.
              </p>
              <button className="btn" onClick={generate}>
                Generate demo data
              </button>
            </div>
          )}
          {dialog === "Run settings" && (
            <div className="guide">
              <p>
                Choose the chronological validation windows. The planner always
                predicts the next 28 days.
              </p>
              {(
                [
                  ["folds", "Folds", 2, 6],
                  ["horizon", "Test days per fold", 1, 28],
                  ["gap", "Gap before test (days)", 0, 28],
                ] as const
              ).map(([k, label, min, max]) => (
                <label key={k}>
                  {label}
                  <select
                    value={config[k]}
                    onChange={(e) =>
                      configure({ ...config, [k]: +e.target.value })
                    }
                  >
                    {Array.from({ length: max - min + 1 }, (_, i) => (
                      <option key={i} value={i + min}>
                        {i + min}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
              <p>
                At least {84 + config.folds * config.horizon + 2 * config.gap}{" "}
                calendar days required. This dataset has {dataset?.days}.
              </p>
              <button className="btn primary" onClick={() => show("")}>
                Done
              </button>
            </div>
          )}
        </Dialog>
      )}
    </>
  );
}
