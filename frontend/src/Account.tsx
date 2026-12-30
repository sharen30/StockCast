import { useState, useRef, useEffect, FormEvent } from "react";
import {
  ArrowRight,
  ChevronDown,
  Eye,
  EyeOff,
  LogOut,
  UserRound,
} from "lucide-react";
import { Dialog } from "./Dialog";
import { post, request } from "./types";
export type Identity = { username: string | null };
export type AccountProps = {
  identity?: Identity;
  signIn: () => void;
  signOut: () => Promise<void>;
};

export function AccountControl({ identity, signIn, signOut }: AccountProps) {
  const menu = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    function close(e: Event) {
      if (menu.current && !menu.current.contains(e.target as Node))
        menu.current.open = false;
    }
    document.addEventListener("pointerdown", close);
    document.addEventListener("focusin", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("focusin", close);
    };
  }, []);
  return identity?.username ? (
    <details
      className="account"
      ref={menu}
      onKeyDown={(e) => {
        if (e.key === "Escape" && menu.current) {
          menu.current.open = false;
          menu.current.querySelector("summary")?.focus();
        }
      }}
    >
      <summary aria-label={"Account for " + identity.username}>
        <UserRound size={16} />
        <span>{identity.username}</span>
        <ChevronDown size={14} />
      </summary>
      <div>
        <b>{identity.username}</b>
        <small>Local account</small>
        <button onClick={() => void signOut()}>
          <LogOut size={15} /> Sign out
        </button>
      </div>
    </details>
  ) : (
    <button className="signLink" disabled={!identity} onClick={signIn}>
      Sign in
    </button>
  );
}

export function AccountDialog({
  close,
  complete,
}: {
  close: () => void;
  complete: (identity: Identity) => void;
}) {
  const [creating, setCreating] = useState(false);
  const [visible, reveal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, fail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [verify, setVerify] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    fail("");
    if (creating && verify !== password) {
      fail("The passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      complete(
        await request<Identity>(
          creating ? "register" : "login",
          post({ username: username.trim(), password }),
        ),
      );
    } catch (e) {
      fail((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <Dialog
      title={creating ? "Create a local account" : "Sign in to StockCast"}
      close={() => {
        if (!busy) close();
      }}
    >
      <form className="authForm" onSubmit={submit}>
        <p>
          {creating
            ? "Start a separate workspace on this computer. Guest data stays in the guest dashboard."
            : "Use a local account to open your saved forecasts on this computer."}
        </p>
        <label>
          Username
          <input
            required
            autoComplete="username"
            minLength={3}
            maxLength={32}
            pattern="[a-zA-Z0-9_.\-]{3,32}"
            title="3 to 32 letters, numbers, dots, underscores or hyphens"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
        </label>
        {creating && (
          <small>3 to 32 letters, numbers, dots, underscores or hyphens.</small>
        )}
        <label htmlFor="password">Password</label>
        <div className="secretInput">
          <input
            id="password"
            type={visible ? "text" : "password"}
            autoComplete={creating ? "new-password" : "current-password"}
            required
            minLength={8}
            maxLength={128}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <button
            type="button"
            aria-label={visible ? "Hide password" : "Show password"}
            onClick={() => reveal(!visible)}
          >
            {visible ? <EyeOff size={17} /> : <Eye size={17} />}
          </button>
        </div>
        {creating && (
          <>
            <small>
              Use at least 8 characters. There is no password reset.
            </small>
            <label>
              Confirm password
              <input
                type={visible ? "text" : "password"}
                required
                autoComplete="new-password"
                value={verify}
                onChange={(e) => setVerify(e.target.value)}
                maxLength={128}
              />
            </label>
          </>
        )}
        {message && <p role="alert">{message}</p>}
        <button className="marketButton solid" disabled={busy}>
          {busy ? "Please wait…" : creating ? "Create account" : "Sign in"}
          <ArrowRight size={16} />
        </button>
        <div className="switchMode">
          {creating ? "Already registered?" : "First time here?"}{" "}
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setCreating(!creating);
              fail("");
              setPassword("");
              setVerify("");
              reveal(false);
            }}
          >
            {creating ? "Sign in" : "Create an account"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
