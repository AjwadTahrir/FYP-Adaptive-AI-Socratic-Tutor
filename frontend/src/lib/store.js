// Small per-browser conveniences. Storage can be unavailable (private mode,
// blocked site data), so every access is guarded; the app still works by
// asking the learner for their code.
function safe(fn, fallback = null) {
  try { return fn(); } catch { return fallback; }
}

const CODE_KEY = "regex-tutor-participant";

export const store = {
  getCode: () => safe(() => window.localStorage.getItem(CODE_KEY)),
  setCode: (c) => safe(() => window.localStorage.setItem(CODE_KEY, c)),
  clearCode: () => safe(() => window.localStorage.removeItem(CODE_KEY)),
  get: (k) => safe(() => JSON.parse(window.sessionStorage.getItem(k))),
  set: (k, v) => safe(() => window.sessionStorage.setItem(k, JSON.stringify(v))),
  remove: (k) => safe(() => window.sessionStorage.removeItem(k)),
};
