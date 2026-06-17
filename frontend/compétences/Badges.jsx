import React from "react";

export function ScoreBox({ score, rerankScore }) {
  let pct;
  if (rerankScore != null) {
    // Cross-encoder rerank scores can be any real number (often roughly -10..10).
    // Use a sigmoid to map them into 0-100 regardless of the exact range.
    const sigmoid = 1 / (1 + Math.exp(-rerankScore));
    pct = Math.round(sigmoid * 100);
  } else {
    pct = Math.round((score || 0) * 100);
  }
  pct = Math.min(100, Math.max(0, pct));
  return (
    <div className="score-col">
      <div className="score-box">
        <div className="score-num">{pct}</div>
        <div className="score-lbl">Score</div>
      </div>
      <div className="score-bar-wrap">
        <div className="score-bar-fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function Tag({ children, variant = "default", icon }) {
  const cls = {
    default: "tag",
    profil: "tag tag-profil",
    competence: "tag tag-competence",
    pays: "tag tag-pays",
    domaine: "tag tag-domaine",
    section: "tag tag-section",
  }[variant] || "tag";
  return (
    <span className={cls}>
      {icon}
      {children}
    </span>
  );
}