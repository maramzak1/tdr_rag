import { useState } from "react";
import "./Global.css";
import "./App.css";
import Navbar from "./Navbar";
import Footer from "./Footer";
import SearchBar from "./Searchbar";
import SearchFilters from "./SearchFilters";
import ScoreRing from "./Scorering";
import { useSearch } from "./Usesearch";
import { useSystem } from "./Usesystem";
import { flagEmoji, scoreColor, scoreLabel } from "./Helpers";

export default function App() {
  const [activeTab, setActiveTab] = useState("search");
  const [query, setQuery] = useState("");
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState({
    domaine: "", bailleur: "", pays: "", type_mission: "", expand_query: true,
  });
  const [selectedDoc, setSelectedDoc] = useState(null);

  const { systemStatus, filterOptions } = useSystem();
  const { loading, results, loadingStep, search } = useSearch();

  const handleSearch = (q) => search(q, filters);

  return (
    <div className="app">
      {/* Background decorations */}
      <div className="bg-grid" />
      <div className="blob blob-yellow" />
      <div className="blob blob-blue" />
      <div className="blob blob-purple" />

      <Navbar activeTab={activeTab} onTabChange={setActiveTab} systemStatus={systemStatus} />

      <main className="container section-gap">

        {/* ── SEARCH TAB ── */}
        {activeTab === "search" && (
          <div className="fade-up">
            {/* Header */}
            <div style={{ marginBottom: 32 }}>
              <h1 style={{ fontSize: 28, fontWeight: 900, marginBottom: 8 }}>
                Recherche <span style={{ color: "var(--yellow)" }}>TdR</span>
              </h1>
              <p style={{ color: "var(--muted)", fontSize: 14 }}>
                Recherche sémantique agentic sur votre base de Termes de Référence
              </p>
            </div>

            {/* Search bar */}
            <SearchBar
              query={query} setQuery={setQuery}
              onSearch={handleSearch} loading={loading}
            />

            {/* Filters toggle */}
            <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 12 }}>
              <button
                onClick={() => setShowFilters((v) => !v)}
                style={{
                  background: "none", border: "1px solid var(--border)",
                  color: showFilters ? "var(--yellow)" : "var(--muted)",
                  fontSize: 12, fontWeight: 600, padding: "6px 14px",
                  borderRadius: 8, cursor: "pointer", transition: "all 0.2s",
                  fontFamily: "Inter, sans-serif",
                  borderColor: showFilters ? "rgba(255,230,0,0.3)" : undefined,
                }}
              >
                ⚙ Filtres {showFilters ? "▲" : "▼"}
              </button>
              {results && (
                <span style={{ fontSize: 12, color: "var(--muted)" }}>
                  {results.total_results} résultat(s) · {results.processing_time_ms}ms
                </span>
              )}
            </div>

            <SearchFilters
              filters={filters} setFilters={setFilters}
              filterOptions={filterOptions} show={showFilters}
            />

            {/* Loading state */}
            {loading && (
              <div className="loading-wrap">
                <div className="loading-dots">
                  <div className="loading-dot" />
                  <div className="loading-dot" />
                  <div className="loading-dot" />
                </div>
                <div className="loading-label">Recherche en cours…</div>
                <div className="loading-step">{loadingStep}</div>
              </div>
            )}

            {/* Results */}
            {!loading && results && (
              <div style={{ marginTop: 32 }}>

                {/* AI Answer */}
                {results.answer && (
                  <div style={{
                    background: "var(--card)", border: "1px solid rgba(255,230,0,0.15)",
                    borderRadius: 12, padding: 20, marginBottom: 24,
                  }}>
                    <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: 1.5, color: "var(--yellow)", marginBottom: 10 }}>
                      ✦ Réponse IA
                    </div>
                    <p style={{ fontSize: 14, color: "var(--muted-light)", lineHeight: 1.7 }}>{results.answer}</p>
                  </div>
                )}

                {/* Agent trace */}
                {results.agent_trace && (
                  <div style={{ marginBottom: 24 }}>
                    <div className="section-label">Trace agentique</div>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      {results.agent_trace.map((step) => (
                        <div key={step.step} style={{
                          background: "var(--card)", border: "1px solid var(--border)",
                          borderRadius: 8, padding: "6px 12px", fontSize: 11,
                          color: "var(--muted)", fontFamily: "monospace",
                          animation: `traceSlide 0.3s ease ${step.step * 0.08}s both`,
                        }}>
                          {step.step}. {step.action}
                          {step.output && <span style={{ color: "var(--yellow)", marginLeft: 6 }}>→ {step.output}</span>}
                          <span style={{ color: "var(--muted)", marginLeft: 6 }}>{step.duration_ms}ms</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Expanded queries */}
                {results.expanded_queries?.length > 0 && (
                  <div style={{ marginBottom: 20, display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                    <span style={{ fontSize: 11, color: "var(--muted)", textTransform: "uppercase", letterSpacing: 1 }}>Requêtes étendues ·</span>
                    {results.expanded_queries.map((q) => (
                      <span key={q} style={{
                        fontSize: 12, padding: "3px 10px", borderRadius: 20,
                        background: "rgba(96,165,250,0.08)", color: "var(--blue)",
                        border: "1px solid rgba(96,165,250,0.15)",
                      }}>{q}</span>
                    ))}
                  </div>
                )}

                {/* Result cards */}
                <div className="section-label">Résultats ({results.results?.length})</div>
                <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                  {results.results?.map((r) => (
                    <div
                      key={r.doc_id}
                      onClick={() => setSelectedDoc(r)}
                      style={{
                        background: "var(--card)", border: "1px solid var(--border)",
                        borderRadius: 12, padding: 20, cursor: "pointer",
                        transition: "all 0.2s", display: "flex", gap: 16, alignItems: "flex-start",
                      }}
                      onMouseEnter={(e) => { e.currentTarget.style.background = "var(--card-hover)"; e.currentTarget.style.borderColor = "rgba(255,230,0,0.15)"; }}
                      onMouseLeave={(e) => { e.currentTarget.style.background = "var(--card)"; e.currentTarget.style.borderColor = "var(--border)"; }}
                    >
                      <ScoreRing score={r.score} />
                      <div style={{ flex: 1 }}>
                        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
                          {r.metadata?.domaine && <span className="tag tag-domain">{r.metadata.domaine}</span>}
                          {r.metadata?.type_mission && <span className="tag tag-mission">{r.metadata.type_mission}</span>}
                          {r.metadata?.bailleur && <span className="tag tag-bailleur">{r.metadata.bailleur}</span>}
                          {r.metadata?.pays?.map((p) => (
                            <span key={p} className="tag tag-pays">{flagEmoji(p)} {p}</span>
                          ))}
                        </div>
                        <div style={{ fontSize: 15, fontWeight: 700, color: "var(--white)", marginBottom: 6 }}>{r.title}</div>
                        {r.metadata?.objectif_general && (
                          <div style={{ fontSize: 13, color: "var(--muted)", lineHeight: 1.6, marginBottom: 10 }}>
                            {r.metadata.objectif_general}
                          </div>
                        )}
                        <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                          {r.key_competences?.slice(0, 4).map((c) => (
                            <span key={c} className="competence-tag">{c}</span>
                          ))}
                        </div>
                      </div>
                      {r.metadata?.duree_mission && (
                        <div style={{ textAlign: "right", flexShrink: 0 }}>
                          <div style={{ fontSize: 13, fontWeight: 700, color: "var(--yellow)", fontFamily: "monospace" }}>{r.metadata.duree_mission}</div>
                          <div style={{ fontSize: 11, color: "var(--muted)" }}>durée</div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                {/* Similar missions */}
                {results.similar_missions?.length > 0 && (
                  <div style={{ marginTop: 32 }}>
                    <div className="section-label">Missions similaires</div>
                    <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                      {results.similar_missions.map((m) => (
                        <div key={m.doc_id} style={{
                          background: "var(--card)", border: "1px solid var(--border)",
                          borderRadius: 10, padding: "12px 16px", flex: "1 1 280px",
                        }}>
                          <div style={{ fontSize: 13, fontWeight: 600, color: "var(--white)", marginBottom: 6 }}>{m.title}</div>
                          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                            {m.pays?.map((p) => <span key={p} className="tag tag-pays">{flagEmoji(p)} {p}</span>)}
                            {m.bailleur && <span className="tag tag-bailleur">{m.bailleur}</span>}
                          </div>
                          <div style={{ marginTop: 8, fontSize: 12, color: "var(--muted)" }}>
                            Similarité : <span style={{ color: scoreColor(m.similarity_score), fontWeight: 700 }}>{Math.round(m.similarity_score * 100)}%</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Empty state */}
            {!loading && !results && (
              <div className="empty-state" style={{ marginTop: 60 }}>
                <div className="empty-icon">🔍</div>
                <div className="empty-title">Recherchez dans votre base TdR</div>
                <div className="empty-text">
                  Décrivez la mission ou le profil expert recherché en langage naturel.
                  Le moteur agentic analyse, étend et recherche pour vous.
                </div>
              </div>
            )}
          </div>
        )}

        {/* ── DOCUMENTS TAB ── */}
        {activeTab === "documents" && (
          <div className="fade-up">
            <h1 style={{ fontSize: 28, fontWeight: 900, marginBottom: 8 }}>
              Base <span style={{ color: "var(--yellow)" }}>TdR</span>
            </h1>
            <p style={{ color: "var(--muted)", fontSize: 14, marginBottom: 32 }}>
              Tous les Termes de Référence indexés
            </p>
            <div className="empty-state">
              <div className="empty-icon">📂</div>
              <div className="empty-title">Base documentaire</div>
              <div className="empty-text">Connectez le backend pour afficher les documents indexés.</div>
            </div>
          </div>
        )}

        {/* ── SYSTEM TAB ── */}
        {activeTab === "system" && (
          <div className="fade-up">
            <h1 style={{ fontSize: 28, fontWeight: 900, marginBottom: 24 }}>
              Système <span style={{ color: "var(--yellow)" }}>·</span> Status
            </h1>
            <div className="stats-bar">
              <div className="stat-block">
                <div className="stat-num">{systemStatus?.indexed_documents ?? "—"}</div>
                <div className="stat-label">TdR indexés</div>
              </div>
              <div className="stat-block">
                <div className="stat-num">{systemStatus?.indexed_chunks ?? "—"}</div>
                <div className="stat-label">Chunks vectorisés</div>
              </div>
              <div className="stat-block">
                <div className="stat-num" style={{ color: systemStatus?.status === "ok" ? "var(--green)" : "var(--red)" }}>
                  {systemStatus?.status ?? "…"}
                </div>
                <div className="stat-label">Statut système</div>
              </div>
            </div>
            <div style={{ background: "var(--card)", border: "1px solid var(--border)", borderRadius: 12, padding: 20 }}>
              <div className="detail-section-title">Services</div>
              {systemStatus?.services ? (
                Object.entries(systemStatus.services).map(([k, v]) => (
                  <div key={k} style={{ display: "flex", justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid var(--border)", fontSize: 13 }}>
                    <span style={{ color: "var(--muted-light)", fontFamily: "monospace" }}>{k}</span>
                    <span style={{ color: v ? "var(--green)" : "var(--red)", fontWeight: 600 }}>{v ? "✓ OK" : "✗ KO"}</span>
                  </div>
                ))
              ) : (
                <div style={{ color: "var(--muted)", fontSize: 13 }}>Backend non connecté — données mock actives</div>
              )}
            </div>
          </div>
        )}
      </main>

      {/* Detail panel */}
      {selectedDoc && (
        <div className="detail-overlay" onClick={() => setSelectedDoc(null)}>
          <div className="detail-panel" onClick={(e) => e.stopPropagation()}>
            <div className="detail-header">
              <div style={{ fontSize: 14, fontWeight: 700, color: "var(--white)", flex: 1, paddingRight: 12 }}>
                {selectedDoc.title}
              </div>
              <button className="detail-close" onClick={() => setSelectedDoc(null)}>×</button>
            </div>
            <div className="detail-body">
              {/* Score */}
              <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 24 }}>
                <ScoreRing score={selectedDoc.score} size={72} />
                <div>
                  <div style={{ fontSize: 16, fontWeight: 700, color: scoreColor(selectedDoc.score) }}>
                    {scoreLabel(selectedDoc.score)}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 4, fontFamily: "monospace" }}>
                    {selectedDoc.doc_id}
                  </div>
                </div>
              </div>

              {/* Tags */}
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 24 }}>
                {selectedDoc.metadata?.domaine && <span className="tag tag-domain">{selectedDoc.metadata.domaine}</span>}
                {selectedDoc.metadata?.type_mission && <span className="tag tag-mission">{selectedDoc.metadata.type_mission}</span>}
                {selectedDoc.metadata?.bailleur && <span className="tag tag-bailleur">{selectedDoc.metadata.bailleur}</span>}
                {selectedDoc.metadata?.pays?.map((p) => <span key={p} className="tag tag-pays">{flagEmoji(p)} {p}</span>)}
              </div>

              {/* Metadata */}
              <div className="detail-section">
                <div className="detail-section-title">Informations mission</div>
                <div className="detail-grid">
                  {selectedDoc.metadata?.duree_mission && (
                    <div>
                      <div className="detail-field-label">Durée</div>
                      <div className="detail-field-value">{selectedDoc.metadata.duree_mission}</div>
                    </div>
                  )}
                  {selectedDoc.metadata?.date_debut && (
                    <div>
                      <div className="detail-field-label">Début</div>
                      <div className="detail-field-value">{selectedDoc.metadata.date_debut}</div>
                    </div>
                  )}
                </div>
                {selectedDoc.metadata?.objectif_general && (
                  <div style={{ marginTop: 16 }}>
                    <div className="detail-field-label">Objectif général</div>
                    <div style={{ fontSize: 13, color: "var(--muted-light)", lineHeight: 1.7, marginTop: 6 }}>
                      {selectedDoc.metadata.objectif_general}
                    </div>
                  </div>
                )}
              </div>

              {/* Expert profiles */}
              {selectedDoc.expert_profiles?.length > 0 && (
                <div className="detail-section">
                  <div className="detail-section-title">Profils experts requis</div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    {selectedDoc.expert_profiles.map((ep, i) => (
                      <div key={i} className="expert-card">
                        <div className="expert-title">{ep.titre}</div>
                        {ep.experience_annees && (
                          <div className="expert-detail">
                            <span className="expert-detail-icon">◈</span>
                            <span>{ep.experience_annees} ans d'expérience minimum</span>
                          </div>
                        )}
                        {ep.domaines_expertise?.length > 0 && (
                          <div className="expert-detail">
                            <span className="expert-detail-icon">◈</span>
                            <span>{ep.domaines_expertise.join(", ")}</span>
                          </div>
                        )}
                        {ep.qualifications?.length > 0 && (
                          <div className="expert-detail">
                            <span className="expert-detail-icon">◈</span>
                            <span>{ep.qualifications.join(", ")}</span>
                          </div>
                        )}
                        {ep.langues?.length > 0 && (
                          <div className="expert-langs">
                            {ep.langues.map((l) => <span key={l} className="lang-badge">{l}</span>)}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Key competences */}
              {selectedDoc.key_competences?.length > 0 && (
                <div className="detail-section">
                  <div className="detail-section-title">Compétences clés</div>
                  <div className="competences-grid">
                    {selectedDoc.key_competences.map((c) => (
                      <span key={c} className="competence-tag">{c}</span>
                    ))}
                  </div>
                </div>
              )}

              {/* Relevant chunks */}
              {selectedDoc.relevant_chunks?.length > 0 && (
                <div className="detail-section">
                  <div className="detail-section-title">Extraits pertinents</div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    {selectedDoc.relevant_chunks.map((rc, i) => (
                      <div key={i} style={{
                        background: "rgba(255,255,255,0.03)", border: "1px solid var(--border)",
                        borderLeft: `3px solid ${scoreColor(rc.score)}`,
                        borderRadius: "0 8px 8px 0", padding: "10px 14px",
                      }}>
                        <div style={{ fontSize: 11, color: scoreColor(rc.score), fontWeight: 700, marginBottom: 6, fontFamily: "monospace" }}>
                          Score : {Math.round(rc.score * 100)}%
                        </div>
                        <div style={{ fontSize: 13, color: "var(--muted-light)", lineHeight: 1.6 }}>
                          {rc.chunk.text}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      <Footer />
    </div>
  );
}