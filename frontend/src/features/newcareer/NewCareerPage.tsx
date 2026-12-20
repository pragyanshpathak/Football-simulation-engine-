import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, ChevronRight, Shield } from "lucide-react";
import { useCareer } from "../../app/AppShell";
import { Card } from "../../components/Card";
import { ErrorState } from "../../components/ErrorState";
import { LoadingState } from "../../components/LoadingState";
import { PageHeader } from "../../components/PageHeader";
import { createCareer, getCareerOptions } from "../../services/api";
import type { CareerOptions } from "../../services/types";

const STEPS = ["Country", "League", "Club", "Manager", "Review"] as const;

export function NewCareerPage() {
  const navigate = useNavigate();
  const career = useCareer();
  const [step, setStep] = useState(0);
  const [options, setOptions] = useState<CareerOptions | null>(null);
  const [country, setCountry] = useState("");
  const [league, setLeague] = useState("");
  const [club, setClub] = useState("");
  const [managerName, setManagerName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getCareerOptions()
      .then((data) => {
        if (!cancelled) setOptions(data);
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load career options.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!league) {
      return;
    }
    let cancelled = false;
    setClub("");
    getCareerOptions({ league })
      .then((data) => {
        if (!cancelled) setOptions(data);
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load clubs.");
      });
    return () => {
      cancelled = true;
    };
  }, [league]);

  const leaguesForCountry = country
    ? (options?.countries.find((c) => c.name === country)?.leagues ?? [])
    : (options?.leagues ?? []);
  const selectedClub = options?.clubs.find((c) => c.name === club);
  const canContinue =
    (step === 0 && country !== "") ||
    (step === 1 && league !== "") ||
    (step === 2 && club !== "") ||
    step >= 3;

  const doCreate = async () => {
    setCreating(true);
    setError(null);
    try {
      await createCareer({ league, club, manager_name: managerName || undefined });
      await career.refreshStatus();
      navigate("/");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Career creation failed.");
    } finally {
      setCreating(false);
    }
  };

  return (
    <>
      <PageHeader
        title="New Career"
        subtitle="Choose your country, league and club, then take charge."
      />
      <Card>
        <div style={{ display: "flex", gap: 8, marginBottom: 20, flexWrap: "wrap" }}>
          {STEPS.map((label, i) => (
            <span key={label} className="phase-pill" style={i === step ? undefined : { opacity: 0.55 }}>
              {i + 1}. {label}
            </span>
          ))}
        </div>

        {error ? <ErrorState message={error} /> : null}
        {!options && !error ? <LoadingState rows={4} /> : null}

        {options && step === 0 ? (
          <label className="field" style={{ maxWidth: 360 }}>
            Country
            <select className="select" value={country} onChange={(e) => { setCountry(e.target.value); setLeague(""); setClub(""); }}>
              <option value="">Select a country…</option>
              {options.countries.map((c) => (
                <option key={c.name} value={c.name}>{c.name}</option>
              ))}
            </select>
          </label>
        ) : null}

        {options && step === 1 ? (
          <label className="field" style={{ maxWidth: 420 }}>
            League
            <select className="select" value={league} onChange={(e) => setLeague(e.target.value)}>
              <option value="">Select a league…</option>
              {leaguesForCountry.map((l) => (
                <option key={l} value={l}>{l}</option>
              ))}
            </select>
          </label>
        ) : null}

        {options && step === 2 ? (
          <label className="field" style={{ maxWidth: 460 }}>
            Club
            <select className="select" value={club} onChange={(e) => setClub(e.target.value)}>
              <option value="">Select a club…</option>
              {options.clubs.map((c) => (
                <option key={c.name} value={c.name}>
                  {c.name} — squad {c.squad_size}, budget ${c.budget.toFixed(1)}M
                </option>
              ))}
            </select>
          </label>
        ) : null}

        {step === 3 ? (
          <label className="field" style={{ maxWidth: 360 }}>
            Manager name (optional)
            <input
              className="select"
              type="text"
              value={managerName}
              onChange={(e) => setManagerName(e.target.value)}
              placeholder="e.g. Alex Morgan"
            />
          </label>
        ) : null}

        {step === 4 ? (
          <div style={{ maxWidth: 460 }}>
            <div className="club-head">
              <div className="crest-tile"><Shield size={26} /></div>
              <div>
                <h2 style={{ margin: 0 }}>{club}</h2>
                <div className="club-meta">{league} · {country}</div>
              </div>
            </div>
            <div className="stat-row"><span className="stat-label">Manager</span><span className="stat-value" style={{ fontSize: 14 }}>{managerName || "—"}</span></div>
            <div className="stat-row"><span className="stat-label">Squad size</span><span className="stat-value tnum">{selectedClub?.squad_size ?? "--"}</span></div>
            <div className="stat-row"><span className="stat-label">Starting budget</span><span className="stat-value tnum">{selectedClub ? `$${selectedClub.budget.toFixed(2)}M` : "--"}</span></div>
            <p style={{ color: "var(--muted)", fontSize: 13 }}>
              Fixtures, tables, cup and continental schedules are generated by the existing
              career engine on creation. You can save at any time from the top bar.
            </p>
          </div>
        ) : null}

        <div style={{ display: "flex", gap: 10, marginTop: 24 }}>
          {step > 0 ? (
            <button type="button" className="btn" onClick={() => setStep(step - 1)}>
              <ArrowLeft size={14} /> Back
            </button>
          ) : null}
          {step < 4 ? (
            <button type="button" className="btn btn-primary" disabled={!canContinue} onClick={() => setStep(step + 1)}>
              Continue <ChevronRight size={14} />
            </button>
          ) : (
            <button type="button" className="btn btn-primary" disabled={creating || !club} onClick={() => void doCreate()}>
              {creating ? "Creating…" : `Create Career — ${club}`}
            </button>
          )}
        </div>
      </Card>
    </>
  );
}
