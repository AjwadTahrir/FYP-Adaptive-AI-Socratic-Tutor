// Everything after joining. The server says which stage the learner is in; a test or the questionnaire
// takes over whatever address was opened, so no lesson or tutor is reachable beside it.
import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowLeft, BookOpen, CalendarPlus, ChartNoAxesColumn, House, LibraryBig, Settings2 } from "lucide-react";
import { learnerApi, publicApi } from "../lib/api.js";
import { delayedTestIcs, downloadIcs } from "../lib/calendar.js";
import { go } from "../lib/router.js";
import { store } from "../lib/store.js";
import { Button, ErrorBox, Loading, MaskedCode, Menu, Redirect, Wordmark, formatDate } from "../ui.jsx";
import Courses from "./Courses.jsx";
import Home from "./Home.jsx";
import Learn from "./Learn.jsx";
import Lesson from "./Lesson.jsx";
import Practice from "./Practice.jsx";
import Progress from "./Progress.jsx";
import Survey from "./Survey.jsx";
import TestPage from "./TestPage.jsx";

const TESTS = { pretest: "pre", posttest: "post", delayed: "delayed" };
const TITLES = { courses: "Courses", study: "Home", learn: "Learn", progress: "Progress", lesson: "Lesson", practice: "Practice" };

const NAV = [["study", "Home", House], ["learn", "Learn", BookOpen], ["progress", "Progress", ChartNoAxesColumn]];
const CATALOGUE = ["courses", "Courses", LibraryBig];          // class learners only: the study is about one course

export default function Learner({ path }) {
  const code = store.getCode();
  const api = useMemo(() => (code ? learnerApi(code) : null), [code]);
  const [me, setMe] = useState(null);
  const [courses, setCourses] = useState(null);
  const [chosen, setChosen] = useState(store.getCourse);
  const [error, setError] = useState(null);
  const refresh = useCallback(async () => {
    setError(null);
    try {
      const who = await api.me();
      if (who.mode === "open") setCourses(await publicApi.courses());
      setMe(who);
    } catch (e) { setError(e); }
  }, [api]);
  useEffect(() => { if (api) refresh(); }, [api, refresh]);

  const toMap = () => { go("/study"); return refresh(); };       // after a test, whatever address was open before

  const [, page, skill] = path.split("/");
  const stage = me?.stage;
  const free = me?.mode === "open" && courses;
  // The course of an open lesson or practice is the course of its skill; elsewhere it is the one opened last.
  const course = !free ? undefined : (courses.find((c) => c.skills.some((s) => s.skill === skill)) || courses.find((c) => c.course === chosen))?.course;
  const inCourse = useMemo(() => learnerApi(code, course), [code, course]);
  useEffect(() => { if (course) { store.setCourse(course); setChosen(course); } }, [course]);
  const focused = stage in TESTS || stage === "survey";
  const working = page === "lesson" || page === "practice";       // focus mode: one way back and nothing else
  useEffect(() => { document.title = `${focused ? "Klass" : `${TITLES[page]} - Klass`}`; }, [page, focused]);
  if (!code) return <Redirect to="/return" />;

  let body;
  if (error) {
    body = (
      <Narrow>
        <ErrorBox error={error.status === 401 ? new Error(`The code ${code} was not found. Check it and try again.`) : error} />
        <div className="row"><Button onClick={refresh}>Try again</Button><a className="btn" href="#/return">Enter a different code</a></div>
      </Narrow>
    );
  } else if (!me) body = <Narrow><Loading /></Narrow>;
  else if (me.design !== "klass") {
    body = (
      <Narrow>
        <h1>This code is from an earlier version</h1>
        <p className="lead">The first version of this study has ended, and its screens are no longer available. You can still withdraw your data.</p>
        <div className="row"><a className="btn" href="#/withdraw">Withdraw</a><a className="btn" href="#/">Join with a new code</a></div>
      </Narrow>
    );
  } else if (TESTS[stage]) body = <TestPage key={stage} api={api} type={TESTS[stage]} onDone={toMap} />;
  else if (stage === "survey") body = <Survey api={api} onDone={toMap} />;
  else if (stage === "waiting") body = <Waiting code={code} opensAt={me.delayed_opens_at} />;
  else if (page === "courses") body = free ? <Courses courses={courses} onOpen={setChosen} /> : <Redirect to="/study" />;
  else if (free && !course) body = <Redirect to="/courses" />;
  else if (page === "lesson") body = <Lesson key={skill} api={inCourse} skill={skill} mode={me.mode} onDone={refresh} />;
  else if (page === "practice") body = <Practice key={skill} api={inCourse} skill={skill} onDone={refresh} />;
  else if (page === "progress") body = <Progress api={inCourse} />;
  else if (page === "learn") body = <Learn api={inCourse} me={me} />;
  else body = <Home api={inCourse} me={me} />;

  const open = me?.design === "klass" && !focused && stage !== "waiting" && !error;
  const nav = open && !working;
  return (
    <>
      <a className="skip-link" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById("main").focus(); }}>Skip to content</a>
      <header className="topbar">
        <div className="topbar-inner container is-wide">
          <Wordmark href="#/study" />
          {nav && (
            <nav className="topnav" aria-label="Klass">
              {(free ? [...NAV, CATALOGUE] : NAV).map(([key, label, Icon]) => (
                <a key={key} href={`#/${key}`} aria-current={page === key ? "page" : undefined}><Icon aria-hidden="true" />{label}</a>))}
            </nav>
          )}
          {open && working && <a className="topbar-back" href="#/learn"><ArrowLeft aria-hidden="true" />Back to Learn</a>}
          <span className="spacer" />
          <Menu label={me?.mode === "open" ? "Options" : "Study options"} icon={Settings2}>
            <h2>Your participant code</h2>
            <p>It opens your work on any device. Keep it to yourself.</p>
            <MaskedCode code={code} />
            <h2>Leaving</h2>
            <p>You can stop at any time, without giving a reason.</p>
            <a href="#/withdraw">Withdraw and delete my data</a>
          </Menu>
        </div>
      </header>
      <main id="main" className={`learner-main ${focused ? "is-focused" : ""} ${nav ? "has-nav" : ""}`} tabIndex={-1}>{body}</main>
    </>
  );
}

function Narrow({ children }) {
  return <div className="page"><div className="measure stack">{children}</div></div>;
}

function Waiting({ code, opensAt }) {
  // The reminder is made in the browser: the study keeps no email or phone number.
  function addToCalendar() {
    const url = `${window.location.origin}${window.location.pathname}#/return`;
    downloadIcs(delayedTestIcs({ opensAt, code, url }), `klass-last-test-${code}.ics`);
  }
  return (
    <div className="page"><div className="measure stack-lg">
      <section className="board wait-board">
        <h1>That was everything for today</h1>
        <p>Thank you. One short test is left. It opens on</p>
        <p className="wait-date">{formatDate(opensAt)}</p>
      </section>
      <section className="stack-sm">
        <h2 className="section-title">You will need your code</h2>
        <MaskedCode code={code} />
      </section>
      <div className="stack-sm">
        <div><Button variant="primary" icon={CalendarPlus} onClick={addToCalendar}>Add a reminder to my calendar</Button></div>
        <p className="muted small">This downloads a calendar file with the date, the link and your code. The website stores no contact details, so it cannot remind you itself.</p>
      </div>
      <p>Until then, please do not practise regular expressions on purpose.</p>
    </div></div>
  );
}
