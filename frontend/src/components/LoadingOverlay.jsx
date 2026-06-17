import React, { useEffect, useState } from "react";

const STEPS = [
  "Embedding sémantique",
  "Recherche vectorielle Qdrant",
  "Reranking cross-encoder",
  "Agent RAG · Raisonnement",
  "Génération LLM · DeepSeek R1",
];
const TIMINGS = [300, 700, 1100, 1600, 2200];
const WIDTHS = [18, 36, 54, 72, 88];

export default function LoadingOverlay({ active }) {
  const [activeStep, setActiveStep] = useState(-1);
  const [doneSteps, setDoneSteps] = useState([]);
  const [width, setWidth] = useState(0);

  useEffect(() => {
    if (!active) {
      setActiveStep(-1);
      setDoneSteps([]);
      setWidth(0);
      return;
    }
    const timers = TIMINGS.map((t, i) => setTimeout(() => {
      setDoneSteps(prev => i > 0 ? [...prev, i - 1] : prev);
      setActiveStep(i);
      setWidth(WIDTHS[i]);
    }, t));
    return () => timers.forEach(clearTimeout);
  }, [active]);

  if (!active) return null;

  return (
    <div className="loading-overlay on">
      <div className="loading-label">Analyse en cours</div>
      <div className="loading-bar-track">
        <div className="loading-bar-fill" style={{ width: `${width}%` }} />
      </div>
      <div className="loading-steps-list">
        {STEPS.map((s, i) => (
          <div key={s} className={`ls ${doneSteps.includes(i) ? "done" : ""} ${activeStep === i ? "active" : ""}`}>
            <div className="ls-dot" /> {s}
          </div>
        ))}
      </div>
    </div>
  );
}