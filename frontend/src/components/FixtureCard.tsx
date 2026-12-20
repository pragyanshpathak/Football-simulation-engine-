import type { FixtureInfo } from "../services/types";

export function FixtureLine({ fixture, managedClub }: { fixture: FixtureInfo; managedClub?: string }) {
  const isHome = managedClub ? fixture.home === managedClub : null;
  const played = fixture.status === "played" && fixture.home_goals !== null;
  return (
    <div className="stat-row">
      <span className="stat-label" style={{ minWidth: 92 }}>{fixture.date ?? ""}</span>
      <span style={{ flex: 1, fontWeight: 600 }}>
        {fixture.home} <span style={{ color: "var(--faint)", fontWeight: 400 }}>vs</span> {fixture.away}
        {isHome !== null ? (
          <span style={{ color: "var(--faint)", fontSize: 11, marginLeft: 8 }}>{isHome ? "(H)" : "(A)"}</span>
        ) : null}
      </span>
      <span className="tnum" style={{ fontWeight: 800 }}>
        {played ? `${fixture.home_goals} - ${fixture.away_goals}` : fixture.competition ?? ""}
      </span>
    </div>
  );
}
