import React, { useEffect, useState } from "react";
import { fetchSimilar } from "../api/client";

export default function SimilarMissions({ documentId, onSelect }) {
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    fetchSimilar(documentId)
      .then(data => { setResults((data.results || []).slice(0, 3)); setLoading(false); })
      .catch(e => { setError(e.message); setLoading(false); });
  }, [documentId]);

  if (loading) {
    return <div className="similar-section"><div style={{ fontSize: 12, color: "var(--ey-muted)" }}>Chargement des missions similaires…</div></div>;
  }

  if (error) {
    return <div className="similar-section"><div style={{ fontSize: 12, color: "#C02020" }}>Erreur : {error}</div></div>;
  }

  if (!results.length) {
    return <div className="similar-section"><div style={{ fontSize: 12, color: "var(--ey-muted)" }}>Aucune mission similaire trouvée.</div></div>;
  }

  return (
    <div className="similar-section">
      <div className="section-heading">
        Missions similaires
        <span className="section-heading-count">{results.length}</span>
      </div>
      <div className="similar-grid">
        {results.map((m, i) => (
          <div key={i} className="similar-card" onClick={() => onSelect && onSelect(m)}>
            <div className="sim-score">{Math.round((m.score || 0) * 100)}% pertinence</div>
            <div className="sim-title">{m.intitule || "Mission"}</div>
            <div className="sim-meta">{m.bailleur || "—"} · {(m.pays || []).join(", ") || "—"}</div>
          </div>
        ))}
      </div>
    </div>
  );
}