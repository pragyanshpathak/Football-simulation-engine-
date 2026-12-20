import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CareerContext } from "../../app/AppShell";
import { NewCareerPage } from "./NewCareerPage";

const careerStub = {
  status: null,
  busy: false,
  dashboardTick: 0,
  refreshStatus: vi.fn(async () => undefined),
  advance: vi.fn(async () => {
    throw new Error("unused");
  }),
  save: vi.fn(async () => ({ saved: true, filename: "x.json" })),
};

function mockFetch() {
  return vi.fn(async (url: string, init?: RequestInit) => {
    const u = String(url);
    const body = (data: unknown, ok = true, status = 200) =>
      Promise.resolve({
        ok,
        status,
        json: async () => data,
      } as Response);
    if (u.includes("/api/career/options") && init?.method !== "POST") {
      if (u.includes("league=")) {
        return body({
          countries: [],
          leagues: [],
          clubs: [{ name: "Arsenal", squad_size: 29, budget: 85.5 }],
        });
      }
      return body({
        countries: [{ name: "England", leagues: ["Premier League"] }],
        leagues: ["Premier League"],
        clubs: [],
      });
    }
    if (u.includes("/api/career/new")) {
      return body({ active: true, club: "Arsenal", league: "Premier League" });
    }
    return body({}, false, 404);
  });
}

function renderWizard() {
  return render(
    <MemoryRouter initialEntries={["/new-career"]}>
      <CareerContext.Provider value={careerStub}>
        <NewCareerPage />
      </CareerContext.Provider>
    </MemoryRouter>,
  );
}

describe("NewCareerPage", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", mockFetch());
  });

  it("disables Continue until a country is selected", async () => {
    renderWizard();
    const btn = await screen.findByRole("button", { name: /continue/i });
    expect(btn).toBeDisabled();
  });

  it("completes country → league → club → create flow", async () => {
    renderWizard();
    // Country step
    const countrySelect = await screen.findByRole("combobox");
    fireEvent.change(countrySelect, { target: { value: "England" } });
    fireEvent.click(screen.getByRole("button", { name: /continue/i }));
    // League step
    const leagueSelect = await screen.findByRole("combobox");
    fireEvent.change(leagueSelect, { target: { value: "Premier League" } });
    fireEvent.click(screen.getByRole("button", { name: /continue/i }));
    // Club step (options refetch by league)
    const clubSelect = await screen.findByRole("combobox");
    await waitFor(() => expect(clubSelect.querySelectorAll("option").length).toBeGreaterThan(1));
    fireEvent.change(clubSelect, { target: { value: "Arsenal" } });
    fireEvent.click(screen.getByRole("button", { name: /continue/i }));
    // Manager step
    const nameInput = screen.getByPlaceholderText(/Alex Morgan/);
    fireEvent.change(nameInput, { target: { value: "Test Boss" } });
    fireEvent.click(screen.getByRole("button", { name: /continue/i }));
    // Review + create
    expect(await screen.findByText("Test Boss")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Create Career/ }));
    await waitFor(() => expect(careerStub.refreshStatus).toHaveBeenCalled());
  });
});
