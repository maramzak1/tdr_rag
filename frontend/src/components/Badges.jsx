import React from "react";

export function ScoreBox({ score, rerankScore }) {
  const pct = Math.min(100, Math.max(0, Math.round(
    rerankScore != null
      ? ((rerankScore + 3) / 4) * 100
      : (score || 0) * 100
  )));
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