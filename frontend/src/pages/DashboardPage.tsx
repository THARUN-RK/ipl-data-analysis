import React, { useEffect, useRef, useState } from "react";
import Plotly from "plotly.js-dist-min";
import { Building2, Calendar, Database, Shield, Trophy, Users } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../services/api";

interface OverviewResponse {
  kpis: {
    total_players: number;
    total_matches: number;
    total_teams: number;
    total_seasons: number;
    available_player_statistics: number;
  };
  top_batsmen: { name: string; runs: number; strike_rate: number; average: number | null }[];
  top_bowlers: { name: string; wickets: number; economy: number | null; best_figures: string | null }[];
  season_matches: { season_year: number; matches: number }[];
}

export function DashboardPage() {
  const { activeFranchise } = useAuth();
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [error, setError] = useState("");
  const batRef = useRef<HTMLDivElement>(null);
  const seasonRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    apiFetch<OverviewResponse>("/analytics/overview").then(setData).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!data) return;
    if (batRef.current && data.top_batsmen.length) {
      const rev = [...data.top_batsmen].reverse();
      Plotly.newPlot(
        batRef.current,
        [{ x: rev.map((b) => b.runs), y: rev.map((b) => b.name), type: "bar", orientation: "h", marker: { color: "#f97316" } }],
        { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { color: "#e2e8f0" }, margin: { l: 110, r: 20, t: 20, b: 40 }, height: 340 },
        { responsive: true }
      );
    }
    if (seasonRef.current && data.season_matches.length) {
      Plotly.newPlot(
        seasonRef.current,
        [{ x: data.season_matches.map((s) => s.season_year), y: data.season_matches.map((s) => s.matches), type: "scatter", mode: "lines+markers", line: { color: "#38bdf8", width: 3 } }],
        { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { color: "#e2e8f0" }, margin: { l: 45, r: 20, t: 20, b: 40 }, height: 340 },
        { responsive: true }
      );
    }
  }, [data]);

  if (error) return <div className="p-4 bg-red-500/15 border border-red-500/40 rounded-xl text-red-300">{error}</div>;
  if (!data) return <div className="text-slate-400">Loading franchise intelligence...</div>;

  const cards = [
    { icon: Users, label: "Total Players", val: data.kpis.total_players.toLocaleString() },
    { icon: Trophy, label: "Total Matches", val: data.kpis.total_matches.toLocaleString() },
    { icon: Shield, label: "Total Teams", val: data.kpis.total_teams.toLocaleString() },
    { icon: Calendar, label: "Total Seasons", val: data.kpis.total_seasons.toLocaleString() },
    { icon: Database, label: "Player Stat Records", val: data.kpis.available_player_statistics.toLocaleString() },
    { icon: Building2, label: "Active Workspace", val: activeFranchise ? `${activeFranchise.short_code} (${activeFranchise.my_role})` : "None Selected" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Franchise Intelligence Dashboard</h1>
        <p className="text-sm text-slate-400">Real-time database KPIs and IPL performance leaders.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {cards.map((c) => (
          <div key={c.label} className="bg-[#0b1630] border border-slate-800 rounded-2xl p-4">
            <div className="flex items-center gap-2 text-xs text-slate-400 uppercase font-semibold mb-1">
              <c.icon className="w-4 h-4 text-orange-400" /> {c.label}
            </div>
            <div className="text-2xl font-bold text-slate-100">{c.val}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-4">
          <h3 className="font-semibold mb-2">Top 10 Run Scorers</h3>
          <div ref={batRef} />
        </div>
        <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-4">
          <h3 className="font-semibold mb-2">Matches Across Seasons</h3>
          <div ref={seasonRef} />
        </div>
      </div>
    </div>
  );
}
