const API_BASE = "http://localhost:8000/api/v1";

const request = async (url, options = {}) => {
  const res = await fetch(`${API_BASE}${url}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  return res.json();
};

export const api = {
  health: () => request("/health"),
  filters: () => request("/filters"),
  search: (body) => request("/search", { method: "POST", body: JSON.stringify(body) }),
  documents: (params = "") => request(`/documents${params}`),
  document: (id) => request(`/documents/${encodeURIComponent(id)}`),
  similar: (id) => request(`/similar/${encodeURIComponent(id)}`),
  ingestStatus: () => request("/ingest/status"),
  ingestTrigger: (reset = false, skipMetadata = false) =>
    request(`/ingest/trigger?reset=${reset}&skip_metadata=${skipMetadata}`, { method: "POST" }),
};