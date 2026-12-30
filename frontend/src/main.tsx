import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import "./landing.css";
import { Landing } from "./Landing";
import { AccountDialog, type Identity } from "./Account";
import { request, setWorkspace } from "./types";

const Dashboard = lazy(() => import("./Dashboard"));
export type Entry = "workspace" | "upload" | "demo";
const hash = () => window.location.hash.slice(1) || "home";

function App() {
  const [route, setRoute] = useState(hash);
  const [identity, setIdentity] = useState<Identity>();
  const [authOpen, showAuth] = useState(false);
  const [error, setError] = useState("");
  const entry = useRef<Entry>("workspace");

  function applySession(session: Identity) {
    setWorkspace(session.username);
    setIdentity(session);
    setError("");
  }
  function visit(mode: Entry) {
    entry.current = mode;
    window.location.hash = "/dashboard";
  }
  function changeSession(next: Identity) {
    applySession(next);
    showAuth(false);
    try {
      localStorage.setItem("stockcast:session-event", String(Date.now()));
    } catch {
      /* The API still rejects requests from stale tabs. */
    }
    if (next.username) visit("workspace");
    else {
      setRoute("home");
      window.location.hash = "home";
    }
  }

  useEffect(() => {
    const update = () => {
      showAuth(false);
      setRoute(hash());
      if (hash() !== "/dashboard") entry.current = "workspace";
    };
    const reloadSession = () => {
      setIdentity(undefined);
      request<Identity>("session")
        .then(applySession)
        .catch(() =>
          setError(
            "Could not reach the local StockCast server. Check that it is running, then reload.",
          ),
        );
    };
    const stale = () => {
      showAuth(false);
      setRoute("home");
      window.location.hash = "home";
      reloadSession();
    };
    const changed = (e: StorageEvent) => {
      if (e.key === "stockcast:session-event") stale();
    };
    window.addEventListener("hashchange", update);
    window.addEventListener("workspace-changed", stale);
    window.addEventListener("storage", changed);
    reloadSession();
    return () => {
      window.removeEventListener("hashchange", update);
      window.removeEventListener("workspace-changed", stale);
      window.removeEventListener("storage", changed);
    };
  }, []);

  const dashboard = route === "/dashboard";
  useEffect(() => {
    document.title = dashboard
      ? "StockCast | Inventory forecast"
      : "StockCast | Retail demand forecasting";
    const target = !dashboard && document.getElementById(route);
    if (target) target.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [dashboard, route]);

  const account = {
    identity,
    signIn: () => showAuth(true),
    signOut: async () => {
      try {
        changeSession(await request<Identity>("logout", { method: "POST" }));
      } catch {
        setError("Could not sign out. Check the local server and try again.");
      }
    },
  };
  const loading = (
    <p className="opening" role="status">
      Opening your workspace…
    </p>
  );
  return (
    <>
      {error && (
        <div className="sessionNotice" role="alert">
          {error} <button onClick={() => location.reload()}>Reload</button>
        </div>
      )}
      {dashboard ? (
        identity ? (
          <Suspense fallback={loading}>
            <Dashboard
              key={identity.username ?? ""}
              entry={entry.current}
              account={account}
            />
          </Suspense>
        ) : (
          !error && loading
        )
      ) : (
        <Landing visit={visit} account={account} />
      )}
      {authOpen && (
        <AccountDialog close={() => showAuth(false)} complete={changeSession} />
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
