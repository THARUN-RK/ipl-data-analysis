/* IPL Cricket Data Mining & Analytics Platform (Plotly.js + Lucide + Dual Flask/Static Mode) */

const state = {
  page: "overview",
  meta: null,
  theme: localStorage.getItem("ipl_theme") || "dark",
  selectedPlayer: "V Kohli",
  selectedTeamA: "Mumbai Indians",
  selectedTeamB: "Chennai Super Kings",
};

const PAGE_LABELS = {
  overview: "Overview",
  predict: "Match Prediction",
  player: "Player Performance",
  compare: "Player Comparison",
  auction: "Auction Intelligence",
  xi: "Playing XI Optimizer",
  live: "Live Match Centre",
  commentary: "Commentator Assistant",
  forecast: "Player Forecasting",
  batting: "Batting Analytics",
  bowling: "Bowling Analytics",
  teams: "Team Performance",
  matches: "Match Analysis",
  venues: "Venue Analysis",
  mining: "Data Mining",
  quality: "Data Quality",
  preview: "Dataset Preview",
};

const $ = (id) => document.getElementById(id);
const _STATIC_CACHE = {};

function playerAvatarHtml(name, size = 56) {
  const safeName = String(name || "Player");
  const initials = safeName.split(" ").map((w) => w[0] || "").join("").slice(0, 2).toUpperCase() || "PL";
  const imgUrl = state.meta?.player_images?.[safeName] || "";
  const badgeStyle = `width:${size}px;height:${size}px;font-size:${Math.round(size * 0.34)}px;`;
  if (!imgUrl) {
    return `<div class="avatar-badge" style="${badgeStyle}">${initials}</div>`;
  }
  return `
    <img class="avatar-img" src="${imgUrl}" alt="${safeName}" style="width:${size}px;height:${size}px;"
         onerror="this.style.display='none';if(this.nextElementSibling)this.nextElementSibling.style.display='flex';" />
    <div class="avatar-badge" style="${badgeStyle}display:none;">${initials}</div>
  `;
}

function refreshIcons() {
  if (window.lucide) window.lucide.createIcons();
}

function setTheme(theme) {
  state.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("ipl_theme", theme);
  $("themeToggle").innerHTML = theme === "dark"
    ? `<i data-lucide="sun"></i> Light Mode`
    : `<i data-lucide="moon"></i> Dark Mode`;
  refreshIcons();
}

function getFilters() {
  const sMin = $("filterSeasonMin").value;
  const sMax = $("filterSeasonMax").value;
  const teams = Array.from($("filterTeams").selectedOptions).map((o) => o.value);
  const venues = Array.from($("filterVenues").selectedOptions).map((o) => o.value);
  return {
    season_min: sMin,
    season_max: sMax,
    teams: teams.join("|"),
    venues: venues.join("|"),
    min_runs: $("filterMinRuns").value,
    min_balls: $("filterMinBalls").value,
    min_overs: $("filterMinOvers").value,
  };
}

function buildQuery(extra = {}) {
  return new URLSearchParams({ ...getFilters(), ...extra }).toString();
}

function getFilterChips() {
  const f = getFilters();
  const chips = [];
  if (state.meta && (Number(f.season_min) !== state.meta.min_season || Number(f.season_max) !== state.meta.max_season)) {
    chips.push({ key: "seasons", label: `Seasons: ${f.season_min}–${f.season_max}` });
  }
  if (f.teams) {
    f.teams.split("|").forEach((t) => chips.push({ key: `team:${t}`, label: `Team: ${t}` }));
  }
  if (f.venues) {
    f.venues.split("|").forEach((v) => chips.push({ key: `venue:${v}`, label: `Venue: ${v}` }));
  }
  $("activeFilterCount").textContent = chips.length;
  return chips;
}

function clearSingleFilter(key) {
  if (key === "seasons" && state.meta) {
    $("filterSeasonMin").value = state.meta.min_season;
    $("filterSeasonMax").value = state.meta.max_season;
    $("lblSeasonMin").textContent = state.meta.min_season;
    $("lblSeasonMax").textContent = state.meta.max_season;
  } else if (key.startsWith("team:")) {
    const val = key.slice(5);
    Array.from($("filterTeams").options).forEach((o) => { if (o.value === val) o.selected = false; });
  } else if (key.startsWith("venue:")) {
    const val = key.slice(6);
    Array.from($("filterVenues").options).forEach((o) => { if (o.value === val) o.selected = false; });
  }
  loadPage();
}

function plotlyLayout(title, xTitle = "", yTitle = "", extra = {}) {
  const isDark = state.theme === "dark";
  const textColor = isDark ? "#f1f5f9" : "#0f172a";
  const gridColor = isDark ? "rgba(148,163,184,0.14)" : "rgba(15,23,42,0.10)";
  return {
    title: { text: title, font: { family: "Outfit, Inter, sans-serif", size: 15, color: textColor } },
    font: { family: "Inter, sans-serif", color: textColor, size: 12 },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    margin: { l: 55, r: 24, t: 48, b: 48 },
    height: 380,
    xaxis: { title: xTitle, gridcolor: gridColor, automargin: true },
    yaxis: { title: yTitle, gridcolor: gridColor, automargin: true },
    hoverlabel: { bgcolor: "#0b1630", font: { color: "#fff" } },
    ...extra,
  };
}

function chartCard(chartId, title, insightText = "") {
  return `
    <div class="card">
      <div class="card-head">
        <h3>${title}</h3>
        <div class="card-actions">
          <button class="icon-btn" onclick="exportChartPNG('${chartId}','${title.replace(/'/g, "")}')" title="Export PNG"><i data-lucide="download"></i></button>
          <button class="icon-btn" onclick="openFullscreenChart('${chartId}','${title.replace(/'/g, "")}')" title="Fullscreen"><i data-lucide="maximize-2"></i></button>
        </div>
      </div>
      <div id="${chartId}"></div>
      ${insightText ? `<div class="insight-box"><strong>Insight:</strong> ${insightText}</div>` : ""}
    </div>
  `;
}

window.exportChartPNG = function (chartId, title) {
  const el = $(chartId);
  if (el && el.data) {
    Plotly.downloadImage(el, { format: "png", width: 1100, height: 650, filename: title.toLowerCase().replace(/\s+/g, "_") });
  }
};

window.openFullscreenChart = function (chartId, title) {
  const el = $(chartId);
  if (!el || !el.data) return;
  $("modalTitle").textContent = title;
  $("chartModal").classList.remove("hidden");
  const layoutCopy = structuredClone(el.layout || {});
  layoutCopy.height = Math.round(window.innerHeight * 0.68);
  Plotly.newPlot("modalChartArea", el.data, layoutCopy, { responsive: true });
};

function renderHeader(title, desc) {
  const chips = getFilterChips();
  const chipsHtml = chips.length
    ? chips.map((c) => `<span class="chip">${c.label} <button class="chip-clear" data-clear="${c.key}">×</button></span>`).join("")
    : `<span class="chip">All Seasons (${state.meta.min_season}–${state.meta.max_season})</span>`;
  return `
    <div class="hero-banner">
      <div class="hero-top">
        <div>
          <div class="page-title">${title}</div>
          <div class="page-desc">${desc}</div>
        </div>
      </div>
      <div class="chip-row">${chipsHtml}</div>
    </div>
  `;
}

function renderKPIs(items) {
  return `<div class="kpi-grid">${items
    .map(
      (k) => `
    <div class="kpi-card">
      <div class="kpi-label"><i data-lucide="${k.icon || "activity"}"></i> ${k.label}</div>
      <div class="kpi-value" data-target="${k.raw ?? ""}">${k.value}</div>
      <div class="kpi-caption">${k.caption}</div>
    </div>`
    )
    .join("")}</div>`;
}

function animateKPIs() {
  document.querySelectorAll(".kpi-value[data-target]").forEach((el) => {
    const raw = Number(el.dataset.target);
    if (!Number.isFinite(raw) || raw <= 0) return;
    const isInt = Number.isInteger(raw);
    const steps = 18;
    let step = 0;
    const timer = setInterval(() => {
      step += 1;
      const val = (raw * step) / steps;
      el.textContent = isInt ? Math.round(val).toLocaleString() : val.toFixed(1);
      if (step >= steps) {
        el.textContent = isInt ? raw.toLocaleString() : raw.toFixed(1);
        clearInterval(timer);
      }
    }, 18);
  });
}

function renderSortableTable(containerId, rows, exportType = null, pageSize = 12) {
  const container = $(containerId);
  if (!container) return;
  if (!rows || !rows.length) {
    container.innerHTML = `<div class="banner info">No records match the current filter selection.</div>`;
    return;
  }
  const cols = Object.keys(rows[0]);
  let sortCol = null;
  let sortAsc = false;
  let page = 1;
  let search = "";

  const draw = () => {
    let filtered = rows;
    if (search) {
      const q = search.toLowerCase();
      filtered = rows.filter((r) => cols.some((c) => String(r[c] ?? "").toLowerCase().includes(q)));
    }
    if (sortCol) {
      filtered = [...filtered].sort((a, b) => {
        const va = a[sortCol], vb = b[sortCol];
        if (typeof va === "number" && typeof vb === "number") return sortAsc ? va - vb : vb - va;
        return sortAsc ? String(va ?? "").localeCompare(String(vb ?? "")) : String(vb ?? "").localeCompare(String(va ?? ""));
      });
    }
    const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
    if (page > totalPages) page = totalPages;
    const slice = filtered.slice((page - 1) * pageSize, page * pageSize);

    container.innerHTML = `
      <div class="table-toolbar">
        <input type="text" class="tbl-search" placeholder="Filter table..." value="${search}" style="padding:0.35rem 0.65rem;border-radius:8px;border:1px solid var(--border);background:var(--surface-alt);color:var(--text);font-size:0.82rem;" />
        ${exportType ? `<button class="btn-secondary tbl-dl" type="button"><i data-lucide="download"></i> Export CSV</button>` : ""}
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr>${cols.map((c) => `<th data-col="${c}">${c} ${sortCol === c ? (sortAsc ? "▲" : "▼") : ""}</th>`).join("")}</tr></thead>
          <tbody>${slice.map((r) => `<tr>${cols.map((c) => `<td>${r[c] ?? "-"}</td>`).join("")}</tr>`).join("")}</tbody>
        </table>
      </div>
      ${totalPages > 1 ? `
        <div class="pagination">
          <button class="btn-secondary pg-prev" ${page <= 1 ? "disabled" : ""}>Prev</button>
          <span>Page ${page} of ${totalPages} (${filtered.length} rows)</span>
          <button class="btn-secondary pg-next" ${page >= totalPages ? "disabled" : ""}>Next</button>
        </div>` : ""}
    `;
    refreshIcons();

    container.querySelector(".tbl-search").oninput = (e) => { search = e.target.value; page = 1; draw(); };
    container.querySelectorAll("th[data-col]").forEach((th) => {
      th.onclick = () => {
        const c = th.dataset.col;
        if (sortCol === c) sortAsc = !sortAsc; else { sortCol = c; sortAsc = false; }
        draw();
      };
    });
    const prev = container.querySelector(".pg-prev");
    const next = container.querySelector(".pg-next");
    if (prev) prev.onclick = () => { page--; draw(); };
    if (next) next.onclick = () => { page++; draw(); };

    const dlBtn = container.querySelector(".tbl-dl");
    if (dlBtn) {
      dlBtn.onclick = () => {
        if (!window.IPL_STATIC_MODE) {
          window.location.href = `/api/export/${exportType}?${buildQuery()}`;
          return;
        }
        const csv = [cols.join(","), ...filtered.map((r) => cols.map((c) => JSON.stringify(r[c] ?? "")).join(","))].join("\n");
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
        a.download = `ipl_${exportType}.csv`;
        a.click();
      };
    }
  };
  draw();
}

async function _loadStaticJson(name) {
  if (!_STATIC_CACHE[name]) {
    const res = await fetch(`data/${name}.json`);
    if (!res.ok) throw new Error(`Failed to load data/${name}.json`);
    _STATIC_CACHE[name] = await res.json();
  }
  return _STATIC_CACHE[name];
}

async function apiGet(path) {
  $("loadingBanner").classList.remove("hidden");
  try {
    if (window.IPL_STATIC_MODE) {
      const [endpoint, qs] = path.split("?");
      const params = new URLSearchParams(qs || "");
      if (endpoint === "/api/meta") return await _loadStaticJson("meta");
      if (endpoint === "/api/overview") {
        const ov = structuredClone(await _loadStaticJson("overview"));
        const sMin = parseInt(params.get("season_min") || "0", 10);
        const sMax = parseInt(params.get("season_max") || "9999", 10);
        if (sMin && sMax) ov.season_summary = ov.season_summary.filter((r) => r.season_year >= sMin && r.season_year <= sMax);
        return ov;
      }
      if (endpoint === "/api/player") {
        const pl = await _loadStaticJson("players");
        const rawName = (params.get("name") || "V Kohli").trim();
        if (pl.profiles[rawName]) return pl.profiles[rawName];
        const lower = rawName.toLowerCase();
        const keys = Object.keys(pl.profiles);
        const exactKey = keys.find((k) => k.toLowerCase() === lower);
        if (exactKey) return pl.profiles[exactKey];
        const partialKey = keys.find((k) => k.toLowerCase().includes(lower));
        return partialKey ? pl.profiles[partialKey] : pl.profiles[keys[0]];
      }
      if (endpoint === "/api/h2h") {
        const mode = params.get("mode") || "batters";
        const a = params.get("a"), b = params.get("b");
        if (mode === "batters") {
          const pl = await _loadStaticJson("players");
          if (!pl.batting_all[a] || !pl.batting_all[b]) return { empty: true };
          return { empty: false, mode: "batters", a: pl.batting_all[a], b: pl.batting_all[b] };
        } else {
          const tm = await _loadStaticJson("teams");
          const ra = tm.standings.find((t) => t.team === a);
          const rb = tm.standings.find((t) => t.team === b);
          if (!ra || !rb) return { empty: true };
          return { empty: false, mode: "teams", a: ra, b: rb };
        }
      }
      if (endpoint === "/api/batting") return await _loadStaticJson("batting");
      if (endpoint === "/api/bowling") return await _loadStaticJson("bowling");
      if (endpoint === "/api/teams") return await _loadStaticJson("teams");
      if (endpoint === "/api/matches") return await _loadStaticJson("matches");
      if (endpoint === "/api/mining") return await _loadStaticJson("mining");
      if (endpoint === "/api/quality") return await _loadStaticJson("quality");
      if (endpoint === "/api/preview") return await _loadStaticJson("preview");
      if (endpoint === "/api/intel/models") return (await _loadStaticJson("intelligence")).models;
      if (endpoint === "/api/intel/predict") {
        const intel = await _loadStaticJson("intelligence");
        const t1 = params.get("team1") || "Mumbai Indians";
        const t2 = params.get("team2") || "Chennai Super Kings";
        const tw = params.get("toss_winner") || t1;
        const td = params.get("toss_decision") || "field";
        const key = [t1, t2].sort().join("||");
        const h2h = intel.team_h2h?.[key] || { total: 0 };
        const w1 = h2h[t1] || 0;
        const w2 = h2h[t2] || 0;
        const f1 = intel.team_form?.[t1] ?? 50.0;
        const f2 = intel.team_form?.[t2] ?? 50.0;
        const h2hShare = h2h.total > 0 ? (w1 / h2h.total) * 100.0 : 50.0;
        const tossBoost = (tw === t1 ? 1.5 : -1.5) * (td === "field" ? 1.2 : 0.8);
        const rawP1 = Math.max(15, Math.min(85, 0.5 * h2hShare + 0.5 * (50 + (f1 - f2) * 0.45) + tossBoost));
        const p1 = +rawP1.toFixed(1);
        const p2 = +(100 - p1).toFixed(1);
        return {
          team1: t1,
          team2: t2,
          team1_win_prob: p1,
          team2_win_prob: p2,
          predicted_winner: p1 >= p2 ? t1 : t2,
          model_used: `${intel.models?.best_model_name || "Gradient Boosting"} (H2H + Form)`,
          h2h: { total: h2h.total || 0, team1_wins: w1, team2_wins: w2 },
          recent_form: { team1_last10_win_pct: f1, team2_last10_win_pct: f2 },
          disclaimer: intel.sample_prediction?.disclaimer || "Probabilities are statistical estimates, not guaranteed outcomes.",
        };
      }
      if (endpoint === "/api/intel/matchup") return (await _loadStaticJson("intelligence")).sample_matchup;
      if (endpoint === "/api/intel/auction") return (await _loadStaticJson("intelligence")).auction;
      if (endpoint === "/api/intel/xi") return (await _loadStaticJson("intelligence")).playing_xi;
      if (endpoint === "/api/intel/forecast") return (await _loadStaticJson("intelligence")).sample_forecast;
      if (endpoint === "/api/intel/commentary") {
        const intel = await _loadStaticJson("intelligence");
        const m = intel.sample_matchup;
        return {
          matchup: m,
          insights: [
            `${m.batter} vs ${m.bowler}: ${m.runs} runs off ${m.balls} balls (SR ${m.strike_rate}, ${m.dismissals} dismissal(s)).`,
            "Static preview mode: run local Flask/FastAPI server for any custom player/venue commentary lookup.",
          ],
        };
      }
      if (endpoint === "/api/intel/live") {
        const target = parseInt(params.get("target") || "185", 10);
        const score = parseInt(params.get("score") || "110", 10);
        const wickets = parseInt(params.get("wickets") || "3", 10);
        const balls = parseInt(params.get("balls") || "78", 10);
        const ballsRem = Math.max(120 - balls, 0);
        const runsReq = Math.max(target - score, 0);
        const crr = balls > 0 ? +(score / balls * 6).toFixed(2) : 0;
        const rrr = ballsRem > 0 ? +(runsReq / ballsRem * 6).toFixed(2) : 0;
        const z = (crr - rrr) * 0.45 + ((10 - wickets) - 4) * 0.35 + (ballsRem / 120) * 0.4;
        const prob = runsReq === 0 ? 100 : (ballsRem === 0 || wickets >= 10 ? 0 : +(100 / (1 + Math.exp(-z))).toFixed(1));
        return {
          mode: "MANUAL / SIMULATION MODE (Client-side)",
          target, current_score: score, wickets_lost: wickets,
          overs_bowled: `${Math.floor(balls / 6)}.${balls % 6}`,
          runs_required: runsReq, balls_remaining: ballsRem, crr, rrr,
          projected_score: balls > 0 ? Math.round(crr * 20) : 0,
          chasing_win_prob: prob, defending_win_prob: +(100 - prob).toFixed(1),
        };
      }
    }

    const res = await fetch(path);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "API request failed");
    return data;
  } finally {
    $("loadingBanner").classList.add("hidden");
  }
}

async function loadPage() {
  const root = $("pageRoot");
  if (!state.meta || !state.meta.ready) return;
  $("errorBanner").classList.add("hidden");
  $("breadcrumb").innerHTML = `IPL Analytics / <strong>${PAGE_LABELS[state.page] || state.page}</strong>`;

  try {
    if (state.page === "predict") {
      const teams = state.meta.teams;
      const venues = state.meta.venues;
      const models = await apiGet("/api/intel/models");
      root.innerHTML =
        renderHeader("AI Match Winner Prediction", "Multi-model chronological evaluation (Logistic Regression, Decision Tree, Random Forest, Gradient Boosting) with zero leakage.") +
        `<div class="card">
          <div class="controls-row">
            <select id="predT1">${teams.map((t, i) => `<option ${t === "Mumbai Indians" || i === 0 ? "selected" : ""}>${t}</option>`).join("")}</select>
            <strong>VS</strong>
            <select id="predT2">${teams.map((t, i) => `<option ${t === "Chennai Super Kings" || i === 1 ? "selected" : ""}>${t}</option>`).join("")}</select>
            <select id="predVenue">${venues.map((v) => `<option>${v}</option>`).join("")}</select>
            <select id="predTossWin"><option value="t1">Toss: Team 1</option><option value="t2">Toss: Team 2</option></select>
            <select id="predTossDec"><option value="field">Decision: Field</option><option value="bat">Decision: Bat</option></select>
            <button class="btn-primary" id="btnPredictMatch" type="button">Predict Match</button>
          </div>
          <div id="predResult"></div>
        </div>
        <div class="card"><h3>Model Comparison (Chronological 80/20 Split | Baseline Acc: ${((models.baseline_accuracy || 0) * 100).toFixed(1)}%)</h3><div id="predModelsTbl"></div></div>`;

      const runPred = async () => {
        const t1 = $("predT1").value, t2 = $("predT2").value, v = $("predVenue").value, td = $("predTossDec").value;
        if (t1 === t2) { $("predResult").innerHTML = `<div class="banner info">Please select two different teams to predict a match.</div>`; return; }
        const tw = $("predTossWin").value === "t2" ? t2 : t1;
        const p = await apiGet(`/api/intel/predict?team1=${encodeURIComponent(t1)}&team2=${encodeURIComponent(t2)}&venue=${encodeURIComponent(v)}&toss_winner=${encodeURIComponent(tw)}&toss_decision=${td}`);
        $("predResult").innerHTML = renderKPIs([
          { icon: "trophy", label: "Predicted Winner", value: p.predicted_winner, caption: `Model: ${p.model_used}` },
          { icon: "percent", label: p.team1, value: `${p.team1_win_prob}%`, caption: `Last 10 form: ${p.recent_form?.team1_last10_win_pct ?? 50}%` },
          { icon: "percent", label: p.team2, value: `${p.team2_win_prob}%`, caption: `Last 10 form: ${p.recent_form?.team2_last10_win_pct ?? 50}%` },
          { icon: "swords", label: "H2H Record", value: `${p.h2h?.team1_wins ?? 0} – ${p.h2h?.team2_wins ?? 0}`, caption: `${p.h2h?.total ?? 0} total matches` },
        ]) + `<div class="insight-box"><strong>Note:</strong> ${p.disclaimer}</div>`;
        refreshIcons();
      };
      $("btnPredictMatch").onclick = runPred;
      renderSortableTable("predModelsTbl", models.comparison || []);
      await runPred();
    }

    else if (state.page === "auction") {
      const d = await apiGet("/api/intel/auction");
      if (!window._simSquad) window._simSquad = [];
      if (!window._simPurse) window._simPurse = 120.0;
      const purse = window._simPurse;
      const spent = window._simSquad.reduce((acc, s) => acc + s.bid, 0);
      const remPurse = +(purse - spent).toFixed(2);
      const roleCounts = {
        Batter: window._simSquad.filter((s) => s.role === "Batter").length,
        "All-Rounder": window._simSquad.filter((s) => s.role === "All-Rounder").length,
        Bowler: window._simSquad.filter((s) => s.role === "Bowler").length,
      };
      root.innerHTML =
        renderHeader("Auction Intelligence & Simulator", "Statistical player valuation ranges, undervalued gem detection, and franchise purse simulator.") +
        renderKPIs([
          { icon: "wallet", label: "Initial Purse", value: `₹${purse} Cr`, caption: "Configurable franchise cap" },
          { icon: "coins", label: "Remaining Purse", value: `₹${remPurse.toFixed(1)} Cr`, caption: `Spent: ₹${spent.toFixed(1)} Cr` },
          { icon: "users", label: "Squad Size", value: `${window._simSquad.length} / 25`, caption: `Bat ${roleCounts.Batter} | AR ${roleCounts["All-Rounder"]} | Bowl ${roleCounts.Bowler}` },
          { icon: "sparkles", label: "Undervalued Gems", value: (d.undervalued || []).length, caption: "Efficiency-ranked targets" },
        ]) +
        `<div class="card">
          <h3>Simulate Player Purchase &amp; Franchise Purse</h3>
          <div class="controls-row">
            <label>Purse (₹ Cr): <input type="number" id="aucPurseInp" min="20" max="300" step="5" value="${purse}" style="width:85px;" /></label>
            <select id="aucPlayerSel">${(d.pool || []).map((p) => `<option value="${p.player}" data-role="${p.role}">${p.player} (${p.role}, Est: ₹${p.est_value_range})</option>`).join("")}</select>
            <input type="number" id="aucBidInp" min="0.2" max="50" step="0.5" value="4.0" style="width:95px;" />
            <button class="btn-primary" id="btnBuyPlayer" type="button">Buy Player (₹ Cr)</button>
            <button class="btn-secondary" id="btnClearSquad" type="button">Reset Squad</button>
          </div>
          <div id="aucSimMsg" style="font-size:0.84rem;color:var(--gold);margin-bottom:0.5rem;"></div>
          ${window._simSquad.length ? `<div id="aucSquadTbl"></div>` : `<div class="banner info">No players purchased yet. Select a player and bid amount above to simulate building your squad.</div>`}
        </div>
        ${chartCard("aucValChart", "Top 12 Players by Statistical Performance Rating")}
        <div class="grid-2">
          <div class="card"><h3>Undervalued Players Leaderboard</h3><div id="aucUnderTbl"></div></div>
          <div class="card"><h3>Full Scouting &amp; Valuation Pool</h3><div id="aucPoolTbl"></div></div>
        </div>
        <div class="insight-box"><strong>Disclaimer:</strong> ${d.disclaimer}</div>`;

      $("aucPurseInp").onchange = (e) => {
        const nextP = parseFloat(e.target.value || "120");
        if (nextP >= spent) { window._simPurse = nextP; loadPage(); }
      };
      $("btnBuyPlayer").onclick = () => {
        const sel = $("aucPlayerSel");
        const pl = sel.value;
        const role = sel.options[sel.selectedIndex]?.dataset.role || "Batter";
        const bid = parseFloat($("aucBidInp").value || "0");
        if (window._simSquad.length >= 25) { $("aucSimMsg").textContent = "Squad limit reached (25 players max)!"; return; }
        if (bid <= 0 || remPurse < bid) { $("aucSimMsg").textContent = `Invalid bid: ₹${bid} Cr exceeds remaining purse (₹${remPurse} Cr)!`; return; }
        if (window._simSquad.some((s) => s.player === pl)) { $("aucSimMsg").textContent = `${pl} is already in your simulated squad.`; return; }
        window._simSquad.push({ player: pl, role, bid });
        loadPage();
      };
      $("btnClearSquad").onclick = () => {
        if (window._simSquad.length && !globalThis.confirm("Reset simulated squad and restore full purse?")) return;
        window._simSquad = [];
        loadPage();
      };
      if (window._simSquad.length) renderSortableTable("aucSquadTbl", window._simSquad, null, 10);
      const top12Val = [...(d.pool || []).slice(0, 12)].reverse();
      Plotly.newPlot("aucValChart", [{ x: top12Val.map((p) => p.performance_rating), y: top12Val.map((p) => p.player), type: "bar", orientation: "h", marker: { color: "#f97316" } }], plotlyLayout("", "Performance Rating (0-100)", "Player"), { responsive: true });
      renderSortableTable("aucUnderTbl", d.undervalued || [], null, 8);
      renderSortableTable("aucPoolTbl", d.pool || [], null, 8);
    }

    else if (state.page === "xi") {
      const d = await apiGet("/api/intel/xi");
      root.innerHTML =
        renderHeader("Playing XI Optimizer", "Role-balanced 11-player selection (5 Batters, 2 All-Rounders, 4 Bowlers) from historical IPL performance.") +
        renderKPIs([
          { icon: "users", label: "Batters", value: d.composition?.batters ?? 0, caption: "Top & middle order" },
          { icon: "layers", label: "All-Rounders", value: d.composition?.all_rounders ?? 0, caption: "Dual-skill balance" },
          { icon: "target", label: "Bowlers", value: d.composition?.bowlers ?? 0, caption: "Powerplay & death" },
        ]) +
        `<div class="card"><h3>Recommended Playing XI (${d.team_context})</h3><div id="xiTbl"></div></div>`;
      renderSortableTable("xiTbl", d.playing_xi || [], null, 11);
    }

    else if (state.page === "live") {
      root.innerHTML =
        renderHeader("Live Match Centre & Win Probability", "Real-time chase probability calculator (MANUAL / SIMULATION MODE when no live external API key is configured).") +
        `<div class="card">
          <div class="controls-row">
            <label>Target: <input type="number" id="lvTarget" value="185" style="width:90px;" /></label>
            <label>Score: <input type="number" id="lvScore" value="110" style="width:90px;" /></label>
            <label>Wickets: <input type="number" id="lvWkts" min="0" max="10" value="3" style="width:70px;" /></label>
            <label>Balls Bowled: <input type="number" id="lvBalls" min="0" max="120" value="78" style="width:80px;" /></label>
            <button class="btn-primary" id="btnLiveCalc" type="button">Update Win Probability</button>
          </div>
          <div id="liveResult"></div>
          ${chartCard("liveProbChart", "Live Win Probability Split")}
        </div>`;
      const updateLive = async () => {
        const d = await apiGet(`/api/intel/live?target=${$("lvTarget").value}&score=${$("lvScore").value}&wickets=${$("lvWkts").value}&balls=${$("lvBalls").value}`);
        $("liveResult").innerHTML = `<div class="banner info">${d.mode}</div>` + renderKPIs([
          { icon: "trending-up", label: "Chasing Win %", value: `${d.chasing_win_prob}%`, caption: `Need ${d.runs_required} off ${d.balls_remaining} balls` },
          { icon: "shield", label: "Defending Win %", value: `${d.defending_win_prob}%`, caption: `Overs: ${d.overs_bowled}` },
          { icon: "gauge", label: "CRR / RRR", value: `${d.crr} / ${d.rrr}`, caption: `Projected: ${d.projected_score}` },
        ]);
        Plotly.newPlot("liveProbChart", [{ x: ["Chasing Team", "Defending Team"], y: [d.chasing_win_prob, d.defending_win_prob], type: "bar", marker: { color: ["#f97316", "#38bdf8"] } }], plotlyLayout("", "Side", "Win Probability (%)"), { responsive: true });
        refreshIcons();
      };
      $("btnLiveCalc").onclick = updateLive;
      await updateLive();
    }

    else if (state.page === "commentary") {
      const players = state.meta.players;
      root.innerHTML =
        renderHeader("Commentator Intelligence Assistant", "Instant data-verified batter vs bowler matchups and venue talking points.") +
        `<div class="card">
          <div class="controls-row">
            <select id="comBat">${players.map((p) => `<option ${p === "V Kohli" ? "selected" : ""}>${p}</option>`).join("")}</select>
            <span>vs</span>
            <select id="comBowl">${players.map((p) => `<option ${p === "JJ Bumrah" ? "selected" : ""}>${p}</option>`).join("")}</select>
            <button class="btn-primary" id="btnGenCom" type="button">Generate Insights</button>
          </div>
          <div id="comBody"></div>
        </div>`;
      const loadCom = async () => {
        const d = await apiGet(`/api/intel/commentary?batter=${encodeURIComponent($("comBat").value)}&bowler=${encodeURIComponent($("comBowl").value)}`);
        const m = d.matchup || {};
        $("comBody").innerHTML = renderKPIs([
          { icon: "flame", label: "Matchup Runs", value: `${m.runs ?? 0} (${m.balls ?? 0}b)`, caption: `SR: ${m.strike_rate ?? 0}` },
          { icon: "target", label: "Dismissals", value: m.dismissals ?? 0, caption: `Dot %: ${m.dot_pct ?? 0}%` },
          { icon: "zap", label: "4s / 6s", value: `${m.fours ?? 0} / ${m.sixes ?? 0}`, caption: m.note || "" },
        ]) + (d.insights || []).map((ins) => `<div class="insight-box">🎙️ ${ins}</div>`).join("");
        refreshIcons();
      };
      $("btnGenCom").onclick = loadCom;
      await loadCom();
    }

    else if (state.page === "forecast") {
      const players = state.meta.players;
      root.innerHTML =
        renderHeader("Player Performance Forecasting", "Time-aware Ridge regression forecast for next match and next 5 matches with uncertainty MAE.") +
        `<div class="card">
          <div class="controls-row">
            <select id="fcPlayer">${players.map((p) => `<option ${p === "V Kohli" ? "selected" : ""}>${p}</option>`).join("")}</select>
            <button class="btn-primary" id="btnForecast" type="button">Forecast Performance</button>
          </div>
          <div id="fcBody"></div>
        </div>`;
      const loadFc = async () => {
        const d = await apiGet(`/api/intel/forecast?player=${encodeURIComponent($("fcPlayer").value)}`);
        if (d.error) { $("fcBody").innerHTML = `<div class="banner info">${d.error}</div>`; return; }
        $("fcBody").innerHTML = renderKPIs([
          { icon: "trending-up", label: "Next Match Exp.", value: `${d.expected_next_match_runs} runs`, caption: `Career Avg: ${d.career_avg_per_innings}` },
          { icon: "calendar", label: "Next 5 Matches", value: `${d.expected_next_5_matches_runs} runs`, caption: `${d.innings_analyzed} innings analyzed` },
          { icon: "alert-circle", label: "Uncertainty (MAE)", value: `±${d.uncertainty_mae}`, caption: "Runs per innings" },
        ]) + `<div class="insight-box"><strong>Uncertainty Notice:</strong> ${d.uncertainty_note}</div>`;
        refreshIcons();
      };
      $("btnForecast").onclick = loadFc;
      await loadFc();
    }

    else if (state.page === "overview") {
      const d = await apiGet(`/api/overview?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("IPL Analytics Overview", "No matches match current filters.") + `<div class="banner info">Try widening the season range or resetting filters.</div>`; return; }
      const k = d.kpis;
      root.innerHTML =
        renderHeader("IPL Analytics Overview", "Comprehensive season trends, franchise dominance, batting/bowling leaders, and cricket-accurate KPIs.") +
        renderKPIs([
          { icon: "calendar", label: "Matches", value: k.matches.toLocaleString(), raw: k.matches, caption: `${k.seasons} Seasons (${k.season_range})` },
          { icon: "shield", label: "Teams", value: k.teams, raw: k.teams, caption: `${k.total_players ?? "-"} Players` },
          { icon: "flame", label: "Total Runs", value: k.total_runs.toLocaleString(), raw: k.total_runs, caption: `Avg ${k.avg_runs_per_match} / match` },
          { icon: "target", label: "Total Wickets", value: (k.total_wickets ?? 0).toLocaleString(), raw: k.total_wickets ?? 0, caption: `Top: ${k.top_bowler ?? "-"} (${k.top_wickets ?? 0})` },
          { icon: "zap", label: "Sixes / Fours", value: k.sixes.toLocaleString(), raw: k.sixes, caption: `${k.fours.toLocaleString()} Fours` },
          { icon: "crown", label: "Top Scorer", value: k.top_scorer, caption: `${k.top_runs.toLocaleString()} runs` },
        ]) +
        `<div class="grid-2">
          ${chartCard("ovSeasonRuns", "Runs Scored Across Seasons")}
          ${chartCard("ovSeasonMatches", "Matches Played Per Season")}
        </div>
        <div class="grid-2">
          ${chartCard("ovTeams", "Team Wins Leaderboard")}
          ${chartCard("ovToss", "Toss Decision Split")}
        </div>
        <div class="grid-2">
          ${chartCard("ovTopBat", "Top 5 Batting Performers")}
          ${chartCard("ovTopBowl", "Top 5 Bowling Performers")}
        </div>`;

      const ss = d.season_summary;
      Plotly.newPlot("ovSeasonRuns", [{ x: ss.map((r) => r.season_year), y: ss.map((r) => r.total_runs), type: "scatter", mode: "lines+markers", line: { color: "#f97316", width: 3 }, fill: "tozeroy", fillcolor: "rgba(249,115,22,0.12)" }], plotlyLayout("", "Season", "Total Runs"), { responsive: true });
      Plotly.newPlot("ovSeasonMatches", [{ x: ss.map((r) => r.season_year), y: ss.map((r) => r.matches), type: "bar", marker: { color: "#38bdf8" } }], plotlyLayout("", "Season", "Matches"), { responsive: true });

      const tw = [...d.team_wins].reverse();
      Plotly.newPlot("ovTeams", [{ x: tw.map((r) => r.wins), y: tw.map((r) => r.team), type: "bar", orientation: "h", marker: { color: tw.map((r) => state.meta.team_colors[r.team] || "#f97316") } }], plotlyLayout("", "Wins", "Franchise"), { responsive: true });

      const td = d.toss_decisions;
      Plotly.newPlot("ovToss", [{ labels: td.map((r) => r.toss_decision), values: td.map((r) => r.matches), type: "pie", hole: 0.48, marker: { colors: ["#f97316", "#38bdf8"] } }], plotlyLayout("", "", "", { annotations: [{ text: `${d.overall_toss_win_pct}%<br>Toss Win`, showarrow: false, font: { size: 13 } }] }), { responsive: true });

      const tb = [...(d.top_batsmen_mini || [])].reverse();
      Plotly.newPlot("ovTopBat", [{ x: tb.map((r) => r.runs), y: tb.map((r) => r.batter), type: "bar", orientation: "h", marker: { color: "#facc15" } }], plotlyLayout("", "Runs", "Batter"), { responsive: true });

      const tbo = [...(d.top_bowlers_mini || [])].reverse();
      Plotly.newPlot("ovTopBowl", [{ x: tbo.map((r) => r.wickets), y: tbo.map((r) => r.bowler), type: "bar", orientation: "h", marker: { color: "#10b981" } }], plotlyLayout("", "Wickets", "Bowler"), { responsive: true });

      animateKPIs();
    }

    else if (state.page === "player") {
      const players = state.meta.players;
      const defPlayer = players.includes(state.selectedPlayer) ? state.selectedPlayer : players[0];
      root.innerHTML =
        renderHeader("Player Performance", "Search any IPL player to inspect batting/bowling career metrics and season-by-season trajectory.") +
        `<div class="card">
          <div class="controls-row">
            <label>Search Player:
              <input list="playerDatalist" id="inpPlayerSearch" value="${defPlayer}" placeholder="Type player name..." />
              <datalist id="playerDatalist">${players.map((p) => `<option value="${p}">`).join("")}</datalist>
            </label>
            <button class="btn-primary" id="btnLoadPlayer" type="button">View Profile</button>
          </div>
          <div id="playerProfileCard"></div>
          <div id="playerKpis"></div>
          ${chartCard("playerChart", "Season-Wise Performance Timeline")}
        </div>
        <div class="grid-2">
          <div class="card"><h3>Top 10 Batsmen</h3><div id="ppTopBat"></div></div>
          <div class="card"><h3>Top 10 Bowlers</h3><div id="ppTopBowl"></div></div>
        </div>`;

      const loadProfile = async (name) => {
        const q = String(name || "").trim();
        const matched = players.find((pl) => pl.toLowerCase() === q.toLowerCase()) || players.find((pl) => pl.toLowerCase().includes(q.toLowerCase())) || defPlayer;
        state.selectedPlayer = matched;
        $("inpPlayerSearch").value = matched;
        const pd = await apiGet(`/api/player?${buildQuery({ name: matched })}`);
        if (!pd || !pd.profile) return;
        const p = pd.profile;
        const roleTag = (p.runs >= 500 && p.wickets >= 25) ? "All-Rounder" : (p.wickets >= 30 ? "Specialist Bowler" : "Specialist Batter");
        const savedNote = localStorage.getItem(`ipl_scout_${p.name}`) || "";
        $("playerProfileCard").innerHTML = `
          <div class="player-profile-card">
            ${playerAvatarHtml(p.name, 68)}
            <div>
              <h2 style="margin:0;">${p.name} <span class="chip" style="vertical-align:middle;">${roleTag}</span></h2>
              <div style="color:var(--text-muted);font-size:0.86rem;">Highest Score: <strong>${p.highest_score}</strong> &bull; Overs Bowled: <strong>${p.overs}</strong></div>
            </div>
          </div>
          <div class="controls-row" style="margin-bottom:0.75rem;">
            <input type="text" id="scoutNoteInp" value="${savedNote.replace(/"/g, "&quot;")}" placeholder="Add private scouting note for ${p.name}..." style="flex:1;min-width:220px;" />
            <button class="btn-secondary" id="btnSaveScoutNote" type="button">Save Scout Note</button>
          </div>`;
        $("btnSaveScoutNote").onclick = () => {
          localStorage.setItem(`ipl_scout_${p.name}`, $("scoutNoteInp").value);
          $("btnSaveScoutNote").textContent = "Saved ✓";
          setTimeout(() => ($("btnSaveScoutNote").textContent = "Save Scout Note"), 1500);
        };
        $("playerKpis").innerHTML = renderKPIs([
          { icon: "calendar", label: "Matches", value: p.matches ?? "-", caption: `HS: ${p.highest_score ?? 0}` },
          { icon: "flame", label: "Batting Runs", value: (p.runs ?? 0).toLocaleString(), caption: `Avg: ${p.average ?? "N/A"} | SR: ${p.strike_rate ?? 0}` },
          { icon: "award", label: "100s / 50s & 4s/6s", value: `${p.hundreds ?? 0} / ${p.fifties ?? 0}`, caption: `4s: ${p.fours ?? 0} | 6s: ${p.sixes ?? 0}` },
          { icon: "target", label: "Bowling Wickets", value: p.wickets ?? 0, caption: `Best: ${p.best_figures ?? "-"} | Overs: ${p.overs ?? 0}` },
          { icon: "gauge", label: "Bowling Econ / Avg", value: p.economy ?? "N/A", caption: `Bowl Avg: ${p.bowling_average ?? "N/A"} | SR: ${p.bowling_strike_rate ?? "N/A"}` },
        ]);
        const traces = [];
        if (pd.season_batting.length) traces.push({ x: pd.season_batting.map((r) => r.season_year), y: pd.season_batting.map((r) => r.runs), name: "Runs", type: "scatter", mode: "lines+markers", line: { color: "#f97316", width: 3 } });
        if (pd.season_bowling.some((r) => r.wickets > 0)) traces.push({ x: pd.season_bowling.map((r) => r.season_year), y: pd.season_bowling.map((r) => r.wickets), name: "Wickets", type: "bar", yaxis: "y2", marker: { color: "#38bdf8", opacity: 0.65 } });
        Plotly.newPlot("playerChart", traces, plotlyLayout("", "Season", "Runs", { yaxis2: { title: "Wickets", overlaying: "y", side: "right" } }), { responsive: true });
        refreshIcons();
      };

      $("btnLoadPlayer").onclick = () => loadProfile($("inpPlayerSearch").value.trim() || defPlayer);
      $("inpPlayerSearch").onchange = (e) => loadProfile(e.target.value);
      $("inpPlayerSearch").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); loadProfile(e.target.value); } };
      await loadProfile(defPlayer);

      const batD = await apiGet(`/api/batting?${buildQuery()}`);
      const bowlD = await apiGet(`/api/bowling?${buildQuery()}`);
      renderSortableTable("ppTopBat", (batD.top_scorers || []).map((r) => ({ batter: r.batter, runs: r.runs, avg: r.average, sr: r.strike_rate })));
      renderSortableTable("ppTopBowl", (bowlD.most_wickets || []).map((r) => ({ bowler: r.bowler, wickets: r.wickets, econ: r.economy, best: r.best_figures })));
    }

    else if (state.page === "compare") {
      const players = state.meta.players;
      root.innerHTML =
        renderHeader("Player Comparison", "Side-by-side radar, bar comparison, and career metrics for any two IPL players.") +
        `<div class="card">
          <div class="controls-row">
            <select id="cmpA">${players.map((p, i) => `<option ${p === "V Kohli" ? "selected" : i === 0 ? "selected" : ""}>${p}</option>`).join("")}</select>
            <strong>VS</strong>
            <select id="cmpB">${players.map((p, i) => `<option ${p === "RG Sharma" ? "selected" : i === 1 ? "selected" : ""}>${p}</option>`).join("")}</select>
            <button class="btn-primary" id="btnCmp" type="button">Compare Players</button>
          </div>
          <div id="cmpCards"></div>
          <div class="grid-2">
            ${chartCard("cmpRadar", "Normalized Performance Radar")}
            ${chartCard("cmpBar", "Direct Metric Comparison")}
          </div>
        </div>`;

      const runCmp = async () => {
        const a = $("cmpA").value, b = $("cmpB").value;
        const [pa, pb] = await Promise.all([
          apiGet(`/api/player?${buildQuery({ name: a })}`),
          apiGet(`/api/player?${buildQuery({ name: b })}`),
        ]);
        const A = pa.profile, B = pb.profile;
        $("cmpCards").innerHTML = `
          <div class="leader-strip">
            <div class="leader-card">${playerAvatarHtml(A.name, 56)}<div><div style="font-weight:700;">${A.name}</div><div style="font-size:0.8rem;color:var(--text-muted);">${A.runs.toLocaleString()} runs &bull; ${A.wickets} wkts</div></div></div>
            <div class="leader-card">${playerAvatarHtml(B.name, 56)}<div><div style="font-weight:700;">${B.name}</div><div style="font-size:0.8rem;color:var(--text-muted);">${B.runs.toLocaleString()} runs &bull; ${B.wickets} wkts</div></div></div>
          </div>` + renderKPIs([
          { icon: "flame", label: "Runs", value: `${A.runs} vs ${B.runs}`, caption: `${A.name} vs ${B.name}` },
          { icon: "trending-up", label: "Average", value: `${A.average ?? "-"} vs ${B.average ?? "-"}`, caption: `SR: ${A.strike_rate} vs ${B.strike_rate}` },
          { icon: "zap", label: "Sixes", value: `${A.sixes} vs ${B.sixes}`, caption: `4s: ${A.fours} vs ${B.fours}` },
          { icon: "target", label: "Wickets", value: `${A.wickets} vs ${B.wickets}`, caption: `Econ: ${A.economy ?? "-"} vs ${B.economy ?? "-"}` },
        ]);
        const cats = ["Runs", "Avg", "Strike Rate", "Sixes", "Wickets"];
        const vA = [A.runs, A.average || 0, A.strike_rate, A.sixes, A.wickets];
        const vB = [B.runs, B.average || 0, B.strike_rate, B.sixes, B.wickets];
        const maxs = vA.map((v, i) => Math.max(v, vB[i], 1));
        Plotly.newPlot("cmpRadar", [
          { type: "scatterpolar", r: vA.map((v, i) => (v / maxs[i]) * 100), theta: cats, fill: "toself", name: A.name, line: { color: "#f97316" } },
          { type: "scatterpolar", r: vB.map((v, i) => (v / maxs[i]) * 100), theta: cats, fill: "toself", name: B.name, line: { color: "#38bdf8" } },
        ], plotlyLayout(""), { responsive: true });

        Plotly.newPlot("cmpBar", [
          { x: ["Runs", "Fours", "Sixes", "Wickets"], y: [A.runs, A.fours, A.sixes, A.wickets], name: A.name, type: "bar", marker: { color: "#f97316" } },
          { x: ["Runs", "Fours", "Sixes", "Wickets"], y: [B.runs, B.fours, B.sixes, B.wickets], name: B.name, type: "bar", marker: { color: "#38bdf8" } },
        ], plotlyLayout("", "Metric", "Value", { barmode: "group" }), { responsive: true });
        refreshIcons();
      };
      $("btnCmp").onclick = runCmp;
      await runCmp();
    }

    else if (state.page === "batting") {
      const d = await apiGet(`/api/batting?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Batting Analytics", "No data."); return; }
      const top3Bat = (d.top_scorers || []).slice(0, 3);
      root.innerHTML =
        renderHeader("Batting Analytics", "Orange Cap history, runs by over, centuries/half-centuries, and cricket-rule batting leaderboards.") +
        `<div class="leader-strip">${top3Bat.map((row, idx) => `
          <div class="leader-card">
            ${playerAvatarHtml(row?.batter, 52)}
            <div>
              <div style="font-size:0.72rem;color:var(--gold);font-weight:700;">#${idx + 1} BATTER</div>
              <div style="font-weight:700;">${row?.batter ?? "-"}</div>
              <div style="font-size:0.8rem;color:var(--text-muted);">${(row?.runs ?? 0).toLocaleString()} runs &bull; SR ${row?.strike_rate ?? 0}</div>
            </div>
          </div>`).join("")}</div>
        <div class="tabs" id="batTabs">
          <button class="tab-btn active" data-k="top_scorers">Top Runs</button>
          <button class="tab-btn" data-k="highest_scores">Highest Scores</button>
          <button class="tab-btn" data-k="best_averages">Best Averages</button>
          <button class="tab-btn" data-k="highest_sr">Highest SR</button>
          <button class="tab-btn" data-k="most_sixes">Most Sixes</button>
          <button class="tab-btn" data-k="most_fours">Most Fours</button>
          <button class="tab-btn" data-k="most_hundreds">100s &amp; 50s</button>
          <button class="tab-btn" data-k="orange_cap">Orange Cap</button>
        </div>
        <div class="grid-2">
          ${chartCard("batChart", "Leaderboard Chart")}
          ${chartCard("batOverChart", "Runs & Run Rate by Over (1–20)")}
        </div>
        <div class="grid-2">
          ${chartCard("batPhaseChart", "Phase-Wise Batting (Powerplay / Middle / Death)")}
          <div class="card"><h3>Batting Leaderboard Table</h3><div id="batTable"></div></div>
        </div>`;

      const rbo = Array.isArray(d.runs_by_over) ? d.runs_by_over.filter(Boolean) : [];
      Plotly.newPlot("batOverChart", [
        { x: rbo.map((overRow) => overRow?.over_num ?? 0), y: rbo.map((overRow) => overRow?.avg_runs ?? 0), name: "Avg Runs/Over", type: "scatter", mode: "lines+markers", line: { color: "#facc15", width: 3 } },
      ], plotlyLayout("", "Over", "Runs per Over"), { responsive: true });

      const bp = Array.isArray(d.batting_phase) ? d.batting_phase.filter(Boolean) : [];
      if (bp.length) {
        Plotly.newPlot("batPhaseChart", [
          { x: bp.map((row) => row.match_phase), y: bp.map((row) => row.strike_rate), name: "Strike Rate", type: "bar", marker: { color: "#f97316" } },
          { x: bp.map((row) => row.match_phase), y: bp.map((row) => row.boundary_pct), name: "Boundary %", type: "bar", marker: { color: "#38bdf8" } },
        ], plotlyLayout("", "Match Phase", "Rate / %", { barmode: "group" }), { responsive: true });
      }

      const showBatTab = (key) => {
        const rows = Array.isArray(d[key]) ? d[key].filter(Boolean) : [];
        const metricMap = { top_scorers: "runs", highest_scores: "runs", best_averages: "average", highest_sr: "strike_rate", most_sixes: "sixes", most_fours: "fours", most_hundreds: "hundreds", orange_cap: "runs" };
        const m = metricMap[key] || "runs";
        const yCol = key === "orange_cap" ? "season_year" : "batter";
        const sorted = [...rows].reverse();
        Plotly.newPlot("batChart", [{ x: sorted.map((row) => row?.[m] ?? 0), y: sorted.map((row) => String(row?.[yCol] ?? "-")), type: "bar", orientation: "h", marker: { color: "#f97316" } }], plotlyLayout("", m.toUpperCase(), yCol), { responsive: true });
        renderSortableTable("batTable", rows, "batting");
      };
      $("batTabs").onclick = (e) => {
        if (!e.target.dataset.k) return;
        document.querySelectorAll("#batTabs .tab-btn").forEach((b) => b.classList.remove("active"));
        e.target.classList.add("active");
        showBatTab(e.target.dataset.k);
      };
      showBatTab("top_scorers");
    }

    else if (state.page === "bowling") {
      const d = await apiGet(`/api/bowling?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Bowling Analytics", "No data."); return; }
      const top3Bowl = (d.most_wickets || []).slice(0, 3);
      root.innerHTML =
        renderHeader("Bowling Analytics", "Purple Cap winners, dot-ball %, wicket dismissal distribution, and phase economy.") +
        `<div class="leader-strip">${top3Bowl.map((row, idx) => `
          <div class="leader-card">
            ${playerAvatarHtml(row?.bowler, 52)}
            <div>
              <div style="font-size:0.72rem;color:var(--secondary);font-weight:700;">#${idx + 1} BOWLER</div>
              <div style="font-weight:700;">${row?.bowler ?? "-"}</div>
              <div style="font-size:0.8rem;color:var(--text-muted);">${row?.wickets ?? 0} wkts &bull; Econ ${row?.economy ?? "-"}</div>
            </div>
          </div>`).join("")}</div>
        <div class="tabs" id="bowlTabs">
          <button class="tab-btn active" data-k="most_wickets">Most Wickets</button>
          <button class="tab-btn" data-k="best_economy">Best Economy</button>
          <button class="tab-btn" data-k="best_figures">Best Figures</button>
          <button class="tab-btn" data-k="purple_cap">Purple Cap</button>
        </div>
        <div class="grid-2">
          ${chartCard("bowlMainChart", "Bowling Leaderboard")}
          ${chartCard("bowlWktDist", "Wicket Distribution by Dismissal Type")}
        </div>
        <div class="grid-2">
          ${chartCard("bowlPhase", "Economy by Match Phase")}
          ${chartCard("bowlSeasonChart", "Total Wickets by Season")}
        </div>
        <div class="card"><h3>Detailed Bowling Table</h3><div id="bowlTable"></div></div>`;

      const wd = d.wicket_distribution || [];
      Plotly.newPlot("bowlWktDist", [{ labels: wd.map((row) => row.dismissal_kind), values: wd.map((row) => row.count), type: "pie", hole: 0.45 }], plotlyLayout(""), { responsive: true });
      const p = d.phase_economy || [];
      Plotly.newPlot("bowlPhase", [{ x: p.map((row) => row.match_phase), y: p.map((row) => row.economy), type: "bar", marker: { color: ["#38bdf8", "#facc15", "#f97316"] } }], plotlyLayout("", "Phase", "Economy (RPO)"), { responsive: true });
      const stW = Array.isArray(d.season_trends) ? d.season_trends.filter(Boolean) : [];
      if (stW.length) {
        Plotly.newPlot("bowlSeasonChart", [{ x: stW.map((row) => row.season_year), y: stW.map((row) => row.wickets), type: "scatter", mode: "lines+markers", line: { color: "#10b981", width: 3 } }], plotlyLayout("", "Season", "Bowler Wickets"), { responsive: true });
      }

      const showBowlTab = (key) => {
        const rows = d[key] || [];
        const mMap = { most_wickets: "wickets", best_economy: "economy", best_figures: "wickets", purple_cap: "wickets" };
        const yCol = key === "purple_cap" ? "season_year" : "bowler";
        const sorted = [...rows].reverse();
        Plotly.newPlot("bowlMainChart", [{ x: sorted.map((r) => r[mMap[key]]), y: sorted.map((r) => String(r[yCol])), type: "bar", orientation: "h", marker: { color: "#10b981" } }], plotlyLayout("", mMap[key].toUpperCase(), yCol), { responsive: true });
        renderSortableTable("bowlTable", rows, "bowling", 8);
      };
      $("bowlTabs").onclick = (e) => {
        if (!e.target.dataset.k) return;
        document.querySelectorAll("#bowlTabs .tab-btn").forEach((b) => b.classList.remove("active"));
        e.target.classList.add("active");
        showBowlTab(e.target.dataset.k);
      };
      showBowlTab("most_wickets");
    }

    else if (state.page === "teams") {
      const d = await apiGet(`/api/teams?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Team Performance", "No data."); return; }
      const teams = d.standings.map((t) => t.team);
      root.innerHTML =
        renderHeader("Team Performance", "Franchise standings, titles, season win-% heatmap, and 2-team head-to-head radar.") +
        `<div class="grid-2">
          ${chartCard("teamStandings", "Franchise Win Percentage")}
          ${chartCard("teamHeatmap", "Team × Season Win % Heatmap")}
        </div>
        <div class="card">
          <h3>⚔️ Team Head-to-Head &amp; Radar</h3>
          <div class="controls-row">
            <select id="tCmpA">${teams.map((t, i) => `<option ${i === 0 ? "selected" : ""}>${t}</option>`).join("")}</select>
            <strong>VS</strong>
            <select id="tCmpB">${teams.map((t, i) => `<option ${i === 1 ? "selected" : ""}>${t}</option>`).join("")}</select>
            <button class="btn-primary" id="btnTeamCmp" type="button">Compare Teams</button>
          </div>
          <div id="teamH2HRadar"></div>
        </div>
        <div class="card"><h3>Franchise Standings</h3><div id="teamTable"></div></div>`;

      const stRev = [...d.standings].reverse();
      Plotly.newPlot("teamStandings", [{ x: stRev.map((r) => r.win_pct), y: stRev.map((r) => r.team), type: "bar", orientation: "h", marker: { color: stRev.map((r) => state.meta.team_colors[r.team] || "#f97316") } }], plotlyLayout("", "Win %", "Team"), { responsive: true });

      const ts = d.team_season || [];
      if (ts.length) {
        const seasons = [...new Set(ts.map((r) => r.season_year))].sort((a, b) => a - b);
        const tNames = [...new Set(ts.map((r) => r.team))].sort();
        const z = tNames.map((t) => seasons.map((s) => {
          const hit = ts.find((r) => r.team === t && r.season_year === s);
          return hit ? hit.win_pct : null;
        }));
        Plotly.newPlot("teamHeatmap", [{ z, x: seasons, y: tNames, type: "heatmap", colorscale: "YlOrRd" }], plotlyLayout("", "Season", "Franchise"), { responsive: true });
      }

      const drawTeamRadar = () => {
        const a = d.standings.find((t) => t.team === $("tCmpA").value);
        const b = d.standings.find((t) => t.team === $("tCmpB").value);
        if (!a || !b) return;
        const cats = ["Matches", "Wins", "Win %", "Titles"];
        const vA = [a.matches_played, a.wins, a.win_pct, a.titles];
        const vB = [b.matches_played, b.wins, b.win_pct, b.titles];
        const maxs = vA.map((v, i) => Math.max(v, vB[i], 1));
        Plotly.newPlot("teamH2HRadar", [
          { type: "scatterpolar", r: vA.map((v, i) => (v / maxs[i]) * 100), theta: cats, fill: "toself", name: a.team, line: { color: state.meta.team_colors[a.team] || "#f97316" } },
          { type: "scatterpolar", r: vB.map((v, i) => (v / maxs[i]) * 100), theta: cats, fill: "toself", name: b.team, line: { color: state.meta.team_colors[b.team] || "#38bdf8" } },
        ], plotlyLayout(`${a.team} vs ${b.team}`), { responsive: true });
      };
      $("btnTeamCmp").onclick = drawTeamRadar;
      drawTeamRadar();
      renderSortableTable("teamTable", d.standings, "teams");
    }

    else if (state.page === "matches") {
      const d = await apiGet(`/api/matches?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Match Analysis", "No data."); return; }
      root.innerHTML =
        renderHeader("Match Analysis", "Winning margins, highest-scoring matches, season champions, and searchable match history.") +
        `<div class="grid-2">
          ${chartCard("matchMargin", "Winning Margin Distribution (Runs)")}
          ${chartCard("matchWktMargin", "Winning Margin Distribution (Wickets)")}
        </div>
        <div class="card"><h3>Searchable Match History</h3><div id="matchHistoryTbl"></div></div>
        <div class="card"><h3>Highest-Scoring Matches</h3><div id="matchHSTbl"></div></div>`;

      Plotly.newPlot("matchMargin", [{ x: d.runs_margins, type: "histogram", marker: { color: "#f97316" } }], plotlyLayout("", "Runs Margin", "Matches"), { responsive: true });
      Plotly.newPlot("matchWktMargin", [{ x: d.wkts_margins, type: "histogram", marker: { color: "#38bdf8" } }], plotlyLayout("", "Wickets Margin", "Matches"), { responsive: true });
      renderSortableTable("matchHistoryTbl", d.match_history || [], "matches", 10);
      renderSortableTable("matchHSTbl", d.highest_scoring || [], null, 10);
    }

    else if (state.page === "venues") {
      const d = await apiGet(`/api/matches?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Venue Analysis", "No data."); return; }
      const topV = d.venue_stats[0] || {};
      root.innerHTML =
        renderHeader("Venue Analysis", "Stadium profiles, 1st vs 2nd innings averages, highest scores, and chase win percentages.") +
        renderKPIs([
          { icon: "map-pin", label: "Top Stadium", value: topV.venue || "-", caption: `${topV.matches || 0} matches` },
          { icon: "trending-up", label: "Avg 1st Innings", value: topV.avg_first_innings ?? "-", caption: `Avg 2nd: ${topV.avg_second_innings ?? "-"}` },
          { icon: "flame", label: "Highest Score", value: topV.highest_score ?? "-", caption: "At top stadium" },
          { icon: "award", label: "Chase Win %", value: `${topV.chase_win_pct ?? 0}%`, caption: "At top stadium" },
        ]) +
        `<div class="grid-2">
          ${chartCard("venueMatches", "Top 12 Venues by Matches")}
          ${chartCard("venueScores", "1st vs 2nd Innings Average Score")}
        </div>
        <div class="card"><h3>All Venues Statistics</h3><div id="venueTable"></div></div>`;

      const v = [...d.venue_stats.slice(0, 12)].reverse();
      Plotly.newPlot("venueMatches", [{ x: v.map((r) => r.matches), y: v.map((r) => r.venue), type: "bar", orientation: "h", marker: { color: "#38bdf8" } }], plotlyLayout("", "Matches", "Venue"), { responsive: true });
      Plotly.newPlot("venueScores", [
        { x: v.map((r) => r.avg_first_innings), y: v.map((r) => r.venue), name: "1st Innings Avg", type: "bar", orientation: "h", marker: { color: "#f97316" } },
        { x: v.map((r) => r.avg_second_innings), y: v.map((r) => r.venue), name: "2nd Innings Avg", type: "bar", orientation: "h", marker: { color: "#facc15" } },
      ], plotlyLayout("", "Average Runs", "Venue", { barmode: "group" }), { responsive: true });
      renderSortableTable("venueTable", d.venue_stats);
    }

    else if (state.page === "mining") {
      root.innerHTML =
        renderHeader("Data Mining Results", "K-Means Player Segmentation, Decision Tree Pre-Match Prediction, Apriori Rules, and Correlation Heatmap.") +
        `<div class="card">
          <div class="controls-row">
            <label>K-Means K: <strong id="lblK">4</strong> <input type="range" id="dmK" min="2" max="7" value="4" /></label>
            <label>Tree Depth: <strong id="lblDepth">5</strong> <input type="range" id="dmDepth" min="2" max="10" value="5" /></label>
            <label>Min Support: <strong id="lblSup">0.05</strong> <input type="range" id="dmSup" min="0.02" max="0.25" step="0.01" value="0.05" /></label>
            <label>Min Confidence: <strong id="lblConf">0.55</strong> <input type="range" id="dmConf" min="0.40" max="0.90" step="0.05" value="0.55" /></label>
            <button class="btn-primary" id="btnRunMining" type="button">Run Models</button>
          </div>
        </div>
        <div id="miningBody"></div>`;

      const runMining = async () => {
        const d = await apiGet(`/api/mining?${buildQuery({ k: $("dmK").value, max_depth: $("dmDepth").value, min_support: $("dmSup").value, min_confidence: $("dmConf").value })}`);
        if (d.empty) { $("miningBody").innerHTML = `<div class="banner info">No data in active filter selection.</div>`; return; }
        const dt = d.decision_tree;
        $("miningBody").innerHTML =
          `<div class="grid-2">
            ${chartCard("kmElbow", "Elbow & Silhouette Analysis")}
            ${chartCard("kmScatter", `K-Means Player Clusters (K=${d.kmeans.optimal_k})`)}
          </div>
          <div class="card"><h3>Cluster Archetype Summary</h3><div id="kmSummaryTbl"></div></div>
          <div class="card">
            <h3>Decision Tree Match-Winner Prediction (Pre-Match Only)</h3>
            ${dt.error ? `<div class="banner info">${dt.error}</div>` : `
              ${renderKPIs([
                { icon: "target", label: "Accuracy", value: `${(dt.accuracy * 100).toFixed(1)}%`, caption: `Baseline: ${(dt.baseline_accuracy * 100).toFixed(1)}%` },
                { icon: "check-circle", label: "Precision", value: `${(dt.precision * 100).toFixed(1)}%`, caption: "Team1 Win" },
                { icon: "activity", label: "Recall", value: `${(dt.recall * 100).toFixed(1)}%`, caption: "Team1 Win" },
                { icon: "award", label: "F1 Score", value: `${(dt.f1 * 100).toFixed(1)}%`, caption: `Test N=${dt.test_size}` },
              ])}
              <div class="insight-box"><strong>Explainability:</strong> ${dt.discussion}</div>
              <div class="grid-2">
                ${chartCard("dtFeat", "Top Pre-Match Feature Importances")}
                ${chartCard("dtCM", "Decision Tree Confusion Matrix")}
              </div>
              ${chartCard("dmCorr", "Batting Metrics Correlation Heatmap")}`}
          </div>
          <div class="card"><h3>Apriori Association Rules (${d.apriori.transactions_count || 0} innings)</h3><div id="apTbl"></div></div>
          <div class="card">
            <h3>Auction &amp; Squad Intelligence: Data-Driven Player Valuation Index</h3>
            <p style="font-size:0.82rem;color:var(--text-muted);margin-top:0;">Computed purely from historical runs, strike rate, wickets, and economy (no fabricated auction prices).</p>
            <div id="aucValTbl"></div>
          </div>`;

        if (!d.kmeans.error) {
          const el = d.kmeans.elbow;
          Plotly.newPlot("kmElbow", [
            { x: el.map((r) => r.k), y: el.map((r) => r.inertia), name: "Inertia", type: "scatter", mode: "lines+markers", line: { color: "#38bdf8" } },
            { x: el.map((r) => r.k), y: el.map((r) => r.silhouette), name: "Silhouette", yaxis: "y2", type: "scatter", mode: "lines+markers", line: { color: "#f97316" } },
          ], plotlyLayout("", "K", "Inertia", { yaxis2: { title: "Silhouette", overlaying: "y", side: "right" } }), { responsive: true });

          const pls = d.kmeans.players;
          const labels = [...new Set(pls.map((p) => p.cluster_label))];
          Plotly.newPlot("kmScatter", labels.map((lbl, i) => {
            const sub = pls.filter((p) => p.cluster_label === lbl);
            return { x: sub.map((p) => p.strike_rate), y: sub.map((p) => p.runs), text: sub.map((p) => p.batter), mode: "markers", type: "scatter", name: lbl, marker: { size: 9, color: state.meta.colorblind_palette[i % 8] } };
          }), plotlyLayout("", "Strike Rate", "Runs"), { responsive: true });
          renderSortableTable("kmSummaryTbl", d.kmeans.summary);
        }
        if (!dt.error && dt.feature_importance.length) {
          const fi = [...dt.feature_importance].reverse();
          Plotly.newPlot("dtFeat", [{ x: fi.map((r) => r.importance), y: fi.map((r) => r.feature), type: "bar", orientation: "h", marker: { color: "#38bdf8" } }], plotlyLayout("", "Importance", "Feature"), { responsive: true });
        }
        if (!dt.error && dt.confusion_matrix) {
          Plotly.newPlot("dtCM", [{ z: dt.confusion_matrix, x: ["Pred: Other", "Pred: Team1"], y: ["Actual: Other", "Actual: Team1"], type: "heatmap", colorscale: "Blues" }], plotlyLayout("", "Predicted", "Actual"), { responsive: true });
        }
        if (d.correlation && d.correlation.cols.length) {
          Plotly.newPlot("dmCorr", [{ z: d.correlation.z, x: d.correlation.cols, y: d.correlation.cols, type: "heatmap", colorscale: "RdBu", zmid: 0 }], plotlyLayout(""), { responsive: true });
        }
        renderSortableTable("apTbl", d.apriori.rules || [], "apriori");
        renderSortableTable("aucValTbl", d.player_valuation || [], null, 10);
        refreshIcons();
      };

      $("dmK").oninput = (e) => ($("lblK").textContent = e.target.value);
      $("dmDepth").oninput = (e) => ($("lblDepth").textContent = e.target.value);
      $("dmSup").oninput = (e) => ($("lblSup").textContent = e.target.value);
      $("dmConf").oninput = (e) => ($("lblConf").textContent = e.target.value);
      $("btnRunMining").onclick = runMining;
      await runMining();
    }

    else if (state.page === "quality") {
      const d = await apiGet("/api/quality");
      const s = d.sanity_checks;
      const qr = d.quality_report;
      const buildMissingRows = (before, after) => {
        const cols = [...new Set([...Object.keys(before || {}), ...Object.keys(after || {})])].sort();
        return cols.map((c) => ({
          column: c,
          missing_before: (before[c] || {}).missing_count || 0,
          pct_before: (before[c] || {}).missing_pct || 0,
          missing_after: (after[c] || {}).missing_count || 0,
          pct_after: (after[c] || {}).missing_pct || 0,
        }));
      };
      root.innerHTML =
        renderHeader("Data Quality & Wrangling Audit", "Dataset completeness, column data types, before/after missing-value resolution, and sanity checks.") +
        renderKPIs([
          { icon: "database", label: "Matches", value: `${qr.matches.clean_shape[0].toLocaleString()} × ${qr.matches.clean_shape[1]}`, caption: `Completeness: ${d.completeness_matches ?? 100}%` },
          { icon: "layers", label: "Deliveries", value: `${qr.deliveries.clean_shape[0].toLocaleString()} × ${qr.deliveries.clean_shape[1]}`, caption: `Completeness: ${d.completeness_wrangled ?? 100}%` },
          { icon: "check-circle", label: "Duplicates", value: `${qr.matches.duplicates_removed + qr.deliveries.duplicates_removed}`, caption: "Removed cleanly" },
          { icon: "crown", label: "Sanity Check", value: s.top_run_scorer, caption: `${s.top_run_scorer_runs.toLocaleString()} runs | ${s.top_wicket_taker_wickets} wkts` },
        ]) +
        `<div class="grid-2">
          <div class="card"><h3>Matches Missing Values (Before vs After)</h3><div id="dqM"></div></div>
          <div class="card"><h3>Deliveries Missing Values (Before vs After)</h3><div id="dqD"></div></div>
        </div>
        <div class="card"><h3>Matches Column Data Types</h3><div id="dqTypes"></div></div>`;
      renderSortableTable("dqM", buildMissingRows(qr.matches.missing_before, qr.matches.missing_after));
      renderSortableTable("dqD", buildMissingRows(qr.deliveries.missing_before, qr.deliveries.missing_after));
      renderSortableTable("dqTypes", d.dtypes_matches || []);
    }

    else if (state.page === "preview") {
      const d = await apiGet(`/api/preview?${buildQuery({ limit: 50 })}`);
      root.innerHTML =
        renderHeader("Dataset Preview & Export", `Showing 50 sample rows (${d.matches_count.toLocaleString()} matches, ${d.deliveries_count.toLocaleString()} deliveries).`) +
        `<div class="card"><h3>Matches Sample</h3><div id="prevM"></div></div>
         <div class="card"><h3>Deliveries Sample</h3><div id="prevD"></div></div>
         <div class="card"><h3>Summary Statistics (describe)</h3><div id="prevDesc"></div></div>`;
      renderSortableTable("prevM", d.matches, "matches", 10);
      renderSortableTable("prevD", d.deliveries, null, 10);
      renderSortableTable("prevDesc", d.matches_describe || [], null, 15);
    }

    root.querySelectorAll(".chip-clear").forEach((btn) => {
      btn.onclick = () => clearSingleFilter(btn.dataset.clear);
    });
    refreshIcons();
  } catch (err) {
    $("errorBanner").textContent = err.message;
    $("errorBanner").classList.remove("hidden");
  }
}

function setupGlobalSearch() {
  const inp = $("globalSearch");
  const box = $("globalSearchResults");
  inp.oninput = () => {
    const q = inp.value.trim().toLowerCase();
    if (!q || !state.meta) { box.classList.add("hidden"); return; }
    const hits = [];
    state.meta.players.filter((p) => p.toLowerCase().includes(q)).slice(0, 5).forEach((p) => hits.push({ type: "Player", label: p, page: "player" }));
    state.meta.teams.filter((t) => t.toLowerCase().includes(q)).slice(0, 4).forEach((t) => hits.push({ type: "Team", label: t, page: "teams" }));
    state.meta.venues.filter((v) => v.toLowerCase().includes(q)).slice(0, 3).forEach((v) => hits.push({ type: "Venue", label: v, page: "venues" }));
    if (!hits.length) { box.classList.add("hidden"); return; }
    box.innerHTML = hits.map((h) => `<div class="search-item" data-page="${h.page}" data-label="${h.label}"><span>${h.label}</span><small style="color:var(--secondary)">${h.type}</small></div>`).join("");
    box.classList.remove("hidden");
    box.querySelectorAll(".search-item").forEach((item) => {
      item.onclick = () => {
        if (item.dataset.page === "player") state.selectedPlayer = item.dataset.label;
        document.querySelectorAll(".nav-btn").forEach((b) => b.classList.toggle("active", b.dataset.page === item.dataset.page));
        state.page = item.dataset.page;
        box.classList.add("hidden");
        inp.value = "";
        loadPage();
      };
    });
  };
  document.addEventListener("click", (e) => { if (!e.target.closest(".search-wrap")) box.classList.add("hidden"); });
}

async function init() {
  setTheme(state.theme);
  $("themeToggle").onclick = () => {
    setTheme(state.theme === "dark" ? "light" : "dark");
    loadPage();
  };

  $("btnSidebarToggle").onclick = () => {
    if (window.innerWidth <= 960) $("sidebar").classList.toggle("mobile-open");
    else $("appShell").classList.toggle("sidebar-collapsed");
  };

  $("btnCloseModal").onclick = () => $("chartModal").classList.add("hidden");
  window.onscroll = () => $("backToTop").classList.toggle("hidden", window.scrollY < 320);
  $("backToTop").onclick = () => window.scrollTo({ top: 0, behavior: "smooth" });

  const meta = await apiGet("/api/meta");
  state.meta = meta;

  if (!meta.ready) {
    $("errorBanner").innerHTML = `<strong>Dataset Not Ready:</strong> ${meta.error}`;
    $("errorBanner").classList.remove("hidden");
    return;
  }

  $("filterSeasonMin").min = meta.min_season;
  $("filterSeasonMin").max = meta.max_season;
  $("filterSeasonMin").value = meta.min_season;
  $("lblSeasonMin").textContent = meta.min_season;

  $("filterSeasonMax").min = meta.min_season;
  $("filterSeasonMax").max = meta.max_season;
  $("filterSeasonMax").value = meta.max_season;
  $("lblSeasonMax").textContent = meta.max_season;

  $("filterTeams").innerHTML = meta.teams.map((t) => `<option value="${t}">${t}</option>`).join("");
  $("filterVenues").innerHTML = meta.venues.map((v) => `<option value="${v}">${v}</option>`).join("");

  $("filterSeasonMin").oninput = (e) => ($("lblSeasonMin").textContent = e.target.value);
  $("filterSeasonMax").oninput = (e) => ($("lblSeasonMax").textContent = e.target.value);
  $("filterMinRuns").oninput = (e) => ($("lblMinRuns").textContent = e.target.value);
  $("filterMinBalls").oninput = (e) => ($("lblMinBalls").textContent = e.target.value);
  $("filterMinOvers").oninput = (e) => ($("lblMinOvers").textContent = e.target.value);

  $("btnApplyFilters").onclick = loadPage;
  $("btnResetFilters").onclick = () => {
    $("filterSeasonMin").value = meta.min_season;
    $("filterSeasonMax").value = meta.max_season;
    $("lblSeasonMin").textContent = meta.min_season;
    $("lblSeasonMax").textContent = meta.max_season;
    Array.from($("filterTeams").options).forEach((o) => (o.selected = false));
    Array.from($("filterVenues").options).forEach((o) => (o.selected = false));
    loadPage();
  };

  $("navList").onclick = (e) => {
    const btn = e.target.closest(".nav-btn");
    if (!btn || !btn.dataset.page) return;
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.page = btn.dataset.page;
    if (window.innerWidth <= 960) $("sidebar").classList.remove("mobile-open");
    loadPage();
  };

  setupGlobalSearch();
  await loadPage();
}

init();
