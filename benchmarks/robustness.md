# Repeated synthetic benchmarks

Five new draws from the same generator. Each uses 15 products, three 14-day test folds and 630 held-out SKU-days per method. The two gap settings reuse the same sales for each seed. Averages give each run equal weight. The range shows variation across the five seeds. These are simulation checks, not a study of real stores.

| Gap days | Method | MAE | WAPE | MASE | Mean pinball | Coverage | Coverage range |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | LightGBM | 4.357 | 15.63% | 0.578 | 1.415 | 79.97% | 79.05% to 81.59% |
| 0 | Seasonal naive | 7.963 | 28.54% | 0.967 | 2.721 | 82.10% | 80.48% to 83.17% |
| 0 | 28-day mean | 7.358 | 26.38% | 0.921 | 2.308 | 78.54% | 75.87% to 80.63% |
| 3 | LightGBM | 4.402 | 15.78% | 0.584 | 1.433 | 79.97% | 77.78% to 81.90% |
| 3 | Seasonal naive | 8.234 | 29.52% | 1.010 | 2.806 | 80.79% | 78.73% to 82.22% |
| 3 | 28-day mean | 7.299 | 26.17% | 0.918 | 2.310 | 77.75% | 75.24% to 81.27% |

## LightGBM against seasonal naive

| Seed | Gap | MAE reduction | WAPE reduction | MASE reduction | Pinball reduction | Coverage |
|---:|---:|---:|---:|---:|---:|---:|
| 101 | 0 | 45.05% | 45.05% | 43.10% | 47.62% | 81.59% |
| 101 | 3 | 47.64% | 47.64% | 43.41% | 49.56% | 81.90% |
| 102 | 0 | 43.86% | 43.86% | 40.41% | 47.22% | 79.68% |
| 102 | 3 | 46.29% | 46.29% | 40.29% | 49.94% | 80.48% |
| 103 | 0 | 50.16% | 50.16% | 43.80% | 51.59% | 80.00% |
| 103 | 3 | 47.73% | 47.73% | 43.58% | 48.12% | 80.63% |
| 104 | 0 | 43.42% | 43.42% | 38.76% | 45.87% | 79.05% |
| 104 | 3 | 44.80% | 44.80% | 42.13% | 47.65% | 77.78% |
| 105 | 0 | 43.08% | 43.08% | 33.66% | 47.12% | 79.52% |
| 105 | 3 | 46.11% | 46.11% | 40.99% | 49.43% | 79.05% |
