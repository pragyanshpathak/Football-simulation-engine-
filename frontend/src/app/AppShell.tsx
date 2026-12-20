import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { advanceCareer, getCareerStatus, getHealth, saveCareer } from "../services/api";
import type { AdvanceResult, CareerStatus } from "../services/types";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

export interface ClubSelection {
  league: string;
  club: string;
  setLeague: (league: string) => void;
  setClub: (club: string) => void;
}

const ClubContext = createContext<ClubSelection>({
  league: "Premier League",
  club: "Arsenal",
  setLeague: () => undefined,
  setClub: () => undefined,
});

export function useClubSelection(): ClubSelection {
  return useContext(ClubContext);
}

export interface CareerContextValue {
  status: CareerStatus | null;
  busy: boolean;
  dashboardTick: number;
  refreshStatus: () => Promise<void>;
  advance: (payload: { days?: number; to_next_match?: boolean }) => Promise<AdvanceResult>;
  save: () => Promise<{ saved: boolean; filename: string }>;
}

export const CareerContext = createContext<CareerContextValue>({
  status: null,
  busy: false,
  dashboardTick: 0,
  refreshStatus: async () => undefined,
  advance: async () => {
    throw new Error("not initialized");
  },
  save: async () => {
    throw new Error("not initialized");
  },
});

export function useCareer(): CareerContextValue {
  return useContext(CareerContext);
}

export function clubInitials(club: string): string {
  const words = club.replace(/[^A-Za-z ]/g, " ").trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase();
  return club.slice(0, 2).toUpperCase();
}

export function AppShell() {
  const [league, setLeague] = useState("Premier League");
  const [club, setClub] = useState("Arsenal");
  const [backendOk, setBackendOk] = useState<boolean | null>(null);
  const [careerStatus, setCareerStatus] = useState<CareerStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [dashboardTick, setDashboardTick] = useState(0);
  const location = useLocation();

  const reloadHealth = useCallback(() => {
    getHealth()
      .then(() => setBackendOk(true))
      .catch(() => setBackendOk(false));
  }, []);

  const refreshStatus = useCallback(async () => {
    try {
      const st = await getCareerStatus();
      setCareerStatus(st);
      if (st.active && st.league && st.club) {
        setLeague(st.league);
        setClub(st.club);
      }
    } catch {
      setCareerStatus(null);
    }
  }, []);

  useEffect(() => {
    reloadHealth();
    void refreshStatus();
  }, [reloadHealth, refreshStatus, location.pathname]);

  const advance = useCallback(
    async (payload: { days?: number; to_next_match?: boolean }): Promise<AdvanceResult> => {
      setBusy(true);
      try {
        const result = await advanceCareer(payload);
        await refreshStatus();
        setDashboardTick((t) => t + 1);
        return result;
      } finally {
        setBusy(false);
      }
    },
    [refreshStatus],
  );

  const save = useCallback(async () => {
    const result = await saveCareer();
    await refreshStatus();
    setDashboardTick((t) => t + 1);
    return result;
  }, [refreshStatus]);

  const selection: ClubSelection = { league, club, setLeague, setClub };
  const career: CareerContextValue = {
    status: careerStatus,
    busy,
    dashboardTick,
    refreshStatus,
    advance,
    save,
  };

  return (
    <ClubContext.Provider value={selection}>
      <CareerContext.Provider value={career}>
        <div className="app-shell">
          <Sidebar club={careerStatus?.active && careerStatus.club ? careerStatus.club : club} />
          <div className="main-column">
            <TopBar backendOk={backendOk} onRetryHealth={reloadHealth} />
            <main className="content">
              <Outlet />
            </main>
          </div>
        </div>
      </CareerContext.Provider>
    </ClubContext.Provider>
  );
}
