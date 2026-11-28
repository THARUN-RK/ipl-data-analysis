"""Programmatically generate notebooks/IPL_Analysis.ipynb using nbformat."""

from __future__ import annotations

from pathlib import Path
import nbformat as nbf

from src.config import NOTEBOOKS_DIR


def build_notebook(output_path: Path = NOTEBOOKS_DIR / "IPL_Analysis.ipynb") -> Path:
    """Create a complete, reproducible Jupyter Notebook executing the IPL pipeline."""
    nb = nbf.v4.new_notebook()
    cells = [
        nbf.v4.new_markdown_cell(
            "# IPL Cricket Data Analysis Using Data Wrangling & Data Mining\n\n"
            "This notebook demonstrates the end-to-end pipeline:\n"
            "1. Schema validation & data cleaning\n"
            "2. Cricket-accurate data wrangling & feature engineering\n"
            "3. Domain analytics (Batting, Bowling, Teams, Matches)\n"
            "4. Data Mining: K-Means clustering, Decision Tree prediction, Apriori rules\n"
            "5. Static Matplotlib/Seaborn visualizations"
        ),
        nbf.v4.new_code_cell(
            "import sys\n"
            "from pathlib import Path\n\n"
            "PROJECT_ROOT = Path('..').resolve()\n"
            "if str(PROJECT_ROOT) not in sys.path:\n"
            "    sys.path.insert(0, str(PROJECT_ROOT))\n\n"
            "from src.data_cleaning import run_cleaning_pipeline\n"
            "from src.data_wrangling import wrangle_ipl_data, compute_sanity_checks\n"
            "from src.data_mining import (\n"
            "    get_top_batting_tables,\n"
            "    get_top_bowling_tables,\n"
            "    compute_team_stats,\n"
            "    compute_toss_analysis,\n"
            "    run_kmeans_player_clustering,\n"
            "    run_decision_tree_match_prediction,\n"
            "    run_apriori_association_rules,\n"
            ")\n"
            "from src.visualization import generate_all_charts"
        ),
        nbf.v4.new_markdown_cell("## 1. Data Cleaning & Before/After Audit"),
        nbf.v4.new_code_cell(
            "matches_clean, deliveries_clean, quality_report = run_cleaning_pipeline(save_outputs=True)\n"
            "print('Matches clean shape:', matches_clean.shape)\n"
            "print('Deliveries clean shape:', deliveries_clean.shape)\n"
            "quality_report['matches']['missing_before']"
        ),
        nbf.v4.new_markdown_cell("## 2. Data Wrangling & Sanity Checks"),
        nbf.v4.new_code_cell(
            "matches_df, wrangled_df = wrangle_ipl_data(matches_clean, deliveries_clean, save_output=True)\n"
            "sanity = compute_sanity_checks(matches_df, wrangled_df)\n"
            "sanity"
        ),
        nbf.v4.new_markdown_cell("## 3. Batting, Bowling & Team Analytics"),
        nbf.v4.new_code_cell(
            "bat_tables = get_top_batting_tables(wrangled_df)\n"
            "bowl_tables = get_top_bowling_tables(wrangled_df)\n"
            "display(bat_tables['top_scorers'].head(10))\n"
            "display(bowl_tables['most_wickets'].head(10))\n"
            "display(compute_team_stats(matches_df).head(10))"
        ),
        nbf.v4.new_markdown_cell("## 4. K-Means Player Segmentation"),
        nbf.v4.new_code_cell(
            "km_res = run_kmeans_player_clustering(wrangled_df)\n"
            "print('Optimal K:', km_res['optimal_k'])\n"
            "display(km_res['elbow_df'])\n"
            "display(km_res['cluster_summary'])"
        ),
        nbf.v4.new_markdown_cell("## 5. Decision Tree Match-Winner Prediction (Pre-Match Only)"),
        nbf.v4.new_code_cell(
            "dt_res = run_decision_tree_match_prediction(matches_df)\n"
            "print(dt_res['discussion'])\n"
            "print('Accuracy:', dt_res['accuracy'], '| Baseline:', dt_res['baseline_accuracy'])\n"
            "display(dt_res['feature_importance'])"
        ),
        nbf.v4.new_markdown_cell("## 6. Apriori Association Rule Mining"),
        nbf.v4.new_code_cell(
            "ap_res = run_apriori_association_rules(wrangled_df)\n"
            "display(ap_res['top_rules'])\n"
            "display(ap_res['rules'].head(10))"
        ),
        nbf.v4.new_markdown_cell("## 7. Generate All 8 Static PNG Charts"),
        nbf.v4.new_code_cell(
            "charts = generate_all_charts(matches_df, wrangled_df)\n"
            "charts"
        ),
    ]

    nb["cells"] = cells
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        nbf.write(nb, f)
    return output_path


if __name__ == "__main__":
    path = build_notebook()
    print(f"Generated notebook at: {path}")
