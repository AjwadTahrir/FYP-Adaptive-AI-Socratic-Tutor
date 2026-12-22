// The fixed lesson between the first test and the tutoring session. Static text, identical in
// all conditions. The session, its timer and the webcam start only after this page.
import { Fragment, useEffect } from "react";
import { Button, ErrorBox, PageHead, RichText, useAction } from "../ui.jsx";
import {
  LESSON_BUTTON, LESSON_BUTTON_BUSY, LESSON_CLOSING, LESSON_COLUMNS, LESSON_LEAD, LESSON_SECTIONS, LESSON_TITLE,
} from "./lessonText.js";

export default function Lesson({ api, onDone }) {
  const finish = useAction();

  // The learner arrives from the bottom of the test page.
  useEffect(() => { window.scrollTo(0, 0); }, []);

  async function start() {
    const ok = await finish.run(() => api.completeLesson());
    if (ok) onDone();
  }

  return (
    <div className="page"><div className="measure" style={{ maxWidth: 820 }}>
      <div className="assess-intro">
        <PageHead title={LESSON_TITLE} lead={LESSON_LEAD} />
      </div>
      <ol className="questions">
        {LESSON_SECTIONS.map((s, i) => (
          <li key={s.heading} className="question">
            <span className="q-num" aria-hidden="true">{i + 1}</span>
            <div className="q-body">
              <h2 className="section-title">{s.heading}</h2>
              <p><RichText text={s.body} /></p>
              <Examples label={s.heading} rows={s.examples} />
            </div>
          </li>
        ))}
      </ol>
      <div className="submit-bar">
        <p>{LESSON_CLOSING}</p>
        <ErrorBox error={finish.error} />
        <div>
          <Button variant="primary" onClick={start} disabled={finish.busy} busy={finish.busy} busyText={LESSON_BUTTON_BUSY}>
            {LESSON_BUTTON}
          </Button>
        </div>
      </div>
    </div></div>
  );
}

function Examples({ label, rows }) {
  return (
    <div className="table-wrap">
      <table className="table" aria-label={`Examples. ${label}`}>
        <thead>
          <tr>
            <th scope="col">{LESSON_COLUMNS.pattern}</th>
            <th scope="col">{LESSON_COLUMNS.matches}</th>
            <th scope="col">{LESSON_COLUMNS.not_matches}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.pattern}>
              <th scope="row"><code>{r.pattern}</code></th>
              <td><Strings items={r.matches} /></td>
              <td><Strings items={r.not_matches} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Strings({ items }) {
  return items.map((s, i) => <Fragment key={s}>{i > 0 && ", "}<code>{s}</code></Fragment>);
}
