import { scoreColor, scoreLabel } from "../../utils/helpers";

export default function ScoreRing({ score, size = 60 }) {
  const r = (size - 6) / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - score);
  const color = scoreColor(score);

  return (
    <div style={{ textAlign: "center" }}>
      <svg
        width={size} height={size}
        style={{ transform: "rotate(-90deg)" }}
        viewBox={`0 0 ${size} ${size}`}
      >
        <circle fill="none" stroke="rgba(255,255,255,0.07)" cx={size / 2} cy={size / 2} r={r} strokeWidth={3} />
        <circle
          fill="none" stroke={color} strokeLinecap="round"
          cx={size / 2} cy={size / 2} r={r}
          strokeWidth={3}
          strokeDasharray={circ}
          strokeDashoffset={offset}
          style={{ transition: "stroke-dashoffset 0.8s ease" }}
        />
      </svg>
      <div style={{ marginTop: -size - 2, height: size, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
        <span style={{ fontSize: 13, fontWeight: 800, fontFamily: "monospace", color }}>{Math.round(score * 100)}</span>
        <span style={{ fontSize: 9, color: "var(--muted)", textTransform: "uppercase", letterSpacing: "0.5px" }}>score</span>
      </div>
    </div>
  );
}