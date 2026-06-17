import React, { useState, useEffect, useCallback } from "react";
import { Search, AlertCircle, TrendingUp } from "lucide-react";
import FilterPanel from "../components/FilterPanel";
import ResultCard from "../components/ResultCard";
import { fetchFacets, searchTdR } from "../api/client";

const EMPTY_FILTERS = {
  domaine: [], bailleur: [], pays: [], region: [],
  profils: [], competences: [], langue_document: "",
};

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [facets, setFacets] = useState(null);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [topK, setTopK] = useState(10);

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
    return Object.keys(f).length ? f : null;
  }, [filters]);

  const handleSearch = useCallback(async () => {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const data = await searchTdR({
        query: query.trim(),
        filters: buildFiltersPayload(),
        top_k: topK,
      });
      setResults(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [query, buildFiltersPayload, topK]);

  const handleKeyDown = (e) => {
    if (e.key === "Enter") handleSearch();
  };

  return (
    <div style={{ display: "flex", height: "calc(100vh - 64px)" }}>
      <FilterPanel
        facets={facets}
        filters={filters}
        setFilters={setFilters}
        onSearch={handleSearch}
        loading={loading}
      />

      {/* Main content */}
      <main style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
        {/* Search bar */}
        <div style={{
          padding: "20px 32px",
          borderBottom: "1px solid var(--ey-border)",
          background: "var(--ey-surface)",
        }}>
          <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
            <div style={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              gap: 12,
              background: "var(--ey-dark)",
              border: "1px solid var(--ey-border)",
              borderRadius: "var(--radius)",
              padding: "0 16px",
              transition: "border-color 0.15s ease",
            }}
            onFocus={e => e.currentTarget.style.borderColor = "var(--ey-yellow)"}
            onBlur={e => e.currentTarget.style.borderColor = "var(--ey-border)"}
            >
              <Search size={16} style={{ color: "var(--ey-text-muted)", flexShrink: 0 }} />
              <input
                type="text"
                placeholder="Rechercher des Termes de Référence… ex: expert financier microfinance Afrique"
                value={query}
                onChange={e => setQuery(e.target.value)}
                onKeyDown={handleKeyDown}
                style={{
                  flex: 1,
                  background: "none",
                  border: "none",
                  outline: "none",
                  color: "var(--ey-text-primary)",
                  fontSize: 14,
                  padding: "14px 0",
                  caretColor: "var(--ey-yellow)",
                }}
              />
              {query && (
                <button
                  onClick={() => setQuery("")}
                  style={{ background: "none", color: "var(--ey-text-muted)", fontSize: 18, lineHeight: 1 }}
                >
                  ×
                </button>
              )}
            </div>

            {/* Top K selector */}
            <select
              value={topK}
              onChange={e => setTopK(Number(e.target.value))}
              style={{
                background: "var(--ey-dark)",
                border: "1px solid var(--ey-border)",
                color: "var(--ey-text-secondary)",
                padding: "0 12px",
                height: 48,
                borderRadius: "var(--radius)",
                fontSize: 13,
                minWidth: 90,
              }}
              title="Nombre de résultats"
            >
              {[5, 10, 20, 50].map(n => (
                <option key={n} value={n}>{n} résultats</option>
              ))}
            </select>

            <button
              onClick={handleSearch}
              disabled={loading || !query.trim()}
              style={{
                background: loading || !query.trim() ? "var(--ey-border)" : "var(--ey-yellow)",
                color: "var(--ey-dark)",
                fontWeight: 700,
                padding: "0 24px",
                height: 48,
                fontSize: 13,
                letterSpacing: "0.06em",
                textTransform: "uppercase",
                borderRadius: "var(--radius)",
                transition: "background 0.15s ease",
                whiteSpace: "nowrap",
              }}
            >
              {loading ? "…" : "Rechercher"}
            </button>
          </div>

          {/* Suggestion pills */}
          <div style={{ marginTop: 10, display: "flex", gap: 8, flexWrap: "wrap" }}>
            <span style={{ fontSize: 11, color: "var(--ey-text-muted)", alignSelf: "center" }}>Suggestions :</span>
            {[
              "expert gestion de projet",
              "consultant développement rural",
              "auditeur financier",
              "spécialiste eau assainissement",
            ].map(s => (
              <button
                key={s}
                onClick={() => { setQuery(s); }}
                style={{
                  background: "none",
                  border: "1px solid var(--ey-border)",
                  color: "var(--ey-text-muted)",
                  fontSize: 11,
                  padding: "3px 10px",
                  borderRadius: 20,
                  transition: "all 0.15s ease",
                }}
                onMouseEnter={e => { e.currentTarget.style.borderColor = "var(--ey-yellow)"; e.currentTarget.style.color = "var(--ey-yellow)"; }}
                onMouseLeave={e => { e.currentTarget.style.borderColor = "var(--ey-border)"; e.currentTarget.style.color = "var(--ey-text-muted)"; }}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        {/* Results area */}
        <div style={{ flex: 1, overflowY: "auto", padding: "24px 32px" }}>
          {!results && !loading && !error && (
            <EmptyState />
          )}

          {loading && (
            <LoadingState />
          )}

          {error && (
            <div style={{
              display: "flex", alignItems: "center", gap: 12,
              background: "rgba(255,107,107,0.1)",
              border: "1px solid rgba(255,107,107,0.3)",
              padding: "16px 20px",
              borderRadius: "var(--radius-md)",
              color: "var(--ey-red)",
            }}>
              <AlertCircle size={16} />
              <div>
                <div style={{ fontWeight: 600 }}>Erreur de connexion</div>
                <div style={{ fontSize: 12, opacity: 0.8 }}>{error}</div>
              </div>
            </div>
          )}

          {results && !loading && (
            <>
              {/* Results header */}
              <div style={{
                display: "flex", alignItems: "center", justifyContent: "space-between",
                marginBottom: 20,
              }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 16 }}>
                    {results.count} résultat{results.count !== 1 ? "s" : ""}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--ey-text-muted)", marginTop: 2 }}>
                    pour « {results.query} »
                  </div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11, color: "var(--ey-text-muted)" }}>
                  <TrendingUp size={12} />
                  Trié par pertinence
                </div>
              </div>

              {results.count === 0 ? (
                <div style={{ color: "var(--ey-text-muted)", textAlign: "center", padding: "60px 0" }}>
                  Aucun résultat pour cette recherche. Modifiez la requête ou supprimez des filtres.
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {results.results.map((r, i) => (
                    <ResultCard key={r.chunk_id} result={r} rank={i + 1} />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}

function EmptyState() {
  return (
    <div style={{ textAlign: "center", padding: "80px 40px" }}>
      <div style={{
        width: 64, height: 64,
        border: "2px solid var(--ey-border)",
        borderRadius: "50%",
        display: "flex", alignItems: "center", justifyContent: "center",
        margin: "0 auto 20px",
      }}>
        <Search size={24} style={{ color: "var(--ey-text-muted)" }} />
      </div>
      <div style={{ fontWeight: 600, fontSize: 18, marginBottom: 8 }}>
        Recherchez dans la base TdR
      </div>
      <div style={{ color: "var(--ey-text-muted)", maxWidth: 400, margin: "0 auto", lineHeight: 1.7 }}>
        Utilisez la barre de recherche pour trouver des Termes de Référence par mission, profil, domaine d'intervention, ou pays.
      </div>
    </div>
  );
}

function LoadingState() {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {[1, 2, 3, 4].map(i => (
        <div key={i} style={{
          height: 88,
          background: "var(--ey-surface)",
          border: "1px solid var(--ey-border)",
          borderRadius: "var(--radius-md)",
          animation: "pulse 1.5s ease-in-out infinite",
          opacity: 1 - i * 0.15,
        }} />
      ))}
      <style>{`@keyframes pulse { 0%,100%{opacity:0.6} 50%{opacity:0.3} }`}</style>
    </div>
  );
}