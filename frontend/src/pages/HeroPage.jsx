import React, { useEffect, useRef } from "react";
import { Search } from "lucide-react";

const TICKER_TEXTS = [
  "TdR · Évaluation Élevage · DGD · Burkina Faso",
  "Profil: Expert Agronome Senior · 10 ans exp.",
  "Budget: 450,000 EUR · AFD · Sénégal",
  "Compétences: Développement rural · Zootechnie",
  "Mission: Gouvernance · Commission Européenne",
  "TdR · Santé · USAID · Mali · 6 mois",
  "Évaluateur Senior · Audit financier · PNUD",
  "Chef de mission · Infrastructure · Banque Mondiale",
  "Expert SIG · Pastoralisme · Niger · Tchad",
  "TdR · Éducation · UNESCO · Afrique de l'Ouest",
  "Consultant Environnement · AFD · RDC",
  "Évaluation finale · Impact terrain · DGD",
];
const COLS = [0.04, 0.18, 0.34, 0.52, 0.68, 0.84];

const HINTS = [
  "Profils consultant santé Afrique de l'Ouest",
  "Expert évaluation agriculture DGD",
  "Mission gouvernance Commission européenne Sahel",
  "Auditeur financier marchés publics",
  "Consultant développement rural Banque Mondiale",
];

const PIPELINE = [
  "PyMuPDF + OCR Tesseract",
  "Section Parser multilingue",
  "Embeddings MiniLM-L12",
  "Qdrant Vector DB",
  "LangGraph Agent",
  "DeepSeek R1 · Génération",
];

export default function HeroPage({ onSearch }) {
  const bgRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    const bg = bgRef.current;
    if (!bg || bg.childElementCount > 0) return;
    const W = window.innerWidth, H = window.innerHeight;

    for (let y = 0; y < H + 60; y += 60) {
      const el = document.createElement("div");
      el.className = "hero-bg-line h";
      el.style.top = y + "px";
      bg.appendChild(el);
    }
    for (let x = 0; x < W + 80; x += 80) {
      const el = document.createElement("div");
      el.className = "hero-bg-line v";
      el.style.left = x + "px";
      bg.appendChild(el);
    }

    const xs = [0.1, 0.2, 0.35, 0.5, 0.65, 0.8, 0.92];
    const ys = [0.2, 0.35, 0.55, 0.7, 0.85];
    xs.forEach(xr => ys.forEach(yr => {
      const el = document.createElement("div");
      el.className = "hero-particle";
      el.style.left = (xr * W) + "px";
      el.style.top = (yr * H) + "px";
      el.style.animationDelay = (Math.random() * 3) + "s";
      el.style.animationDuration = (3 + Math.random() * 2) + "s";
      bg.appendChild(el);
    }));

    TICKER_TEXTS.forEach((t, i) => {
      const el = document.createElement("div");
      el.className = "ticker-item";
      el.textContent = t;
      el.style.left = (COLS[i % COLS.length] * 100) + "%";
      el.style.animationDelay = (i * 2.2) + "s";
      el.style.animationDuration = (22 + Math.random() * 10) + "s";
      bg.appendChild(el);
    });
  }, []);

  const handleSearch = () => {
    const q = inputRef.current.value.trim();
    if (!q) { inputRef.current.focus(); return; }
    onSearch(q);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter") handleSearch();
  };

  const setQ = (q) => {
    inputRef.current.value = q;
    inputRef.current.focus();
  };

  return (
    <div className="view-hero">
      <div className="hero-bg" ref={bgRef} />

      <nav className="hero-nav">
        <div className="logo">
          <div className="logo-mark">EY</div>
          <div className="logo-sep" />
          <div className="logo-text">TdR Intelligence</div>
        </div>
        <div className="nav-right">
          <span className="nav-link">Documentation</span>
          <span className="nav-link">Pipeline</span>
          <button className="nav-cta" onClick={handleSearch}>Démarrer la recherche</button>
        </div>
      </nav>

      <div className="hero-body">
        <div className="hero-label">
          <div className="hero-label-dot" />
          Système RAG Agentique · Marchés Publics · Afrique
        </div>

        <h1 className="hero-h1">
          Intelligence<br /><em>Termes de Référence</em>
        </h1>

        <p className="hero-sub">
          Interrogez 100+ TdR indexés par domaine, bailleur et région.
          Profils requis, compétences, missions similaires — réponse en quelques secondes.
        </p>

        <div className="hero-search">
          <div className="search-wrap">
            <input
              ref={inputRef}
              className="search-input-main"
              placeholder="Quels profils pour une mission évaluation élevage DGD ?"
              autoComplete="off"
              spellCheck="false"
              onKeyDown={handleKeyDown}
            />
            <button className="search-btn-main" onClick={handleSearch}>
              <Search size={15} />
              Rechercher
            </button>
          </div>
          <div className="search-hints">
            {HINTS.map(h => (
              <span key={h} className="hint-pill" onClick={() => setQ(h)}>
                {h.length > 28 ? h.slice(0, 28).trim() : h}
              </span>
            ))}
          </div>
        </div>

        <div className="hero-stats">
          <div className="hero-stat"><div className="stat-n">100+</div><div className="stat-l">TdR indexés</div></div>
          <div className="hero-stat"><div className="stat-n">6</div><div className="stat-l">Domaines</div></div>
          <div className="hero-stat"><div className="stat-n">384D</div><div className="stat-l">Vecteurs</div></div>
          <div className="hero-stat"><div className="stat-n">R1·7B</div><div className="stat-l">DeepSeek local</div></div>
        </div>
      </div>

      <div className="pipeline-strip">
        {PIPELINE.map((p, i) => (
          <div className="pipe-step" key={p}>
            <span className="pipe-num">{String(i + 1).padStart(2, "0")}</span>
            <span className="pipe-label">{p}</span>
            {i < PIPELINE.length - 1 && <span className="pipe-arrow">→</span>}
          </div>
        ))}
      </div>
    </div>
  );
}