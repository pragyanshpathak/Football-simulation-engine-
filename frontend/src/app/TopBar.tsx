import { useState } from "react";
import { ChevronRight, FastForward, Play, Save } from "lucide-react";
import { useLocation } from "react-router-dom";
import { sectionForPath } from "./navigation";
import { useCareer, useClubSelection } from "./AppShell";

export function TopBar({
  backendOk,
  onRetryHealth,
}: {
  backendOk: boolean | null;
  onRetryHealth: () => void;
}) {
  const location = useLocation();
  const section = sectionForPath(location.pathname);
  const { league, club } = useClubSelection();
  const career = useCareer();
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const active = career.status?.active;

  const onSave = async () => {
    try {
      const res = await career.save();
      setSaveMsg(`Saved ${res.filename}`);
      window.setTimeout(() => setSaveMsg(null), 3000);
    } catch {
      setSaveMsg("Save failed");
      window.setTimeout(() => setSaveMsg(null), 3000);
    }
  };

  return (
    <header className="topbar">
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <span>FIFA-69</span>
        <ChevronRight size={14} />
        <span className="crumb-current">{section.label}</span>
      </nav>
      <div className="topbar-context">
        {active ? (
          <>
            <button type="button" className="btn" onClick={() => void career.advance({ days: 1 })} disabled={career.busy}>
              <Play size={14} /> Continue
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => void career.advance({ to_next_match: true })}
              disabled={career.busy}
            >
              <FastForward size={14} /> Next Match
            </button>
            <button type="button" className="btn" onClick={() => void onSave()} disabled={career.busy}>
              <Save size={14} /> Save{career.status?.dirty ? " ●" : ""}
            </button>
            {saveMsg ? <span style={{ color: "var(--accent)", fontSize: 12.5 }}>{saveMsg}</span> : null}
            <span style={{ color: "var(--faint)" }}>|</span>
            <span>
              {career.status?.current_date ?? ""} · {league} · {career.status?.club ?? club}
            </span>
          </>
        ) : (
          <>
            <span className="dot" style={backendOk === false ? { background: "var(--red)", boxShadow: "0 0 8px var(--red)" } : undefined} />
            <span>
              {backendOk === false ? (
                <button
                  type="button"
                  onClick={onRetryHealth}
                  style={{ background: "none", border: "none", color: "var(--red)", cursor: "pointer", font: "inherit", padding: 0 }}
                >
                  Backend offline — retry
                </button>
              ) : (
                "Backend online"
              )}
            </span>
            <span style={{ color: "var(--faint)" }}>|</span>
            <span>
              {league} · {club}
            </span>
          </>
        )}
      </div>
    </header>
  );
}
