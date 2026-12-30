# StockCast acceptance report

The packaged application was exercised with a new Python 3.12 environment on Linux and a real headless Chromium browser. The suite completed with **39 passed** and no skipped tests when browser checks were enabled. The model results in this report are synthetic.

## Home page and local accounts

- The updated browser suite opened the landing page first, navigated via the menu, used the upload shortcut and demo, returned using the logo, and checked for horizontal overflow from 320 through 1440 pixels. It exercised account creation, reload, local sign-in, logout across two tabs, separate CSV histories and the original dashboard.
- The packaged build was checked in Linux with Python 3.12 and Chromium 158. All 42 preview order quantities (three products and fourteen lead times) matched the Python reorder function. The landing data was checked against the default model run. Runtime browser requests stayed on loopback.
- A separate local upgrade check created a store using the earlier Windows repair package’s Python code, then started the new extracted application with that same database. With port 8000 reserved, the launcher selected another free port. The saved run reopened, and a second restart recovered it with the guest database byte-identical. This exercises the bundled Python entry point. The Windows command shell itself was not available here.
- Tests cover separate account databases, isolation of cached forecasts and exports with overlapping run IDs, invalid credentials, cross-origin rejection and invalidation of the previous session cookie. Guest data remains accessible without login.

## PART 1

### Phase results

| Phase | Verified | Pending at the end of that phase |
|---|---|---|
| 1. Sales data and features | Reproducible 15-SKU generator, 610 days, five patterns, daily and transaction input, shifted statistics, calendar and price features, target perturbations. All 12 initial checks passed. | Forecasting, metrics, SHAP, inventory, service, CLI and UI |
| 2. Engine and service | Quantile models, both baselines, calibrated noncrossing bands, chronological validation, all required metrics, anomalies, top-five impacts, cost-aware order, read-only scenarios and SQLite. All 28 checks then available passed. | Benchmark deliverables, M5 adapter, dashboard and packaging |
| 3. Benchmarks | CLI produces Markdown plus scored CSVs by fold, SKU and pattern. M5 adapter fixture passes. Both initial synthetic runs beat both baselines on all four main error measures. | UI verification, startup, documentation and platform checks |
| 4. Dashboard and delivery | Production build, Chromium interaction, tabular figures, empty states, uploaded data, demo, persistence, charts, daily numbers, scenarios, local-only operation, startup script, Compose configuration and documentation. | Native Windows execution and Docker runtime verification require those platforms. Public retail adapters were tested with representative fixtures only. |

### Delivery checks

- A clean pip installation, clean npm install from the lockfile, TypeScript checking and Vite production build completed. Python lint checks passed.
- A fresh command-line startup generated demo data, trained the models, served the dashboard and health endpoint, restored a run and answered a promotion scenario. Model training and simulation also passed with outbound socket connections and name resolution blocked.
- The production browser session made requests only to the loopback host. It raised no unexpected console warnings, script errors or failed workflow assertions. Layout checks covered 360, 390, 768, 1024 and 1440 pixels. The 1280-pixel view was used for import and run settings.
- Docker Compose parsed and resolved the service, loopback port and named volume. No engine was available for an image build or container startup.
- The offline Windows bundle contains 32 wheels. ZIP integrity, package dependencies including Windows-specific markers and offline pip resolution for CPython 3.12 x64 were checked. The Windows command file and binary libraries were not executed on Linux.

## PART 2

### Model evidence

Each benchmark uses three nonoverlapping chronological folds of 14 scored days for 15 products, giving 630 observations per method. The validation code computes all results from actual held-out rows. Each SKU's sales at and after the forecast origin are withheld throughout recursive prediction.

| Measure | Demo LightGBM | Seasonal naive | 28-day mean |
|---|---:|---:|---:|
| MAE in units | 4.2691 | 7.4746 | 7.2711 |
| WAPE | 15.29% | 26.76% | 26.03% |
| MASE | 0.6164 | 0.9879 | 0.9234 |
| Mean pinball | 1.3775 | 2.6208 | 2.2866 |
| P10 to P90 coverage | 80.63% | 82.86% | 80.32% |

For the default simulation, LightGBM improved MAE and WAPE by 42.9%, MASE by 37.6% and average pinball by 47.4% relative to seasonal naive. The 28-day mean's coverage was slightly closer to 80%. The demo was used during development to diagnose spurious positive recursive sales for intermittent products. The fix rounds only the recursively reused lag values to whole units.

A separate seed of 2027 and a three-day gap yielded MAE 4.5157, WAPE 15.72%, MASE 0.6009, mean pinball 1.4815 and **75.71%** coverage. The shortfall is 4.29 percentage points. Predictions for both runs were reproduced from the CLI in the clean environment and compared byte for byte against the two stored CSVs.

Five additional synthetic draws, seeds 101 through 105, were each evaluated at gaps of zero and three days. Average coverage was 79.97% in each setting. Individual coverage ranged from 77.78% to 81.90%. All ten runs improved the four error measures over seasonal naive. The same seed is paired across gaps. These draws share the same demand generator and do not demonstrate real-store accuracy.

See [the demo](benchmarks/demo.md), [the three-day gap run](benchmarks/independent.md) and [the repeated runs](benchmarks/robustness.md) for full results.

## PART 3

### Interface review

- Reviewed an empty database, a loaded dataset before training and a completed run. Metrics appear only for a saved result. The server persists completed runs in a transaction.
- Exercised search, empty search results, column sort, product selection, history length, anomaly expansion, daily table selection, SHAP date selection and five signed bars.
- Tested promotion, discount, lead time, high on-hand inventory, scenario reset, fold metric selection, per-fold expansion and the 1,890-row predictions download.
- Imported malformed and valid CSVs, changed the validation gap, trained an uploaded sample, reloaded the page and switched datasets.
- Reviewed desktop and mobile layouts, explicit labels, local font and icon assets, compact rectangular controls, number alignment, anomaly color plus text and the explanation of quantiles. The dashboard uses no remote images, fabricated performance values, autoplay effects or external model services.

## PART 4

PROJECT-SPECIFIC INVARIANTS TO TEST (StockCast):
- Strict zero-leakage test: perturb target values (units_sold) strictly after a cutoff date T and assert every engineered feature row at or before date T remains bit-for-bit identical.
- Monotonicity and bounds test: every forecast row satisfies 0 <= p10 <= p50 <= p90 with zero NaN or Inf values, even on cold-start SKUs or all-zero intermittent demand series.
- Quantile-crossing safeguard test: pass artificially inverted raw predictions (e.g., p10 > p50) through the post-processor and confirm ordering is restored cleanly.
- Backtest integrity test: TimeSeriesSplit folds are strictly chronological (max train date < min test date, respecting gap), and reported MAE, WAPE, MASE, mean_pinball_loss, and 80% coverage are computed solely from held-out predictions (zero hardcoded numbers).
- Zero-denominator safety: WAPE and MASE return clean finite values or explicit null/flagged status when test actuals are all zeros.
- Reorder calculator sanity check: increasing lead time or stockout cost monotonically increases or maintains suggested order quantity; setting huge on-hand stock yields 0 reorder units.
- What-if simulation endpoint returns updated predictions without modifying rows in SQLite.
- SHAP TreeExplainer returns finite top-5 feature attributions for a valid SKU forecast, and invalid/empty/oversized CSV uploads return clean 4xx errors and delete temporary upload files.
- UI shows real model-vs-baseline metrics only after a run completes (honest empty state before training), uses tabular numerals for all numbers/dates/tables, and explains P10/P50/P90 clearly without hype copy.

### Test inventory

| File | Checks |
|---|---|
| [Data](tests/test_data.py) | Byte-identical cutoff features, same-day target change, exact lag and rolling values, gaps, validation, transactions and demo reproducibility |
| [Engine](tests/test_engine.py) | Crossing, finite bounds, sparse and all-zero demand, inverted values, fold gaps, held-out target perturbation, denominator handling, order monotonicity and high inventory |
| [API](tests/test_api.py) | Independent metric calculation, actual-to-source reconciliation, persistence, temporal boundaries, SHAP sum, scenario immutability, malformed uploads and closure of spooled temporary files |
| [Scripts](tests/test_scripts.py) | M5 calendar and price joins, store selection, no future price backfill and null-safe reports |
| [Delivery](tests/test_delivery.py) | Network restriction, first launch, training versus inference feature equivalence, Compose configuration, built assets, cross-origin checks and transaction uploads |
| [Accounts](tests/test_accounts.py) | Guest and profile isolation, credentials, session revocation, cached models and CSV downloads |
| [Dashboard](tests/test_dashboard.py) | Full production browser workflow with real API and isolated SQLite store |

The [README](README.md) explains how to reproduce the suite and the assumptions behind inventory probabilities. The strongest real-world follow-up would be a chronological evaluation on store data with genuinely preplanned price schedules and reliable stock records.
