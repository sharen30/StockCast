export type Dataset = {
  id: number;
  name: string;
  demo: boolean;
  rows: number;
  skus: number;
  start: string;
  end: string;
  days: number;
};
export type Metric = {
  n: number;
  mae: number;
  wape: number | null;
  mase: number | null;
  scaled_n: number;
  pinball: number;
  coverage: number;
  pinball10: number;
  pinball50: number;
  pinball90: number;
};
export type Metrics = Record<string, Metric>;
export type Band = {
  date: string;
  p10: number;
  p50: number;
  p90: number;
  actual?: number;
  anomaly?: string;
  stockout?: boolean;
};
export type Plan = {
  order: number;
  target: number;
  safety: number;
  service: number;
  risk: number;
  tier: string;
  p10: number;
  p50: number;
  p90: number;
};
export type Item = {
  sku: string;
  product: string;
  price: number;
  pattern: string;
  on_hand: number;
  plan: Plan;
  history: Band[];
  forecast: Band[];
};
export type Config = { folds: number; horizon: number; gap: number };
export type Run = {
  id: number;
  config: Config;
  metrics: Metrics;
  items: Item[];
  folds: {
    fold: number;
    fit_end: string;
    train_end: string;
    test_start: string;
    test_end: string;
    gap: number;
    metrics: Metrics;
  }[];
};
export type DataState = {
  dataset: Dataset | null;
  datasets: Dataset[];
  run: Run | null;
};
export type Explain = {
  base: number;
  p50: number;
  adjustment: number;
  other: number;
  date: string;
  drivers: { key: string; name: string; impact: number; value: number }[];
};
export type Scenario = {
  price: number;
  forecast: Band[];
  plan: Plan;
  explanation: Explain;
};
export const fmt = (x: number | null, k = 1) =>
  x === null
    ? "N/A"
    : x.toLocaleString("en-US", {
        minimumFractionDigits: k,
        maximumFractionDigits: k,
      });
export const pct = (x: number | null, p = 1) =>
  x === null ? "N/A" : fmt(x * 100, p) + "%";
export const day = (s: string, long = false) =>
  new Date(s + "T00:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    ...(long ? { year: "numeric" } : {}),
  });
export const signed = (x: number) => (x > 0 ? "+" : "") + fmt(x, 2);
let workspace = "guest";
export function setWorkspace(name: string | null) {
  workspace = name ? "user:" + name : "guest";
}
export function downloadPath(id: number) {
  return (
    "/api/runs/" +
    id +
    "/predictions.csv?workspace=" +
    encodeURIComponent(workspace)
  );
}
export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("X-StockCast-Workspace", workspace);
  const response = await fetch("/api/" + path, { ...init, headers });
  if (response.status === 401 && path !== "login") {
    window.dispatchEvent(new Event("workspace-changed"));
  }
  const json = await response.json().catch(() => null);
  if (!response.ok)
    throw new Error(
      typeof json?.detail === "string"
        ? json.detail
        : json?.detail?.[0]?.msg ||
            "The local server could not complete this request.",
    );
  return json;
}
export const post = (body: unknown) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
