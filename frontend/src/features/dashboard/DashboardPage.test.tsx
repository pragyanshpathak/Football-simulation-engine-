import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CareerContext } from "../../app/AppShell";
import { DashboardPage } from "./DashboardPage";

const dashboardPayload = {
  club: "Arsenal",
  league: "Premier League",
  manager_name: "Test Boss",
  season_label: "2026/2027",
  season_year: 2026,
  current_date: "2026-08-10",
  budget: 85.5,
  wage_bill_m: 12.3,
  dirty: true,
  save_name: null,
  league_position: 3,
  standings: [
    { pos: 3, club: "Arsenal", played: 2, won: 1, drawn: 1, lost: 0, gf: 4, ga: 2, gd: 2, points: 4, form: ["W", "D"] },
  ],
  next_fixture: {
    id: "L1", competition: "Premier League", date: "2026-08-15",
    home: "Arsenal", away: "Chelsea", status: "scheduled",
    home_goals: null, away_goals: null, round: 2, knockout: false, played_at: null,
  },
  match_ready: null,
  recent_results: [],
  squad: {
    size: 29, available: 27,
    injured: [{ name: "Gabriel Jesus", position: "ST", days_remaining: 12 }],
    average_rating: 81.4,
  },
  news: [{ date: "2026-08-10", kind: "info", text: "Career started at Arsenal (Premier League)." }],
  pending_event: null,
  pending_events_count: 0,
};

function renderDashboard(statusActive: boolean) {
  const ctx = {
    status: statusActive
      ? { active: true, club: "Arsenal", league: "Premier League", current_date: "2026-08-10" }
      : { active: false },
    busy: false,
    dashboardTick: 0,
    refreshStatus: vi.fn(async () => undefined),
    advance: vi.fn(async () => {
      throw new Error("unused");
    }),
    save: vi.fn(async () => ({ saved: true, filename: "x.json" })),
  };
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <CareerContext.Provider value={ctx}>
        <DashboardPage />
      </CareerContext.Provider>
    </MemoryRouter>,
  );
}

describe("DashboardPage", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        const u = String(url);
        const respond = (data: unknown) =>
          Promise.resolve({ ok: true, status: 200, json: async () => data } as Response);
        if (u.includes("/api/career/dashboard")) return respond(dashboardPayload);
        if (u.includes("/api/career/saves")) return respond({ saves: [] });
        if (u.includes("/api/leagues")) return respond({ leagues: [{ name: "Premier League", club_count: 20 }] });
        if (u.includes("/api/clubs")) return respond({ league: "Premier League", clubs: [{ name: "Arsenal", squad_size: 29 }] });
        if (u.includes("/api/squad")) {
          return respond({
            club: "Arsenal", league: "Premier League",
            players: [{ name: "Gabriel", position: "CB", rating: 89, potential: 89, age: 28 }],
          });
        }
        return respond({});
      }),
    );
  });

  it("renders career dashboard data when active", async () => {
    renderDashboard(true);
    expect(await screen.findByText("Arsenal — Career")).toBeInTheDocument();
    expect(await screen.findByText("Next Fixture")).toBeInTheDocument();
    expect(screen.getByText("League Table")).toBeInTheDocument();
    expect(screen.getByText(/Gabriel Jesus/)).toBeInTheDocument();
  });

  it("renders entry view when no career is active", async () => {
    renderDashboard(false);
    expect(await screen.findByText("Welcome to FIFA-69")).toBeInTheDocument();
    expect(screen.getByText(/Start a New Career/)).toBeInTheDocument();
    expect(screen.getByText(/Explore Database/)).toBeInTheDocument();
  });
});
