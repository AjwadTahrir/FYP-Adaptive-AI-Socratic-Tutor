import { lazy, Suspense } from "react";
import { useRoute } from "./lib/router.js";
import Admin from "./admin/Admin.jsx";
import Learner from "./learner/Learner.jsx";
import { Consent, Join, Profile, Return, ShowCode, Welcome } from "./learner/Onboarding.jsx";
import Withdraw from "./learner/Withdraw.jsx";
import { Wordmark } from "./ui.jsx";

// Dev-only pages of the separate webcam experiment (ml/). Production builds leave them out.
const ParityCheck = import.meta.env.DEV ? lazy(() => import("./webcam/ParityCheck.jsx")) : null;
const WebcamMonitor = import.meta.env.DEV ? lazy(() => import("./webcam/WebcamMonitor.jsx")) : null;

const ENTRY_ROUTES = { "/": Welcome, "/join": Join, "/consent": Consent, "/profile": Profile, "/code": ShowCode, "/return": Return, "/withdraw": Withdraw };
const LEARNER = /^\/(courses|study|learn|progress|lesson\/\w+|practice\/\w+)$/;

export default function App() {
  const path = useRoute();
  if (ParityCheck && path === "/dev/parity") return <Suspense fallback={null}><ParityCheck /></Suspense>;
  if (WebcamMonitor && path === "/dev/webcam") return <Suspense fallback={null}><WebcamMonitor /></Suspense>;
  if (path === "/admin" || path.startsWith("/admin/")) return <Admin path={path} />;
  if (LEARNER.test(path)) return <Learner path={path} />;

  // No code in this header: during registration the only code in the browser could belong to somebody else.
  const Page = ENTRY_ROUTES[path] || Welcome;
  return (
    <>
      <a className="skip-link" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main").focus(); }}>Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner container">
          <Wordmark href={path === "/join" ? "#/join" : "#/"} />
          <span className="spacer" />
          <nav className="topbar-meta" aria-label="Your data">
            {path !== "/withdraw" && <a href="#/withdraw">Withdraw</a>}
          </nav>
        </div>
      </header>
      <main id="main" className="learner-main" tabIndex={-1}><Page key={path} /></main>
    </>
  );
}
