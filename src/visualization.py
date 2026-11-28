"""Static Matplotlib/Seaborn visualizations saved as PNGs in outputs/."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from src.config import (
    ACCENT_COLOR,
    COLORBLIND_PALETTE,
    OUTPUTS_DIR,
    PRIMARY_COLOR,
    TEAM_COLORS,
)
from src.data_mining import (
    compute_match_stats,
    compute_team_stats,
    compute_toss_analysis,
    get_top_batting_tables,
    get_top_bowling_tables,
    run_kmeans_player_clustering,
)

logger = logging.getLogger(__name__)

sns.set_theme(style="whitegrid", context="notebook")


def _save_fig(fig: plt.Figure, filename: str, output_dir: Path = OUTPUTS_DIR) -> Path:
    """Save figure safely to outputs/ with high DPI and close it."""
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / filename
    try:
        fig.tight_layout()
        fig.savefig(out_path, dpi=200, bbox_inches="tight")
        logger.info("Saved chart: %s", out_path)
    except OSError as exc:
        logger.error("Failed to save chart %s: %s", out_path, exc)
        raise
    finally:
        plt.close(fig)
    return out_path


def plot_top_10_batsmen(wrangled_df: pd.DataFrame, output_dir: Path = OUTPUTS_DIR) -> Path:
    """1. Horizontal bar chart of top 10 IPL run scorers."""
    top_bat = get_top_batting_tables(wrangled_df, top_n=10)["top_scorers"]
    fig, ax = plt.subplots(figsize=(10, 6))
    data = top_bat.sort_values("runs", ascending=True)
    bars = ax.barh(data["batter"], data["runs"], color=COLORBLIND_PALETTE[0], edgecolor="none")
    ax.set_title("Top 10 Run Scorers in IPL History", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("Total Runs Scored", fontsize=11)
    ax.set_ylabel("Batter", fontsize=11)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 40, bar.get_y() + bar.get_height() / 2, f"{int(w):,}", va="center", fontsize=9)
    ax.set_xlim(0, data["runs"].max() * 1.15 if not data.empty else 100)
    return _save_fig(fig, "01_top_10_batsmen.png", output_dir)


def plot_top_10_bowlers(wrangled_df: pd.DataFrame, output_dir: Path = OUTPUTS_DIR) -> Path:
    """2. Horizontal bar chart of top 10 IPL wicket-takers."""
    top_bowl = get_top_bowling_tables(wrangled_df, top_n=10)["most_wickets"]
    fig, ax = plt.subplots(figsize=(10, 6))
    data = top_bowl.sort_values("wickets", ascending=True)
    bars = ax.barh(data["bowler"], data["wickets"], color=COLORBLIND_PALETTE[2], edgecolor="none")
    ax.set_title("Top 10 Wicket Takers in IPL (Excl. Run-Outs)", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("Total Wickets", fontsize=11)
    ax.set_ylabel("Bowler", fontsize=11)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 1.5, bar.get_y() + bar.get_height() / 2, f"{int(w)}", va="center", fontsize=9)
    ax.set_xlim(0, data["wickets"].max() * 1.15 if not data.empty else 50)
    return _save_fig(fig, "02_top_10_bowlers.png", output_dir)


def plot_team_wins(matches_df: pd.DataFrame, output_dir: Path = OUTPUTS_DIR) -> Path:
    """3. Bar chart of total IPL wins per team using official team colors."""
    team_stats = compute_team_stats(matches_df).sort_values("wins", ascending=True)
    colors = [TEAM_COLORS.get(team, PRIMARY_COLOR) for team in team_stats["team"]]
    fig, ax = plt.subplots(figsize=(10, 6.5))
    bars = ax.barh(team_stats["team"], team_stats["wins"], color=colors, edgecolor="none")
    ax.set_title("Total Match Wins by IPL Franchise", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("Total Wins", fontsize=11)
    ax.set_ylabel("Franchise", fontsize=11)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 1.5, bar.get_y() + bar.get_height() / 2, f"{int(w)}", va="center", fontsize=9)
    ax.set_xlim(0, team_stats["wins"].max() * 1.12 if not team_stats.empty else 50)
    return _save_fig(fig, "03_team_wins.png", output_dir)


def plot_season_wise_matches(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
    output_dir: Path = OUTPUTS_DIR,
) -> Path:
    """4. Line chart of matches played per IPL season."""
    season_df = compute_match_stats(matches_df, wrangled_df)["season_summary"]
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(
        season_df["season_year"],
        season_df["matches"],
        marker="o",
        linewidth=2.5,
        color=PRIMARY_COLOR,
        markerfacecolor=ACCENT_COLOR,
        markersize=7,
    )
    for _, row in season_df.iterrows():
        ax.text(row["season_year"], row["matches"] + 1.2, str(int(row["matches"])), ha="center", fontsize=8.5)
    ax.set_title("Season-Wise Number of IPL Matches", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("Season (Year)", fontsize=11)
    ax.set_ylabel("Number of Matches", fontsize=11)
    ax.set_xticks(season_df["season_year"])
    ax.tick_params(axis="x", rotation=45)
    ax.set_ylim(0, season_df["matches"].max() * 1.15 if not season_df.empty else 80)
    return _save_fig(fig, "04_season_wise_matches.png", output_dir)


def plot_runs_distribution(wrangled_df: pd.DataFrame, output_dir: Path = OUTPUTS_DIR) -> Path:
    """5. Histogram of innings total runs (regular innings 1 & 2)."""
    reg = wrangled_df[(wrangled_df["is_super_over"] == 0) & (wrangled_df["inning"].isin([1, 2]))]
    inn_runs = reg.groupby(["match_id", "inning"], as_index=False)["total_runs"].sum()

    fig, ax = plt.subplots(figsize=(10, 5.5))
    sns.histplot(
        data=inn_runs,
        x="total_runs",
        bins=25,
        kde=True,
        color=COLORBLIND_PALETTE[0],
        ax=ax,
    )
    mean_val = inn_runs["total_runs"].mean()
    med_val = inn_runs["total_runs"].median()
    ax.axvline(mean_val, color=COLORBLIND_PALETTE[5], linestyle="--", linewidth=2, label=f"Mean: {mean_val:.1f}")
    ax.axvline(med_val, color=COLORBLIND_PALETTE[2], linestyle=":", linewidth=2, label=f"Median: {med_val:.1f}")
    ax.set_title("Distribution of Team Innings Total Runs", fontsize=14, fontweight="bold", pad=12)
    ax.set_xlabel("Innings Total Runs", fontsize=11)
    ax.set_ylabel("Frequency (Innings Count)", fontsize=11)
    ax.legend()
    return _save_fig(fig, "05_runs_distribution.png", output_dir)


def plot_toss_decisions(matches_df: pd.DataFrame, output_dir: Path = OUTPUTS_DIR) -> Path:
    """6. Pie chart of toss decisions (field vs bat)."""
    toss_df = compute_toss_analysis(matches_df)["decision_counts"]
    fig, ax = plt.subplots(figsize=(7, 6))
    labels = [f"{str(d).title()} ({int(m)})" for d, m in zip(toss_df["toss_decision"], toss_df["matches"])]
    ax.pie(
        toss_df["matches"],
        labels=labels,
        autopct="%1.1f%%",
        startangle=140,
        colors=[COLORBLIND_PALETTE[0], COLORBLIND_PALETTE[1]],
        wedgeprops={"edgecolor": "white", "linewidth": 2},
        textprops={"fontsize": 11},
    )
    ax.set_title("IPL Toss Decisions Breakdown (Bat vs Field)", fontsize=14, fontweight="bold", pad=12)
    return _save_fig(fig, "06_toss_decisions.png", output_dir)


def plot_player_clusters(wrangled_df: pd.DataFrame, output_dir: Path = OUTPUTS_DIR) -> Path:
    """7. Scatter plot of K-Means batsman clusters (Strike Rate vs Total Runs)."""
    res = run_kmeans_player_clustering(wrangled_df)
    clustered = res["clustered_players"]
    fig, ax = plt.subplots(figsize=(10, 6))

    if clustered.empty:
        ax.text(0.5, 0.5, "Insufficient data for clustering", ha="center", va="center")
        return _save_fig(fig, "07_player_clusters.png", output_dir)

    unique_clusters = sorted(clustered["cluster"].unique())
    for idx, cid in enumerate(unique_clusters):
        sub = clustered[clustered["cluster"] == cid]
        label = sub["cluster_label"].iloc[0]
        ax.scatter(
            sub["strike_rate"],
            sub["runs"],
            s=80,
            alpha=0.8,
            color=COLORBLIND_PALETTE[idx % len(COLORBLIND_PALETTE)],
            label=f"C{cid}: {label}",
            edgecolors="white",
            linewidth=0.6,
        )

    # Annotate top 5 run scorers in the scatter plot
    for _, row in clustered.sort_values("runs", ascending=False).head(5).iterrows():
        ax.annotate(
            row["batter"],
            (row["strike_rate"], row["runs"]),
            xytext=(5, 4),
            textcoords="offset points",
            fontsize=8.5,
            fontweight="bold",
        )

    ax.set_title(
        f"K-Means Batsman Segmentation (K={res['optimal_k']}): Strike Rate vs Total Runs",
        fontsize=13.5,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Career Strike Rate (Runs per 100 Balls)", fontsize=11)
    ax.set_ylabel("Career Total Runs", fontsize=11)
    ax.legend(loc="upper left", fontsize=8.5, frameon=True)
    return _save_fig(fig, "07_player_clusters.png", output_dir)


def plot_venue_performance(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
    output_dir: Path = OUTPUTS_DIR,
) -> Path:
    """8. Horizontal bar chart of top 12 IPL venues by matches & avg 1st-innings score."""
    venue_df = compute_match_stats(matches_df, wrangled_df)["venue_stats"].head(12)
    data = venue_df.sort_values("matches", ascending=True)
    fig, ax = plt.subplots(figsize=(11, 6.5))
    bars = ax.barh(data["venue"], data["matches"], color=COLORBLIND_PALETTE[4], edgecolor="none")
    ax.set_title("Top 12 IPL Venues by Matches Played (with Avg 1st-Innings Score)", fontsize=13.5, fontweight="bold", pad=12)
    ax.set_xlabel("Matches Played", fontsize=11)
    ax.set_ylabel("Stadium / Venue", fontsize=11)
    for bar, avg_score in zip(bars, data["avg_first_innings"]):
        w = bar.get_width()
        ax.text(
            w + 1.0,
            bar.get_y() + bar.get_height() / 2,
            f"{int(w)} matches (Avg 1st Inn: {avg_score:.0f})",
            va="center",
            fontsize=8.5,
        )
    ax.set_xlim(0, data["matches"].max() * 1.38 if not data.empty else 50)
    return _save_fig(fig, "08_venue_performance.png", output_dir)


def generate_all_charts(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
    output_dir: Path = OUTPUTS_DIR,
) -> Dict[str, Path]:
    """Generate and save all 8 required Matplotlib/Seaborn PNG charts."""
    charts = {
        "top_10_batsmen": plot_top_10_batsmen(wrangled_df, output_dir),
        "top_10_bowlers": plot_top_10_bowlers(wrangled_df, output_dir),
        "team_wins": plot_team_wins(matches_df, output_dir),
        "season_wise_matches": plot_season_wise_matches(matches_df, wrangled_df, output_dir),
        "runs_distribution": plot_runs_distribution(wrangled_df, output_dir),
        "toss_decisions": plot_toss_decisions(matches_df, output_dir),
        "player_clusters": plot_player_clusters(wrangled_df, output_dir),
        "venue_performance": plot_venue_performance(matches_df, wrangled_df, output_dir),
    }
    logger.info("Generated %d static PNG charts in %s", len(charts), output_dir)
    return charts
