import { useEffect, useState } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ArrowDown,
  ArrowUp,
  ChevronDown,
  Info,
  RotateCcw,
  SlidersHorizontal,
  TriangleAlert,
} from "lucide-react";
import {
  Band,
  Explain,
  Item,
  Scenario,
  day,
  fmt,
  pct,
  post,
  request,
  signed,
} from "./types";

export function Risk({ tier }: { tier: string }) {
  return <span className={"risk " + tier.toLowerCase()}>{tier}</span>;
}

function Hover({
  active,
  payload,
}: {
  active?: boolean;
  payload?: readonly { payload?: Band }[];
}) {
  const r = payload?.[0]?.payload;
  if (!active || !r) return null;
  return (
    <div className="hoverbox">
      <strong>{day(r.date, true)}</strong>
      {r.actual !== undefined && (
        <div>
          Actual <b>{fmt(r.actual, 0)}</b>
        </div>
      )}
      <div>
        P90 <b>{fmt(r.p90)}</b>
      </div>
      <div>
        P50 <b>{fmt(r.p50)}</b>
      </div>
      <div>
        P10 <b>{fmt(r.p10)}</b>
      </div>
      {r.anomaly && <span className="warn capitalize">{r.anomaly}</span>}
      {r.stockout && <p>Reported stockout</p>}
    </div>
  );
}
function Marker({
  cx,
  cy,
  payload,
}: {
  cx?: number;
  cy?: number;
  payload?: Band;
}) {
  if (!payload?.anomaly || cx === undefined || cy === undefined) return <g />;
  return (
    <circle
      cx={cx}
      cy={cy}
      r={4.6}
      fill="#d86736"
      stroke="white"
      strokeWidth={1.6}
    />
  );
}

function Fan({ history, forecast }: { history: Band[]; forecast: Band[] }) {
  const [span, setSpan] = useState(28);
  const past = history.slice(-span);
  const data = [...past, ...forecast].map((r, i) => ({
    ...r,
    band: [r.p10, r.p90],
    prior: i <= past.length ? r.p50 : undefined,
    future: i >= past.length ? r.p50 : undefined,
  }));
  const boundary = forecast[0].date;
  const ticks = data.filter((_, i) => i % 7 === 0).map((r) => r.date);
  const alerts = past.filter((r) => r.anomaly);
  return (
    <>
      <div className="chartHeading flex items-center justify-between gap-3 flex-wrap">
        <div className="legend flex items-center flex-wrap">
          <span>
            <i className="actual" />
            Actual
          </span>
          <span>
            <i className="prediction" />
            P50 forecast
          </span>
          <span>
            <i className="band" />
            P10 to P90
          </span>
          <span>
            <i className="dot" />
            Anomaly
          </span>
        </div>
        <div className="selectBox">
          <select
            aria-label="History shown"
            value={span}
            onChange={(e) => setSpan(+e.target.value)}
          >
            <option value={14}>14 days prior</option>
            <option value={28}>28 days prior</option>
            <option value={168}>All test days</option>
          </select>
          <ChevronDown size={14} />
        </div>
      </div>
      <div
        className="chart"
        aria-label="Daily sales in units and 28 forecast days"
      >
        <ResponsiveContainer
          initialDimension={{ width: 640, height: 225 }}
          width="100%"
          height="100%"
        >
          <ComposedChart
            data={data}
            margin={{ left: 0, right: 16, top: 22, bottom: 0 }}
          >
            <CartesianGrid
              vertical={false}
              stroke="#e7eceb"
              strokeDasharray="4 4"
            />
            <XAxis
              dataKey="date"
              ticks={ticks}
              minTickGap={18}
              axisLine={false}
              tickLine={false}
              tickMargin={10}
              tickFormatter={(s) => day(s)}
              fontSize={11}
              stroke="#647471"
            />
            <YAxis
              width={38}
              tickLine={false}
              axisLine={false}
              allowDecimals={false}
              fontSize={11}
              stroke="#647471"
            />
            <Tooltip
              content={<Hover />}
              cursor={{ stroke: "#759991", strokeDasharray: "4 4" }}
              isAnimationActive={false}
            />
            <ReferenceArea
              x1={boundary}
              x2={forecast.at(-1)!.date}
              fill="#f3faf7"
              fillOpacity={1}
            />
            <Area
              dataKey="band"
              stroke="none"
              type="linear"
              fill="#9adcca"
              fillOpacity={0.55}
              isAnimationActive={false}
              activeDot={false}
            />
            <Line
              dataKey="prior"
              stroke="#399d87"
              strokeWidth={1.7}
              strokeDasharray="4 3"
              type="linear"
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="future"
              stroke="#05735e"
              strokeWidth={2.5}
              type="linear"
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="actual"
              stroke="#243851"
              strokeWidth={2.2}
              dot={<Marker />}
              type="linear"
              isAnimationActive={false}
            />
            <ReferenceLine
              x={boundary}
              stroke="#649b8d"
              strokeDasharray="4 4"
              label={{
                value: "Forecast start",
                position: "top",
                fill: "#40756a",
                fontSize: 11,
              }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <details className="anomaly">
        <summary>
          <TriangleAlert size={15} />
          {alerts.length} {alerts.length === 1 ? "anomaly" : "anomalies"} in{" "}
          {past.length} test days <ChevronDown size={14} />
        </summary>
        {alerts.length === 0 && (
          <p>No sales outside the estimated band for these days.</p>
        )}
        {alerts.map((r) => (
          <div key={r.date} className="alertRow">
            <span>{day(r.date)}</span>
            <strong className="capitalize">{r.anomaly}</strong>
            <span>
              {r.actual} sold, expected {fmt(r.p10)} to {fmt(r.p90)}{" "}
              {r.stockout ? "(stockout)" : ""}
            </span>
          </div>
        ))}
      </details>
    </>
  );
}

function Drivers({
  explanation,
  forecast,
  date,
  change,
}: {
  explanation?: Explain;
  forecast: Band[];
  date: string;
  change: (s: string) => void;
}) {
  const exp = explanation;
  const max = exp
    ? Math.max(0.01, ...exp.drivers.map((d) => Math.abs(d.impact)))
    : 1;
  return (
    <section className="card padded drivers">
      <div className="row">
        <h3>Forecast drivers</h3>
        <div className="selectBox">
          <select
            aria-label="Forecast explanation date"
            value={date}
            onChange={(e) => change(e.target.value)}
          >
            {forecast.map((r) => (
              <option key={r.date} value={r.date}>
                {day(r.date)}
              </option>
            ))}
          </select>
          <ChevronDown size={14} />
        </div>
      </div>
      {!exp ? (
        <p className="muted mt-5">Calculating feature contributions…</p>
      ) : (
        <>
          <p className="muted mt-2">
            Top five influences on the {fmt(exp.p50)} unit P50 forecast.
          </p>
          <div className="barLegend">
            <span>
              <ArrowDown size={13} />
              Lowers
            </span>
            <span>
              <ArrowUp size={13} />
              Raises
            </span>
          </div>
          <div className="barPlot">
            {exp.drivers.map((d) => (
              <div
                className="barRow"
                key={d.key}
                title={d.name + " = " + fmt(d.value, 3)}
              >
                <span>{d.name}</span>
                <div className="barTrack">
                  <div
                    className={d.impact < 0 ? "minus" : "plus"}
                    style={{ width: (Math.abs(d.impact) / max) * 49 + "%" }}
                  />
                </div>
                <b className={d.impact < 0 ? "warn" : "positive"}>
                  {signed(d.impact)}
                </b>
              </div>
            ))}
          </div>
          <div className="explainText">
            Model average <b>{fmt(exp.base, 2)}</b> units. Other features
            contribute <b>{signed(exp.other)}</b> units.
            {Math.abs(exp.adjustment) > 0.0001 && (
              <>
                {" "}
                Forecast adjustment <b>{signed(exp.adjustment)}</b> units.
              </>
            )}
            <p className="mt-2">
              SHAP values describe the model’s prediction. They do not establish
              cause.
            </p>
          </div>
        </>
      )}
    </section>
  );
}

const defaults = (item: Item) => ({
  discount: 0,
  promo: false,
  lead: 7,
  stock: String(item.on_hand),
  holding: "1",
  shortage: "5",
});
export function Detail({
  item,
  example,
  runId,
}: {
  item: Item;
  example: boolean;
  runId: number;
}) {
  const [form, set] = useState(defaults(item));
  const [date, setDate] = useState(item.forecast[0].date);
  const [scenario, setResult] = useState<Scenario>();
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState(true);
  const valid =
    form.stock.trim() !== "" &&
    Number.isInteger(+form.stock) &&
    +form.stock >= 0 &&
    +form.stock <= 1e11 &&
    +form.holding > 0 &&
    +form.shortage > 0 &&
    +form.holding <= 1e9 &&
    +form.shortage <= 1e9;
  useEffect(() => {
    const abort = new AbortController();
    setMessage("");
    setPending(true);
    if (!valid) {
      setMessage("Enter whole units on hand and positive costs.");
      setPending(false);
      return;
    }
    const t = setTimeout(() => {
      request<Scenario>("runs/" + runId + "/what-if", {
        ...post({
          sku: item.sku,
          unit_price_change_pct: -form.discount,
          promo_flag: form.promo ? 1 : 0,
          lead_time_days: form.lead,
          on_hand: +form.stock,
          holding_cost: +form.holding,
          stockout_cost: +form.shortage,
          forecast_date: date,
        }),
        signal: abort.signal,
      })
        .then((r) => {
          if (!abort.signal.aborted) setResult(r);
        })
        .catch((e) => {
          if (!abort.signal.aborted) setMessage(e.message);
        })
        .finally(() => {
          if (!abort.signal.aborted) setPending(false);
        });
    }, 135);
    return () => {
      clearTimeout(t);
      abort.abort();
    };
  }, [date, item.sku, runId, form, valid]);
  const plan = scenario?.plan || item.plan;
  const forecast = scenario?.forecast || item.forecast;
  const changed = JSON.stringify(defaults(item)) !== JSON.stringify(form);
  const update = (values: Partial<typeof form>) => set({ ...form, ...values });
  return (
    <div className="detail min-w-0">
      <section className="card forecast">
        <div className="titleRow flex justify-between flex-wrap items-start gap-2">
          <div>
            <div className="flex items-center gap-3 flex-wrap">
              <h2>{item.product}</h2>
              <Risk tier={plan.tier} />
            </div>
            <p className="muted mt-1">
              {item.sku} <span className="divider">/</span> Daily demand in
              units
            </p>
          </div>
          <div className="order">
            <small>{changed ? "Scenario order" : "Suggested order"}</small>
            <div>
              {!message ? fmt(plan.order, 0) : "N/A"} <span>units</span>
            </div>
          </div>
        </div>
        <Fan history={item.history} forecast={forecast} />
        <details className="dailyData">
          <summary>
            Daily forecast <ChevronDown size={14} />
          </summary>
          <p className="muted">
            P10 is the low estimate, P50 is the median and P90 is the high
            estimate. Select a date to see its drivers below.
          </p>
          <div className="dailyScroll">
            <table className="compare">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>P10</th>
                  <th>P50</th>
                  <th>P90</th>
                </tr>
              </thead>
              <tbody>
                {forecast.map((r) => (
                  <tr
                    key={r.date}
                    className={date === r.date ? "chosenDay" : ""}
                  >
                    <td>
                      <button
                        className="textButton"
                        onClick={() => setDate(r.date)}
                      >
                        {day(r.date)}
                      </button>
                    </td>
                    <td>{fmt(r.p10)}</td>
                    <td>{fmt(r.p50)}</td>
                    <td>{fmt(r.p90)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
        <div className="planStrip" aria-live="polite">
          <div>
            <span>Lead time</span>
            <b>
              {form.lead} {form.lead === 1 ? "day" : "days"}
            </b>
          </div>
          <div>
            <span>P50 demand</span>
            <b>{fmt(plan.p50, 0)}</b>
          </div>
          <div>
            <span>P90 demand</span>
            <b>{fmt(plan.p90, 0)}</b>
          </div>
          <div>
            <span>Safety stock</span>
            <b>{fmt(plan.safety, 0)}</b>
          </div>
          <div>
            <span>Stockout risk</span>
            <b className={plan.tier.toLowerCase()}>{pct(plan.risk)}</b>
          </div>
        </div>
      </section>
      <div className="lowerGrid">
        <Drivers
          forecast={forecast}
          explanation={scenario?.explanation}
          date={date}
          change={setDate}
        />
        <section className="card padded controls">
          <div className="row">
            <h3 className="flex items-center gap-2">
              <SlidersHorizontal size={17} />
              What-if planner
            </h3>
            <button
              className="textButton"
              disabled={!changed}
              onClick={() => set(defaults(item))}
            >
              <RotateCcw size={13} />
              Reset
            </button>
          </div>
          <p className="muted mt-2">
            {example
              ? "Demo stock and costs are illustrative."
              : "Enter your stock and unit costs."}{" "}
            Changes are temporary.
          </p>
          <label className="range">
            Supplier lead time{" "}
            <b>
              {form.lead} {form.lead === 1 ? "day" : "days"}
            </b>
            <input
              type="range"
              min={1}
              max={28}
              value={form.lead}
              onChange={(e) => update({ lead: +e.target.value })}
            />
          </label>
          <label className="range">
            Planned discount <b>{form.discount}%</b>
            <input
              type="range"
              min={0}
              max={50}
              step={1}
              value={form.discount}
              onChange={(e) => update({ discount: +e.target.value })}
            />
          </label>
          <div className="row promo">
            <label>
              <input
                type="checkbox"
                checked={form.promo}
                onChange={(e) => update({ promo: e.target.checked })}
              />
              Promotion
            </label>
            <span>Unit price {fmt(scenario?.price ?? item.price, 2)}</span>
          </div>
          <div className="inputGrid">
            {(
              [
                ["stock", "On hand"],
                ["holding", "Holding cost"],
                ["shortage", "Stockout cost"],
              ] as const
            ).map(([k, label]) => (
              <label key={k}>
                {label}
                <input
                  type="number"
                  min={k === "stock" ? 0 : 0.01}
                  step={k === "stock" ? 1 : 0.01}
                  value={form[k]}
                  onChange={(e) => update({ [k]: e.target.value })}
                />
              </label>
            ))}
          </div>
          {message ? (
            <div role="alert" className="error mt-3">
              {message}
            </div>
          ) : (
            <p className="reorderNote">
              <Info size={15} />
              {pending
                ? "Updating forecast…"
                : "Target " +
                  fmt(plan.target, 0) +
                  " units at " +
                  pct(plan.service) +
                  " service. " +
                  (plan.order
                    ? "Order " + fmt(plan.order, 0) + " units."
                    : "Stock covers the target.")}
            </p>
          )}
        </section>
      </div>
    </div>
  );
}
