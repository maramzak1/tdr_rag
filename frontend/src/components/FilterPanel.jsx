import React from "react";

const DOMAINES = ["agriculture", "élevage", "santé", "gouvernance", "education", "infrastructure", "finance", "environnement"];
const BAILLEURS = ["DGD", "UE", "AFD", "BM", "USAID", "PNUD"];
const PAYS = ["Maroc", "Tunisie", "Algérie", "Sénégal", "Mali", "Burkina Faso", "Niger", "Tchad", "RDC", "Éthiopie", "Kenya"];
const REGIONS = ["Afrique de l'Ouest", "Afrique de l'Est", "Afrique centrale", "Afrique du Nord", "Sahel"];

export const EMPTY_FILTERS = {
  domaine: [], bailleur: [], pays: [], region: [],
  profils: [], competences: [],
  langue_document: "",
  date_debut: "", date_fin: "",
  min_score: 0,
};

function ChipGroup({ label, group, options, selected, onToggle, onClear }) {
  return (
    <div className="filter-block">
      <div className="filter-block-title">
        {label}
        <button className="filter-clear-link" onClick={() => onClear(group)}>Effacer</button>
      </div>
      <div className="chip-grid">
        {options.map(opt => (
          <div
            key={opt}
            className={`chip ${selected.includes(opt) ? "on" : ""}`}
            onClick={() => onToggle(group, opt)}
          >
            {opt.charAt(0).toUpperCase() + opt.slice(1)}
          </div>
        ))}
      </div>
    </div>
  );
}

export default function FilterPanel({ facets, filters, setFilters, onSearch, loading }) {
  const toggleChip = (group, value) => {
    setFilters(prev => {
      const cur = prev[group] || [];
      const next = cur.includes(value) ? cur.filter(v => v !== value) : [...cur, value];
      return { ...prev, [group]: next };
    });
  };

  const clearGroup = (group) => setFilters(prev => ({ ...prev, [group]: [] }));

  const update = (key, val) => setFilters(prev => ({ ...prev, [key]: val }));

  const resetAll = () => setFilters({ ...EMPTY_FILTERS });

  const domaineOptions = facets?.domaines?.length ? facets.domaines : DOMAINES;
  const bailleurOptions = facets?.bailleurs?.length ? facets.bailleurs : BAILLEURS;
  const paysOptions = facets?.pays?.length ? facets.pays : PAYS;
  const regionOptions = facets?.regions?.length ? facets.regions : REGIONS;
  const profilsOptions = facets?.profils || [];
  const competencesOptions = facets?.competences || [];

  return (
    <aside className="app-sidebar">
      <div className="sidebar-header">
        <span className="sidebar-header-title">Filtres</span>
        <button className="sidebar-reset" onClick={resetAll}>Tout effacer</button>
      </div>

      <ChipGroup
        label="Domaine" group="domaine" options={domaineOptions}
        selected={filters.domaine} onToggle={toggleChip} onClear={clearGroup}
      />

      <ChipGroup
        label="Bailleur de fonds" group="bailleur" options={bailleurOptions}
        selected={filters.bailleur} onToggle={toggleChip} onClear={clearGroup}
      />

      {profilsOptions.length > 0 && (
        <ChipGroup
          label="Profils requis" group="profils" options={profilsOptions}
          selected={filters.profils} onToggle={toggleChip} onClear={clearGroup}
        />
      )}

      {competencesOptions.length > 0 && (
        <ChipGroup
          label="Compétences" group="competences" options={competencesOptions}
          selected={filters.competences} onToggle={toggleChip} onClear={clearGroup}
        />
      )}

      {/* Pays */}
      <div className="filter-block">
        <div className="filter-block-title">Pays</div>
        <select
          className="filter-select"
          value={filters.pays?.[0] || ""}
          onChange={e => update("pays", e.target.value ? [e.target.value] : [])}
        >
          <option value="">Tous les pays</option>
          {paysOptions.map(p => <option key={p} value={p}>{p}</option>)}
        </select>
      </div>

      {/* Région */}
      <div className="filter-block">
        <div className="filter-block-title">Région</div>
        <select
          className="filter-select"
          value={filters.region?.[0] || ""}
          onChange={e => update("region", e.target.value ? [e.target.value] : [])}
        >
          <option value="">Toutes les régions</option>
          {regionOptions.map(r => <option key={r} value={r}>{r}</option>)}
        </select>
      </div>

      {/* Langue */}
      <div className="filter-block">
        <div className="filter-block-title">Langue du document</div>
        <select
          className="filter-select"
          value={filters.langue_document || ""}
          onChange={e => update("langue_document", e.target.value)}
        >
          <option value="">Toutes les langues</option>
          <option value="fr">Français</option>
          <option value="en">Anglais</option>
          <option value="ar">Arabe</option>
        </select>
      </div>

      {/* Dates */}
      <div className="filter-block">
        <div className="filter-block-title">
          Date limite de soumission
          <button className="filter-clear-link" onClick={() => setFilters(prev => ({ ...prev, date_debut: "", date_fin: "" }))}>Effacer</button>
        </div>
        <div className="filter-date-row">
          <div>
            <label>Du</label>
            <input
              type="date"
              value={filters.date_debut || ""}
              onChange={e => update("date_debut", e.target.value)}
            />
          </div>
          <div>
            <label>Au</label>
            <input
              type="date"
              value={filters.date_fin || ""}
              onChange={e => update("date_fin", e.target.value)}
            />
          </div>
        </div>
      </div>

      {/* Score */}
      <div className="filter-block">
        <div className="filter-block-title">Score minimum de pertinence</div>
        <div className="score-filter-row">
          <input
            type="range" min="0" max="100"
            value={filters.min_score || 0}
            onChange={e => update("min_score", Number(e.target.value))}
          />
          <span className="score-val">{filters.min_score || 0}%</span>
        </div>
      </div>

      <div className="sidebar-apply">
        <button className="btn-apply" onClick={onSearch} disabled={loading}>
          {loading ? "Recherche…" : "Appliquer & Relancer"}
        </button>
      </div>
    </aside>
  );
}