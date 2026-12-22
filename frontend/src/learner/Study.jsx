// #/study: asks the backend for the participant's stage and shows that screen.
// Reloading the page, or coming back a week later with the code, lands on the right step.
import { useCallback, useEffect, useMemo, useState } from "react";
import { learnerApi } from "../lib/api.js";
import { store } from "../lib/store.js";
import { CalendarClock, CalendarPlus, CheckCheck } from "lucide-react";
import { delayedTestIcs, downloadIcs } from "../lib/calendar.js";
import { Button, CodeDisplay, ErrorBox, Loading, Redirect, formatDate } from "../ui.jsx";
import Lesson from "./Lesson.jsx";
import Survey from "./Survey.jsx";
import TestPage from "./TestPage.jsx";
import Tutor from "./Tutor.jsx";

export default function Study() {
  const code = store.getCode();
  const api = useMemo(() => (code ? learnerApi(code) : null), [code]);
  const [me, setMe] = useState(null);
  const [error, setError] = useState(null);

  const refresh = useCallback(async () => {
    setError(null);
    try {
      setMe(await api.me());
    } catch (e) {
      setError(e);
    }
  }, [api]);

  useEffect(() => { if (api) refresh(); }, [api, refresh]);

  if (!code) return <Redirect to="/return" />;
  if (error) {
    return (
      <div className="page"><div className="measure stack">
        <ErrorBox error={error.status === 401 ? new Error(`The code ${code} was not found. Check it and try again.`) : error} />
        <div className="row">
          <Button onClick={refresh}>Try again</Button>
          <a className="btn" href="#/return">Enter a different code</a>
        </div>
      </div></div>
    );
  }
  if (!me) return <div className="page"><div className="measure"><Loading /></div></div>;

  switch (me.stage) {
    case "pretest":
      return <TestPage key="pre" api={api} type="pre" onDone={refresh} />;
    case "lesson":
      return <Lesson api={api} onDone={refresh} />;
    case "session":
      return <Tutor api={api} onDone={refresh} />;
    case "posttest":
      return <TestPage key="post" api={api} type="post" onDone={refresh} />;
    case "survey":
      return <Survey api={api} onDone={refresh} />;
    case "delayed":
      return <TestPage key="delayed" api={api} type="delayed" onDone={refresh} />;
    case "waiting":
      return <Waiting code={code} opensAt={me.delayed_opens_at} />;
    default:
      return <Finished code={code} />;
  }
}

function Waiting({ code, opensAt }) {
  // The reminder is made here in the browser: the study keeps no email or phone number.
  function addToCalendar() {
    const url = `${window.location.origin}${window.location.pathname}#/return`;
    downloadIcs(delayedTestIcs({ opensAt, code, url }), `regex-study-second-test-${code}.ics`);
  }
  return (
    <div className="page status-page"><div className="measure">
      <div className="status-mark" aria-hidden="true"><CalendarClock /></div>
      <h1>Thank you! Session 1 is complete</h1>
      <p className="lead">Your participant code is:</p>
      <div style={{ marginTop: 12 }}><CodeDisplay code={code} /></div>
      <div className="when">
        <span className="muted small">The second short test opens on</span>
        <div className="when-date">{formatDate(opensAt)}</div>
        <p className="small" style={{ marginTop: 8 }}>
          Please come back to this site then and choose <em>Enter your participant code</em>.
        </p>
        <div style={{ marginTop: 16 }}>
          <Button icon={CalendarPlus} onClick={addToCalendar}>Add a reminder to my calendar</Button>
        </div>
        <p className="muted small" style={{ marginTop: 8 }}>
          Downloads a calendar file with the date, this site's link and your code. Open it to add it to your calendar.
          We do not store any contact details, so this is the only reminder you will get.
        </p>
      </div>
      <p className="muted small" style={{ marginTop: 24 }}>Please do not practise regular expressions on purpose before the second test.</p>
    </div></div>
  );
}

function Finished({ code }) {
  return (
    <div className="page status-page"><div className="measure">
      <div className="status-mark" aria-hidden="true"><CheckCheck /></div>
      <h1>All done, thank you!</h1>
      <p className="lead">You have completed every part of the study. Your participant code was <span className="mono">{code}</span>.</p>
      <p className="muted small" style={{ marginTop: 24 }}>You can still withdraw your data with the link at the top of the page.</p>
    </div></div>
  );
}
