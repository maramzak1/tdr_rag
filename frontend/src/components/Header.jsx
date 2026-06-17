import React from "react";

export default function Header({ activeTab, setActiveTab }) {
  return (
    <header
      style={{
        background: "var(--ey-charcoal)",
        borderBottom: "2px solid var(--ey-yellow)",
        position: "sticky",
        top: 0,
        zIndex: 100,
      }}
    >
      <div
        style={{
          maxWidth: 1400,
          margin: "0 auto",
          padding: "0 32px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          height: 64,
        }}
      >
        {/* Logo */}
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <div
            style={{
              background: "var(--ey-yellow)",
              color: "var(--ey-dark)",
              fontWeight: 700,
              fontSize: 20,
              letterSpacing: "-0.5px",
              padding: "4px 10px",
              fontFamily: "var(--font-mono)",
            }}
          >
            EY
          </div>

          <div>
            <div
              style={{
                fontWeight: 600,
                fontSize: 15,
                letterSpacing: "0.02em",
              }}
            >
              TdR Intelligence
            </div>

            <div
              style={{
                fontSize: 11,
                color: "var(--ey-text-muted)",
                letterSpacing: "0.08em",
                textTransform: "uppercase",
              }}
            >
              Agentic RAG Platform
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav style={{ display: "flex", gap: 4 }}>
          {[
            { id: "search", label: "Recherche" },
            { id: "ask", label: "Assistant IA" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              style={{
                padding: "8px 20px",
                background:
                  activeTab === tab.id
                    ? "var(--ey-yellow)"
                    : "transparent",
                color:
                  activeTab === tab.id
                    ? "var(--ey-dark)"
                    : "var(--ey-text-secondary)",
                fontWeight: activeTab === tab.id ? 600 : 400,
                fontSize: 13,
                letterSpacing: "0.04em",
                textTransform: "uppercase",
                borderBottom:
                  activeTab === tab.id
                    ? "none"
                    : "2px solid transparent",
                transition: "all 0.15s ease",
                cursor: "pointer",
                border: "none",
              }}
              onMouseEnter={(e) => {
                if (activeTab !== tab.id) {
                  e.target.style.color = "var(--ey-text-primary)";
                }
              }}
              onMouseLeave={(e) => {
                if (activeTab !== tab.id) {
                  e.target.style.color = "var(--ey-text-secondary)";
                }
              }}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </div>
    </header>
  );
}