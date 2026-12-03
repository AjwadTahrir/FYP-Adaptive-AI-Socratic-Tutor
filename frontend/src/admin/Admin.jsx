// Researcher area (#/admin/...). The researcher sees every screen; the pedagogy
// collaborator only the decision review. The login token lives in sessionStorage,
// so it is gone when the tab closes.
import { useMemo, useState } from "react";
import { adminApi } from "../lib/api.js";
import { go } from "../lib/router.js";
import { store } from "../lib/store.js";
import { ErrorBox, Redirect, useAction } from "../ui.jsx";
import Overview from "./Overview.jsx";
import Policies from "./Policies.jsx";
import Problems from "./Problems.jsx";
import Review from "./Review.jsx";

const AUTH_KEY = "regex-tutor-admin";

const PAGES = [
  { path: "/admin/overview", label: "Overview", Page: Overview, roles: ["researcher"] },
  { path: "/admin/problems", label: "Problems", Page: Problems, roles: ["researcher"] },
  { path: "/admin/policies", label: "Policies", Page: Policies, roles: ["researcher"] },
  { path: "/admin/review", label: "Decision review", Page: Review, roles: ["researcher", "collaborator"] },
];

export default function Admin({ path }) {
  const [auth, setAuth] = useState(() => store.get(AUTH_KEY));
  const logout = () => { store.remove(AUTH_KEY); setAuth(null); go("/admin"); };
  // Any 401 (expired token) logs out; other errors pass through to the screen.
  const api = useMemo(() => {
    if (!auth) return null;
    const raw = adminApi(auth.token);
    const wrapped = {};
    for (const [k, fn] of Object.entries(raw)) {
      wrapped[k] = async (...args) => {
        try { return await fn(...args); } catch (e) { if (e.status === 401) logout(); throw e; }
      };
    }
    return wrapped;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [auth]);

  if (!auth) {
    return <Login onLogin={(a) => { store.set(AUTH_KEY, a); setAuth(a); }} />;
  }
  const allowed = PAGES.filter((p) => p.roles.includes(auth.role));
  const page = allowed.find((p) => p.path === path);
  if (!page) return <Redirect to={allowed[0].path} />;

  return (
    <>
      <nav className="tabs page wide" aria-label="Researcher screens">
        {allowed.map((p) => (
          <a key={p.path} href={`#${p.path}`} className={p.path === path ? "on" : ""}
             aria-current={p.path === path ? "page" : undefined}>{p.label}</a>
        ))}
        <span className="spacer" />
        <span className="small muted">{auth.email} ({auth.role})</span>
        <button className="link small" onClick={logout}>Log out</button>
      </nav>
      <page.Page api={api} role={auth.role} />
    </>
  );
}

function Login({ onLogin }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, run } = useAction();

  async function submit(e) {
    e.preventDefault();
    const res = await run(() => adminApi(null).login(email.trim(), password));
    if (res) onLogin({ token: res.token, role: res.role, email: email.trim() });
  }

  return (
    <div className="page">
      <form className="card" onSubmit={submit}>
        <h1>Researcher login</h1>
        <p className="muted small">For the research team only. Participants do not need an account.</p>
        <label className="field">
          <span>Email</span>
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" required />
        </label>
        <label className="field">
          <span>Password</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                 autoComplete="current-password" required />
        </label>
        <ErrorBox error={error} />
        <button className="primary" disabled={busy}>{busy ? "Logging in..." : "Log in"}</button>
      </form>
    </div>
  );
}
