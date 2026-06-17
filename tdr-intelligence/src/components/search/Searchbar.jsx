import { useRef } from "react";
import "./SearchBar.css";

const HINTS = [
  "expert évaluation agriculture Maroc",
  "consultant santé publique Sahel",
  "ingénieur eau assainissement Afrique subsaharienne",
  "expert genre développement communautaire",
  "auditeur financier ONG développement",
];

export default function SearchBar({ query, setQuery, onSearch, loading }) {
  const textareaRef = useRef(null);

  const handleKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      onSearch(query);
    }
  };

  const handleChange = (e) => {
    setQuery(e.target.value);
    e.target.style.height = "auto";
    e.target.style.height = Math.min(e.target.scrollHeight, 120) + "px";
  };

  return (
    <div className="search-outer">
      <div className="search-inner">
        <svg className="search-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" />
        </svg>
        <textarea
          ref={textareaRef}
          className="search-textarea"
          placeholder="Décrivez la mission ou le profil recherché… (Ex: expert évaluation agriculture Maroc AFD)"
          value={query}
          onChange={handleChange}
          onKeyDown={handleKey}
          rows={1}
        />
        <button
          className="search-btn"
          onClick={() => onSearch(query)}
          disabled={loading || !query.trim()}
        >
          {loading ? (
            <span className="search-btn-spinner" />
          ) : (
            <>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                <path d="M5 12h14M12 5l7 7-7 7" />
              </svg>
              Rechercher
            </>
          )}
        </button>
      </div>
      <div className="search-hints">
        <span className="search-hints-label">Suggestions ·</span>
        {HINTS.map((h) => (
          <button key={h} className="search-hint" onClick={() => { setQuery(h); setTimeout(() => onSearch(h), 50); }}>
            {h}
          </button>
        ))}
      </div>
    </div>
  );
}