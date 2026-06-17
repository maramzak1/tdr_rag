import { useState, useEffect } from "react";
import { api } from "../api/client";

export function useSystem() {
  const [systemStatus, setSystemStatus] = useState(null);
  const [filterOptions, setFilterOptions] = useState(null);

  useEffect(() => {
    api.health().then(setSystemStatus).catch(() => {
      setSystemStatus({ status: "degraded", services: {}, indexed_chunks: 0, indexed_documents: 0 });
    });
    api.filters().then(setFilterOptions).catch(() => {});
  }, []);

  return { systemStatus, filterOptions };
}