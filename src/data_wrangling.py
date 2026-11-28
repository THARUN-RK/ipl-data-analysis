"""Data wrangling: merging, cricket-rule transformations, derived features, and sanity checks."""

from __future__ import annotations

import logging
from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd

from src.config import (
    MIDDLE_MAX_OVER,
    NON_BOWLER_DISMISSALS,
    OUTPUTS_DIR,
    POWERPLAY_MAX_OVER,
    WRANGLED_DATA_PATH,
)

logger = logging.getLogger(__name__)


def _derive_extra_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Create boolean flags for wide, no-ball, bye, and leg-bye deliveries."""
    extras_lower = df["extras_type"].astype(str).str.lower()

    # Step 1: Identify extra types from extras_type (or legacy *_runs columns if present)
    if "wide_runs" in df.columns:
        df["is_wide"] = (df["wide_runs"] > 0) | extras_lower.str.contains("wide", na=False)
    else:
        df["is_wide"] = extras_lower.str.contains("wide", na=False)

    if "noball_runs" in df.columns:
        df["is_noball"] = (df["noball_runs"] > 0) | extras_lower.str.contains("noball", na=False)
    else:
        df["is_noball"] = extras_lower.str.contains("noball", na=False)

    if "bye_runs" in df.columns:
        df["is_bye"] = (df["bye_runs"] > 0) | (extras_lower == "byes")
    else:
        df["is_bye"] = extras_lower == "byes"

    if "legbye_runs" in df.columns:
        df["is_legbye"] = (df["legbye_runs"] > 0) | extras_lower.str.contains("legbye", na=False)
    else:
        df["is_legbye"] = extras_lower.str.contains("legbye", na=False)

    return df


def wrangle_ipl_data(
    matches_clean: pd.DataFrame,
    deliveries_clean: pd.DataFrame,
    save_output: bool = True,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Merge cleaned matches & deliveries and engineer cricket-accurate features.

    Returns:
        Tuple of (matches_enriched, wrangled_deliveries).
    """
    matches_df = matches_clean.copy()
    deliveries_df = deliveries_clean.copy()

    # Step 1: Flag No-Result matches explicitly so win-% & ML targets exclude them
    matches_df["is_no_result"] = (
        matches_df["result"].eq("no result") | matches_df["winner"].eq("No Result")
    )

    # Step 2: Derive match-level toss_winner_won_match (False/NaN-safe for no-result)
    matches_df["toss_winner_won_match"] = (
        (matches_df["toss_winner"] == matches_df["winner"]) & (~matches_df["is_no_result"])
    )

    # Step 3: Select match metadata columns to merge into deliveries on match_id
    match_cols_to_merge = [
        "match_id",
        "season",
        "season_year",
        "date",
        "city",
        "venue",
        "team1",
        "team2",
        "toss_winner",
        "toss_decision",
        "winner",
        "result",
        "is_dls",
        "is_super_over_match",
        "is_no_result",
        "toss_winner_won_match",
    ]
    available_match_cols = [c for c in match_cols_to_merge if c in matches_df.columns]

    # Step 3b: Referential integrity check between matches and deliveries
    match_ids = set(matches_df["match_id"].unique())
    delivery_match_ids = set(deliveries_df["match_id"].unique())
    orphan_deliveries = len(delivery_match_ids - match_ids)
    matches_without_deliveries = len(match_ids - delivery_match_ids)
    if orphan_deliveries > 0 or matches_without_deliveries > 0:
        logger.warning(
            "Referential integrity check: %d orphan match_ids in deliveries, %d matches without deliveries",
            orphan_deliveries,
            matches_without_deliveries,
        )

    # Inner join keeps only deliveries belonging to valid, deduplicated matches
    wrangled = deliveries_df.merge(
        matches_df[available_match_cols],
        on="match_id",
        how="inner",
        validate="many_to_one",
    )

    # Step 4: Derive extra-type flags (wides, no-balls, byes, leg-byes)
    wrangled = _derive_extra_flags(wrangled)

    # Step 5: Cricket-rule ball legality flags
    # - Wides are NOT balls faced by the batter; no-balls ARE balls faced.
    wrangled["is_batter_ball"] = ~wrangled["is_wide"]
    # - Neither wides nor no-balls count as legal deliveries bowled in an over.
    wrangled["is_legal_delivery"] = ~(wrangled["is_wide"] | wrangled["is_noball"])

    # Step 6: Bowler runs conceded (exclude byes, leg-byes, and penalty runs)
    # Bowler is charged for batsman_runs plus wides and no-ball extras.
    bowler_extra = np.where(
        wrangled["is_wide"] | wrangled["is_noball"],
        wrangled["extra_runs"],
        0,
    )
    wrangled["bowler_runs"] = wrangled["batsman_runs"] + bowler_extra

    # Step 7: Bowler wicket flag (excludes run-out, retired hurt, obstructing the field)
    wrangled["is_bowler_wicket"] = (
        (wrangled["is_wicket"] == 1)
        & (~wrangled["dismissal_kind"].isin(NON_BOWLER_DISMISSALS))
        & (wrangled["dismissal_kind"] != "none")
    ).astype(int)

    # Step 8: Boundary & dot-ball indicators
    wrangled["is_four"] = (wrangled["batsman_runs"] == 4).astype(int)
    wrangled["is_six"] = (wrangled["batsman_runs"] == 6).astype(int)
    wrangled["is_boundary"] = wrangled["batsman_runs"].isin([4, 6]).astype(int)
    wrangled["is_dot_ball"] = (
        (wrangled["total_runs"] == 0) & wrangled["is_legal_delivery"]
    ).astype(int)

    # Step 9: Match phase classification (Powerplay: 0-5, Middle: 6-14, Death: 15-19)
    conditions = [
        wrangled["over"] <= POWERPLAY_MAX_OVER,
        (wrangled["over"] > POWERPLAY_MAX_OVER) & (wrangled["over"] <= MIDDLE_MAX_OVER),
        wrangled["over"] > MIDDLE_MAX_OVER,
    ]
    choices = ["Powerplay", "Middle", "Death"]
    wrangled["match_phase"] = np.select(conditions, choices, default="Unknown")

    # Step 10: Innings context flags (batting_first & batting_team_won)
    wrangled["batting_first"] = wrangled["inning"] == 1
    wrangled["batting_team_won"] = (
        (wrangled["batting_team"] == wrangled["winner"]) & (~wrangled["is_no_result"])
    )

    # Step 11: Save wrangled dataset to outputs/
    if save_output:
        try:
            OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
            wrangled.to_csv(WRANGLED_DATA_PATH, index=False)
            logger.info(
                "Saved wrangled dataset (%s rows, %s cols) to %s",
                wrangled.shape[0],
                wrangled.shape[1],
                WRANGLED_DATA_PATH,
            )
        except OSError as exc:
            logger.error("Failed to save wrangled dataset: %s", exc)
            raise

    return matches_df, wrangled


def compute_sanity_checks(
    matches_df: pd.DataFrame,
    wrangled_df: pd.DataFrame,
) -> Dict[str, Any]:
    """Compute data-driven sanity checks so users can verify against official IPL stats."""
    reg_deliveries = wrangled_df[wrangled_df["is_super_over"] == 0]

    top_batter_series = (
        reg_deliveries.groupby("batter")["batsman_runs"]
        .sum()
        .sort_values(ascending=False)
    )
    top_bowler_series = (
        reg_deliveries.groupby("bowler")["is_bowler_wicket"]
        .sum()
        .sort_values(ascending=False)
    )

    return {
        "total_matches": int(matches_df["match_id"].nunique()),
        "total_seasons": int(matches_df["season_year"].nunique()),
        "season_range": f"{int(matches_df['season_year'].min())}-{int(matches_df['season_year'].max())}",
        "total_deliveries": int(len(wrangled_df)),
        "super_over_deliveries_excluded_from_career": int((wrangled_df["is_super_over"] == 1).sum()),
        "dls_matches": int(matches_df["is_dls"].sum()),
        "no_result_matches": int(matches_df["is_no_result"].sum()),
        "top_run_scorer": str(top_batter_series.index[0]) if not top_batter_series.empty else "N/A",
        "top_run_scorer_runs": int(top_batter_series.iloc[0]) if not top_batter_series.empty else 0,
        "top_wicket_taker": str(top_bowler_series.index[0]) if not top_bowler_series.empty else "N/A",
        "top_wicket_taker_wickets": int(top_bowler_series.iloc[0]) if not top_bowler_series.empty else 0,
    }
