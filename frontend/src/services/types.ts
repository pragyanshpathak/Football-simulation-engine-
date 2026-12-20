export interface LeagueInfo {
  name: string;
  club_count: number;
}

export interface ClubInfo {
  name: string;
  squad_size: number;
}

export interface PlayerInfo {
  name: string;
  position: string;
  rating: number | null;
  potential: number | null;
  age: number | null;
}

export interface SquadResponse {
  club: string;
  league: string;
  players: PlayerInfo[];
}

export interface HealthResponse {
  status: string;
  api_version: string;
  service: string;
}

export interface CareerStatus {
  active: boolean;
  club?: string;
  league?: string;
  manager_name?: string | null;
  season_label?: string;
  current_date?: string;
  budget?: number;
  save_name?: string | null;
  dirty?: boolean;
  pending_events?: number;
  match_ready?: FixtureInfo | null;
}

export interface FixtureInfo {
  id: string | null;
  competition: string | null;
  date: string | null;
  home: string | null;
  away: string | null;
  status: string | null;
  home_goals: number | null;
  away_goals: number | null;
  round: number | null;
  knockout: boolean;
  played_at: string | null;
}

export interface StandingRow {
  pos: number;
  club: string;
  played: number;
  won: number;
  drawn: number;
  lost: number;
  gf: number;
  ga: number;
  gd: number;
  points: number;
  form: string[];
}

export interface InjuredPlayer {
  name: string;
  position: string;
  days_remaining: number;
}

export interface NewsItem {
  date: string | null;
  kind: string;
  text: string;
}

export interface PendingEvent {
  key: string | null;
  title: string | null;
  text: string | null;
  player: string | null;
  options: string[];
}

export interface CareerDashboard {
  club: string;
  league: string;
  manager_name: string | null;
  season_label: string | null;
  season_year: number | null;
  current_date: string;
  budget: number;
  wage_bill_m: number | null;
  dirty: boolean;
  save_name: string | null;
  league_position: number | null;
  standings: StandingRow[];
  next_fixture: FixtureInfo | null;
  match_ready: FixtureInfo | null;
  recent_results: FixtureInfo[];
  squad: {
    size: number;
    available: number;
    injured: InjuredPlayer[];
    average_rating: number | null;
  };
  news: NewsItem[];
  pending_event: PendingEvent | null;
  pending_events_count: number;
}

export interface SaveEntry {
  filename: string;
  club: string;
  league: string;
  budget: number;
  timestamp: string;
  note: string;
}

export interface CareerOptions {
  countries: { name: string; leagues: string[] }[];
  leagues: string[];
  clubs: { name: string; squad_size: number; budget: number }[];
}

export interface CareerPlayerSummary {
  id: string;
  index: number;
  name: string;
  position: string;
  formation_position: string | null;
  position_group: string;
  age: number | null;
  rating: number | null;
  potential: number | null;
  morale: number | null;
  captain: boolean;
  injured: boolean;
  injury_days: number | null;
  suspended: boolean;
  available: boolean;
  contract: {
    status: string | null;
    years_remaining: number | null;
    weekly_wage: number | null;
  };
}

export interface CareerSquadResponse {
  club: string;
  league: string;
  season_label: string | null;
  current_date: string;
  players: CareerPlayerSummary[];
  summary: {
    size: number;
    available: number;
    injured: number;
    suspended: number;
    average_rating: number | null;
  };
}

export interface PlayerDetail {
  summary: CareerPlayerSummary;
  attributes: Record<string, number>;
  preferred_foot: string | null;
  playstyles: string[];
  career: Record<string, unknown>;
}

export interface DepthBucket {
  total: number;
  available: number;
  injured: number;
}

export interface SquadDepth {
  groups: Record<string, DepthBucket>;
  by_position: Record<string, DepthBucket>;
}

export interface ComparisonResponse {
  first: PlayerDetail;
  second: PlayerDetail;
}

export interface AdvanceResult {
  advanced_days: number;
  date: string;
  ai_results: string[];
  ai_results_count: number;
  events: string[];
  match_ready: FixtureInfo | null;
  rollover: string[] | null;
  pending_events: number;
  note?: string;
}
