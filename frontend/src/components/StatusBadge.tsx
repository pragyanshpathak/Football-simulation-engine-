export function positionGroup(position: string): "GK" | "DEF" | "MID" | "FWD" {
  const p = position.toUpperCase();
  if (p === "GK") return "GK";
  if (["CB", "LB", "RB", "LWB", "RWB", "WB"].includes(p)) return "DEF";
  if (["ST", "CF", "LW", "RW", "SS"].includes(p)) return "FWD";
  return "MID";
}

export function PositionBadge({ position }: { position: string }) {
  return <span className={`badge badge-${positionGroup(position)}`}>{position}</span>;
}

export function RatingBar({ value }: { value: number | null }) {
  if (value === null) return <span style={{ color: "var(--faint)" }}>--</span>;
  return (
    <span className="rating-bar tnum">
      <span className="rating-track">
        <span className="rating-fill" style={{ width: `${Math.min(100, value)}%`, display: "block" }} />
      </span>
      {value}
    </span>
  );
}
