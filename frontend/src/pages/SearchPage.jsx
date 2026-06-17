import React, { useState, useEffect, useCallback } from "react";
import { AlertCircle } from "lucide-react";
import FilterPanel, { EMPTY_FILTERS } from "../components/FilterPanel";
import ResultCard from "../components/ResultCard";
import LoadingOverlay from "../components/LoadingOverlay";
import { fetchFacets, searchTdR, askAgent } from "../api/client";

export default function SearchPage({ initialQuery, onGoHome }) {
  const [query, setQuery] = useState(initialQuery || "");
  const [filters, setFilters] = useState({ ...EMPTY_FILTERS });
  const [facets, setFacets] = useState(null);
  const [results, setResults] = useState(null);
  const [answer, setAnswer] = useState(null);
  const [trace, setTrace] = useState([]);
  const [showTrace, setShowTrace] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [sortKey, setSortKey] = useState("rerank");

  useEffect(() => {
    fetchFacets()
      .then(setFacets)
      .catch(() => setFacets({ domaines: [], bailleurs: [], pays: [], regions: [], profils: [], competences: [] }));
  }, []);

  const buildFiltersPayload = useCallback(() => {
    const f = {};
    if (filters.domaine?.length) f.domaine = filters.domaine;
    if (filters.bailleur?.length) f.bailleur = filters.bailleur;
    if (filters.pays?.length) f.pays = filters.pays;
    if (filters.region?.length) f.region = filters.region;
    if (filters.profils?.length) f.profils = filters.profils;
    if (filters.competences?.length) f.competences = filters.competences;
    if (filters.langue_document) f.langue_document = filters.langue_document;
    if (filters.date_debut) f.date_debut = filters.date_debut;
    if (filters.date_fin) f.date_fin = filters.date_fin;
    return Object.keys(f).length ? f : null;
  }, [filters]);

  const runSearch = useCallback(async (q) => {
    const queryStr = (q || query).trim();
    if (!queryStr) return;
    setQuery(queryStr);
    setLoading(true);
    setError(null);
    setAnswer(null);

    try {
      const [searchData, askData] = await Promise.allSettled([
        searchTdR({ query: queryStr, filters: buildFiltersPayload(), top_k: 20 }),
        askAgent({ query: queryStr, filters: buildFiltersPayload() }),
      ]);

      if (searchData.status === "fulfilled") {
        setResults(searchData.value);
      } else {
        throw searchData.reason;
      }

      if (askData.status === "fulfilled") {
        setAnswer(askData.value.answer || "");
        setTrace(askData.value.reasoning_trace || []);
      }
    } catch (e) {
      setError(e.message);
      setResults({ count: 0, query: queryStr, results: [] });
    } finally {
      setLoading(false);
    }
  }, [query, buildFiltersPayload]);

  useEffect(() => {
    if (initialQuery) runSearch(initialQuery);
    
  }, []);

  const handleTopbarSearch = () => runSearch(query);

  const handleSimilarSelect = (mission) => {
    if (mission?.intitule) runSearch(mission.intitule);
  };

  const minScore = (filters.min_score || 0) / 100;
  const sourcesRaw = results?.results || [];
  const sources = sourcesRaw.filter(s => (s.score || 0) >= minScore);

  const sorted = [...sources].sort((a, b) => {
    if (sortKey === "rerank") return (b.rerank_score || -99) - (a.rerank_score || -99);
    if (sortKey === "score") return (b.score || 0) - (a.score || 0);
    if (sortKey === "budget") {
      const pb = (s) => parseFloat((s.budget || "").replace(/[^\d.]/g, "")) || 0;
      return pb(b) - pb(a);
    }
    return 0;
  });

  return (
    <div className="view-app">
      <LoadingOverlay active={loading} />

      <div className="app-topbar">
        <div className="app-logo" onClick={onGoHome}>
          <div className="app-logo-mark">EY</div>
          <div className="app-logo-text">TdR Intel</div>
        </div>
        <div className="topbar-search">
          <input
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Nouvelle requête..."
            autoComplete="off"
            spellCheck="false"
            onKeyDown={e => { if (e.key === "Enter") handleTopbarSearch(); }}
          />
          <button onClick={handleTopbarSearch}>→</button>
        </div>
        <button className="topbar-back" onClick={onGoHome}>
          ← Accueil
        </button>
      </div>

      <div className="app-layout">
        <FilterPanel
          facets={facets}
          filters={filters}
          setFilters={setFilters}
          onSearch={handleTopbarSearch}
          loading={loading}
        />

        <main className="app-main">
          {!results && !loading && !error && (
            <div className="empty-state">
              <div className="empty-icon">⚡</div>
              <div className="empty-title">Lancez une recherche</div>
              <div className="empty-desc">Utilisez la barre en haut pour interroger les TdR</div>
            </div>
          )}

          {error && (
            <div className="error-banner fade-in">
              <AlertCircle size={16} />
              <div>
                <div style={{ fontWeight: 600 }}>Erreur de connexion</div>
                <div style={{ fontSize: 12, opacity: 0.8 }}>
                  Impossible de contacter l'API. {error}
                </div>
              </div>
            </div>
          )}

          {answer && (
            <div className="answer-panel">
              {trace.length > 0 && (
                <button className="answer-toggle" onClick={() => setShowTrace(!showTrace)}>
                  Trace agentique
                </button>
              )}
              <div className="answer-label">
                <span className="answer-label-dot" />
                Analyse IA · DeepSeek R1 · LangGraph
              </div>
              <div className="answer-text">{answer}</div>
              {showTrace && trace.length > 0 && (
                <div className="answer-trace">
                  {trace.map((t, i) => <span key={i} className="trace-badge">{t}</span>)}
                </div>
              )}
            </div>
          )}

          {results && !loading && (
            <>
              <div className="results-bar fade-in">
                <div className="results-count">
                  <strong>{sources.length}</strong> résultat{sources.length !== 1 ? "s" : ""} pour <strong>« {results.query} »</strong>
                </div>
                <div className="results-sort">
                  <label>Tri</label>
                  <select value={sortKey} onChange={e => setSortKey(e.target.value)}>
                    <option value="rerank">Pertinence (rerank)</option>
                    <option value="score">Score vectoriel</option>
                    <option value="budget">Budget</option>
                  </select>
                </div>
              </div>

              {sorted.length === 0 ? (
                <div className="empty-state fade-in">
                  <div className="empty-icon">🔍</div>
                  <div className="empty-title">Aucun résultat</div>
                  <div className="empty-desc">Élargissez les filtres ou reformulez la requête</div>
                </div>
              ) : (
                sorted.map((r, i) => (
                  <ResultCard key={r.chunk_id || r.document_id || i} result={r} onSimilarSelect={handleSimilarSelect} />
                ))
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}