// Small per-browser conveniences. Storage can be unavailable (private mode,
// blocked site data), so every access is guarded; the app still works by
// asking the learner for their code.
function safe(fn, fallback = null) {
  try { return fn(); } catch { return fallback; }
}

const CODE_KEY = "regex-tutor-participant";
const COURSE_KEY = "klass-course";          // the course a class learner opened last

export const store = {
  getCode: () => safe(() => window.localStorage.getItem(CODE_KEY)),
  // Whoever enters a code starts at the catalogue, not in the course of the person before them.
  setCode: (c) => safe(() => { window.localStorage.removeItem(COURSE_KEY); window.localStorage.setItem(CODE_KEY, c); }),
  clearCode: () => safe(() => { window.localStorage.removeItem(COURSE_KEY); window.localStorage.removeItem(CODE_KEY); }),
  getCourse: () => safe(() => window.localStorage.getItem(COURSE_KEY)),
  setCourse: (c) => safe(() => window.localStorage.setItem(COURSE_KEY, c)),
  get: (k) => safe(() => JSON.parse(window.sessionStorage.getItem(k))),
  set: (k, v) => safe(() => window.sessionStorage.setItem(k, JSON.stringify(v))),
  remove: (k) => safe(() => window.sessionStorage.removeItem(k)),
};
