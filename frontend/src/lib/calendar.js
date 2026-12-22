// A calendar file (.ics) reminding a participant when the delayed test opens. It is built
// and downloaded in the browser; the server stores no contact details and never sees it.

const pad = (n) => String(n).padStart(2, "0");

// 20270104T091500Z (UTC)
export function icsTime(date) {
  const d = new Date(date);
  return `${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}T` +
    `${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}${pad(d.getUTCSeconds())}Z`;
}

// RFC 5545 text: escape backslash, semicolon, comma and newlines.
export function icsText(s) {
  return String(s).replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");
}

// Lines longer than 75 octets are folded with CRLF + space (ASCII content assumed).
function fold(line) {
  const out = [];
  for (let i = 0; i < line.length; i += 74) out.push((i ? " " : "") + line.slice(i, i + 74));
  return out.join("\r\n");
}

export function delayedTestIcs({ opensAt, code, url, now = new Date(), uid }) {
  const start = new Date(opensAt);
  const end = new Date(start.getTime() + 30 * 60 * 1000);
  const description = `The second short test of the regular expressions tutor study is open from now.\n` +
    `Go to ${url} and choose "Enter your participant code".\nYour participant code: ${code}\n` +
    `Please do not practise regular expressions on purpose before it.`;
  const lines = [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Regex Tutor Study//Delayed test reminder//EN", "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH", "BEGIN:VEVENT",
    `UID:${uid || `${code}-delayed-test@regex-tutor`}`,
    `DTSTAMP:${icsTime(now)}`, `DTSTART:${icsTime(start)}`, `DTEND:${icsTime(end)}`,
    `SUMMARY:${icsText("Regex tutor study: second short test")}`,
    `DESCRIPTION:${icsText(description)}`,
    `URL:${url}`,
    "BEGIN:VALARM", "ACTION:DISPLAY", `DESCRIPTION:${icsText("Regex tutor study: second short test")}`, "TRIGGER:PT0M", "END:VALARM",
    "END:VEVENT", "END:VCALENDAR",
  ];
  return lines.map(fold).join("\r\n") + "\r\n";
}

export function downloadIcs(text, filename) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/calendar;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
