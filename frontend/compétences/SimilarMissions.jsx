import React, { useEffect, useState } from "react";
import { fetchSimilar } from "../api/client";
import { ScoreBadge, Tag } from "./Badges";
import { MapPin, Briefcase } from "lucide-react";

export default function SimilarMissions({ documentId }) {
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setLoading(true);
    fetchSimilar(documentId)
      .then(data => { setResults(data.results || []); setLoading(false); })
      .catch(e => { setError(e.message); setLoading(false); });
  }, [documentId]);

  if (loading) return (
    <div style={{ padding: "12px 0", color: "var(--ey-text-muted)", fontSize: 12 }}>
      Chargement des missions similaires…
    </div>
  );

  if (error) return (
    <div style={{ padding: "12px 0", color: "var(--ey-red)", fontSize: 12 }}>
      Erreur : {error}
    </div>
  );

  if (!results.length) return (
    <div style={{ padding: "12px 0", color: "var(--ey-text-muted)", fontSize: 12 }}>
      Aucune mission similaire trouvée.
    </div>
  );

  return (
    <div style={{
      marginTop: 12,
      background: "var(--ey-dark)",
      border: "1px solid var(--ey-border)",
      borderRadius: "var(--radius)",
      overflow: "hidden",
    }}>
      <div style={{
        padding: "8px 12px",
        borderBottom: "1px solid var(--ey-border)",
        fontSize: 11,
        fontWeight: 600,
        color: "var(--ey-yellow)",
        textTransform: "uppercase",
        letterSpacing: "0.08em",
      }}>
        {results.length} missions similaires
      </div>
      {results.map((r, i) => (
        <div key={i} style={{
          padding: "10px 12px",
          borderBottom: i < results.length - 1 ? "1px solid var(--ey-border)" : "none",
          display: "flex",
          alignItems: "flex-start",
          gap: 10,
        }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: 13, fontWeight: 500, color: "var(--ey-text-primary)", marginBottom: 4, lineHeight: 1.4 }}>
              {r.intitule || "Mission"}
            </div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
              <span style={{ fontSize: 11, color: "var(--ey-text-muted)", display: "flex", alignItems: "center", gap: 3 }}>
                <Briefcase size={10} /> {r.domaine}
              </span>
              <span style={{ fontSize: 11, color: "var(--ey-text-muted)", display: "flex", alignItems: "center", gap: 3 }}>
                <MapPin size={10} /> {(r.pays || []).join(", ") || "—"}
              </span>
              {(r.profils || []).slice(0, 2).map((p, j) => (
                <Tag key={j} variant="profil">{p}</Tag>
              ))}
            </div>
          </div>
          <ScoreBadge score={r.score} type="vector" />
        </div>
      ))}
    </div>
  );
}