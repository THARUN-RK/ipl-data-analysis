"""End-to-end CLI pipeline for IPL Data Wrangling, Data Mining, and Visualization."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from src.config import OUTPUTS_DIR
from src.data_cleaning import DatasetValidationError, run_cleaning_pipeline
from src.data_mining import (
    compute_team_stats,
    compute_toss_analysis,
    get_top_batting_tables,
    get_top_bowling_tables,
    run_apriori_association_rules,
    run_decision_tree_match_prediction,
    run_kmeans_player_clustering,
)
from src.data_wrangling import compute_sanity_checks, wrangle_ipl_data
from src.visualization import generate_all_charts

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("ipl_pipeline")


def main() -> int:
    """Execute cleaning, wrangling, analytics, ML/Apriori, and chart generation."""
    print("=" * 72)
    print("  IPL Cricket Data Analysis: Data Wrangling & Data Mining Pipeline")
    print("=" * 72)

    try:
        matches_clean, deliveries_clean, quality_report = run_cleaning_pipeline(save_outputs=True)
    except DatasetValidationError as exc:
        print(f"\n[DATASET ERROR]\n{exc}\n")
        return 1
    except Exception as exc:
        logger.exception("Unexpected error during data cleaning: %s", exc)
        return 1

    matches_df, wrangled_df = wrangle_ipl_data(matches_clean, deliveries_clean, save_output=True)

    # 1. Sanity Checks
    sanity = compute_sanity_checks(matches_df, wrangled_df)
    print("\n--- SANITY CHECKS (Verify against Official IPL Stats) ---")
    for key, val in sanity.items():
        print(f"  {key:<42}: {val}")

    # 2. Domain Analytics
    bat_tables = get_top_batting_tables(wrangled_df)
    bowl_tables = get_top_bowling_tables(wrangled_df)
    team_stats = compute_team_stats(matches_df)
    toss_stats = compute_toss_analysis(matches_df)

    print("\n--- TOP 5 RUN SCORERS ---")
    print(bat_tables["top_scorers"][["batter", "runs", "average", "strike_rate", "fours", "sixes"]].head(5).to_string(index=False))

    print("\n--- TOP 5 WICKET TAKERS ---")
    print(bowl_tables["most_wickets"][["bowler", "wickets", "overs", "economy", "best_figures"]].head(5).to_string(index=False))

    print("\n--- TOP 5 TEAMS BY WINS ---")
    print(team_stats[["team", "matches_played", "wins", "win_pct", "titles"]].head(5).to_string(index=False))
    print(f"\nOverall Toss-Winner Match Win %: {toss_stats['overall_toss_win_pct']:.2f}%")

    # 3. Data Mining Algorithms
    km_res = run_kmeans_player_clustering(wrangled_df)
    print(f"\n--- K-MEANS PLAYER SEGMENTATION (Optimal K = {km_res['optimal_k']}) ---")
    if not km_res["cluster_summary"].empty:
        print(km_res["cluster_summary"].to_string(index=False))

    dt_res = run_decision_tree_match_prediction(matches_df)
    print("\n--- DECISION TREE MATCH-WINNER PREDICTION (Pre-Match Only) ---")
    if not dt_res.get("error"):
        print(
            f"  Accuracy: {dt_res['accuracy']:.4f} | Baseline: {dt_res['baseline_accuracy']:.4f} | "
            f"Precision: {dt_res['precision']:.4f} | Recall: {dt_res['recall']:.4f} | F1: {dt_res['f1']:.4f}"
        )
        print(f"  Note: {dt_res['discussion']}")

    ap_res = run_apriori_association_rules(wrangled_df)
    print("\n--- APRIORI ASSOCIATION RULES (Top 3) ---")
    if not ap_res.get("error") and not ap_res["top_rules"].empty:
        print(ap_res["top_rules"].to_string(index=False))

    # 4. Generate All 8 Static PNG Charts
    charts = generate_all_charts(matches_df, wrangled_df, OUTPUTS_DIR)
    print(f"\n--- GENERATED {len(charts)} CHARTS IN {OUTPUTS_DIR} ---")
    for name, path in charts.items():
        print(f"  {name:<22}: {Path(path).name}")

    print("\nPipeline complete! Launch the Web UI with:")
    print("  python web/server.py")
    print("  Then open http://127.0.0.1:5000 in your browser.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
