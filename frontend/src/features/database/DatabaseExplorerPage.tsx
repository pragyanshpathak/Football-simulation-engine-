import { useCallback, useEffect, useMemo, useState } from "react";
import { Database, Users } from "lucide-react";
import { useClubSelection, clubInitials } from "../../app/AppShell";
import { Card } from "../../components/Card";
import { DataTable } from "../../components/DataTable";
import { ErrorState } from "../../components/ErrorState";
import { LoadingState } from "../../components/LoadingState";
import { PageHeader } from "../../components/PageHeader";
import { PositionBadge, RatingBar } from "../../components/StatusBadge";
import { ApiError, getClubs, getLeagues, getSquad } from "../../services/api";
import type { ClubInfo, LeagueInfo, SquadResponse } from "../../services/types";

export function DatabaseExplorerPage() {
  const { league, club, setLeague, setClub } = useClubSelection();
  const [leagues, setLeagues] = useState<LeagueInfo[] | null>(null);
  const [clubs, setClubs] = useState<ClubInfo[] | null>(null);
  const [squad, setSquad] = useState<SquadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retryTick, setRetryTick] = useState(0);

  const retry = useCallback(() => {
    setError(null);
    setRetryTick((t) => t + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;
    getLeagues()
      .then((data) => {
        if (cancelled) return;
        setLeagues(data);
        if (!data.some((l) => l.name === league) && data.length > 0) {
          setLeague(data[0].name);
        }
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof ApiError ? e.message : "Failed to load leagues.");
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [retryTick]);

  useEffect(() => {
    if (!league) return;
    let cancelled = false;
    setClubs(null);
    getClubs(league)
      .then((data) => {
        if (cancelled) return;
        setClubs(data);
        if (data.length > 0 && !data.some((c) => c.name === club)) {
          setClub(data[0].name);
        }
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof ApiError ? e.message : "Failed to load clubs.");
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [league, retryTick]);

  useEffect(() => {
    if (!league || !club) return;
    let cancelled = false;
    setSquad(null);
    getSquad(club, league)
      .then((data) => {
        if (!cancelled) setSquad(data);
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof ApiError ? e.message : "Failed to load squad.");
      });
    return () => {
      cancelled = true;
    };
  }, [league, club, retryTick]);

  const topPlayers = useMemo(() => {
    if (!squad) return [];
    return [...squad.players].sort((a, b) => (b.rating ?? 0) - (a.rating ?? 0)).slice(0, 8);
  }, [squad]);

  const avgRating = useMemo(() => {
    if (!squad || squad.players.length === 0) return null;
    const vals = squad.players.map((p) => p.rating).filter((v): v is number => v !== null);
    return vals.length ? Math.round((vals.reduce((a, b) => a + b, 0) / vals.length) * 10) / 10 : null;
  }, [squad]);

  const totalPlayers = leagues ? leagues.reduce((sum, l) => sum + l.club_count, 0) : null;

  return (
    <>
      <PageHeader
        title="Database Explorer"
        subtitle="Browse the real FIFA-69 club and player database. This is reference data — it does not start a career."
      />

      <div className="controls-row">
        <label className="field">
          League
          <select
            className="select"
            value={league}
            onChange={(e) => setLeague(e.target.value)}
            disabled={!leagues}
          >
            {(leagues ?? []).map((l) => (
              <option key={l.name} value={l.name}>
                {l.name} ({l.club_count} clubs)
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Club
          <select
            className="select"
            value={club}
            onChange={(e) => setClub(e.target.value)}
            disabled={!clubs}
          >
            {(clubs ?? []).map((c) => (
              <option key={c.name} value={c.name}>
                {c.name} ({c.squad_size})
              </option>
            ))}
          </select>
        </label>
        <span className="phase-pill">
          <Database size={13} /> Live database
        </span>
      </div>

      {error ? (
        <Card>
          <ErrorState message={error} onRetry={retry} />
        </Card>
      ) : !squad ? (
        <Card>
          <LoadingState rows={6} />
        </Card>
      ) : (
        <div className="grid grid-dashboard">
          <Card className="span-4">
            <div className="club-head">
              <div className="crest-tile">{clubInitials(squad.club)}</div>
              <div>
                <h2>{squad.club}</h2>
                <div className="club-meta">{squad.league}</div>
              </div>
            </div>
            <div className="stat-row">
              <span className="stat-label">Squad size</span>
              <span className="stat-value tnum">{squad.players.length}</span>
            </div>
            <div className="stat-row">
              <span className="stat-label">Average rating</span>
              <span className="stat-value tnum">{avgRating ?? "--"}</span>
            </div>
            <div className="stat-row">
              <span className="stat-label">Top rated</span>
              <span className="stat-value tnum">{topPlayers[0] ? `${topPlayers[0].name} · ${topPlayers[0].rating ?? "--"}` : "--"}</span>
            </div>
          </Card>

          <Card className="span-4">
            <h2><Users size={16} style={{ verticalAlign: "-3px", marginRight: 7 }} /> Database</h2>
            <p className="card-sub">The real FIFA-69 club and player records behind this screen.</p>
            <div className="stat-row">
              <span className="stat-label">Leagues</span>
              <span className="stat-value tnum">{leagues ? leagues.length : "--"}</span>
            </div>
            <div className="stat-row">
              <span className="stat-label">Clubs</span>
              <span className="stat-value tnum">{totalPlayers ?? "--"}</span>
            </div>
            <div className="stat-row">
              <span className="stat-label">Players in league</span>
              <span className="stat-value tnum">
                {clubs ? clubs.reduce((sum, c) => sum + c.squad_size, 0) : "--"}
              </span>
            </div>
          </Card>

          <Card className="span-4">
            <h2>Coming next for this club</h2>
            <p className="card-sub">
              Fixtures, league position, finances and inbox will appear here once career
              state is wired into the dashboard in Phase 2.
            </p>
            <div className="stat-row">
              <span className="stat-label">Selected league</span>
              <span className="stat-value" style={{ fontSize: 14 }}>{league}</span>
            </div>
            <div className="stat-row">
              <span className="stat-label">Selected club</span>
              <span className="stat-value" style={{ fontSize: 14 }}>{club}</span>
            </div>
          </Card>

          <Card className="span-12">
            <h2>Top rated players</h2>
            <p className="card-sub">Highest-rated members of the {squad.club} squad, straight from the database.</p>
            <DataTable head={["Player", "Position", "Rating", "Potential", "Age"]}>
              {topPlayers.map((p) => (
                <tr key={p.name}>
                  <td style={{ fontWeight: 600 }}>{p.name}</td>
                  <td><PositionBadge position={p.position} /></td>
                  <td><RatingBar value={p.rating} /></td>
                  <td className="tnum">{p.potential ?? "--"}</td>
                  <td className="tnum">{p.age ?? "--"}</td>
                </tr>
              ))}
            </DataTable>
          </Card>
        </div>
      )}
    </>
  );
}
