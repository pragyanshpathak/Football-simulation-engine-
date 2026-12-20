import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Database, FolderOpen, Play, Sparkles } from "lucide-react";
import { useCareer } from "../../app/AppShell";
import { Card } from "../../components/Card";
import { DataTable } from "../../components/DataTable";
import { ErrorState } from "../../components/ErrorState";
import { LoadingState } from "../../components/LoadingState";
import { PageHeader } from "../../components/PageHeader";
import { getCareerSaves, loadCareer } from "../../services/api";
import type { SaveEntry } from "../../services/types";

export function EntryView() {
  const career = useCareer();
  const [saves, setSaves] = useState<SaveEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retryTick, setRetryTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    getCareerSaves()
      .then((data) => {
        if (!cancelled) setSaves(data);
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load saves.");
      });
    return () => {
      cancelled = true;
    };
  }, [retryTick]);

  const latest = saves
    ? [...saves].filter((s) => s.club !== "Corrupted").sort((a, b) => b.timestamp.localeCompare(a.timestamp))[0]
    : undefined;

  const doLoad = async (filename: string) => {
    setError(null);
    try {
      await loadCareer(filename);
      await career.refreshStatus();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Load failed.");
    }
  };

  return (
    <>
      <PageHeader
        title="Welcome to FIFA-69"
        subtitle="Continue a managerial career, start a new one, or explore the database."
      />

      {error ? (
        <Card style={{ marginBottom: 16 }}>
          <ErrorState message={error} onRetry={() => setRetryTick((t) => t + 1)} />
        </Card>
      ) : null}

      <div className="grid grid-dashboard">
        <Card className="span-4">
          <h2><Play size={16} style={{ verticalAlign: "-3px", marginRight: 7 }} /> Continue Career</h2>
          <p className="card-sub">Jump straight back into your most recent save.</p>
          {saves === null ? (
            <LoadingState rows={2} />
          ) : latest ? (
            <>
              <div className="stat-row"><span className="stat-label">Club</span><span className="stat-value" style={{ fontSize: 14 }}>{latest.club}</span></div>
              <div className="stat-row"><span className="stat-label">League</span><span className="stat-value" style={{ fontSize: 14 }}>{latest.league}</span></div>
              <div className="stat-row"><span className="stat-label">Saved</span><span className="stat-value tnum" style={{ fontSize: 13 }}>{latest.timestamp}</span></div>
              <button type="button" className="btn btn-primary" style={{ marginTop: 12 }} onClick={() => void doLoad(latest.filename)}>
                Continue — {latest.club}
              </button>
            </>
          ) : (
            <p className="card-sub">No career saves found yet. Create a new career to get started.</p>
          )}
        </Card>

        <Card className="span-4">
          <h2><Sparkles size={16} style={{ verticalAlign: "-3px", marginRight: 7 }} /> New Career</h2>
          <p className="card-sub">
            Take charge of a real club from the FIFA-69 database — 49 leagues and 670 clubs,
            with real budgets, fixtures and transfers.
          </p>
          <Link to="/new-career" className="btn btn-primary">
            Start a New Career
          </Link>
        </Card>

        <Card className="span-4">
          <h2><Database size={16} style={{ verticalAlign: "-3px", marginRight: 7 }} /> Database Explorer</h2>
          <p className="card-sub">
            Browse leagues, clubs and squads without starting a career. Reference data only —
            selecting a club here does not create a career.
          </p>
          <Link to="/database" className="btn">
            Explore Database
          </Link>
        </Card>

        <Card className="span-12">
          <h2><FolderOpen size={16} style={{ verticalAlign: "-3px", marginRight: 7 }} /> Load Career</h2>
          {saves === null ? (
            <LoadingState rows={3} />
          ) : saves.length === 0 ? (
            <p className="card-sub">No saved careers found in your save folder yet.</p>
          ) : (
            <DataTable head={["File", "Club", "League", "Saved", "Note", ""]}>
              {saves.map((s) => (
                <tr key={s.filename}>
                  <td className="tnum" style={{ color: "var(--muted)" }}>{s.filename}</td>
                  <td style={{ fontWeight: 600 }}>{s.club}</td>
                  <td>{s.league}</td>
                  <td className="tnum">{s.timestamp}</td>
                  <td style={{ color: "var(--muted)" }}>{s.note || "—"}</td>
                  <td>
                    <button
                      type="button"
                      className="btn"
                      disabled={s.club === "Corrupted"}
                      onClick={() => void doLoad(s.filename)}
                    >
                      {s.club === "Corrupted" ? "Corrupted" : "Load"}
                    </button>
                  </td>
                </tr>
              ))}
            </DataTable>
          )}
        </Card>
      </div>
    </>
  );
}
