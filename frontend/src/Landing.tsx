import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  FileUp,
  Grid2X2,
  LockKeyhole,
  Menu,
  Milk,
  Minus,
  PackageCheck,
  Plus,
  ShoppingBasket,
  Upload,
  X,
} from "lucide-react";
import { AccountControl, type AccountProps } from "./Account";
import type { Entry } from "./main";
import examples from "./sample.json";

type Props = { account: AccountProps; visit: (entry: Entry) => void };
const links = [
  ["how-it-works", "How it works"],
  ["preview", "Order preview"],
  ["faq", "FAQ"],
];
const process = [
  [
    FileUp,
    "Start with sales",
    "Upload daily sales by product or explore the built-in demo store.",
  ],
  [
    ChartNoAxesCombined,
    "See demand ahead",
    "Check the likely range of sales for each of the next 28 days.",
  ],
  [
    PackageCheck,
    "Plan your order",
    "Factor in delivery time and stock on hand to decide how much to buy.",
  ],
] as const;
const questions = [
  [
    "Do I need to sign in?",
    "No. The dashboard opens the guest workspace on this computer. A local account gives you a separate workspace with its own datasets and forecasts. Guest uploads stay in the guest workspace.",
  ],
  [
    "What should my sales file contain?",
    "Use a UTF-8 CSV with one row per date and SKU. Include date, sku, units_sold, unit_price, promo_flag and stockout_flag. The default forecast settings need 126 calendar days. You can also import transaction records using the UCI format.",
  ],
  [
    "How does the forecast handle uncertainty?",
    "StockCast estimates a low, middle and high sales level for each day. The band from P10 to P90 aims to cover 80% of outcomes. Open Backtests in the dashboard to see how often it covered actual sales on past dates.",
  ],
  [
    "Where is my data stored?",
    "The local server stores sales, forecasts and models in SQLite files on this computer. Forecasting works offline. Accounts keep workspaces separate in the app. Anyone with access to the underlying files may still be able to read them.",
  ],
  [
    "Will StockCast place an order for me?",
    "No. You can test discounts, promotions, inventory and supplier lead times, then review the suggested quantity. You decide what to send to your supplier.",
  ],
];
function Brand() {
  return (
    <a className="brand" href="#home" aria-label="StockCast home">
      <img width="36" height="36" src="/mark.svg" alt="" />
      StockCast
    </a>
  );
}

// Frozen forecasts from the public synthetic store, never a visitor's workspace.
function sparkline(rows: number[][]) {
  const points = rows.map((r, i) => [
    (i * 200) / (rows.length - 1),
    47 - (r[1] - 48) * 2.35,
  ]);
  return points.reduce((path, [x, y], i) => {
    if (!i) return "M0 " + y;
    const [oldX, oldY] = points[i - 1],
      mid = (oldX + x) / 2;
    return (
      path + " C" + mid + " " + oldY + " " + mid + " " + y + " " + x + " " + y
    );
  }, "");
}
function basketTotal(bands: number[][], days: number, col: number) {
  return bands.slice(0, days).reduce((total, row) => total + row[col], 0);
}

function Basket({ reset }: { reset: () => void }) {
  const milk = examples[0];
  const curve = sparkline(milk.bands.slice(0, 7));
  return (
    <div className="stillLife">
      <img
        className="groceries"
        fetchPriority="high"
        width="1402"
        height="1122"
        src="/basket.webp"
        alt="A green shopping basket with milk, fresh vegetables, a baguette and an orange"
      />
      <div className="stockSeal" aria-hidden="true">
        <svg viewBox="0 0 110 110">
          <path
            fill="currentColor"
            d={
              Array.from({ length: 44 }, (_, i) => {
                const t = (i * Math.PI) / 22;
                const r = i % 2 ? 48 : 55;
                return (
                  (i === 0 ? "M" : "L") +
                  (55 + Math.sin(t) * r) +
                  "," +
                  (55 - Math.cos(t) * r)
                );
              }).join(" ") + "Z"
            }
          />
        </svg>
        <div>
          <b>28</b>
          <strong>DAY</strong>
          <span>FORECAST</span>
        </div>
      </div>
      <a
        href="#preview"
        onClick={reset}
        className="milkCard"
        aria-label="Explore the Whole milk sample order"
      >
        <div className="milkHeading">
          <Milk size={18} />
          <b>Whole milk</b>
          <ArrowUpRight size={15} />
        </div>
        <div className="milkFigure">
          <b>{Math.round(basketTotal(milk.bands, 7, 1))}</b> units
        </div>
        <span>7-day demo forecast</span>
        <svg className="milkLine" aria-hidden="true" viewBox="-2 0 204 56">
          <path d={curve + " L200 55 L0 55 Z"} fill="#e1f3e9" />
          <path
            d={curve}
            stroke="currentColor"
            strokeWidth="2.7"
            strokeLinecap="round"
            fill="none"
          />
        </svg>
      </a>
    </div>
  );
}

function Planner({ visit }: Pick<Props, "visit">) {
  const [which, choose] = useState(0);
  const [lead, change] = useState(7);
  const [stock, setStock] = useState(String(examples[0].stock));
  const sku = examples[which];
  const median = basketTotal(sku.bands, lead, 1);
  const high = basketTotal(sku.bands, lead, 2);
  // Default holding and shortage costs (1 and 5), as in inventory.reorder.
  const target = Math.ceil(median + (high - median) * ((5 / 6 - 0.5) / 0.4));
  const ok = /^\d{1,6}$/.test(stock);
  const total = ok ? Math.max(target - Number(stock), 0) : null;
  function select(n: number) {
    choose(n);
    setStock(String(examples[n].stock));
  }
  return (
    <section
      className="preview marketWidth"
      id="preview"
      aria-labelledby="preview-title"
    >
      <div className="explain">
        <p className="sectionTag">Order preview</p>
        <h2 id="preview-title">
          How much should <em>you order?</em>
        </h2>
        <p>
          Try a product from the demo store. Change the delivery time or shelf
          count and see how the suggested order changes.
        </p>
        <button className="textNav" onClick={() => visit("demo")}>
          Explore the full demo <ArrowRight size={17} />
        </button>
      </div>
      <div className="planner">
        <div className="skuSwitch" role="group" aria-label="Demo product">
          {examples.map((s, i) => (
            <button
              key={s.sku}
              aria-pressed={i === which}
              onClick={() => select(i)}
            >
              {s.product}
            </button>
          ))}
        </div>
        <div className="previewForm">
          <div className="delivery">
            <label htmlFor="lead">
              Delivery in{" "}
              <b>
                {lead} {lead === 1 ? "day" : "days"}
              </b>
            </label>
            <input
              id="lead"
              aria-label="Delivery time in days"
              type="range"
              min="1"
              max="14"
              value={lead}
              onChange={(e) => change(Number(e.target.value))}
            />
          </div>
          <div>
            <label htmlFor="stock">Units on hand</label>
            <div className="stockStepper">
              <button
                aria-label="Decrease stock"
                disabled={!ok || +stock < 1}
                onClick={() => setStock(String(+stock - 1))}
              >
                <Minus size={15} />
              </button>
              <input
                id="stock"
                inputMode="numeric"
                maxLength={6}
                value={stock}
                aria-invalid={!ok}
                onChange={(e) => setStock(e.target.value)}
              />
              <button
                aria-label="Increase stock"
                disabled={!ok || +stock >= 999999}
                onClick={() => setStock(String(+stock + 1))}
              >
                <Plus size={15} />
              </button>
            </div>
          </div>
        </div>
        {!ok && <p role="alert">Enter a whole number from 0 to 999999.</p>}
        <div className="planOutput" aria-live="polite">
          <div>
            <span>Median demand</span>
            <b>{Math.round(median)}</b>
          </div>
          <div>
            <span>Target stock</span>
            <b>{target}</b>
          </div>
          <div>
            <span>Suggested order</span>
            <b>
              {total ?? "N/A"} <small>units</small>
            </b>
          </div>
        </div>
        <div className="explainTarget">
          <Check size={16} />
          Demo assumes a shortage costs five times as much as excess stock.
        </div>
      </div>
    </section>
  );
}

export function Landing({ account, visit }: Props) {
  const [menu, setMenu] = useState(false);
  const [previewId, reset] = useState(0);
  return (
    <div className="landing" id="home">
      <header className="marketHeader">
        <div
          className="marketWidth marketNav"
          onKeyDown={(e) => {
            if (e.key === "Escape") setMenu(false);
          }}
        >
          <Brand />
          <nav
            aria-label="Home"
            id="homeLinks"
            className={menu ? "expanded" : ""}
          >
            {links.map(([key, title]) => (
              <a href={"#" + key} key={key} onClick={() => setMenu(false)}>
                {title}
              </a>
            ))}
          </nav>
          <div className="marketRight">
            <AccountControl
              {...account}
              signIn={() => {
                setMenu(false);
                account.signIn();
              }}
            />
            <a className="marketButton solid topCTA" href="#/dashboard">
              Dashboard <ArrowUpRight size={17} />
            </a>
            <button
              className="menuTrigger"
              aria-label={menu ? "Close navigation" : "Open navigation"}
              aria-controls="homeLinks"
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </div>
      </header>
      <main>
        <section className="hero marketWidth">
          <div className="introduction">
            <p className="sectionTag">Retail demand forecasting</p>
            <h1>
              Know what to
              <br />
              <em>restock next.</em>
            </h1>
            <p className="standfirst">
              Use daily sales to forecast demand, spot products at risk of
              selling out, and plan how much to reorder.
            </p>
            <div className="heroButtons">
              <button
                className="marketButton solid"
                onClick={() => visit("demo")}
              >
                Try the demo <ArrowRight size={19} />
              </button>
              <button
                className="marketButton subtle"
                onClick={() => visit("upload")}
              >
                <Upload size={17} />
                Upload CSV
              </button>
            </div>
            <p className="note">
              <LockKeyhole size={14} />
              Runs locally. Your sales stay on this computer.
            </p>
          </div>
          <Basket reset={() => reset((i) => i + 1)} />
        </section>
        <section id="how-it-works" aria-label="How it works" className="steps">
          <div className="marketWidth">
            {process.map(([Icon, title, copy]) => (
              <article key={title}>
                <Icon size={30} strokeWidth={1.6} />
                <div>
                  <h2>{title}</h2>
                  <p>{copy}</p>
                </div>
              </article>
            ))}
          </div>
        </section>
        <Planner key={previewId} visit={visit} />
        <section className="answers" id="faq" aria-labelledby="faq-title">
          <div className="marketWidth">
            <div>
              <p className="sectionTag">FAQ</p>
              <h2 id="faq-title">
                Common <em>questions.</em>
              </h2>
            </div>
            <div>
              {questions.map(([q, a]) => (
                <details key={q}>
                  <summary>
                    {q}
                    <ChevronDown size={19} />
                  </summary>
                  <p>{a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>
      </main>
      <footer>
        <div className="marketWidth">
          <Brand />
          <span>
            <ShoppingBasket size={16} />
            Retail demand forecasting
          </span>
          <a href="#/dashboard">
            <Grid2X2 size={15} />
            Dashboard
          </a>
        </div>
      </footer>
    </div>
  );
}
