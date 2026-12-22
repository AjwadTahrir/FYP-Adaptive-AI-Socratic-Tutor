// Researcher area (#/admin/...). The researcher sees every screen; the pedagogy
// collaborator only the decision review. The login token lives in sessionStorage,
// so it is gone when the tab closes.
import { useMemo, useState } from "react";
import { ClipboardCheck, FileCode2, LayoutDashboard, LogIn, LogOut, SlidersHorizontal } from "lucide-react";
import { adminApi } from "../lib/api.js";
import { go } from "../lib/router.js";
import { store } from "../lib/store.js";
import { Button, ErrorBox, Field, Redirect, Tag, useAction, Wordmark } from "../ui.jsx";
import Overview from "./Overview.jsx";
import Policies from "./Policies.jsx";
import Problems from "./Problems.jsx";
import Review from "./Review.jsx";

const AUTH_KEY = "regex-tutor-admin";

const PAGES = [
  { path: "/admin/overview", label: "Overview", icon: LayoutDashboard, Page: Overview, roles: ["researcher"] },
  { path: "/admin/problems", label: "Problems", icon: FileCode2, Page: Problems, roles: ["researcher"] },
  { path: "/admin/policies", label: "Policies", icon: SlidersHorizontal, Page: Policies, roles: ["researcher"] },
  { path: "/admin/review", label: "Decision review", icon: ClipboardCheck, Page: Review, roles: ["researcher", "collaborator"] },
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
    <div className="admin">
      <a className="skip-link" href="#admin-main">Skip to content</a>
      <aside className="admin-side">
        <Wordmark href={`#${allowed[0].path}`} sub="Research" />
        <nav className="admin-nav" aria-label="Researcher screens">
          {allowed.map((p) => (
            <a key={p.path} href={`#${p.path}`} aria-current={p.path === path ? "page" : undefined}>
              <p.icon aria-hidden="true" />{p.label}
            </a>
          ))}
        </nav>
        <div className="admin-user">
          <div className="who">
            <div className="email" title={auth.email}>{auth.email}</div>
            <div style={{ marginTop: 4 }}><Tag>{auth.role}</Tag></div>
          </div>
          <Button size="sm" variant="ghost" icon={LogOut} onClick={logout}>Log out</Button>
        </div>
      </aside>
      <main className="admin-main" id="admin-main">
        <div className="wrap">
          <page.Page api={api} role={auth.role} />
        </div>
      </main>
    </div>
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
    <main className="login">
      <div className="login-card">
        <Wordmark href="#/admin" sub="Research" />
        <form className="panel" onSubmit={submit}>
          <div className="panel-body stack">
            <div>
              <h1 style={{ fontSize: "1.625rem" }}>Researcher login</h1>
              <p className="muted small" style={{ marginTop: 6 }}>For the research team only. Participants do not need an account.</p>
            </div>
            <Field label="Email">
              {(a) => <input {...a} type="email" className="input" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" required />}
            </Field>
            <Field label="Password">
              {(a) => <input {...a} type="password" className="input" value={password} onChange={(e) => setPassword(e.target.value)}
                             autoComplete="current-password" required />}
            </Field>
            <ErrorBox error={error} />
            <Button type="submit" variant="primary" block icon={LogIn} busy={busy} busyText="Logging in">Log in</Button>
          </div>
        </form>
      </div>
    </main>
  );
}
