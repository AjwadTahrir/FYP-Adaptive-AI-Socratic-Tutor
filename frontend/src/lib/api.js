// Thin fetch wrapper. Learners send their participant code as X-Participant;
// researchers send a Bearer token. Errors throw ApiError with the backend's detail.
const BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === "string" ? detail : "Something went wrong. Please try again.");
    this.status = status;
    this.detail = detail;
  }
}

export async function request(method, path, { body, participant, token, raw } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (participant) headers["X-Participant"] = participant;
  if (token) headers["Authorization"] = `Bearer ${token}`;
  let res;
  try {
    res = await fetch(BASE + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join("; ") : data.detail;
    } catch { /* not JSON */ }
    throw new ApiError(res.status, detail);
  }
  if (raw) return res;
  return res.status === 204 ? null : res.json();
}

// Learner calls, bound to a participant code and, for class learners, to the course they opened.
export function learnerApi(code, course) {
  const o = { participant: code };
  const of = course ? `?course=${encodeURIComponent(course)}` : "";
  return {
    me: () => request("GET", "/participants/me", o),
    withdraw: () => request("DELETE", `/participants/${encodeURIComponent(code)}`, o),
    test: (type) => request("GET", `/tests/${type}`, o),
    submitTest: (type, answers) => request("POST", `/tests/${type}/attempts`, { ...o, body: { answers } }),
    skills: () => request("GET", `/skills${of}`, o),
    lesson: (skill) => request("GET", `/skills/${skill}/lesson`, o),
    completeLesson: (skill) => request("POST", "/lesson/complete", { ...o, body: { skill } }),
    progress: () => request("GET", `/progress${of}`, o),
    startSession: (skill) => request("POST", "/sessions", { ...o, body: { skill } }),
    check: (sid) => request("GET", `/sessions/${sid}/check`, o),
    submitCheck: (sid, body) => request("POST", `/sessions/${sid}/check`, { ...o, body }),
    turn: (sid, body) => request("POST", `/sessions/${sid}/turns`, { ...o, body }),
    endSession: (sid) => request("POST", `/sessions/${sid}/end`, o),
    surveyItems: () => request("GET", "/surveys/items"),
    submitSurvey: (responses) => request("POST", "/surveys", { ...o, body: { responses } }),
  };
}

export const publicApi = {
  courses: () => request("GET", "/courses"),
  checkCode: (study_code) => request("POST", "/participants/check-code", { body: { study_code } }),
  join: (body) => request("POST", "/participants", { body }),
};

// Researcher / collaborator calls, bound to a login token.
export function adminApi(token) {
  const o = { token };
  return {
    login: (email, password) => request("POST", "/auth/login", { body: { email, password } }),
    me: () => request("GET", "/auth/me", o),
    overview: () => request("GET", "/admin/overview", o),
    participants: () => request("GET", "/admin/participants", o),
    withdrawParticipant: (id) => request("DELETE", `/participants/${encodeURIComponent(id)}`, o),
    problems: (kind) => request("GET", `/admin/problems${kind ? `?kind=${kind}` : ""}`, o),
    createProblem: (body) => request("POST", "/admin/problems", { ...o, body }),
    updateProblem: (id, body) => request("PUT", `/admin/problems/${id}`, { ...o, body }),
    deactivateProblem: (id) => request("DELETE", `/admin/problems/${id}`, o),
    checkStrings: (body) => request("POST", "/admin/problems/check-strings", { ...o, body }),
    classView: (skill) => request("GET", `/lecturer/misconceptions${skill ? `?skill=${skill}` : ""}`, o),
    misconception: (code) => request("GET", `/lecturer/misconceptions/${code}`, o),
    klassOverview: () => request("GET", "/admin/klass/overview", o),
    decisions: (q) => request("GET", `/admin/decisions?${new URLSearchParams(q)}`, o),
    trace: (id) => request("GET", `/admin/decisions/${id}/trace`, o),
    createKlassPolicy: (body) => request("POST", "/admin/klass/policies", { ...o, body }),
    replayKlass: (id, use_diagnosis) => request("POST", `/admin/klass/policies/${id}/replay`, { ...o, body: { use_diagnosis } }),
    study: (n, path, body) => request(body === undefined ? "GET" : "POST", `/admin/study${n}/${path}`, { ...o, body }),
    policies: () => request("GET", "/admin/policies", o),
    createPolicy: (body) => request("POST", "/admin/policies", { ...o, body }),
    freezePolicy: (id) => request("POST", `/admin/policies/${id}/freeze`, o),
    activatePolicy: (id) => request("POST", `/admin/policies/${id}/activate`, o),
    replayPolicy: (id, body) => request("POST", `/admin/policies/${id}/replay`, { ...o, body }),
    drawSample: (body) => request("POST", "/admin/decisions/sample", { ...o, body }),
    nextReview: () => request("GET", "/admin/decisions/sample", o),
    rate: (id, body) => request("POST", `/admin/decisions/${id}/ratings`, { ...o, body }),
    kappa: () => request("GET", "/admin/ratings/kappa", o),
    // The export is a zip: fetch it with the token, then hand it to the browser as a download.
    exportZip: async () => {
      const res = await request("GET", "/admin/export", { ...o, raw: true });
      const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") || "")?.[1] || "tutor-export.zip";
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = name;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      return name;
    },
  };
}
