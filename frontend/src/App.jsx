import { lazy, Suspense } from "react";
import { useRoute } from "./lib/router.js";
import { store } from "./lib/store.js";
import Admin from "./admin/Admin.jsx";
import { Consent, Join, Profile, Return, ShowCode } from "./learner/Onboarding.jsx";
import Study from "./learner/Study.jsx";
import Withdraw from "./learner/Withdraw.jsx";
import { Wordmark } from "./ui.jsx";

// Dev-only webcam parity page; the branch is dropped from production builds.
const ParityCheck = import.meta.env.DEV ? lazy(() => import("./webcam/ParityCheck.jsx")) : null;
const WebcamMonitor = import.meta.env.DEV ? lazy(() => import("./webcam/WebcamMonitor.jsx")) : null;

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
  if (WebcamMonitor && path === "/dev/webcam") return <Suspense fallback={null}><WebcamMonitor /></Suspense>;
  if (path === "/admin" || path.startsWith("/admin/")) return <Admin path={path} />;

  const Page = LEARNER_ROUTES[path] || Join;
  const code = store.getCode();
  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner container is-full">
          <Wordmark href="#/" />
          <span className="spacer" />
          <nav className="topbar-meta" aria-label="Participant">
            {code && path !== "/" && <span className="row-tight"><span className="muted">Code</span><span className="code-chip">{code}</span></span>}
            {path !== "/withdraw" && <a href="#/withdraw">Withdraw</a>}
          </nav>
        </div>
      </header>
      <main id="main" className="learner-main">
        <Page key={path} />
      </main>
    </>
  );
}
