// Staff area (#/admin/...). A lecturer sees the class and its problems, a collaborator the two blind
// reviews, a researcher everything. The server checks the role again on every request. The login token lives in sessionStorage,
// so it is gone when the tab closes.
import { useEffect, useMemo, useState } from "react";
import { Archive as ArchiveIcon, ChartNoAxesColumn, ClipboardCheck, FileCode2, LayoutDashboard, ListTree, LogIn, LogOut, SlidersHorizontal, Tags, Users } from "lucide-react";
import { adminApi, publicApi } from "../lib/api.js";
import { go } from "../lib/router.js";
import { store } from "../lib/store.js";
import { Button, ErrorBox, Field, Loading, Redirect, Tag, useAction, Wordmark } from "../ui.jsx";
import ClassView from "./ClassView.jsx";
import Decisions from "./Decisions.jsx";
import Overview, { ParticipantsPage } from "./Overview.jsx";
import KlassPolicies from "./KlassPolicies.jsx";
import Problems from "./Problems.jsx";
import Review from "./Review.jsx";
import Study1 from "./Study1.jsx";
import Study2 from "./Study2.jsx";

const AUTH_KEY = "regex-tutor-admin";

const R = "researcher", L = "lecturer", C = "collaborator";
const PAGES = [
  { path: "/admin/overview", label: "Study overview", icon: LayoutDashboard, Page: Overview, roles: [R], group: "Research" },
  { path: "/admin/participants", label: "Participants", icon: Users, Page: ParticipantsPage, roles: [R], group: "Research" },
  { path: "/admin/decisions", label: "Decision inspector", icon: ListTree, Page: Decisions, roles: [R], sub: true, group: "Research" },
  { path: "/admin/class", label: "Class insights", icon: ChartNoAxesColumn, Page: ClassView, roles: [L, R], group: "Teaching" },
  { path: "/admin/problems", label: "Problem bank", icon: FileCode2, Page: Problems, roles: [L, R], sub: true, group: "Teaching" },
  { path: "/admin/labels", label: "Label answers", icon: Tags, Page: Study1, roles: [R, C], group: "Evaluation" },
  { path: "/admin/replies", label: "Rate interventions", icon: ClipboardCheck, Page: Study2, roles: [R, C], group: "Evaluation" },
  { path: "/admin/policies", label: "Tutor policies", icon: SlidersHorizontal, Page: KlassPolicies, roles: [R], group: "Configuration" },
  { path: "/admin/review", label: "Archive", icon: ArchiveIcon, Page: Review, roles: [R, C], group: "Configuration" },
];
const HOME = { researcher: "/admin/overview", lecturer: "/admin/class", collaborator: "/admin/labels" };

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
  }, [auth]);

  const title = PAGES.find((p) => path.startsWith(p.path))?.label;
  useEffect(() => { document.title = title && auth ? `${title} - Klass` : "Staff login - Klass"; }, [title, auth]);

  // The names of the skills, for every screen below.
  const [skills, setSkills] = useState(null);
  const names = useAction();
  const loadNames = () => names.run(async () => setSkills((await publicApi.courses()).flatMap((c) => c.skills)));
  useEffect(() => { if (auth) loadNames(); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [auth]);

  if (!auth) {
    return <Login onLogin={(a) => { store.set(AUTH_KEY, a); setAuth(a); }} />;
  }
  const allowed = PAGES.filter((p) => p.roles.includes(auth.role));
  const page = allowed.find((p) => p.path === path || (p.sub && path.startsWith(`${p.path}/`)));
  if (!page) return <Redirect to={HOME[auth.role]} />;

  return (
    <div className="admin">
      <a className="skip-link" href="#admin-main" onClick={(e) => { e.preventDefault(); document.getElementById("admin-main").focus(); }}>Skip to content</a>
      <aside className="admin-side">
        <Wordmark href={`#${HOME[auth.role]}`} sub="Staff" />
        <nav className="admin-nav" aria-label="Staff screens">
          {[...new Set(allowed.map((p) => p.group))].map((g) => (
            <section key={g} aria-label={g}>
              <h2 aria-hidden="true">{g}</h2>
              {allowed.filter((p) => p.group === g).map((p) => (
                <a key={p.path} href={`#${p.path}`} aria-current={p === page ? "page" : undefined}>
                  <p.icon aria-hidden="true" />{p.label}
                </a>
              ))}
            </section>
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
      <main className="admin-main" id="admin-main" tabIndex={-1}>
        <div className="wrap">
          {names.error ? <div className="stack"><ErrorBox error={names.error} /><div><Button onClick={loadNames}>Try again</Button></div></div> : !skills ? <Loading /> : <page.Page api={api} role={auth.role} skills={skills} id={page.sub ? path.slice(page.path.length + 1) : undefined} />}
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
        <Wordmark href="#/admin" sub="Staff" />
        <form className="panel" onSubmit={submit}>
          <div className="panel-body stack">
            <div>
              <h1 style={{ fontSize: "1.625rem" }}>Staff login</h1>
              <p className="muted small" style={{ marginTop: 6 }}>For lecturers and the research team. Learners join with a code and need no account.</p>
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
