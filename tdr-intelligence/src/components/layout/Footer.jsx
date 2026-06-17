export default function Footer() {
  return (
    <div style={{
      borderTop: "1px solid var(--border)", padding: "20px 32px",
      display: "flex", justifyContent: "space-between", alignItems: "center",
      fontSize: 12, color: "var(--muted)",
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <div style={{ width: 20, height: 20, background: "var(--yellow)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 9, fontWeight: 900, color: "#000" }}>EY</div>
        <span>TdR Intelligence · Agentic RAG</span>
      </div>
      <div style={{ fontFamily: "monospace" }}>Qwen3:4b · all-MiniLM-L6-v2 · ChromaDB</div>
    </div>
  );
}