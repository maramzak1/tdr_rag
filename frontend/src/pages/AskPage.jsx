import React, { useState, useRef, useEffect } from "react";
import { Send, Bot, User, ChevronDown, ChevronUp, BookOpen, AlertCircle } from "lucide-react";
import { askAgent, fetchFacets } from "../api/client";
import { Tag, ScoreBadge } from "../components/Badges";
import FilterPanel from "../components/FilterPanel";

const EMPTY_FILTERS = {
  domaine: [], bailleur: [], pays: [], region: [],
  profils: [], competences: [], langue_document: "",
};

export default function AskPage() {
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [facets, setFacets] = useState(null);
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    fetchFacets().then(setFacets).catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const buildFiltersPayload = () => {
    const f = {};
    if (filters.domaine?.length) f.domaine = filters.domaine;
    if (filters.bailleur?.length) f.bailleur = filters.bailleur;
    if (filters.pays?.length) f.pays = filters.pays;
    if (filters.region?.length) f.region = filters.region;
    if (filters.profils?.length) f.profils = filters.profils;
    if (filters.competences?.length) f.competences = filters.competences;
    if (filters.langue_document) f.langue_document = filters.langue_document;
    return Object.keys(f).length ? f : null;
  };

  const handleSend = async () => {
    if (!query.trim() || loading) return;
    const q = query.trim();
    setQuery("");
    setMessages(prev => [...prev, { role: "user", content: q }]);
    setLoading(true);
    try {
      const data = await askAgent({ query: q, filters: buildFiltersPayload() });
      setMessages(prev => [...prev, { role: "assistant", ...data }]);
    } catch (e) {
      setMessages(prev => [...prev, { role: "error", content: e.message }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: "flex", height: "calc(100vh - 64px)" }}>
      <FilterPanel
        facets={facets}
        filters={filters}
        setFilters={setFilters}
        onSearch={() => {}}
        loading={loading}
      />

      <main style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
        {/* Messages */}
        <div style={{ flex: 1, overflowY: "auto", padding: "24px 40px", display: "flex", flexDirection: "column", gap: 20 }}>
          {messages.length === 0 && <WelcomeBanner />}

          {messages.map((msg, i) => (
            <MessageBubble key={i} msg={msg} />
          ))}

          {loading && (
            <div style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
              <AgentAvatar />
              <div style={{
                background: "var(--ey-surface)",
                border: "1px solid var(--ey-border)",
                padding: "14px 18px",
                borderRadius: "var(--radius-md)",
                display: "flex", gap: 6, alignItems: "center",
              }}>
                <span style={{ color: "var(--ey-yellow)", fontFamily: "var(--font-mono)", fontSize: 16 }}>
                  ···
                </span>
                <span style={{ color: "var(--ey-text-muted)", fontSize: 13 }}>Analyse en cours…</span>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input bar */}
        <div style={{
          padding: "16px 40px 24px",
          borderTop: "1px solid var(--ey-border)",
          background: "var(--ey-surface)",
        }}>
          <div style={{
            display: "flex",
            gap: 12,
            background: "var(--ey-dark)",
            border: "1px solid var(--ey-border)",
            borderRadius: "var(--radius-md)",
            padding: "12px 16px",
            alignItems: "flex-end",
          }}>
            <textarea
              value={query}
              onChange={e => setQuery(e.target.value)}
              onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); } }}
              placeholder="Posez une question sur les TdR… ex: Quels sont les profils les plus demandés dans le domaine de la santé en Afrique subsaharienne ?"
              rows={2}
              style={{
                flex: 1,
                background: "none",
                border: "none",
                outline: "none",
                color: "var(--ey-text-primary)",
                fontSize: 14,
                resize: "none",
                lineHeight: 1.6,
                caretColor: "var(--ey-yellow)",
              }}
            />
            <button
              onClick={handleSend}
              disabled={loading || !query.trim()}
              style={{
                background: loading || !query.trim() ? "var(--ey-border)" : "var(--ey-yellow)",
                color: "var(--ey-dark)",
                width: 40, height: 40,
                borderRadius: "var(--radius)",
                display: "flex", alignItems: "center", justifyContent: "center",
                flexShrink: 0,
                transition: "background 0.15s ease",
              }}
            >
              <Send size={16} />
            </button>
          </div>
          <div style={{ marginTop: 8, fontSize: 11, color: "var(--ey-text-muted)", textAlign: "center" }}>
            Entrée pour envoyer · Maj+Entrée pour saut de ligne
          </div>
        </div>
      </main>
    </div>
  );
}

function AgentAvatar() {
  return (
    <div style={{
      width: 36, height: 36, flexShrink: 0,
      background: "var(--ey-yellow)",
      borderRadius: "var(--radius)",
      display: "flex", alignItems: "center", justifyContent: "center",
    }}>
      <Bot size={18} style={{ color: "var(--ey-dark)" }} />
    </div>
  );
}

function MessageBubble({ msg }) {
  const [showTrace, setShowTrace] = useState(false);
  const [showSources, setShowSources] = useState(false);

  if (msg.role === "user") {
    return (
      <div style={{ display: "flex", gap: 12, alignItems: "flex-start", flexDirection: "row-reverse" }}>
        <div style={{
          width: 36, height: 36, flexShrink: 0,
          background: "var(--ey-mid)",
          borderRadius: "var(--radius)",
          display: "flex", alignItems: "center", justifyContent: "center",
        }}>
          <User size={16} style={{ color: "var(--ey-text-secondary)" }} />
        </div>
        <div style={{
          background: "var(--ey-charcoal)",
          border: "1px solid var(--ey-border)",
          padding: "12px 16px",
          borderRadius: "var(--radius-md)",
          maxWidth: 600,
          fontSize: 14,
          lineHeight: 1.6,
        }}>
          {msg.content}
        </div>
      </div>
    );
  }

  if (msg.role === "error") {
    return (
      <div style={{
        display: "flex", alignItems: "center", gap: 10,
        background: "rgba(255,107,107,0.1)",
        border: "1px solid rgba(255,107,107,0.3)",
        padding: "12px 16px",
        borderRadius: "var(--radius-md)",
        color: "var(--ey-red)",
        fontSize: 13,
      }}>
        <AlertCircle size={14} /> {msg.content}
      </div>
    );
  }

  // Assistant
  return (
    <div style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
      <AgentAvatar />
      <div style={{ flex: 1, maxWidth: 760 }}>
        {/* Answer */}
        <div style={{
          background: "var(--ey-surface)",
          border: "1px solid var(--ey-border)",
          borderLeft: "3px solid var(--ey-yellow)",
          padding: "16px 20px",
          borderRadius: "var(--radius-md)",
          fontSize: 14,
          lineHeight: 1.8,
          color: "var(--ey-text-primary)",
          whiteSpace: "pre-wrap",
          marginBottom: 10,
        }}>
          {msg.answer}
        </div>

        {/* Reasoning trace */}
        {msg.reasoning_trace?.length > 0 && (
          <div style={{ marginBottom: 8 }}>
            <button
              onClick={() => setShowTrace(!showTrace)}
              style={{
                background: "none",
                border: "1px solid var(--ey-border)",
                color: "var(--ey-text-muted)",
                fontSize: 11,
                padding: "4px 10px",
                borderRadius: 2,
                display: "inline-flex", alignItems: "center", gap: 4,
              }}
            >
              {showTrace ? <ChevronUp size={10} /> : <ChevronDown size={10} />}
              Trace de raisonnement ({msg.reasoning_trace.length} étapes)
            </button>
            {showTrace && (
              <div style={{
                marginTop: 6,
                background: "var(--ey-dark)",
                border: "1px solid var(--ey-border)",
                padding: "12px 16px",
                borderRadius: "var(--radius)",
                fontFamily: "var(--font-mono)",
                fontSize: 11,
                color: "var(--ey-text-muted)",
                lineHeight: 1.8,
              }}>
                {msg.reasoning_trace.map((step, i) => (
                  <div key={i} style={{ marginBottom: 4 }}>
                    <span style={{ color: "var(--ey-yellow)" }}>[{i + 1}]</span> {step}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Sources */}
        {msg.sources?.length > 0 && (
          <div>
            <button
              onClick={() => setShowSources(!showSources)}
              style={{
                background: "none",
                border: "1px solid var(--ey-border)",
                color: "var(--ey-text-muted)",
                fontSize: 11,
                padding: "4px 10px",
                borderRadius: 2,
                display: "inline-flex", alignItems: "center", gap: 4,
              }}
            >
              <BookOpen size={10} />
              {showSources ? "Masquer" : "Voir"} les sources ({msg.sources.length})
            </button>
            {showSources && (
              <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 6 }}>
                {msg.sources.map((src, i) => (
                  <SourceCard key={i} source={src} index={i + 1} />
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function SourceCard({ source, index }) {
  return (
    <div style={{
      background: "var(--ey-dark)",
      border: "1px solid var(--ey-border)",
      padding: "10px 14px",
      borderRadius: "var(--radius)",
      display: "flex", gap: 12, alignItems: "flex-start",
    }}>
      <span style={{
        background: "var(--ey-surface)",
        color: "var(--ey-text-muted)",
        fontSize: 10,
        fontFamily: "var(--font-mono)",
        padding: "2px 6px",
        borderRadius: 2,
        flexShrink: 0,
      }}>
        [{index}]
      </span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontWeight: 500, fontSize: 13, marginBottom: 4 }}>
          {source.intitule}
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <Tag variant="domaine">{source.domaine}</Tag>
          {(source.pays || []).slice(0, 2).map((p, i) => <Tag key={i} variant="pays">{p}</Tag>)}
          {(source.profils || []).slice(0, 2).map((p, i) => <Tag key={i} variant="profil">{p}</Tag>)}
        </div>
      </div>
      <ScoreBadge score={source.rerank_score ?? source.score} type={source.rerank_score != null ? "rerank" : "vector"} />
    </div>
  );
}

function WelcomeBanner() {
  return (
    <div style={{
      margin: "40px auto",
      maxWidth: 520,
      textAlign: "center",
      padding: "40px",
    }}>
      <div style={{
        width: 56, height: 56,
        background: "var(--ey-yellow)",
        borderRadius: "var(--radius-md)",
        display: "flex", alignItems: "center", justifyContent: "center",
        margin: "0 auto 20px",
      }}>
        <Bot size={28} style={{ color: "var(--ey-dark)" }} />
      </div>
      <div style={{ fontWeight: 700, fontSize: 20, marginBottom: 10 }}>
        Assistant TdR IA
      </div>
      <div style={{ color: "var(--ey-text-muted)", lineHeight: 1.8, marginBottom: 24 }}>
        Posez des questions en langage naturel sur les Termes de Référence. L'agent analysera la base documentaire et vous fournira une réponse synthétique avec les sources.
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {[
          "Quels profils sont les plus demandés dans le secteur santé ?",
          "Quelles compétences reviennent dans les TdR financés par la Banque mondiale ?",
          "Résume les TdR disponibles pour des missions en Tunisie.",
        ].map(q => (
          <div key={q} style={{
            background: "var(--ey-surface)",
            border: "1px solid var(--ey-border)",
            padding: "10px 16px",
            borderRadius: "var(--radius)",
            fontSize: 13,
            color: "var(--ey-text-secondary)",
            textAlign: "left",
            cursor: "pointer",
          }}>
            {q}
          </div>
        ))}
      </div>
    </div>
  );
}