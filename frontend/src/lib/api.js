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

// Learner calls, bound to a participant code.
export function learnerApi(code) {
  const o = { participant: code };
  return {
    me: () => request("GET", "/participants/me", o),
    withdraw: () => request("DELETE", `/participants/${encodeURIComponent(code)}`, o),
    test: (type) => request("GET", `/tests/${type}`, o),
    submitTest: (type, answers) => request("POST", `/tests/${type}/attempts`, { ...o, body: { answers } }),
    startSession: () => request("POST", "/sessions", o),
    turn: (sid, body) => request("POST", `/sessions/${sid}/turns`, { ...o, body }),
    webcamWindow: (sid, body) => request("POST", `/sessions/${sid}/webcam`, { ...o, body }),
    webcamOff: (sid) => request("POST", `/sessions/${sid}/webcam/off`, o),
    endSession: (sid) => request("POST", `/sessions/${sid}/end`, o),
    surveyItems: () => request("GET", "/surveys/items"),
    submitSurvey: (responses) => request("POST", "/surveys", { ...o, body: { responses } }),
  };
}

export const publicApi = {
  checkCode: (study_code) => request("POST", "/participants/check-code", { body: { study_code } }),
  join: (body) => request("POST", "/participants", { body }),
};
