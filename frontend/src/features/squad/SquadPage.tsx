import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Search, Star, X } from "lucide-react";
import { useCareer } from "../../app/AppShell";
import { Card } from "../../components/Card";
import { ErrorState } from "../../components/ErrorState";
import { LoadingState } from "../../components/LoadingState";
import { PageHeader } from "../../components/PageHeader";
import { PositionBadge, RatingBar } from "../../components/StatusBadge";
import {
  getCareerSquad,
  getPlayerComparison,
  getPlayerDetail,
  getSelection,
  getSquadDepth,
  putSelection,
} from "../../services/api";
import type {
  CareerSquadResponse,
  ComparisonResponse,
  PlayerDetail,
  SquadDepth,
} from "../../services/types";

const ATTR_GROUPS: { title: string; keys: string[]; gkOnly?: boolean }[] = [
  {
    title: "Technical",
    keys: ["passing", "technique", "crossing", "finishing", "dribbling", "heading", "tackling"],
  },
  {
    title: "Mental",
    keys: ["vision", "positioning", "composure", "reactions", "aggression", "intercepting", "awareness"],
  },
  {
    title: "Physical",
    keys: ["pace", "acceleration", "stamina", "strength", "agility", "balance", "jumping"],
  },
  {
    title: "Long shots & set pieces",
    keys: ["long_shots", "shot_power", "volleys", "fk_accuracy", "curve", "penalties"],
  },
  {
    title: "Goalkeeping",
    keys: ["gk_diving", "gk_handling", "gk_kicking", "gk_positioning", "gk_reflexes"],
    gkOnly: true,
  },
];

function attrLabel(key: string): string {
  return key
    .split("_")
    .map((w) => (w === "gk" ? "GK" : w[0]?.toUpperCase() + w.slice(1)))
    .join(" ");
}

function initials(name: string): string {
  const words = name.replace(/[^A-Za-z ]/g, " ").trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) return (words[words.length - 1][0] + words[words.length - 2][0]).toUpperCase();
  return name.slice(0, 2).toUpperCase();
}

function AttributeRows({ detail, other }: { detail: PlayerDetail; other?: PlayerDetail }) {
  const isGk = detail.summary.position === "GK";
  return (
    <>
      {ATTR_GROUPS.filter((g) => !g.gkOnly || isGk).map((group) => {
        const rows = group.keys.filter((k) => k in detail.attributes || (other && k in other.attributes));
        if (rows.length === 0) return null;
        return (
          <div key={group.title} style={{ marginBottom: 14 }}>
            <h4 style={{ margin: "0 0 8px", fontSize: 12, letterSpacing: "0.08em", textTransform: "uppercase", color: "var(--faint)" }}>
              {group.title}
            </h4>
            {rows.map((k) => (
              <div key={k} className="attr-row">
                <span className="attr-label">{attrLabel(k)}</span>
                {other ? (
                  <>
                    <span className="attr-side">
                      <span className="rating-track"><span className="rating-fill" style={{ display: "block", width: `${detail.attributes[k] ?? 0}%` }} /></span>
                      <span className="tnum">{detail.attributes[k] !== undefined ? Math.round(detail.attributes[k]) : "—"}</span>
                    </span>
                    <span className="attr-side">
                      <span className="rating-track"><span className="rating-fill" style={{ display: "block", width: `${other.attributes[k] ?? 0}%`, background: "var(--pos-fwd)" }} /></span>
                      <span className="tnum">{other.attributes[k] !== undefined ? Math.round(other.attributes[k]) : "—"}</span>
                    </span>
                  </>
                ) : (
                  <span className="attr-side">
                    <span className="rating-track"><span className="rating-fill" style={{ display: "block", width: `${detail.attributes[k] ?? 0}%` }} /></span>
                    <span className="tnum">{detail.attributes[k] !== undefined ? Math.round(detail.attributes[k]) : "—"}</span>
                  </span>
                )}
              </div>
            ))}
          </div>
        );
      })}
    </>
  );
}

function CareerRows({ detail }: { detail: PlayerDetail }) {
  const c = detail.career;
  const rows: [string, string][] = [
    ["Contract status", c.contract_status ? String(c.contract_status) : "—"],
    ["Contract years", c.contract_years !== null && c.contract_years !== undefined ? String(c.contract_years) : "—"],
    ["Weekly wage", c.weekly_wage !== null && c.weekly_wage !== undefined ? `$${Number(c.weekly_wage).toLocaleString()}/wk` : "—"],
    ["Morale", c.morale !== null && c.morale !== undefined ? String(c.morale) : "—"],
    ["Captain", c.captain ? "Yes" : "No"],
    ["Starting XI", c.is_starting ? "Yes" : "No"],
    ["Corner taker", c.corner_taker ? "Yes" : "No"],
    ["Free-kick taker", c.free_kick_taker ? "Yes" : "No"],
    ["Penalty taker", c.penalty_taker ? "Yes" : "No"],
    ["Injury", c.injury_days ? `${c.injury_days} day(s) remaining` : "Fit"],
    ["Goals", c.goals !== null && c.goals !== undefined ? String(c.goals) : "—"],
    ["Assists", c.assists !== null && c.assists !== undefined ? String(c.assists) : "—"],
    ["Appearances", c.appearances !== null && c.appearances !== undefined ? String(c.appearances) : "—"],
  ];
  return (
    <>
      {rows.map(([label, value]) => (
        <div key={label} className="stat-row">
          <span className="stat-label">{label}</span>
          <span className="stat-value tnum" style={{ fontSize: 13.5 }}>{value}</span>
        </div>
      ))}
    </>
  );
}

type SortKey = "name" | "age" | "rating" | "potential";

export function SquadPage() {
  const career = useCareer();
  const active = career.status?.active;
  const [squad, setSquad] = useState<CareerSquadResponse | null>(null);
  const [depth, setDepth] = useState<SquadDepth | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [retryTick, setRetryTick] = useState(0);

  const [search, setSearch] = useState("");
  const [groupFilter, setGroupFilter] = useState("ALL");
  const [availFilter, setAvailFilter] = useState("ALL");
  const [onlySelected, setOnlySelected] = useState(false);
  const [sortKey, setSortKey] = useState<SortKey>("rating");
  const [sortDir, setSortDir] = useState<1 | -1>(-1);

  const [profileId, setProfileId] = useState<string | null>(null);
  const [profile, setProfile] = useState<PlayerDetail | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [showCompare, setShowCompare] = useState(false);

  const load = useCallback(() => {
    setError(null);
    Promise.all([getCareerSquad(), getSquadDepth(), getSelection()])
      .then(([sq, dp, sel]) => {
        setSquad(sq);
        setDepth(dp);
        setSelected(sel);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Failed to load squad."));
  }, []);

  useEffect(() => {
    if (active) load();
  }, [active, career.status?.club, career.dashboardTick, retryTick, load]);

  useEffect(() => {
    if (!profileId) {
      setProfile(null);
      return;
    }
    let cancelled = false;
    getPlayerDetail(profileId)
      .then((d) => {
        if (!cancelled) setProfile(d);
      })
      .catch(() => {
        if (!cancelled) setProfile(null);
      });
    return () => {
      cancelled = true;
    };
  }, [profileId]);

  const toggleSelected = async (id: string) => {
    const next = selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id];
    setSelected(next);
    try {
      const saved = await putSelection(next);
      setSelected(saved);
    } catch {
      setSelected(selected);
    }
  };

  const toggleCompare = (id: string) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      return [...prev.slice(-1), id];
    });
  };

  const openCompare = async () => {
    if (compareIds.length !== 2) return;
    try {
      const data = await getPlayerComparison(compareIds[0], compareIds[1]);
      setComparison(data);
      setShowCompare(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Comparison failed.");
    }
  };

  const visible = useMemo(() => {
    if (!squad) return [];
    let rows = squad.players.filter((p) => {
      if (groupFilter !== "ALL" && p.position_group !== groupFilter) return false;
      if (availFilter === "AVAILABLE" && !p.available) return false;
      if (availFilter === "INJURED" && !p.injured) return false;
      if (onlySelected && !selected.includes(p.id)) return false;
      if (search && !p.name.toLowerCase().includes(search.toLowerCase())) return false;
      return true;
    });
    rows = [...rows].sort((a, b) => {
      const av = a[sortKey] ?? -1;
      const bv = b[sortKey] ?? -1;
      if (typeof av === "string") return sortDir * av.localeCompare(String(bv));
      return sortDir * ((av as number) - (bv as number));
    });
    return rows;
  }, [squad, groupFilter, availFilter, onlySelected, search, selected, sortKey, sortDir]);

  const onSort = (key: SortKey) => {
    if (key === sortKey) {
      setSortDir(sortDir === 1 ? -1 : 1);
    } else {
      setSortKey(key);
      setSortDir(key === "name" ? 1 : -1);
    }
  };

  const sortMark = (key: string) => (sortKey === key ? (sortDir === 1 ? " ▲" : " ▼") : "");

  if (career.status === null) {
    return (
      <>
        <PageHeader title="Squad" />
        <Card><LoadingState rows={6} /></Card>
      </>
    );
  }

  if (!active) {
    return (
      <>
        <PageHeader title="Squad" subtitle="Squad management lives inside an active Manager Career." />
        <Card>
          <div className="state-box">
            <h3>No active career</h3>
            <p>Create a new career or load an existing one to manage its squad.</p>
            <Link to="/" className="btn btn-primary">Go to Career Home</Link>
          </div>
        </Card>
      </>
    );
  }

  return (
    <>
      <PageHeader
        title={`${squad?.club ?? career.status.club ?? ""} — Squad`}
        subtitle={`${squad?.season_label ?? ""} · ${squad?.current_date ?? career.status.current_date ?? ""}`}
      />

      {error ? (
        <Card style={{ marginBottom: 16 }}>
          <ErrorState message={error} onRetry={() => setRetryTick((t) => t + 1)} />
        </Card>
      ) : null}

      {!squad && !error ? (
        <Card><LoadingState rows={8} /></Card>
      ) : squad ? (
        <>
          <div className="grid grid-dashboard" style={{ marginBottom: 16 }}>
            <Card className="span-4">
              <h2>Squad Overview</h2>
              <div className="stat-row"><span className="stat-label">Squad size</span><span className="stat-value tnum">{squad.summary.size}</span></div>
              <div className="stat-row"><span className="stat-label">Available</span><span className="stat-value tnum" style={{ color: "var(--accent)" }}>{squad.summary.available}</span></div>
              <div className="stat-row"><span className="stat-label">Injured</span><span className="stat-value tnum" style={{ color: "var(--amber)" }}>{squad.summary.injured}</span></div>
              <div className="stat-row"><span className="stat-label">Average rating</span><span className="stat-value tnum">{squad.summary.average_rating ?? "--"}</span></div>
            </Card>
            {(["GK", "DEF", "MID", "FWD"] as const).map((g) => {
              const d = depth?.groups[g];
              return (
                <Card key={g} className="span-4" style={{ gridColumn: "span 2" }}>
                  <h2>{g === "GK" ? "Goalkeepers" : g === "DEF" ? "Defenders" : g === "MID" ? "Midfielders" : "Forwards"}</h2>
                  <div className="stat-row"><span className="stat-label">Total</span><span className="stat-value tnum">{d?.total ?? 0}</span></div>
                  <div className="stat-row"><span className="stat-label">Available</span><span className="stat-value tnum" style={{ color: "var(--accent)" }}>{d?.available ?? 0}</span></div>
                  <div className="stat-row"><span className="stat-label">Injured</span><span className="stat-value tnum">{d?.injured ?? 0}</span></div>
                </Card>
              );
            })}
          </div>

          <Card style={{ marginBottom: 16, padding: "12px 18px" }}>
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
              <label className="field" style={{ flex: "1 1 220px" }}>
                Search players
                <input
                  className="select"
                  type="text"
                  placeholder="Search by name…"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </label>
              <label className="field">
                Position group
                <select className="select" value={groupFilter} onChange={(e) => setGroupFilter(e.target.value)}>
                  <option value="ALL">All positions</option>
                  <option value="GK">Goalkeepers</option>
                  <option value="DEF">Defenders</option>
                  <option value="MID">Midfielders</option>
                  <option value="FWD">Forwards</option>
                </select>
              </label>
              <label className="field">
                Availability
                <select className="select" value={availFilter} onChange={(e) => setAvailFilter(e.target.value)}>
                  <option value="ALL">All players</option>
                  <option value="AVAILABLE">Available</option>
                  <option value="INJURED">Injured</option>
                </select>
              </label>
              <button
                type="button"
                className="btn"
                aria-pressed={onlySelected}
                onClick={() => setOnlySelected(!onlySelected)}
                style={onlySelected ? { borderColor: "var(--accent)", color: "var(--accent)" } : undefined}
              >
                <Search size={14} /> Selected only ({selected.length})
              </button>
              <button
                type="button"
                className="btn"
                disabled={compareIds.length !== 2}
                onClick={() => void openCompare()}
              >
                Compare ({compareIds.length}/2)
              </button>
              <button
                type="button"
                className="btn"
                disabled={selected.length === 0}
                onClick={() => void putSelection([]).then(setSelected).catch(() => undefined)}
              >
                Clear selection
              </button>
            </div>
            <p style={{ color: "var(--faint)", fontSize: 12, margin: "10px 0 0" }}>
              Tick <b>Pick</b> to mark your starting-pool selection (kept in the Phase 4 workspace,
              not written to your save). Tick <b>Cmp</b> on two players to compare them.
            </p>
          </Card>

          <Card>
            {visible.length === 0 ? (
              <div className="state-box">
                <h3>No players match those filters</h3>
                <p>Try a different search or clear the filters.</p>
                <button
                  type="button"
                  className="btn"
                  onClick={() => { setSearch(""); setGroupFilter("ALL"); setAvailFilter("ALL"); setOnlySelected(false); }}
                >
                  Clear filters
                </button>
              </div>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Pick</th>
                    <th>Cmp</th>
                    <th>
                      <button type="button" className="th-sort" onClick={() => onSort("name")}>Player{sortMark("name")}</button>
                    </th>
                    <th>Pos</th>
                    <th>
                      <button type="button" className="th-sort" onClick={() => onSort("age")}>Age{sortMark("age")}</button>
                    </th>
                    <th>
                      <button type="button" className="th-sort" onClick={() => onSort("rating")}>Rating{sortMark("rating")}</button>
                    </th>
                    <th>
                      <button type="button" className="th-sort" onClick={() => onSort("potential")}>Potential{sortMark("potential")}</button>
                    </th>
                    <th>Status</th>
                    <th>Morale</th>
                    <th>Contract</th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((p) => (
                    <tr key={p.id} onClick={() => setProfileId(p.id)} style={{ cursor: "pointer" }}>
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          aria-label={`Select ${p.name}`}
                          checked={selected.includes(p.id)}
                          onChange={() => void toggleSelected(p.id)}
                        />
                      </td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          aria-label={`Compare ${p.name}`}
                          checked={compareIds.includes(p.id)}
                          onChange={() => toggleCompare(p.id)}
                        />
                      </td>
                      <td>
                        <span className="player-cell">
                          <span className="player-tile">{initials(p.name)}</span>
                          <span style={{ fontWeight: 600 }}>{p.name}</span>
                          {p.captain ? <Star size={13} style={{ color: "var(--amber)", fill: "var(--amber)" }} /> : null}
                        </span>
                      </td>
                      <td><PositionBadge position={p.position} /></td>
                      <td className="tnum">{p.age ?? "--"}</td>
                      <td><RatingBar value={p.rating} /></td>
                      <td><RatingBar value={p.potential} /></td>
                      <td>
                        {p.injured ? (
                          <span className="badge" style={{ background: "rgba(248,113,113,0.15)", color: "var(--red)", borderColor: "rgba(248,113,113,0.35)" }}>
                            Injured{p.injury_days ? ` · ${p.injury_days}d` : ""}
                          </span>
                        ) : p.suspended ? (
                          <span className="badge" style={{ background: "rgba(245,181,68,0.15)", color: "var(--amber)", borderColor: "rgba(245,181,68,0.35)" }}>Suspended</span>
                        ) : (
                          <span className="badge" style={{ background: "rgba(47,208,108,0.13)", color: "var(--accent)", borderColor: "rgba(47,208,108,0.35)" }}>Available</span>
                        )}
                      </td>
                      <td className="tnum">{p.morale ?? "--"}</td>
                      <td className="tnum" style={{ color: "var(--muted)", fontSize: 12.5 }}>
                        {p.contract.years_remaining !== null && p.contract.years_remaining !== undefined
                          ? `${p.contract.years_remaining} yr${p.contract.years_remaining === 1 ? "" : "s"}`
                          : "--"}
                        {p.contract.weekly_wage ? ` · $${Number(p.contract.weekly_wage).toLocaleString()}/wk` : ""}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </>
      ) : null}

      {profileId && profile ? (
        <div className="drawer-overlay" onClick={() => setProfileId(null)}>
          <aside className="drawer" onClick={(e) => e.stopPropagation()} aria-label="Player profile">
            <div className="drawer-head">
              <div className="crest-tile">{initials(profile.summary.name ?? "?")}</div>
              <div>
                <h2 style={{ margin: 0, fontSize: 20 }}>{profile.summary.name}</h2>
                <div style={{ color: "var(--muted)", fontSize: 13 }}>
                  {profile.summary.position} · Age {profile.summary.age ?? "--"} · {squad?.club ?? ""}
                  {profile.preferred_foot ? ` · ${profile.preferred_foot} foot` : ""}
                </div>
              </div>
              <button type="button" className="btn" style={{ marginLeft: "auto" }} onClick={() => setProfileId(null)} aria-label="Close profile">
                <X size={16} />
              </button>
            </div>
            <div className="drawer-body">
              <AttributeRows detail={profile} />
              {profile.playstyles.length > 0 ? (
                <p style={{ color: "var(--muted)", fontSize: 12.5 }}>
                  Playstyles: {profile.playstyles.join(", ")}
                </p>
              ) : null}
              <h3 className="drawer-section">Career</h3>
              <CareerRows detail={profile} />
            </div>
          </aside>
        </div>
      ) : null}

      {showCompare && comparison ? (
        <div className="drawer-overlay" onClick={() => setShowCompare(false)}>
          <aside className="drawer drawer-wide" onClick={(e) => e.stopPropagation()} aria-label="Player comparison">
            <div className="drawer-head">
              <h2 style={{ margin: 0, fontSize: 19 }}>Player Comparison</h2>
              <button type="button" className="btn" style={{ marginLeft: "auto" }} onClick={() => setShowCompare(false)} aria-label="Close comparison">
                <X size={16} />
              </button>
            </div>
            <div className="drawer-body">
              <div className="compare-heads">
                {[comparison.first, comparison.second].map((side) => (
                  <div key={side.summary.id} className="compare-head">
                    <div className="crest-tile">{initials(side.summary.name ?? "?")}</div>
                    <div>
                      <div style={{ fontWeight: 800 }}>{side.summary.name}</div>
                      <div style={{ color: "var(--muted)", fontSize: 12.5 }}>
                        {side.summary.position} · OVR {side.summary.rating ?? "--"} · POT {side.summary.potential ?? "--"}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
              {comparison.first.summary.position_group !== comparison.second.summary.position_group ? (
                <p style={{ color: "var(--amber)", fontSize: 12.5, marginTop: 10 }}>
                  Different playing positions — attribute importance differs by role; compare with that in mind.
                </p>
              ) : null}
              <AttributeRows detail={comparison.first} other={comparison.second} />
            </div>
          </aside>
        </div>
      ) : null}
    </>
  );
}
