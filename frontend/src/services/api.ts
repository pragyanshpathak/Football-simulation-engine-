import type {
  AdvanceResult,
  CareerDashboard,
  CareerOptions,
  CareerPlayerSummary,
  CareerSquadResponse,
  CareerStatus,
  ClubInfo,
  ComparisonResponse,
  HealthResponse,
  LeagueInfo,
  PlayerDetail,
  SaveEntry,
  SquadDepth,
  SquadResponse,
} from "./types";

const API_BASE: string =
  (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE ??
  "http://127.0.0.1:8766";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function getJson<T>(path: string): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, { headers: { Accept: "application/json" } });
  } catch {
    throw new ApiError(0, `Cannot reach the FIFA-69 backend at ${API_BASE}. Is it running?`);
  }
  const body = await resp.json().catch(() => ({} as Record<string, unknown>));
  if (!resp.ok) {
    const msg = typeof body.error === "string" ? body.error : `Request failed (${resp.status})`;
    throw new ApiError(resp.status, msg);
  }
  return body as T;
}

export function getHealth(): Promise<HealthResponse> {
  return getJson<HealthResponse>("/api/health");
}

export async function getLeagues(): Promise<LeagueInfo[]> {
  const body = await getJson<{ leagues: LeagueInfo[] }>("/api/leagues");
  return body.leagues;
}

export async function getClubs(league: string): Promise<ClubInfo[]> {
  const body = await getJson<{ league: string; clubs: ClubInfo[] }>(
    `/api/clubs?league=${encodeURIComponent(league)}`,
  );
  return body.clubs;
}

export function getSquad(club: string, league: string): Promise<SquadResponse> {
  return getJson<SquadResponse>(
    `/api/squad?club=${encodeURIComponent(club)}&league=${encodeURIComponent(league)}`,
  );
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body ?? {}),
    });
  } catch {
    throw new ApiError(0, `Cannot reach the FIFA-69 backend at ${API_BASE}. Is it running?`);
  }
  const data = await resp.json().catch(() => ({} as Record<string, unknown>));
  if (!resp.ok) {
    const msg = typeof data.error === "string" ? data.error : `Request failed (${resp.status})`;
    throw new ApiError(resp.status, msg);
  }
  return data as T;
}

export function getCareerStatus(): Promise<CareerStatus> {
  return getJson<CareerStatus>("/api/career/status");
}

export function getCareerOptions(params?: { country?: string; league?: string }): Promise<CareerOptions> {
  const qs = new URLSearchParams();
  if (params?.country) qs.set("country", params.country);
  if (params?.league) qs.set("league", params.league);
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return getJson<CareerOptions>(`/api/career/options${suffix}`);
}

export async function getCareerSaves(): Promise<SaveEntry[]> {
  const body = await getJson<{ saves: SaveEntry[] }>("/api/career/saves");
  return body.saves;
}

export function getCareerDashboard(): Promise<CareerDashboard> {
  return getJson<CareerDashboard>("/api/career/dashboard");
}

export function createCareer(payload: {
  league: string;
  club: string;
  manager_name?: string;
}): Promise<CareerStatus> {
  return postJson<CareerStatus>("/api/career/new", payload);
}

export function loadCareer(filename: string): Promise<CareerStatus> {
  return postJson<CareerStatus>("/api/career/load", { filename });
}

export function saveCareer(name?: string): Promise<{ saved: boolean; filename: string }> {
  return postJson<{ saved: boolean; filename: string }>("/api/career/save", { name: name ?? null });
}

export function advanceCareer(payload: { days?: number; to_next_match?: boolean }): Promise<AdvanceResult> {
  return postJson<AdvanceResult>("/api/career/advance", payload);
}

export function applyCareerEvent(
  choiceIndex: number,
): Promise<{ outcome: string; remaining_events: number }> {
  return postJson<{ outcome: string; remaining_events: number }>("/api/career/event", {
    choice_index: choiceIndex,
  });
}

export function getCareerSquad(): Promise<CareerSquadResponse> {
  return getJson<CareerSquadResponse>("/api/career/squad");
}

export function getPlayerDetail(playerId: string): Promise<PlayerDetail> {
  return getJson<PlayerDetail>(`/api/career/player/${encodeURIComponent(playerId)}`);
}

export function getSquadDepth(): Promise<SquadDepth> {
  return getJson<SquadDepth>("/api/career/squad/depth");
}

export function getPlayerComparison(
  first: string,
  second: string,
): Promise<ComparisonResponse> {
  return getJson<ComparisonResponse>(
    `/api/career/squad/comparison?first=${encodeURIComponent(first)}&second=${encodeURIComponent(second)}`,
  );
}

export async function getSelection(): Promise<string[]> {
  const body = await getJson<{ selected: string[] }>("/api/career/squad/selection");
  return body.selected;
}

export async function putSelection(playerIds: string[]): Promise<string[]> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}/api/career/squad/selection`, {
      method: "PUT",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ player_ids: playerIds }),
    });
  } catch {
    throw new ApiError(0, `Cannot reach the FIFA-69 backend at ${API_BASE}. Is it running?`);
  }
  const data = await resp.json().catch(() => ({} as Record<string, unknown>));
  if (!resp.ok) {
    throw new ApiError(
      resp.status,
      typeof data.error === "string" ? data.error : `Request failed (${resp.status})`,
    );
  }
  return (data as { selected: string[] }).selected;
}

export type { CareerPlayerSummary };
