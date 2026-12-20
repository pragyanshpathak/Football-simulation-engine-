import { useCallback, useEffect, useState } from "react";
import { FastForward, Play, Sparkles } from "lucide-react";
import { useCareer, clubInitials } from "../../app/AppShell";
import { Card } from "../../components/Card";
import { ErrorState } from "../../components/ErrorState";
import { FixtureLine } from "../../components/FixtureCard";
import { LeagueTable } from "../../components/LeagueTable";
import { LoadingState } from "../../components/LoadingState";
import { NewsList } from "../../components/NewsList";
import { PageHeader } from "../../components/PageHeader";
import { applyCareerEvent, getCareerDashboard } from "../../services/api";
import type { CareerDashboard } from "../../services/types";

export function CareerDashboardPage() {
  const career = useCareer();
  const [dash, setDash] = useState<CareerDashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retryTick, setRetryTick] = useState(0);
  const [eventMsg, setEventMsg] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    getCareerDashboard()
      .then(setDash)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Failed to load dashboard."));
  }, []);

  useEffect(() => {
    load();
  }, [load, career.dashboardTick, career.status?.current_date, retryTick]);

  const onEventChoice = async (idx: number) => {
    try {
      const res = await applyCareerEvent(idx);
      setEventMsg(res.outcome);
      await career.refreshStatus();
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Event choice failed.");
    }
  };

  if (error && !dash) {
    return (
      <>
        <PageHeader title="Club Dashboard" />
        <Card>
          <ErrorState message={error} onRetry={() => setRetryTick((t) => t + 1)} />
        </Card>
      </>
    );
  }
  if (!dash) {
    return (
      <>
        <PageHeader title="Club Dashboard" />
        <Card>
          <LoadingState rows={6} />
        </Card>
      </>
    );
  }

  const ready = dash.match_ready;

  return (
    <>
      <PageHeader
        title={`${dash.club} — Career`}
        subtitle={`${dash.season_label ?? ""} · ${dash.current_date} · League position ${dash.league_position ?? "—"}`}
      />

      {dash.pending_event ? (
        <Card style={{ borderColor: "#7c5a1e", marginBottom: 16 }}>
          <span className="phase-pill" style={{ background: "rgba(245,181,68,0.14)", color: "var(--amber)", borderColor: "rgba(245,181,68,0.4)" }}>
            <Sparkles size={13} /> Club event
          </span>
          <h2 style={{ marginTop: 10 }}>{dash.pending_event.title}</h2>
          <p style={{ color: "var(--muted)", margin: "4px 0 14px" }}>{dash.pending_event.text}</p>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            {dash.pending_event.options.map((label, i) => (
              <button key={label} type="button" className="btn btn-primary" onClick={() => void onEventChoice(i)}>
                {label}
              </button>
            ))}
          </div>
          {dash.pending_events_count > 1 ? (
            <p style={{ color: "var(--faint)", fontSize: 12, marginTop: 8 }}>
              +{dash.pending_events_count - 1} more event(s) queued
            </p>
          ) : null}
        </Card>
      ) : null}

      {eventMsg ? (
        <Card style={{ marginBottom: 16, padding: "10px 18px" }}>
          <span style={{ color: "var(--accent)", fontWeight: 600 }}>{eventMsg}</span>
        </Card>
      ) : null}

      {ready ? (
        <Card style={{ borderColor: "#7c5a1e", marginBottom: 16 }}>
          <span className="phase-pill" style={{ background: "rgba(245,181,68,0.14)", color: "var(--amber)", borderColor: "rgba(245,181,68,0.4)" }}>
            Match Ready
          </span>
          <h2 style={{ marginTop: 10 }}>
            {ready.home} vs {ready.away}
          </h2>
          <p style={{ color: "var(--muted)", margin: "4px 0 12px" }}>
            {ready.competition} · {ready.date}. The live graphical match presentation arrives in
            Phase 5 — this fixture is preserved and Continue will not advance past it.
          </p>
          <FixtureLine fixture={ready} managedClub={dash.club} />
        </Card>
      ) : null}

      <div className="grid grid-dashboard">
        <Card className="span-4">
          <div className="club-head">
            <div className="crest-tile">{clubInitials(dash.club)}</div>
            <div>
              <h2>{dash.club}</h2>
              <div className="club-meta">{dash.league}</div>
            </div>
          </div>
          <div className="stat-row"><span className="stat-label">Manager</span><span className="stat-value" style={{ fontSize: 14 }}>{dash.manager_name ?? "—"}</span></div>
          <div className="stat-row"><span className="stat-label">Season</span><span className="stat-value tnum">{dash.season_label ?? "--"}</span></div>
          <div className="stat-row"><span className="stat-label">Date</span><span className="stat-value tnum">{dash.current_date}</span></div>
          <div className="stat-row"><span className="stat-label">League position</span><span className="stat-value tnum">{dash.league_position ?? "--"}</span></div>
        </Card>

        <Card className="span-4">
          <h2>{ready ? "Matchday" : "Next Fixture"}</h2>
          {dash.next_fixture ? (
            <>
              <FixtureLine fixture={dash.next_fixture} managedClub={dash.club} />
              <p className="card-sub" style={{ marginTop: 8 }}>
                {dash.next_fixture.competition} · {dash.next_fixture.date}
              </p>
            </>
          ) : (
            <p className="card-sub">No upcoming fixture found in the current season.</p>
          )}
          <div style={{ display: "flex", gap: 10, marginTop: 10, flexWrap: "wrap" }}>
            <button type="button" className="btn btn-primary" onClick={() => void career.advance({ days: 1 })} disabled={career.busy}>
              <Play size={14} /> Continue
            </button>
            <button type="button" className="btn" onClick={() => void career.advance({ to_next_match: true })} disabled={career.busy}>
              <FastForward size={14} /> Next Match
            </button>
          </div>
        </Card>

        <Card className="span-4">
          <h2>Club Finances</h2>
          <div className="stat-row"><span className="stat-label">Transfer budget</span><span className="stat-value tnum">${dash.budget.toFixed(2) ?? "--"}M</span></div>
          <div className="stat-row"><span className="stat-label">Wage bill</span><span className="stat-value tnum">{dash.wage_bill_m !== null ? `$${dash.wage_bill_m.toFixed(2)}M` : "--"}</span></div>
          <div className="stat-row"><span className="stat-label">Save state</span><span className="stat-value" style={{ fontSize: 13 }}>{dash.dirty ? "Unsaved changes ●" : "Saved"}</span></div>
          <div className="stat-row"><span className="stat-label">Save file</span><span className="stat-value" style={{ fontSize: 13 }}>{dash.save_name ?? "— (not saved yet)"}</span></div>
        </Card>

        <Card className="span-8">
          <h2>League Table</h2>
          <p className="card-sub">{dash.league} · {dash.season_label ?? ""}</p>
          <LeagueTable standings={dash.standings} managedClub={dash.club} />
        </Card>

        <Card className="span-4">
          <h2>Recent Results</h2>
          {dash.recent_results.length === 0 ? (
            <p className="card-sub">No matches played yet this season.</p>
          ) : (
            dash.recent_results.map((f, i) => <FixtureLine key={`${f.date}-${i}`} fixture={f} managedClub={dash.club} />)
          )}
          <h2 style={{ marginTop: 18 }}>Squad Overview</h2>
          <div className="stat-row"><span className="stat-label">Squad size</span><span className="stat-value tnum">{dash.squad.size}</span></div>
          <div className="stat-row"><span className="stat-label">Available</span><span className="stat-value tnum">{dash.squad.available}</span></div>
          <div className="stat-row"><span className="stat-label">Average rating</span><span className="stat-value tnum">{dash.squad.average_rating ?? "--"}</span></div>
          {dash.squad.injured.length > 0 ? (
            <>
              <h2 style={{ marginTop: 14 }}>Injured</h2>
              {dash.squad.injured.map((p) => (
                <div key={p.name} className="stat-row">
                  <span style={{ fontSize: 13.5 }}>{p.name} <span style={{ color: "var(--faint)" }}>({p.position})</span></span>
                  <span className="tnum" style={{ color: "var(--amber)", fontWeight: 700 }}>{p.days_remaining}d out</span>
                </div>
              ))}
            </>
          ) : null}
        </Card>

        <Card className="span-12">
          <h2>Inbox &amp; News</h2>
          <p className="card-sub">Events generated by your career as days advance.</p>
          <NewsList items={dash.news} />
        </Card>
      </div>
    </>
  );
}
