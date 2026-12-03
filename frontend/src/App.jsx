import { lazy, Suspense } from "react";
import { useRoute } from "./lib/router.js";
import { store } from "./lib/store.js";
import Admin from "./admin/Admin.jsx";
import { Consent, Join, Profile, Return, ShowCode } from "./learner/Onboarding.jsx";
import Study from "./learner/Study.jsx";
import Withdraw from "./learner/Withdraw.jsx";

// Dev-only webcam parity page; the branch is dropped from production builds.
const ParityCheck = import.meta.env.DEV ? lazy(() => import("./webcam/ParityCheck.jsx")) : null;

const LEARNER_ROUTES = {
  "/": Join,
  "/consent": Consent,
  "/profile": Profile,
  "/code": ShowCode,
  "/study": Study,
  "/return": Return,
  "/withdraw": Withdraw,
};

export default function App() {
  const path = useRoute();
  if (ParityCheck && path === "/dev/parity") return <Suspense fallback={null}><ParityCheck /></Suspense>;
  if (path === "/admin" || path.startsWith("/admin/")) {
    return (
      <>
        <header className="topbar">
          <a className="brand" href="#/admin" style={{ color: "inherit", textDecoration: "none" }}>Regex Tutor Study: research team</a>
        </header>
        <main><Admin path={path} /></main>
      </>
    );
  }
  const Page = LEARNER_ROUTES[path] || Join;
  const code = store.getCode();
  return (
    <>
      <header className="topbar">
        <a className="brand" href="#/" style={{ color: "inherit", textDecoration: "none" }}>Regex Tutor Study</a>
        <nav className="meta">
          {code && path !== "/" && <span>Code: <span className="mono">{code}</span></span>}
          {path !== "/withdraw" && <a href="#/withdraw">Withdraw</a>}
        </nav>
      </header>
      <main>
        <Page key={path} />
      </main>
    </>
  );
}
