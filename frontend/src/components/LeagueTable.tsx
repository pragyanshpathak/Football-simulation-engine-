import type { StandingRow } from "../services/types";
import { DataTable } from "./DataTable";

export function LeagueTable({ standings, managedClub }: { standings: StandingRow[]; managedClub: string }) {
  return (
    <DataTable head={["#", "Club", "P", "W", "D", "L", "GF", "GA", "GD", "Pts", "Form"]}>
      {standings.map((r) => (
        <tr key={r.club} style={r.club === managedClub ? { background: "rgba(47,208,108,0.10)", fontWeight: 700 } : undefined}>
          <td className="tnum">{r.pos}</td>
          <td>{r.club}</td>
          <td className="tnum">{r.played}</td>
          <td className="tnum">{r.won}</td>
          <td className="tnum">{r.drawn}</td>
          <td className="tnum">{r.lost}</td>
          <td className="tnum">{r.gf}</td>
          <td className="tnum">{r.ga}</td>
          <td className="tnum">{r.gd > 0 ? `+${r.gd}` : r.gd}</td>
          <td className="tnum" style={{ fontWeight: 800 }}>{r.points}</td>
          <td style={{ letterSpacing: 1, fontSize: 11 }}>{(r.form ?? []).join("")}</td>
        </tr>
      ))}
    </DataTable>
  );
}
