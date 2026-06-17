import React, { useState } from "react";
import HeroPage from "./pages/HeroPage";
import SearchPage from "./pages/SearchPage";

export default function App() {
  const [view, setView] = useState("hero");
  const [initialQuery, setInitialQuery] = useState("");
  const [searchKey, setSearchKey] = useState(0);

  const handleSearch = (q) => {
    setInitialQuery(q);
    setSearchKey(k => k + 1);
    setView("app");
  };

  const goHome = () => setView("hero");

  if (view === "hero") {
    return <HeroPage onSearch={handleSearch} />;
  }

  return <SearchPage key={searchKey} initialQuery={initialQuery} onGoHome={goHome} />;
}