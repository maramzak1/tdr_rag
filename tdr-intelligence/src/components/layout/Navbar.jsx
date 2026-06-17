import "./Navbar.css";

const TABS = [
  { id: "search", label: "Recherche" },
  { id: "documents", label: "Base TdR" },
  { id: "system", label: "Système" },
];

export default function Navbar({ activeTab, onTabChange, systemStatus }) {
  const dotClass = systemStatus?.status === "ok" ? "ok" : systemStatus ? "error" : "loading";

  return (
    <nav className="navbar">
      <div className="nav-logo">
        <div className="nav-logo-mark">EY</div>
        <div>
          <div className="nav-logo-text">TdR Intelligence</div>
          <div className="nav-logo-sub">Agentic RAG · Appels d'offres</div>
        </div>
      </div>

      <div style={{ display: "flex", gap: 4 }}>
        {TABS.map((t) => (
          <button
            key={t.id}
            className={`nav-tab ${activeTab === t.id ? "active" : ""}`}
            onClick={() => onTabChange(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="nav-right">
        <div className="nav-status">
          <span className={`status-dot ${dotClass}`} />
          {systemStatus?.indexed_documents
            ? `${systemStatus.indexed_documents} TdR`
            : "Connexion…"}
        </div>
      </div>
    </nav>
  );
}