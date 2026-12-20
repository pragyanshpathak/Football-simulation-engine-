import type { NewsItem } from "../services/types";

export function NewsList({ items }: { items: NewsItem[] }) {
  if (items.length === 0) {
    return <p style={{ color: "var(--muted)", margin: 0 }}>No news yet. Advance the season to generate club news.</p>;
  }
  return (
    <div>
      {items.map((n, i) => (
        <div key={i} className="stat-row" style={{ alignItems: "flex-start", gap: 12 }}>
          <span className="stat-label" style={{ minWidth: 86, flex: "none" }}>{n.date ?? ""}</span>
          <span style={{ fontSize: 13.5 }}>{n.text}</span>
        </div>
      ))}
    </div>
  );
}
