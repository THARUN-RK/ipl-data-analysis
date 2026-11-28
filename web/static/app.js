/* IPL Data Analysis Web UI (Plotly.js + Vanilla JS) */

const state = {
  page: "overview",
  meta: null,
  theme: localStorage.getItem("ipl_theme") || "light",
};

const $ = (id) => document.getElementById(id);

function setTheme(theme) {
  state.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("ipl_theme", theme);
  $("themeToggle").textContent = theme === "dark" ? "☀️ Light Mode" : "🌙 Dark Mode";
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
  const params = new URLSearchParams({ ...getFilters(), ...extra });
  return params.toString();
}

function activeFilterChips() {
  const f = getFilters();
  const chips = [`Seasons: ${f.season_min}–${f.season_max}`];
  if (f.teams) chips.push(`Teams: ${f.teams.split("|").slice(0, 3).join(", ")}`);
  if (f.venues) chips.push(`Venues: ${f.venues.split("|").length} selected`);
  return chips;
}

function plotlyLayout(title, xTitle = "", yTitle = "", extra = {}) {
  const isDark = state.theme === "dark";
  const textColor = isDark ? "#f1f5f9" : "#1e293b";
  const gridColor = isDark ? "rgba(148,163,184,0.18)" : "rgba(148,163,184,0.28)";
  return {
    title: { text: title, font: { family: "Poppins, Inter, sans-serif", size: 15, color: textColor } },
    font: { family: "Inter, sans-serif", color: textColor, size: 12 },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    margin: { l: 55, r: 24, t: 48, b: 48 },
    height: 390,
    xaxis: { title: xTitle, gridcolor: gridColor, automargin: true },
    yaxis: { title: yTitle, gridcolor: gridColor, automargin: true },
    ...extra,
  };
}

function renderHeader(title, desc) {
  const chips = activeFilterChips().map((c) => `<span class="chip">${c}</span>`).join("");
  return `
    <div class="page-header">
      <div class="page-title">${title}</div>
      <div class="page-desc">${desc}</div>
      <div class="chip-row">${chips}</div>
    </div>
  `;
}

function renderKPIs(items) {
  return `<div class="kpi-grid">${items
    .map(
      (k) => `
    <div class="kpi-card">
      <div class="kpi-label">${k.icon} ${k.label}</div>
      <div class="kpi-value">${k.value}</div>
      <div class="kpi-caption">${k.caption}</div>
    </div>`
    )
    .join("")}</div>`;
}

function renderTable(rows, exportType = null) {
  if (!rows || !rows.length) return `<p class="banner info">No records match the active filters.</p>`;
  const cols = Object.keys(rows[0]);
  const dlBtn = exportType
    ? `<div style="margin-bottom:0.5rem;"><a class="btn-secondary" href="/api/export/${exportType}?${buildQuery()}" style="text-decoration:none;display:inline-block;">⬇️ Download CSV</a></div>`
    : "";
  return `
    ${dlBtn}
    <div class="table-wrap">
      <table>
        <thead><tr>${cols.map((c) => `<th>${c}</th>`).join("")}</tr></thead>
        <tbody>
          ${rows
            .map(
              (r) =>
                `<tr>${cols.map((c) => `<td>${r[c] === null || r[c] === undefined ? "-" : r[c]}</td>`).join("")}</tr>`
            )
            .join("")}
        </tbody>
      </table>
    </div>
  `;
}

async function apiGet(path) {
  $("loadingBanner").classList.remove("hidden");
  try {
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

  try {
    if (state.page === "overview") {
      const d = await apiGet(`/api/overview?${buildQuery()}`);
      if (d.empty) {
        root.innerHTML = renderHeader("IPL Analytics Overview", "No matches match current filters.") + `<div class="banner info">Try widening the season range or resetting filters.</div>`;
        return;
      }
      const k = d.kpis;
      root.innerHTML =
        renderHeader("IPL Analytics Overview", "High-level summary of matches, scoring trends, toss patterns, and franchise dominance.") +
        renderKPIs([
          { icon: "🏟️", label: "Matches", value: k.matches.toLocaleString(), caption: `${k.dls} DLS | ${k.no_result} NR` },
          { icon: "📅", label: "Seasons", value: k.seasons, caption: k.season_range },
          { icon: "🛡️", label: "Teams", value: k.teams, caption: "Standardized franchises" },
          { icon: "🏏", label: "Total Runs", value: k.total_runs.toLocaleString(), caption: `Avg ${k.avg_runs_per_match} / match` },
          { icon: "💥", label: "Sixes Hit", value: k.sixes.toLocaleString(), caption: `${k.fours.toLocaleString()} Fours` },
          { icon: "👑", label: "Top Scorer", value: k.top_scorer, caption: `${k.top_runs.toLocaleString()} runs` },
        ]) +
        `<div class="grid-2">
          <div class="card"><div id="ovSeason"></div><div class="insight-box" id="ovSeasonIns"></div></div>
          <div class="card"><div id="ovToss"></div><div class="insight-box" id="ovTossIns"></div></div>
        </div>
        <div class="card"><div id="ovTeams"></div><div class="insight-box" id="ovTeamsIns"></div></div>`;

      const ss = d.season_summary;
      Plotly.newPlot(
        "ovSeason",
        [{ x: ss.map((r) => r.season_year), y: ss.map((r) => r.total_runs), type: "scatter", mode: "lines+markers", line: { color: "#0072B2", width: 3 } }],
        plotlyLayout("Season-Wise Total Runs", "Season", "Runs")
      );
      const peak = ss.reduce((a, b) => (b.total_runs > a.total_runs ? b : a), ss[0]);
      $("ovSeasonIns").innerHTML = `<strong>Insight:</strong> Peak scoring season was ${peak.season_year} with ${peak.total_runs.toLocaleString()} runs across ${peak.matches} matches.`;

      const td = d.toss_decisions;
      Plotly.newPlot(
        "ovToss",
        [{ labels: td.map((r) => r.toss_decision), values: td.map((r) => r.matches), type: "pie", hole: 0.45, marker: { colors: ["#0072B2", "#E69F00"] } }],
        plotlyLayout("Toss Decision Split (Field vs Bat)")
      );
      $("ovTossIns").innerHTML = `<strong>Insight:</strong> Overall toss-winner match win rate is ${d.overall_toss_win_pct}%.`;

      const tw = [...d.team_wins].reverse();
      Plotly.newPlot(
        "ovTeams",
        [{ x: tw.map((r) => r.wins), y: tw.map((r) => r.team), type: "bar", orientation: "h", marker: { color: tw.map((r) => state.meta.team_colors[r.team] || "#0B2545") } }],
        plotlyLayout("Top Franchises by Wins", "Wins", "Franchise")
      );
      const leader = d.team_wins[0];
      $("ovTeamsIns").innerHTML = `<strong>Insight:</strong> ${leader.team} leads with ${leader.wins} wins (${leader.win_pct}% win rate, ${leader.titles} title(s)).`;
    }

    else if (state.page === "player") {
      const players = state.meta.players;
      const defPlayer = players.includes("V Kohli") ? "V Kohli" : players[0];
      root.innerHTML =
        renderHeader("Player Performance & Head-to-Head", "Search any IPL player's career profile or compare two players/teams.") +
        `<div class="card">
          <div class="controls-row">
            <label>Player: <select id="selPlayer">${players.map((p) => `<option ${p === defPlayer ? "selected" : ""}>${p}</option>`).join("")}</select></label>
          </div>
          <div id="playerKpis"></div>
          <div id="playerChart"></div>
        </div>
        <div class="card">
          <h3>⚔️ Head-to-Head Batter Comparison</h3>
          <div class="controls-row">
            <select id="h2hA">${players.map((p, i) => `<option ${i === 0 ? "selected" : ""}>${p}</option>`).join("")}</select>
            <span>vs</span>
            <select id="h2hB">${players.map((p, i) => `<option ${i === 1 ? "selected" : ""}>${p}</option>`).join("")}</select>
            <button class="btn-primary" id="btnH2H" type="button">Compare</button>
          </div>
          <div id="h2hChart"></div>
        </div>`;

      const loadPlayer = async (name) => {
        const pd = await apiGet(`/api/player?${buildQuery({ name })}`);
        const p = pd.profile;
        $("playerKpis").innerHTML = renderKPIs([
          { icon: "🏏", label: "Runs", value: p.runs.toLocaleString(), caption: `HS: ${p.highest_score}` },
          { icon: "📈", label: "Average", value: p.average ?? "N/A", caption: `SR: ${p.strike_rate}` },
          { icon: "💥", label: "4s / 6s", value: `${p.fours} / ${p.sixes}`, caption: "Boundaries" },
          { icon: "🎯", label: "Wickets", value: p.wickets, caption: `Econ: ${p.economy ?? "N/A"}` },
        ]);
        const traces = [];
        if (pd.season_batting.length) {
          traces.push({ x: pd.season_batting.map((r) => r.season_year), y: pd.season_batting.map((r) => r.runs), name: "Runs", type: "scatter", mode: "lines+markers", line: { color: "#0072B2", width: 3 } });
        }
        if (pd.season_bowling.some((r) => r.wickets > 0)) {
          traces.push({ x: pd.season_bowling.map((r) => r.season_year), y: pd.season_bowling.map((r) => r.wickets), name: "Wickets", type: "bar", yaxis: "y2", marker: { color: "#E69F00", opacity: 0.65 } });
        }
        Plotly.newPlot("playerChart", traces, plotlyLayout(`${p.name} — Season Trajectory`, "Season", "Runs", { yaxis2: { title: "Wickets", overlaying: "y", side: "right" } }));
      };

      const loadH2H = async () => {
        const d = await apiGet(`/api/h2h?${buildQuery({ mode: "batters", a: $("h2hA").value, b: $("h2hB").value })}`);
        if (d.empty) return;
        const cats = ["runs", "average", "strike_rate", "sixes", "boundary_pct"];
        const maxs = cats.map((c) => Math.max(d.a[c] || 0, d.b[c] || 0, 1));
        Plotly.newPlot(
          "h2hChart",
          [
            { type: "scatterpolar", r: cats.map((c, i) => ((d.a[c] || 0) / maxs[i]) * 100), theta: cats, fill: "toself", name: d.a.batter },
            { type: "scatterpolar", r: cats.map((c, i) => ((d.b[c] || 0) / maxs[i]) * 100), theta: cats, fill: "toself", name: d.b.batter },
          ],
          plotlyLayout(`${d.a.batter} vs ${d.b.batter} (Normalized Radar)`)
        );
      };

      $("selPlayer").onchange = (e) => loadPlayer(e.target.value);
      $("btnH2H").onclick = loadH2H;
      await loadPlayer(defPlayer);
      await loadH2H();
    }

    else if (state.page === "batting") {
      const d = await apiGet(`/api/batting?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Batting Analytics", "No data."); return; }
      root.innerHTML =
        renderHeader("Batting Analytics", "Cricket-rule compliant leaderboards (wides excluded from balls; avg = runs / dismissals).") +
        `<div class="tabs" id="batTabs">
          <button class="tab-btn active" data-k="top_scorers">🏅 Top Runs</button>
          <button class="tab-btn" data-k="highest_scores">💯 Highest Scores</button>
          <button class="tab-btn" data-k="best_averages">⚖️ Best Averages</button>
          <button class="tab-btn" data-k="highest_sr">⚡ Highest SR</button>
          <button class="tab-btn" data-k="most_sixes">💥 Most Sixes</button>
        </div>
        <div class="card"><div id="batChart"></div><div id="batTable"></div></div>`;

      const showBatTab = (key) => {
        const rows = d[key] || [];
        const metricMap = { top_scorers: "runs", highest_scores: "runs", best_averages: "average", highest_sr: "strike_rate", most_sixes: "sixes" };
        const m = metricMap[key];
        const sorted = [...rows].reverse();
        Plotly.newPlot("batChart", [{ x: sorted.map((r) => r[m]), y: sorted.map((r) => r.batter), type: "bar", orientation: "h", marker: { color: "#0072B2" } }], plotlyLayout(`Top 10 by ${m.replace("_", " ").toUpperCase()}`, m, "Batter"));
        $("batTable").innerHTML = renderTable(rows, "batting");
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
      root.innerHTML =
        renderHeader("Bowling Analytics", "Bowler wickets exclude run-outs; economy excludes byes & leg-byes.") +
        `<div class="grid-2">
          <div class="card"><div id="bowlWkts"></div></div>
          <div class="card"><div id="bowlPhase"></div></div>
        </div>
        <div class="card"><h3>Best Economy &amp; Career Table</h3>${renderTable(d.best_economy, "bowling")}</div>`;

      const w = [...d.most_wickets].reverse();
      Plotly.newPlot("bowlWkts", [{ x: w.map((r) => r.wickets), y: w.map((r) => r.bowler), type: "bar", orientation: "h", marker: { color: "#009E73" } }], plotlyLayout("Top 10 Wicket Takers", "Wickets", "Bowler"));
      const p = d.phase_economy;
      Plotly.newPlot("bowlPhase", [{ x: p.map((r) => r.match_phase), y: p.map((r) => r.economy), type: "bar", marker: { color: ["#0072B2", "#E69F00", "#D55E00"] } }], plotlyLayout("Economy by Match Phase", "Phase", "Economy (RPO)"));
    }

    else if (state.page === "teams") {
      const d = await apiGet(`/api/teams?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Team Analysis", "No data."); return; }
      root.innerHTML =
        renderHeader("Team Analysis", "Franchise standings, IPL titles, toss impact, and Home vs Away splits.") +
        `<div class="grid-2">
          <div class="card"><div id="teamStandings"></div></div>
          <div class="card"><div id="teamHA"></div></div>
        </div>
        <div class="card"><h3>Franchise Standings</h3>${renderTable(d.standings, "teams")}</div>`;

      const stRev = [...d.standings].reverse();
      Plotly.newPlot("teamStandings", [{ x: stRev.map((r) => r.win_pct), y: stRev.map((r) => r.team), type: "bar", orientation: "h", marker: { color: stRev.map((r) => state.meta.team_colors[r.team] || "#0B2545") } }], plotlyLayout("Franchise Win %", "Win %", "Team"));
      const home = d.home_away.filter((r) => r.location_type === "Home");
      const away = d.home_away.filter((r) => r.location_type !== "Home");
      Plotly.newPlot("teamHA", [
        { x: home.map((r) => r.team), y: home.map((r) => r.win_pct), name: "Home", type: "bar", marker: { color: "#009E73" } },
        { x: away.map((r) => r.team), y: away.map((r) => r.win_pct), name: "Away/Neutral", type: "bar", marker: { color: "#56B4E9" } },
      ], plotlyLayout("Home vs Away Win %", "Franchise", "Win %", { barmode: "group" }));
    }

    else if (state.page === "matches") {
      const d = await apiGet(`/api/matches?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Match & Venue Analysis", "No data."); return; }
      root.innerHTML =
        renderHeader("Match & Venue Analysis", "Stadium chase biases, highest-scoring matches, and winning margins.") +
        `<div class="grid-2">
          <div class="card"><div id="matchVenue"></div></div>
          <div class="card"><div id="matchMargin"></div></div>
        </div>
        <div class="card"><h3>Highest-Scoring Matches</h3>${renderTable(d.highest_scoring)}</div>`;

      const v = [...d.venue_stats.slice(0, 12)].reverse();
      Plotly.newPlot("matchVenue", [{ x: v.map((r) => r.matches), y: v.map((r) => r.venue), type: "bar", orientation: "h", marker: { color: "#0072B2" } }], plotlyLayout("Top 12 Venues by Matches", "Matches", "Venue"));
      Plotly.newPlot("matchMargin", [{ x: d.runs_margins, type: "histogram", marker: { color: "#E69F00" } }], plotlyLayout("Winning Margin Distribution (Runs)", "Runs Margin", "Matches"));
    }

    else if (state.page === "mining") {
      const d = await apiGet(`/api/mining?${buildQuery()}`);
      if (d.empty) { root.innerHTML = renderHeader("Data Mining Results", "No data."); return; }
      const dt = d.decision_tree;
      root.innerHTML =
        renderHeader("Data Mining Results", "K-Means Player Segmentation, Decision Tree Pre-Match Prediction, and Apriori Association Rules.") +
        `<div class="card">
          <h3>🧩 K-Means Player Segmentation (K=${d.kmeans.optimal_k})</h3>
          <div class="grid-2">
            <div id="kmElbow"></div>
            <div id="kmScatter"></div>
          </div>
          ${renderTable(d.kmeans.summary)}
        </div>
        <div class="card">
          <h3>🌳 Decision Tree Match-Winner Prediction (Pre-Match Only)</h3>
          ${renderKPIs([
            { icon: "🎯", label: "Accuracy", value: `${(dt.accuracy * 100).toFixed(1)}%`, caption: `Baseline: ${(dt.baseline_accuracy * 100).toFixed(1)}%` },
            { icon: "📐", label: "Precision", value: `${(dt.precision * 100).toFixed(1)}%`, caption: "Team1 Win" },
            { icon: "📡", label: "Recall", value: `${(dt.recall * 100).toFixed(1)}%`, caption: "Team1 Win" },
            { icon: "⚖️", label: "F1 Score", value: `${(dt.f1 * 100).toFixed(1)}%`, caption: `Test N=${dt.test_size}` },
          ])}
          <div class="insight-box"><strong>Honest Discussion:</strong> ${dt.discussion}</div>
          <div id="dtFeat"></div>
        </div>
        <div class="card">
          <h3>🔗 Apriori Association Rules</h3>
          ${renderTable(d.apriori.rules, "apriori")}
        </div>`;

      const el = d.kmeans.elbow;
      Plotly.newPlot("kmElbow", [
        { x: el.map((r) => r.k), y: el.map((r) => r.inertia), name: "Inertia", type: "scatter", mode: "lines+markers" },
        { x: el.map((r) => r.k), y: el.map((r) => r.silhouette), name: "Silhouette", yaxis: "y2", type: "scatter", mode: "lines+markers" },
      ], plotlyLayout("Elbow & Silhouette Curve", "K", "Inertia", { yaxis2: { title: "Silhouette", overlaying: "y", side: "right" } }));

      const pls = d.kmeans.players;
      const labels = [...new Set(pls.map((p) => p.cluster_label))];
      Plotly.newPlot("kmScatter", labels.map((lbl, i) => {
        const sub = pls.filter((p) => p.cluster_label === lbl);
        return { x: sub.map((p) => p.strike_rate), y: sub.map((p) => p.runs), text: sub.map((p) => p.batter), mode: "markers", type: "scatter", name: lbl, marker: { size: 9, color: state.meta.colorblind_palette[i % 8] } };
      }), plotlyLayout("Player Clusters (SR vs Runs)", "Strike Rate", "Runs"));

      const fi = [...dt.feature_importance].reverse();
      Plotly.newPlot("dtFeat", [{ x: fi.map((r) => r.importance), y: fi.map((r) => r.feature), type: "bar", orientation: "h", marker: { color: "#0072B2" } }], plotlyLayout("Top Pre-Match Feature Importances", "Importance", "Feature"));
    }

    else if (state.page === "quality") {
      const d = await apiGet("/api/quality");
      const s = d.sanity_checks;
      const qr = d.quality_report;
      root.innerHTML =
        renderHeader("Data Quality & Wrangling Audit", "Before/after cleaning audit, IQR outlier policy, and official sanity checks.") +
        renderKPIs([
          { icon: "📄", label: "Matches", value: `${qr.matches.clean_shape[0].toLocaleString()} × ${qr.matches.clean_shape[1]}`, caption: `Dups removed: ${qr.matches.duplicates_removed}` },
          { icon: "⚾", label: "Deliveries", value: `${qr.deliveries.clean_shape[0].toLocaleString()} × ${qr.deliveries.clean_shape[1]}`, caption: `Dups removed: ${qr.deliveries.duplicates_removed}` },
          { icon: "👑", label: "Sanity Top Scorer", value: s.top_run_scorer, caption: `${s.top_run_scorer_runs.toLocaleString()} runs` },
          { icon: "🎯", label: "Sanity Top Bowler", value: s.top_wicket_taker, caption: `${s.top_wicket_taker_wickets} wickets` },
        ]) +
        `<div class="card"><h3>Sanity Checks</h3><pre>${JSON.stringify(s, null, 2)}</pre></div>
         <div class="card"><h3>IQR Outlier Audit</h3><pre>${JSON.stringify(qr.deliveries.iqr_ball_runs, null, 2)}</pre></div>`;
    }

    else if (state.page === "preview") {
      const d = await apiGet(`/api/preview?${buildQuery({ limit: 50 })}`);
      root.innerHTML =
        renderHeader("Dataset Preview & Export", `Showing up to 50 rows (${d.matches_count.toLocaleString()} matches, ${d.deliveries_count.toLocaleString()} deliveries).`) +
        `<div class="card"><h3>Matches Sample</h3>${renderTable(d.matches, "matches")}</div>
         <div class="card"><h3>Deliveries Sample</h3>${renderTable(d.deliveries)}</div>`;
    }
  } catch (err) {
    $("errorBanner").textContent = err.message;
    $("errorBanner").classList.remove("hidden");
  }
}

async function init() {
  setTheme(state.theme);
  $("themeToggle").onclick = () => {
    setTheme(state.theme === "dark" ? "light" : "dark");
    loadPage();
  };

  const meta = await apiGet("/api/meta");
  state.meta = meta;

  if (!meta.ready) {
    $("errorBanner").innerHTML = `<strong>Dataset Not Ready:</strong> ${meta.error}<br/>Place <code>matches.csv</code> and <code>deliveries.csv</code> in <code>dataset/</code> and refresh.`;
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
    if (!e.target.dataset.page) return;
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    e.target.classList.add("active");
    state.page = e.target.dataset.page;
    loadPage();
  };

  await loadPage();
}

init();
