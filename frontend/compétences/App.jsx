import React, { useState } from "react";
import "./index.css";
import Header from "./components/Header";
import SearchPage from "./pages/SearchPage";
import AskPage from "./pages/AskPage";

export default function App() {
  const [activeTab, setActiveTab] = useState("search");

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      <Header activeTab={activeTab} setActiveTab={setActiveTab} />
      {activeTab === "search" ? <SearchPage /> : <AskPage />}
    </div>
  );
}