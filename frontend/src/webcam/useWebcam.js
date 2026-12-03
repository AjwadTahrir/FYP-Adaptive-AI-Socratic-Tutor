// Runs the webcam estimator while the session is live and the learner has the webcam
// on. The camera is opened only if a trained classifier is available; otherwise
// nothing is captured or sent. Status: off | starting | on | not_used | error.
import { useEffect, useRef, useState } from "react";
import { loadClassifier, WebcamEstimator } from "./webcam.js";

export function useWebcam({ api, sessionId, enabled, active }) {
  const [status, setStatus] = useState("off");
  const estimator = useRef(null);

  useEffect(() => {
    if (!enabled || !active || !sessionId) { setStatus("off"); return undefined; }
    let cancelled = false;
    setStatus("starting");

    const giveUp = (e) => {
      if (cancelled) return;
      console.warn("[webcam] stopped:", e?.message || e);
      estimator.current?.stop();
      setStatus("error");
      api.webcamOff(sessionId).catch(() => {});      // later turns then have no webcam signal
    };

    (async () => {
      const { model, reason } = await loadClassifier();
      if (cancelled) return;
      if (!model) { console.info(`[webcam] not used: ${reason}`); setStatus("not_used"); return; }
      const est = new WebcamEstimator({
        model,
        onWindow: (w) => api.webcamWindow(sessionId, w).catch((e) => { if (e.status === 409) est.stop(); }),
        onError: giveUp,
      });
      estimator.current = est;
      try {
        await est.start();
        if (!cancelled) setStatus("on");
      } catch (e) {
        giveUp(e);
      }
    })();

    return () => { cancelled = true; estimator.current?.stop(); estimator.current = null; };
  }, [api, sessionId, enabled, active]);

  return status;
}
