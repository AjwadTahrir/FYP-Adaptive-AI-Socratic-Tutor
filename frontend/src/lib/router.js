// Hash routing (#/study): works on any static host without rewrite rules.
import { useEffect, useState } from "react";

const current = () => window.location.hash.replace(/^#/, "") || "/";

export function useRoute() {
  const [path, setPath] = useState(current);
  useEffect(() => {
    const onChange = () => { setPath(current()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return path;
}

export function go(path) {
  window.location.hash = path;
}
