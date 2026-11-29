export interface User {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  is_super_admin: boolean;
  created_at: string;
}

export interface Franchise {
  id: number;
  name: string;
  short_code: string;
  slug: string;
  home_city?: string | null;
  budget_cap_cr: number;
  owner_user_id: number;
  my_role?: string | null;
  created_at: string;
}

export interface FranchiseMember {
  user_id: number;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
}

export interface ScoutingReport {
  id: number;
  franchise_id: number;
  player_id: number;
  author_user_id: number;
  rating: number;
  summary: string;
  target_price_cr?: number | null;
  created_at: string;
}

export interface PlayerStats {
  matches: number;
  innings: number;
  runs: number;
  balls_faced: number;
  dismissals: number;
  highest_score: number;
  batting_average?: number | null;
  strike_rate: number;
  fours: number;
  sixes: number;
  fifties: number;
  hundreds: number;
  boundary_pct: number;
  wickets: number;
  overs_bowled: number;
  runs_conceded: number;
  economy?: number | null;
  bowling_average?: number | null;
  dot_ball_pct: number;
  best_figures?: string | null;
}

export interface PlayerItem {
  id: number;
  player_slug: string;
  name: string;
  full_name?: string | null;
  country?: string | null;
  playing_role?: string | null;
  batting_style?: string | null;
  bowling_style?: string | null;
  primary_team?: string | null;
  stats?: PlayerStats | null;
}

export interface PlayerSeason {
  season_year: number;
  team_name?: string | null;
  runs: number;
  balls_faced: number;
  wickets: number;
  runs_conceded: number;
}
