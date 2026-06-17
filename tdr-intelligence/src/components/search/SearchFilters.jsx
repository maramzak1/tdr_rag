import { flagEmoji } from "../../utils/helpers";
import "./SearchFilters.css";

const MISSION_TYPES = ["Évaluation", "Audit", "Étude", "Assistance technique", "Formation", "Conseil"];

export default function SearchFilters({ filters, setFilters, filterOptions, show }) {
  if (!show) return null;

  const update = (key, value) => setFilters((f) => ({ ...f, [key]: value }));
  const reset = () => setFilters({ domaine: "", bailleur: "", pays: "", type_mission: "", expand_query: true });

  const domaines = filterOptions?.domaines || ["Agriculture", "Santé", "Education", "Gouvernance", "Environnement"];
  const bailleurs = filterOptions?.bailleurs || ["Union Européenne", "AFD", "Banque Mondiale", "PNUD", "UNICEF"];
  const pays = filterOptions?.pays || ["Maroc", "Tunisie", "Sénégal", "Mali", "Cameroun"];

  return (
    <div className="filters-bar fade-in">
      <select className="filter-select" value={filters.domaine} onChange={(e) => update("domaine", e.target.value)}>
        <option value="">Tous les domaines</option>
        {domaines.map((d) => <option key={d} value={d}>{d}</option>)}
      </select>
      <select className="filter-select" value={filters.bailleur} onChange={(e) => update("bailleur", e.target.value)}>
        <option value="">Tous les bailleurs</option>
        {bailleurs.map((b) => <option key={b} value={b}>{b}</option>)}
      </select>
      <select className="filter-select" value={filters.pays} onChange={(e) => update("pays", e.target.value)}>
        <option value="">Tous les pays</option>
        {pays.map((p) => <option key={p} value={p}>{flagEmoji(p)} {p}</option>)}
      </select>
      <select className="filter-select" value={filters.type_mission} onChange={(e) => update("type_mission", e.target.value)}>
        <option value="">Tous les types</option>
        {MISSION_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
      </select>
      <button className="filter-clear" onClick={reset}>Réinitialiser</button>
    </div>
  );
}