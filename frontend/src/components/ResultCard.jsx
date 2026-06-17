import React, { useState } from "react";
import { ChevronDown, ChevronUp, MapPin, Clock, DollarSign, User, Code2 } from "lucide-react";
import { ScoreBox, Tag } from "./Badges";
import SimilarMissions from "./SimilarMissions";

export default function ResultCard({ result, onSimilarSelect }) {
  const [expanded, setExpanded] = useState(false);
  const [showSimilar, setShowSimilar] = useState(false);

  const profils = (result.profils || []).slice(0, 5);
  const comps = (result.competences || []).slice(0, 4);
  const pays = (result.pays || []).slice(0, 3);
  const excerpt = (result.text || "").substring(0, 280);
  const hasMore = (result.text || "").length > 280;

  const copyId = (e) => {
    e.stopPropagation();
    const id = result.document_id || result.chunk_id || "";
    if (navigator.clipboard) navigator.clipboard.writeText(id);
  };

  return (
    <article className={`result-card ${expanded ? "expanded" : ""}`}>
      <div className="card-top" onClick={() => setExpanded(!expanded)}>
        <div className="card-meta-col">
          <div className="card-domain-badge">{result.domaine || "TdR"}</div>
          <div className="card-title">{result.intitule || result.document_id || "Document sans titre"}</div>
          <div className="card-submeta">
            {pays.length > 0 && (
              <span className="card-submeta-item">
                <MapPin size={11} /> {pays.join(", ")}
              </span>
            )}
            {result.duree && (
              <span className="card-submeta-item">
                <Clock size={11} /> {result.duree}
              </span>
            )}
            {result.budget && (
              <span className="card-submeta-item">
                <DollarSign size={11} /> {result.budget}
              </span>
            )}
            {!pays.length && !result.duree && !result.budget && <span style={{ color: "#bbb", fontSize: 11 }}>—</span>}
          </div>
        </div>

        <ScoreBox score={result.score} rerankScore={result.rerank_score} />

        <div className="expand-chevron">
          {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        </div>
      </div>

      {expanded && (
        <div className="card-mid">
          {result.section && (
            <div className="tags-row">
              <Tag variant="section">§ {result.section}</Tag>
            </div>
          )}

          {result.text && (
            <div className="card-excerpt">
              {excerpt}{hasMore ? "…" : ""}
            </div>
          )}

          {profils.length > 0 && (
            <>
              <div className="section-title-sm"><User size={11} /> Profils requis</div>
              <div className="tags-row">
                {profils.map((p, i) => <Tag key={i} variant="profil">{p}</Tag>)}
              </div>
            </>
          )}

          {comps.length > 0 && (
            <>
              <div className="section-title-sm"><Code2 size={11} /> Compétences exigées</div>
              <div className="tags-row">
                {comps.map((c, i) => <Tag key={i} variant="competence">{c}</Tag>)}
                {pays.map((p, i) => <Tag key={`p-${i}`} variant="pays">📍 {p}</Tag>)}
              </div>
            </>
          )}
        </div>
      )}

      <div className="card-footer">
        <div className="card-footer-left">
          <span><strong>{result.bailleur || "—"}</strong></span>
          {result.date_limite && <span>Clôture: {result.date_limite}</span>}
          {result.langue_document && result.langue_document !== "unknown" && (
            <span>Langue: {result.langue_document.toUpperCase()}</span>
          )}
          <span style={{ fontFamily: "monospace", fontSize: 10, color: "#CCC" }}>
            {result.document_id || result.chunk_id || "—"}
          </span>
        </div>
        <div className="card-actions">
          <button className="btn-ghost" onClick={copyId}>Copier ID</button>
          <button
            className="btn-dark"
            onClick={(e) => { e.stopPropagation(); setExpanded(true); setShowSimilar(!showSimilar); }}
          >
            {showSimilar ? "Masquer similaires" : "Missions similaires →"}
          </button>
        </div>
      </div>

      {expanded && showSimilar && (
        <SimilarMissions documentId={result.document_id} onSelect={onSimilarSelect} />
      )}
    </article>
  );
}