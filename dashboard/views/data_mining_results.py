"""Data Mining Results page: K-Means, Decision Tree, and Apriori Association Rules."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from dashboard.components import (
    render_chart_with_insight,
    render_empty_state,
    render_kpi_row,
    render_page_header,
    render_styled_table,
)
from dashboard.theme import apply_ipl_plotly_theme
from src.config import (
    APRIORI_MIN_CONFIDENCE,
    APRIORI_MIN_SUPPORT,
    COLORBLIND_PALETTE,
    DEFAULT_MIN_BALLS_CLUSTERING,
)
from src.data_mining import (
    run_apriori_association_rules,
    run_decision_tree_match_prediction,
    run_kmeans_player_clustering,
)


@st.cache_resource(show_spinner=False)
def _cached_decision_tree(matches_hash: int, matches_df: pd.DataFrame, max_depth: int) -> Dict[str, Any]:
    """Cache trained Decision Tree model evaluation by dataset hash and depth."""
    _ = matches_hash
    return run_decision_tree_match_prediction(matches_df, max_depth=max_depth)


def render(
    matches_f: pd.DataFrame,
    wrangled_f: pd.DataFrame,
    active_filters: List[str],
    min_balls: int = DEFAULT_MIN_BALLS_CLUSTERING,
    **_kwargs,
) -> None:
    """Render K-Means, Decision Tree, and Apriori Association Rules tabs."""
    render_page_header(
        title="Data Mining Results",
        description="Unsupervised clustering (K-Means), supervised classification (Decision Tree), and pattern mining (Apriori).",
        active_filters=active_filters,
    )

    if matches_f.empty or wrangled_f.empty:
        render_empty_state()
        return

    tab_km, tab_dt, tab_ap = st.tabs(
        ["🧩 K-Means Player Clusters", "🌳 Decision Tree Predictor", "🔗 Apriori Association Rules"]
    )

    with tab_km:
        k_override = st.slider(
            "Number of Clusters (K)",
            min_value=2,
            max_value=7,
            value=4,
            help="Adjust K to explore batsman segmentation; inspect Elbow & Silhouette below.",
        )
        km_res = run_kmeans_player_clustering(wrangled_f, min_balls=min_balls, n_clusters=k_override)
        if km_res["error"]:
            st.warning(km_res["error"])
        else:
            elbow_df = km_res["elbow_df"]
            fig_el = make_subplots(specs=[[{"secondary_y": True}]])
            fig_el.add_trace(
                go.Scatter(x=elbow_df["k"], y=elbow_df["inertia"], mode="lines+markers", name="Inertia (Elbow)", line={"color": COLORBLIND_PALETTE[0], "width": 2.5}),
                secondary_y=False,
            )
            fig_el.add_trace(
                go.Scatter(x=elbow_df["k"], y=elbow_df["silhouette"], mode="lines+markers", name="Silhouette Score", line={"color": COLORBLIND_PALETTE[1], "width": 2.5, "dash": "dot"}),
                secondary_y=True,
            )
            fig_el.update_yaxes(title_text="Inertia", secondary_y=False)
            fig_el.update_yaxes(title_text="Silhouette Score", secondary_y=True)
            apply_ipl_plotly_theme(fig_el, "Elbow & Silhouette Analysis for Optimal K", "Number of Clusters (K)", None)
            best_sil_k = int(elbow_df.loc[elbow_df["silhouette"].idxmax(), "k"])
            render_chart_with_insight(
                fig_el,
                f"Silhouette score peaks at K={best_sil_k} ({elbow_df['silhouette'].max():.3f}); currently displaying K={km_res['optimal_k']}.",
                key="dm_elbow",
            )

            clustered = km_res["clustered_players"]
            fig_sc = px.scatter(
                clustered,
                x="strike_rate",
                y="runs",
                color="cluster_label",
                size="average",
                hover_name="batter",
                hover_data=["runs", "average", "strike_rate", "boundary_pct"],
                color_discrete_sequence=COLORBLIND_PALETTE,
            )
            apply_ipl_plotly_theme(fig_sc, "Batsman Clusters (Strike Rate vs Runs, Sized by Avg)", "Strike Rate", "Career Runs")
            render_chart_with_insight(
                fig_sc,
                f"Segmented {len(clustered)} qualified batters (≥{min_balls} balls) into {km_res['optimal_k']} distinct batting archetypes.",
                key="dm_scatter",
            )
            render_styled_table(km_res["cluster_summary"], download_filename="kmeans_cluster_summary.csv", key_prefix="km_sum")

    with tab_dt:
        depth = st.slider("Decision Tree Max Depth", min_value=2, max_value=10, value=5, help="Controls tree complexity to prevent overfitting.")
        dt_res = _cached_decision_tree(len(matches_f), matches_f, depth)
        if dt_res.get("error"):
            st.warning(dt_res["error"])
        else:
            render_kpi_row(
                [
                    {"icon": "🎯", "label": "Accuracy", "value": f"{dt_res['accuracy']:.1%}", "caption": f"Baseline: {dt_res['baseline_accuracy']:.1%}", "help": "Chronological test accuracy vs majority-class baseline."},
                    {"icon": "📐", "label": "Precision", "value": f"{dt_res['precision']:.1%}", "caption": "Team1 win precision", "help": "TP / (TP + FP) on test matches."},
                    {"icon": "📡", "label": "Recall", "value": f"{dt_res['recall']:.1%}", "caption": "Team1 win recall", "help": "TP / (TP + FN) on test matches."},
                    {"icon": "⚖️", "label": "F1 Score", "value": f"{dt_res['f1']:.1%}", "caption": f"Test N={dt_res['test_size']}", "help": "Harmonic mean of Precision & Recall."},
                ]
            )
            st.info(dt_res["discussion"], icon="ℹ️")

            c1, c2 = st.columns(2)
            with c1:
                cm = dt_res["confusion_matrix"]
                fig_cm = px.imshow(
                    cm,
                    text_auto=True,
                    x=["Pred: Team2/Other", "Pred: Team1 Won"],
                    y=["Actual: Team2/Other", "Actual: Team1 Won"],
                    color_continuous_scale="Blues",
                )
                apply_ipl_plotly_theme(fig_cm, "Confusion Matrix (Chronological Test Set)", show_legend=False)
                render_chart_with_insight(fig_cm, f"Evaluated on the latest {dt_res['test_size']} matches after training on {dt_res['train_size']} earlier matches.", key="dt_cm")
            with c2:
                fi = dt_res["feature_importance"]
                fig_fi = px.bar(fi.sort_values("importance", ascending=True), x="importance", y="feature", orientation="h", color_discrete_sequence=[COLORBLIND_PALETTE[0]])
                apply_ipl_plotly_theme(fig_fi, "Top Pre-Match Feature Importances", "Importance", "Encoded Feature", show_legend=False)
                render_chart_with_insight(fig_fi, f"Top pre-match predictor: '{fi.iloc[0]['feature']}' ({fi.iloc[0]['importance']:.3f}).", key="dt_fi")

    with tab_ap:
        c1, c2 = st.columns(2)
        min_sup = c1.slider("Minimum Support", 0.02, 0.25, APRIORI_MIN_SUPPORT, 0.01, help="Minimum fraction of innings containing the itemset.")
        min_conf = c2.slider("Minimum Confidence", 0.40, 0.90, APRIORI_MIN_CONFIDENCE, 0.05, help="Minimum P(Consequent | Antecedent).")

        ap_res = run_apriori_association_rules(wrangled_f, min_support=min_sup, min_confidence=min_conf)
        if ap_res.get("error"):
            st.warning(ap_res["error"])
        else:
            st.markdown("#### Highlighted Top Tactical Rules")
            for idx, r in ap_res["top_rules"].iterrows():
                st.success(
                    f"**Rule {idx + 1}:** `{r['antecedents']}` → `{r['consequents']}`  "
                    f"(Support: **{r['support']:.2f}**, Confidence: **{r['confidence']:.2%}**, Lift: **{r['lift']:.2f}**)"
                )
            render_styled_table(ap_res["rules"], download_filename="apriori_association_rules.csv", key_prefix="ap_tbl")
