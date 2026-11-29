import React, { useEffect, useRef, useState } from "react";
import Plotly from "plotly.js-dist-min";
import { Search } from "lucide-react";
import { apiFetch } from "../services/api";
import type { PlayerItem, PlayerSeason } from "../types";

export function PlayersPage() {
  const [query, setQuery] = useState("");
  const [minRuns, setMinRuns] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [players, setPlayers] = useState<PlayerItem[]>([]);
  const [selected, setSelected] = useState<PlayerItem | null>(null);
  const [seasons, setSeasons] = useState<PlayerSeason[]>([]);
  const [cmpB, setCmpB] = useState<PlayerItem | null>(null);
  const seasonRef = useRef<HTMLDivElement>(null);

  const loadPlayers = async (p = 1) => {
    const params = new URLSearchParams({ page: String(p), page_size: "15", sort_by: "runs", sort_dir: "desc" });
    if (query.trim()) params.set("name", query.trim());
    if (minRuns.trim()) params.set("min_runs", minRuns.trim());
    const res = await apiFetch<{ total: number; items: PlayerItem[] }>(`/players?${params.toString()}`);
    setTotal(res.total);
    setPlayers(res.items);
    if (!selected && res.items.length) selectPlayer(res.items[0]);
    if (!cmpB && res.items.length > 1) setCmpB(res.items[1]);
  };

  const selectPlayer = async (p: PlayerItem) => {
    setSelected(p);
    const s = await apiFetch<PlayerSeason[]>(`/players/${p.id}/seasons`);
    setSeasons(s);
  };

  useEffect(() => {
    loadPlayers(page);
  }, [page]);

  useEffect(() => {
    if (!seasonRef.current || !seasons.length) return;
    Plotly.newPlot(
      seasonRef.current,
      [{ x: seasons.map((s) => s.season_year), y: seasons.map((s) => s.runs), type: "scatter", mode: "lines+markers", line: { color: "#f97316", width: 3 } }],
      { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: { color: "#e2e8f0" }, margin: { l: 45, r: 15, t: 15, b: 35 }, height: 240 },
      { responsive: true }
    );
  }, [seasons]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Player Intelligence &amp; Scouting</h1>
        <p className="text-sm text-slate-400">Filter 790+ IPL players from PostgreSQL/SQLite, inspect career profiles, and compare players.</p>
      </div>

      <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-52">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input placeholder="Search player name..." value={query} onChange={(e) => setQuery(e.target.value)} className="w-full bg-slate-900 border border-slate-700 rounded-xl pl-9 pr-3 py-2 text-sm" />
        </div>
        <input type="number" placeholder="Min Runs" value={minRuns} onChange={(e) => setMinRuns(e.target.value)} className="w-36 bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-sm" />
        <button onClick={() => { setPage(1); loadPlayers(1); }} className="px-4 py-2 bg-orange-500 hover:bg-orange-600 rounded-xl text-sm font-semibold text-white cursor-pointer">Search</button>
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-[#0b1630] border border-slate-800 rounded-2xl p-4 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-slate-400 border-b border-slate-800">
                <th className="py-2">Player</th><th>Team</th><th>Runs</th><th>Avg</th><th>SR</th><th>Wkts</th><th>Econ</th>
              </tr>
            </thead>
            <tbody>
              {players.map((p) => (
                <tr key={p.id} onClick={() => selectPlayer(p)} className={`border-b border-slate-800/60 cursor-pointer hover:bg-slate-800/50 ${selected?.id === p.id ? "bg-orange-500/10" : ""}`}>
                  <td className="py-2 font-semibold">{p.name}</td>
                  <td className="text-slate-400 text-xs">{p.primary_team || "-"}</td>
                  <td>{p.stats?.runs ?? 0}</td>
                  <td>{p.stats?.batting_average ?? "-"}</td>
                  <td>{p.stats?.strike_rate ?? 0}</td>
                  <td>{p.stats?.wickets ?? 0}</td>
                  <td>{p.stats?.economy ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="flex items-center justify-between mt-3 text-xs text-slate-400">
            <span>Total matching players: {total}</span>
            <div className="flex gap-2">
              <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="px-3 py-1 bg-slate-800 rounded disabled:opacity-40 cursor-pointer">Prev</button>
              <button disabled={page * 15 >= total} onClick={() => setPage(page + 1)} className="px-3 py-1 bg-slate-800 rounded disabled:opacity-40 cursor-pointer">Next</button>
            </div>
          </div>
        </div>

        <div className="bg-[#0b1630] border border-slate-800 rounded-2xl p-4 space-y-4">
          {selected ? (
            <>
              <div>
                <h2 className="text-lg font-bold text-orange-400">{selected.name}</h2>
                <div className="text-xs text-slate-400">{selected.full_name || selected.primary_team}</div>
                <div className="text-xs text-slate-400 mt-1">{selected.batting_style || ""} {selected.bowling_style ? `• ${selected.bowling_style}` : ""}</div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-sm">
                <div className="bg-slate-900/70 p-2.5 rounded-xl"><div className="text-[11px] text-slate-400">Runs</div><div className="font-bold">{selected.stats?.runs ?? 0}</div></div>
                <div className="bg-slate-900/70 p-2.5 rounded-xl"><div className="text-[11px] text-slate-400">Strike Rate</div><div className="font-bold">{selected.stats?.strike_rate ?? 0}</div></div>
                <div className="bg-slate-900/70 p-2.5 rounded-xl"><div className="text-[11px] text-slate-400">Wickets</div><div className="font-bold">{selected.stats?.wickets ?? 0}</div></div>
                <div className="bg-slate-900/70 p-2.5 rounded-xl"><div className="text-[11px] text-slate-400">Economy</div><div className="font-bold">{selected.stats?.economy ?? "-"}</div></div>
              </div>
              <div>
                <h3 className="text-xs uppercase text-slate-400 font-semibold mb-1">Season Runs Timeline</h3>
                <div ref={seasonRef} />
              </div>
              {cmpB && (
                <div className="pt-2 border-t border-slate-800 text-xs text-slate-400">
                  Quick Compare vs <strong>{cmpB.name}</strong>: {selected.stats?.runs ?? 0} vs {cmpB.stats?.runs ?? 0} runs
                </div>
              )}
            </>
          ) : (
            <div className="text-slate-400 text-sm">Select a player to inspect profile.</div>
          )}
        </div>
      </div>
    </div>
  );
}
