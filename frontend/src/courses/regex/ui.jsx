// The regular expression pieces: coloured pattern, bracket note, editor, and example strings.
import { useId, useLayoutEffect, useRef, useState } from "react";
import { Check, X } from "lucide-react";
import { compile, pairAt, tokens, unfinished } from "./regex.js";
import { RichText } from "../../ui.jsx";

/** A pattern in syntax colours. `pair` marks two bracket positions. */
export function Pattern({ value, pair }) {
  return tokens(value).map((t) => {
    if (!pair?.some((p) => p >= t.start && p < t.end)) return <span key={t.start} className={`rx-${t.kind}`}>{t.text}</span>;
    return (
      <span key={t.start} className={`rx-${t.kind}`}>
        {[...t.text].map((c, i) => (pair.includes(t.start + i) ? <b key={i} className="rx-pair">{c}</b> : c))}
      </span>
    );
  });
}

/** A pattern with a bracket under one part of it and, optionally, a note that hangs from the bracket. */
export function MarkedPattern({ value, start, end, note }) {
  if (start == null) return <code className="rx rx-line"><Pattern value={value} /></code>;
  const parts = [value.slice(0, start), value.slice(start, end), value.slice(end)];
  return (
    <figure className="marked">
      <code className="rx rx-line">
        <Pattern value={parts[0]} />
        <span className="rx-mark"><Pattern value={parts[1]} /></span>
        <Pattern value={parts[2]} />
      </code>
      <figcaption><span className="sr-only">Marked part: {parts[1]}. </span>{note && <RichText text={note} />}</figcaption>
    </figure>
  );
}

/** One-line pattern editor that wraps. Enter submits. A coloured copy sits exactly under the transparent text.
    `mark` = {pattern, start, end, note}: the tutor's bracket, shown for as long as the pattern is unchanged. */
export function PatternEditor({ value, onChange, onSubmit, label, mark, describedBy, invalid, disabled, inputRef, large = true }) {
  const id = useId();
  const own = useRef(null);
  const ref = inputRef || own;
  const [caret, setCaret] = useState(null);
  const remark = value ? unfinished(value) : null;
  useLayoutEffect(() => {
    const el = ref.current;
    const fit = () => { el.style.height = "0px"; el.style.height = `${el.scrollHeight}px`; };
    fit();
    let width = el.clientWidth;
    const watch = new ResizeObserver(() => { if (el.clientWidth !== width) { width = el.clientWidth; fit(); } });
    watch.observe(el);
    return () => watch.disconnect();
  }, [value, ref]);
  const marked = mark && mark.pattern === value ? mark : null;
  const track = (e) => setCaret(e.target.selectionStart === e.target.selectionEnd ? e.target.selectionStart : null);
  return (
    <div className="editor-field">
      <label className="field-label" htmlFor={id}>{label}</label>
      <div className={`editor ${large ? "is-large" : ""} ${invalid ? "is-invalid" : ""} ${disabled ? "is-disabled" : ""}`}>
        <div className="editor-copy rx" aria-hidden="true">
          {marked
            ? <><Pattern value={value.slice(0, marked.start)} /><span className="rx-mark"><Pattern value={value.slice(marked.start, marked.end)} /></span><Pattern value={value.slice(marked.end)} /></>
            : <Pattern value={value} pair={caret == null ? null : pairAt(value, caret)} />}{"\u200b"}
        </div>
        <textarea id={id} ref={ref} rows={1} className="editor-input rx" value={value} maxLength={200} disabled={disabled}
                  spellCheck={false} autoComplete="off" autoCapitalize="off" autoCorrect="off" enterKeyHint="send"
                  aria-invalid={invalid || undefined} aria-describedby={`${id}-r ${describedBy || ""}`.trim()}
                  onChange={(e) => { onChange(e.target.value.replace(/[\r\n]+/g, "")); track(e); }}
                  onSelect={track} onBlur={() => setCaret(null)}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.nativeEvent.isComposing) { e.preventDefault(); onSubmit?.(); } }} />
      </div>
      <p className={marked ? "editor-note" : "editor-remark"} id={`${id}-r`}>
        {marked ? <><span className="sr-only">The tutor marked {value.slice(marked.start, marked.end)}. </span><RichText text={marked.note} /></> : remark}
      </p>
    </div>
  );
}

const say = (m) => (m ? "match" : "no match");

/** A string with the part that a pattern found lit up. */
export function Found({ text, at }) {
  if (!at) return <span className="str">{text === "" ? "(empty)" : text}</span>;
  return <span className="str is-found">{text.slice(0, at[0])}<mark>{text.slice(at[0], at[1])}</mark>{text.slice(at[1])}</span>;
}

/** The visible examples: what the task asks for and, after a submission, what the pattern did. */
export function Examples({ rows, results, caption = "Example strings" }) {
  const by = new Map((results || []).map((r) => [r.text, r]));
  return (
    <table className="examples">
      <caption>{caption}</caption>
      <thead><tr><th scope="col">String</th><th scope="col">Should be</th><th scope="col">Your pattern</th></tr></thead>
      <tbody>
        {rows.map((r) => {
          const got = by.get(r.text);
          const ok = got && got.actual === r.match;
          return (
            <tr key={r.text} className={got ? (ok ? "is-ok" : "is-off") : ""}>
              <th scope="row"><code>{r.text === "" ? "(empty)" : r.text}</code></th>
              <td>{say(r.match)}</td>
              <td>{got ? <span className="got">{ok ? <Check aria-hidden="true" /> : <X aria-hidden="true" />}{say(got.actual)}
                {!ok && <span className="sr-only">, different from the task</span>}</span> : <span className="not-run">not run yet</span>}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

// One pattern for each skill, taken from its own lesson.
const PREVIEWS = {
  classes: { pattern: "b[iu]g", reach: [1, 5], strings: ["big", "bug", "bag"] },
  quantifiers: { pattern: "^mo+$", reach: [2, 3], strings: ["mo", "mooo", "m"] },
  anchors: { pattern: "^sea", reach: [0, 1], strings: ["seaside", "sea", "the sea"] },
  groups: { pattern: "^(me){2}$", reach: [1, 5], strings: ["meme", "mee", "me"] },
};

/** A lesson pattern with the strings it finds, for the board and the course path. */
export function Preview({ skill }) {
  const p = PREVIEWS[skill];
  if (!p) return null;
  const { find } = compile(p.pattern);
  return (
    <div className="preview">
      <MarkedPattern value={p.pattern} start={p.reach[0]} end={p.reach[1]} />
      <ul aria-label="Strings from the lesson">{p.strings.map((s) => { const at = find(s); return <li key={s}><Found text={s} at={at} /><span className="sr-only">: {say(at)}</span></li>; })}</ul>
    </div>
  );
}

/** One example of a lesson: the pattern, what it means and the strings it finds. */
export function LessonExample({ ex }) {
  const { find } = compile(ex.pattern);
  return (
    <div className="lesson-example">
      <MarkedPattern value={ex.pattern} start={ex.reach?.[0]} end={ex.reach?.[1]} />
      <p>{ex.means}</p>
      <dl>
        <div><dt>Finds a match in</dt><dd>{ex.match.map((s) => <Found key={s} text={s} at={find?.(s)} />)}</dd></div>
        <div><dt>Finds none in</dt><dd>{ex.nomatch.map((s) => <Found key={s} text={s} />)}</dd></div>
      </dl>
    </div>
  );
}
