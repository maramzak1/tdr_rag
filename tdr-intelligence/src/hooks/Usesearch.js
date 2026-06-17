import { useState, useCallback } from "react";
import { api } from "../api/client";
import { MOCK_RESULTS } from "../api/mockData";

const LOADING_STEPS = [
  "Analyse de l'intention…",
  "Expansion de la requête…",
  "Recherche vectorielle…",
  "Reranking des résultats…",
  "Génération de la réponse…",
];

export function useSearch() {
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [loadingStep, setLoadingStep] = useState("");

  const search = useCallback(async (query, filters = {}) => {
    if (!query.trim()) return;
    setLoading(true);
    setResults(null);
    setLoadingStep(LOADING_STEPS[0]);

    let si = 0;
    const interval = setInterval(() => {
      setLoadingStep(LOADING_STEPS[++si % LOADING_STEPS.length]);
    }, 800);

    try {
      const body = {
        query,
        top_k: 10,
        expand_query: filters.expand_query ?? true,
        include_similar: true,
        filters: {
          domaine: filters.domaine || undefined,
          bailleur: filters.bailleur || undefined,
          pays: filters.pays ? [filters.pays] : undefined,
          type_mission: filters.type_mission || undefined,
        },
      };
      const data = await api.search(body);
      setResults(data);
    } catch {
      await new Promise((r) => setTimeout(r, 2200));
      setResults(MOCK_RESULTS);
    } finally {
      clearInterval(interval);
      setLoading(false);
      setLoadingStep("");
    }
  }, []);

  return { loading, results, loadingStep, search };
}