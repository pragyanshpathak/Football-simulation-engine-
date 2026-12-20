import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CareerContext } from "../../app/AppShell";
import { SquadPage } from "./SquadPage";

const players = [
  { id: "0", index: 0, name: "Gabriel", position: "CB", formation_position: "CB", position_group: "DEF", age: 28, rating: 89, potential: 89, morale: 70, captain: true, injured: false, injury_days: null, suspended: false, available: true, contract: { status: "Active", years_remaining: 2, weekly_wage: 14256 } },
  { id: "1", index: 1, name: "William Saliba", position: "CB", formation_position: "CB", position_group: "DEF", age: 24, rating: 87, potential: 88, morale: 68, captain: false, injured: true, injury_days: 9, suspended: false, available: false, contract: { status: "Active", years_remaining: 1, weekly_wage: 11000 } },
  { id: "2", index: 2, name: "Bukayo Saka", position: "RW", formation_position: "RW", position_group: "FWD", age: 24, rating: 88, potential: 91, morale: 75, captain: false, injured: false, injury_days: null, suspended: false, available: true, contract: { status: "Active", years_remaining: 3, weekly_wage: 19500 } },
];

const detail = (p: (typeof players)[number]) => ({
  summary: p,
  attributes: { pace: 70, passing: 75, vision: 72, positioning: 80 },
  preferred_foot: "Right",
  playstyles: [],
  career: { contract_status: "Active", morale: p.morale, captain: p.captain },
});

function mockFetch() {
  return vi.fn(async (url: string, init?: RequestInit) => {
    const u = String(url);
    const respond = (data: unknown, ok = true, status = 200) =>
      Promise.resolve({ ok, status, json: async () => data } as Response);
    if (u.includes("/api/career/squad/comparison")) {
      return respond({ first: detail(players[0]), second: detail(players[2]) });
    }
    if (u.includes("/api/career/squad/depth")) {
      return respond({
        groups: {
          GK: { total: 0, available: 0, injured: 0 },
          DEF: { total: 2, available: 1, injured: 1 },
          MID: { total: 0, available: 0, injured: 0 },
          FWD: { total: 1, available: 1, injured: 0 },
        },
        by_position: { CB: { total: 2, available: 1, injured: 1 } },
      });
    }
    if (u.includes("/api/career/squad/selection")) {
      if (init?.method === "PUT") {
        const body = JSON.parse(String(init.body ?? "{}"));
        return respond({ selected: body.player_ids });
      }
      return respond({ selected: [] });
    }
    if (u.includes("/api/career/squad")) {
      return respond({
        club: "Arsenal", league: "Premier League", season_label: "2026/2027",
        current_date: "2026-08-10", players,
        summary: { size: 3, available: 2, injured: 1, suspended: 0, average_rating: 88 },
      });
    }
    if (u.includes("/api/career/player/")) {
      const id = u.split("/player/")[1];
      const p = players.find((x) => x.id === id);
      return p ? respond(detail(p)) : respond({ error: "not found" }, false, 404);
    }
    return respond({}, false, 404);
  });
}

function renderSquad() {
  const ctx = {
    status: { active: true, club: "Arsenal", league: "Premier League", current_date: "2026-08-10" },
    busy: false,
    dashboardTick: 0,
    refreshStatus: vi.fn(async () => undefined),
    advance: vi.fn(async () => {
      throw new Error("unused");
    }),
    save: vi.fn(async () => ({ saved: true, filename: "x.json" })),
  };
  return render(
    <MemoryRouter>
      <CareerContext.Provider value={ctx}>
        <SquadPage />
      </CareerContext.Provider>
    </MemoryRouter>,
  );
}

describe("SquadPage", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", mockFetch());
  });

  it("renders squad table and depth", async () => {
    renderSquad();
    expect(await screen.findByText("Gabriel")).toBeInTheDocument();
    expect(screen.getByText("William Saliba")).toBeInTheDocument();
    expect(screen.getByText("Injured · 9d")).toBeInTheDocument();
  });

  it("search filters players", async () => {
    renderSquad();
    const input = await screen.findByPlaceholderText(/Search by name/);
    fireEvent.change(input, { target: { value: "saka" } });
    await waitFor(() => expect(screen.queryByText("Gabriel")).not.toBeInTheDocument());
    expect(screen.getByText("Bukayo Saka")).toBeInTheDocument();
  });

  it("opens player profile with attributes", async () => {
    renderSquad();
    fireEvent.click(await screen.findByText("Gabriel"));
    expect(await screen.findByText("Pace")).toBeInTheDocument();
    expect(screen.getByText("Weekly wage")).toBeInTheDocument();
  });

  it("selection checkbox updates count and compare opens", async () => {
    renderSquad();
    const gabrielRow = (await screen.findByText("Gabriel")).closest("tr")!;
    fireEvent.click(gabrielRow.querySelector('input[aria-label="Select Gabriel"]') as HTMLElement);
    await waitFor(() => expect(screen.getByText(/Selected only \(1\)/)).toBeInTheDocument());
    const sakaRow = screen.getByText("Bukayo Saka").closest("tr")!;
    fireEvent.click(sakaRow.querySelector('input[aria-label="Compare Bukayo Saka"]') as HTMLElement);
    fireEvent.click(gabrielRow.querySelector('input[aria-label="Compare Gabriel"]') as HTMLElement);
    fireEvent.click(screen.getByRole("button", { name: /Compare \(2\/2\)/ }));
    expect(await screen.findByText("Player Comparison")).toBeInTheDocument();
  });
});
