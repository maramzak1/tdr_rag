const API_BASE = process.env.REACT_APP_API_URL || "/api";

export async function fetchFacets() {
  const res = await fetch(`${API_BASE}/facets`);
  if (!res.ok) throw new Error("Facets fetch failed");
  return res.json();
}

export async function searchTdR({ query, filters, top_k = 10 }) {
  const res = await fetch(`${API_BASE}/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, filters, top_k }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status} — ${res.statusText}`);
  return res.json();
}

export async function askAgent({ query, filters }) {
  const res = await fetch(`${API_BASE}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, filters }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status} — ${res.statusText}`);
  return res.json();
}

export async function fetchSimilar(documentId) {
  const res = await fetch(`${API_BASE}/similar/${documentId}`);
  if (!res.ok) throw new Error("Similar fetch failed");
  return res.json();
}