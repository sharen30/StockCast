# StockCast

StockCast forecasts daily units sold by SKU, explains the median prediction and suggests a replenishment quantity. It runs locally with Python, LightGBM, SHAP, SQLite and a prebuilt React dashboard. All application requests stay on the computer. No LLM, cloud account, remote font, API key or public dataset is needed.

## Start on Windows

1. Install 64-bit Python 3.12 with the Python launcher.
2. Clone the repository or extract the complete ZIP to a writable folder. Keep the files and subfolders together.
3. Double-click `Start-StockCast.cmd`. The first start creates a virtual environment, installs the Python requirements and trains the demo if the database is empty. It opens the home page in your browser.
4. Leave the console open while using StockCast. Press Ctrl+C to stop. The next launch reuses the saved data.

The dashboard is already built. Node.js is only needed to change the interface. The first installation requires internet access unless you supply the compatible Windows packages in `wheels/`. Forecasting, validation and explanations work offline.

The Windows launcher loads the package using its location on disk, so it can start from another working directory. It selects an available loopback port from 8000 through 8020. If startup fails, it opens `StockCast-startup.log` in Notepad.

### Other platforms and manual startup

Run commands in the directory containing this README. On Linux and macOS use Python 3.12 and an OpenMP runtime for LightGBM. For example, Debian-based Linux uses `libgomp1`. Use the following commands in a terminal.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m stockcast --demo --open
```

In Windows PowerShell you can also run these commands manually. Using the explicit interpreter path avoids PowerShell activation policies.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m stockcast --demo --open
```

Omit `--demo` to start with no automatic data generation. Omit `--open` to open the address yourself. The default bind address is `127.0.0.1` and the port is `8000`. For manual startup with `python -m stockcast`, set `STOCKCAST_PORT` to change it. The database defaults to `data/stockcast.db` relative to the launch directory. Set `STOCKCAST_DB` to use another local path. Stop the server before copying the database for a backup. Keep the app on loopback. For a full backup include the adjacent profiles directory.

### Docker Compose

From the project root run `docker compose up --build` and visit [StockCast](http://127.0.0.1:8000). The first image build needs access to image and package registries. The running application uses local assets and a named SQLite volume. `docker compose down` stops the service and retains the volume. The Docker volume and the regular Python database are separate.

## Home and optional local sign-in

The home page opens at `/`. Use **Dashboard** to open `/#/dashboard`, or select the StockCast logo to come back. The navbar also links to How it works, Order preview and FAQ. **Upload CSV** opens the import dialog. **Try the demo** opens an existing synthetic store or creates one and runs the models locally. Opening the dashboard by itself does not train a model.

The order preview uses a saved sample from the default seed 42 run. It sums daily forecasts for the first 1 to 14 days and uses the same default holding and shortage costs as the dashboard. Edits do not modify saved runs. The full dashboard supports 28 days. The homepage photo, icons and fonts are bundled locally.

- **Guest** opens the original database on this computer. Existing data remains accessible to anyone who can open the guest dashboard.
- **Sign in** and **Create an account** let you start an independent workspace. Each account has its own datasets, models and downloads. Sign out through the account menu to return home. Keep your password safe. There is no email or password recovery service.
- Accounts are local to this installation. With default settings the app stores salted scrypt password digests in `data/stockcast.db.profiles/accounts.db` and separate SQLite databases in the same folder. Sessions are held in memory, expire after 12 hours and end at server restart. The database files are not encrypted. Use this on a trusted device. Check any sync settings on the data directory, particularly on a OneDrive desktop.
- The application runs a single local server process. It does not upload data to an account provider or require a public service.

## A quick demonstration

1. Select **Try the demo** on the home page or choose **Generate demo data**. It builds 15 products over 610 days, from 31 March 2025 through 30 November 2026, and performs a real backtest. The demo has three products each for steady, weekend-heavy, seasonal, promotion-sensitive and intermittent sales.
2. Search for **Whole milk**. The table shows its original stock level and risk tier. In the chart, dark ink shows actual sales, dashed green shows historical held-out medians and solid green shows future medians. The band is the daily low-to-high range. Click the anomaly count for dates and recorded stockouts.
3. Expand **Daily forecast**. Pick any of the next 28 days or use the date control in **Forecast drivers**. The five bars rank the strongest influences on the median in units. Green raises the estimate and orange lowers it.
4. Select **Dark chocolate**. In **What-if planner**, enable promotion and try a 20% discount. Increase lead time from 7 to 12 days, then change stock on hand. The order, risk, lead-time demand and safety buffer update. A longer lead time changes how many daily forecasts are added. It does not change daily sales predictions. Reset restores the original inputs.
5. Open **Backtests**. Compare the three methods, inspect individual folds and download the scored predictions CSV. Each row contains a date, SKU, method, fold, actual sales, three predictions, seasonal scale, anomaly and stockout flag.

The demo's stock levels are illustrative multiples of trailing average sales. Actual stock is absent from the CSV schema. Uploaded products initially use zero on hand. Enter the real inventory and per-unit costs before relying on an order. Scenario settings reset when switching products or leaving the page. The product table always refers to the original seven-day plan. StockCast does not place orders.

## Load your sales

Choose **Load data**, select the format and import a UTF-8 comma-separated CSV. After validation, click **Run forecast**. Use the sliders icon beside the run button to change fold count, test horizon or gap. The dataset selector under the page title reopens saved datasets. Each shows its latest completed run. A new upload has no scores until training succeeds.

### Daily CSV

```csv
date,sku,units_sold,unit_price,promo_flag,stockout_flag
2026-01-01,0012,18,45.00,0,0
2026-01-02,0012,23,39.00,1,0
2026-01-03,0012,0,45.00,0,1
```

| Field | Meaning |
|---|---|
| `date` | Store calendar date, YYYY-MM-DD |
| `sku` | Product identifier, 1 to 80 characters. Leading zeroes are retained. |
| `units_sold` | Observed whole units, zero or greater |
| `unit_price` | Planned selling price for that day, zero or greater, in a consistent currency |
| `promo_flag` | 1 for a known promotion, otherwise 0 |
| `stockout_flag` | 1 if supply constrained sales, otherwise 0 |
| `product`, `pattern` | Optional display name and benchmark group. Neither enters the model. |

Use one row per date and SKU. Include explicit zero sales on open days with no purchases. A missing row is treated as unknown. Missing observations are excluded from training and scoring, rolling moments use the available observations, and a missing lag uses zero. Missing observations break zero streaks. Price carries forward from earlier observations, and missing promotion flags on unobserved dates default to zero. A missing day on a sparse product may be absent from its historical chart. Combine locations only if that represents the inventory decision being made.

The limits are 8 MiB per CSV, 100 SKUs, 4,000 calendar days and 150,000 possible SKU-days across the full date range. Duplicate SKU-days, fractional units, nonfinite numbers and invalid flags are rejected. Select a smaller store or product subset before importing a large dataset. Default validation needs at least 126 calendar days. The general minimum is `28 + 56 + folds × horizon + 2 × gap`. Each test window needs observations and the initial model needs uncensored history. The short example above illustrates the format only. Use [the full sample CSV](examples/daily_sales.csv) for an import with enough history.

### UCI Online Retail II or Online Retail transactions

Use a local worksheet export. Select the desired stock codes and time window before exporting as UTF-8 CSV. Use unambiguous ISO invoice timestamps, for example `2011-11-02 13:15:00`. Choose **UCI transactions** in the upload dialog.

Required columns are `StockCode`, `InvoiceDate`, `Quantity` and `Price` or `UnitPrice`. Optional `Invoice` or `InvoiceNo` identifies cancellations beginning with C. Positive quantities and positive prices are aggregated by day and stock code. The adapter excludes returns and cancellations, calculates the quantity-weighted unit price, and fills days from first sale to the selected period end with zero units and the last observed price. Promotion and stockout flags default to zero. This assumes the export covers every trading day. Unobserved closures can look like low demand.

Historical validation assumes prices and promotions are known in advance. Transaction-derived daily average prices may only become known after sales. If they differ from scheduled prices, use the daily format with genuine advance prices, or a conservative prior price, before interpreting a benchmark as operational performance.

### Single-store M5 slice

Place `sales_train_evaluation.csv` or `sales_train_validation.csv`, `calendar.csv` and `sell_prices.csv` in one directory. Run the adapter locally.

```sh
python scripts/m5_slice.py ./m5-files --store CA_1 --limit 15 --days 610 --output m5.csv
```

The script reads sales and prices in chunks. It selects the first requested items for that store, maps `d_*` columns to calendar dates and joins weekly selling prices on store, item and week. Prices carry forward only. Days before the first available price are excluded. The script sets both flags to zero because price changes alone do not establish promotions or lost sales. Upload the result as **Daily SKU sales**. Real public datasets are not bundled.

## How predictions are made

The target is **sales**, a proxy for demand. A sold-out day can hide unmet demand. Stockout-flagged rows are excluded as fit and calibration labels. Recorded sales remain in past histories and in the held-out evaluation, where the flag is visible. The app does not estimate lost customers.

### Time and features

The pipeline forms a calendar grid per SKU. Every sales window stops at day t minus one. The same numerical kernel builds training features and recursive forecast inputs.

- Sales lags at 1, 7, 14 and 28 calendar days, trailing 7- and 28-day mean and population standard deviation, four earlier matching weekdays, recent non-promotion average, zero-sales frequency and consecutive zero days.
- Known calendar inputs include day of week, weekend, month, and sine/cosine pairs for weekly and annual cycles.
- Planned promotion and price are the only same-day commercial inputs. Relative prices compare the plan to yesterday and to the highest price in the previous 28 days. A missing or zero reference uses the neutral ratio 1. Recent promotion frequency uses prior days only.

Three pooled LightGBM regressors use the quantile objective with alpha 0.10, 0.50 and 0.90. All SKUs share the models. Each SKU has separate historical features and tail corrections. Recursive steps feed rounded, nonnegative predicted medians into subsequent lag features, keeping sales histories in whole units. Displayed predictions and scores retain their precision. If the entire observed history is zero, the forecast is zero. For little or no history the shared model has limited evidence, so review forecasts carefully.

### Validation and calibration

1. Scikit-learn `TimeSeriesSplit` splits the ordered calendar dates once for all SKUs. Training expands through time. By default there are three nonoverlapping 14-day test windows and no gap. The gap setting leaves that many dates between the last observed training day and the first scored day.
2. Within each training block, withhold the final 56 days for calibration. Model fitting ends before this block and its first gap. Predict the calibration days in successive blocks using only observations available at each origin. Compute residuals `actual - raw quantile` separately for each method and tail.
3. Add the historical 10th percentile of lower residuals to P10 and the 90th percentile of upper residuals to P90. The lower and higher empirical order statistics are used respectively. SKUs with fewer than 14 valid calibration errors borrow pooled errors. No available errors means zero correction. The median stays anchored. Clamp negatives to zero, cap the lower tail at the median and raise the upper tail to at least the median.
4. Forecast recursively through the gap and test dates without consuming any sales from those dates. The only future inputs are the calendar and assumed known price and promotion schedule. The seasonal baseline repeats sales at t minus 7, falling back to the available trailing mean when missing. The second baseline recursively uses the trailing 28-day mean. Both get calibration bands from their own past errors.
5. Compare all three methods on exactly the same observed test rows. Earlier test observations may enter later folds once they are in the past. Historical anomaly markers cover only these out-of-sample LightGBM dates. Strictly above P90 means unexpected spike. Strictly below P10 means unexpected drop.
6. The live 28-day model uses its own preceding 56-day calibration block with a 28-day forecast length and no gap. Its default future plan carries the latest price with promotions off. Validation horizon and gap settings change evaluation only. A default 14-day score does not measure accuracy on all 28 live forecast days.

### Reading the scores

| Score | Calculation and interpretation |
|---|---|
| MAE | Mean absolute difference between actual sales and P50. Measured in units per SKU-day. |
| WAPE | Sum of absolute errors divided by total absolute actual sales. Undefined if total sales are zero. |
| MASE | Mean absolute error scaled per observation by the SKU's average absolute seven-day difference in that fold's training history. Rows with zero or unavailable scale are excluded and counted separately. No valid scale gives N/A. |
| Pinball | For error e = actual minus predicted quantile, loss is `max(alpha × e, (alpha - 1) × e)`. The overall value averages the three mean losses equally. |
| Coverage | Share of actuals inside the inclusive P10 to P90 band. The nominal target is 80%. Very wide bands can cover too often, so inspect loss alongside coverage. |

WAPE weights high-volume products heavily. For a slow mover selling one unit in a month, two units of absolute error give 200% WAPE. A month with zero sales has no meaningful WAPE. Look at MAE, valid MASE scales, pinball and the actual chart together. The demo's intermittent group illustrates this with 0.31 units of MAE and WAPE above 100%.

### Explanations and purchasing

SHAP `TreeExplainer` evaluates the selected date's median model row, including any recursive lags affected by a scenario. It returns five features ranked by absolute impact, with signed values in units. Model average plus all contributions gives the raw median. The remaining contributions and any correction for bounds or an all-zero history are shown separately. These are associations learned by the model. A simulated promotion is not a causal estimate of its effect.

For a lead time of L days the calculator sums the first L daily quantiles separately. This assumes daily demand ranks move together. It is a simplifying, often conservative approximation to the distribution of cumulative demand. It does not imply calibrated lead-time coverage.

- Let H be the per-unit holding cost for the planning period and S the per-unit cost of a shortage. The service fraction is `S / (S + H)`. Both costs must be positive in the same currency.
- Interpolate a piecewise linear demand curve at probabilities 0, 0.1, 0.5, 0.9 and 1 using unit totals 0, P10, P50, P90 and 1.25 times P90. The two endpoints are assumptions. The suggested order is `max(0, ceil(demand at service fraction) - on hand)`. Safety stock is the positive difference between unrounded service demand and P50, rounded up.
- Invert the same curve at on-hand inventory to estimate the chance of demand exceeding it before delivery. Equal demand knots use the rightmost cumulative probability. Medium risk starts at 20% and high risk starts at 50%. These are planning thresholds. The probability has not been validated against real inventory outcomes.
- The calculation assumes one replenishment decision with no outstanding inbound shipments, supplier minimums or case-size constraints. The cost settings affect the order target. Only demand, lead time and inventory affect pre-delivery risk.

## Reproduce the benchmarks

```sh
python scripts/generate_demo_data.py --output demo.csv
python scripts/run_backtest.py --csv demo.csv --output benchmarks/replay.md
python scripts/run_backtest.py --seed 2027 --gap 3 --output benchmarks/independent.md
python scripts/robustness.py
```

The standalone runner defaults to the built-in seed 42. It accepts `--folds`, `--horizon`, `--gap` and `--adapter transactions`. It writes a Markdown table and matching CSV of scored rows. The robustness script repeats the experiment for five seeds at two gaps.

| Demo method | MAE | WAPE | MASE | Mean pinball | 80% coverage |
|---|---:|---:|---:|---:|---:|
| LightGBM | 4.2691 | 15.29% | 0.6164 | 1.3775 | 80.63% |
| Seasonal naive | 7.4746 | 26.76% | 0.9879 | 2.6208 | 82.86% |
| 28-day mean | 7.2711 | 26.03% | 0.9234 | 2.2866 | 80.32% |

These are synthetic results for 630 scored SKU-days per method. The default demo was inspected during development. A separate draw with a three-day gap yielded 75.71% coverage. The five-seed follow-up averaged 79.97% at each gap setting. Simulated data cannot establish performance at a particular store.

- [Default results, folds, patterns and individual SKUs](benchmarks/demo.md)
- [Additional seed with a three-day gap](benchmarks/independent.md)
- [Repeated simulation results](benchmarks/robustness.md)
- [Test scope and known limits](QA.md)

## Development and tests

The backend is in `stockcast/`. The React, TypeScript, Tailwind and Recharts source is in `frontend/src/`. Vite builds `frontend/dist/`, served by FastAPI. To develop with Node 22.12+ or Node 24, start the API, then run `npm ci` and `npm run dev` in `frontend/`. The development proxy forwards `/api` to the local backend on port 8000. Run `npm run build` after UI edits. Restart Python if the static folder did not exist at startup.

From the project root, with the Python environment active, run the following optional developer checks. These development packages and Chromium are separate from the application requirements.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m playwright install chromium
```

For the full browser test use `STOCKCAST_BROWSER_TESTS=1 python -m pytest -q` on Linux or macOS. On PowerShell set `$env:STOCKCAST_BROWSER_TESTS = "1"` on its own line, then run `python -m pytest -q`. An installed browser can be selected via `CHROMIUM_PATH`. Tests create temporary databases. No personal sales data is required.

### HTTP and storage

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Local readiness |
| `GET /api/session` | Current local username or null for a guest |
| `POST /api/register` | Create a separate local workspace using username and password |
| `POST /api/login` | Start a local session with an HTTP-only cookie |
| `POST /api/logout` | End the session and return to guest access |
| `GET /api/state?dataset_id=1` | Dataset list and most recent completed run for a dataset. Omit the ID for the newest dataset. |
| `POST /api/datasets/demo` | Generate and store sales only |
| `POST /api/datasets/upload?adapter=daily` | Multipart field `file`. Change adapter to `transactions` for the UCI format. |
| `POST /api/datasets/1/runs` | Train and evaluate with optional JSON fields `folds`, `horizon` and `gap` |
| `POST /api/runs/1/what-if` | Recalculate one product, its order and SHAP drivers without writing to SQLite |
| `GET /api/runs/1/predictions.csv` | Export scored rows for all methods |

Use the dataset and run IDs returned by the server. A sample scenario body for the built-in demo follows.

```json
{
  "sku": "SC-011",
  "forecast_date": "2026-12-04",
  "promo_flag": 1,
  "unit_price_change_pct": -20,
  "lead_time_days": 12,
  "on_hand": 150,
  "holding_cost": 1,
  "stockout_cost": 5
}
```

A negative price change means a discount. The endpoint supports changes from -95% to +100%, a 1 to 28 day lead and an optional explanation date inside the forecast. Omitted on-hand stock is zero. The demo UI sends its illustrative inventory explicitly. The API schema is available locally at `/openapi.json`.

SQLite stores normalized daily CSV data and metadata in `datasets`, completed results, LightGBM text models, calibration corrections and scored rows in `runs`, and per-fold and pooled measures in `metrics`. Fold 0 denotes the pooled metrics. Uploaded files are closed after parsing. No raw transaction file is retained. The normalized sales rows remain in the local database.

## Troubleshooting

- **No dashboard**. Launch from the extracted project folder. Use the local HTTP address and keep the console open. Opening the HTML file directly cannot connect to the API.
- **Python cannot be found**. Use 64-bit Python 3.12 with its Windows launcher. If an OpenMP DLL is missing, check the 64-bit Microsoft Visual C++ runtime. Keep the project folder on a local drive with write access.
- **Port in use**. Close the previous StockCast process or choose another port using `STOCKCAST_PORT`. The browser opened by `--open` uses that port.
- **History too short**. Load more calendar days or reduce the validation horizon, gap or folds. Training cannot infer performance without a test window.
- **Moving the project**. Python virtual environments contain absolute paths. Recreate the project-local `.venv` after moving an installation. Keep the `data` folder for saved runs.
