"""Schema validation, data loading, exploration, cleaning, and outlier auditing."""

from __future__ import annotations

import json
import logging
import os
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests

from src.config import (
    ALT_NEW_MATCHES_RAW_PATH,
    CLEANED_DELIVERIES_PATH,
    CLEANED_MATCHES_PATH,
    DATA_QUALITY_REPORT_PATH,
    DELIVERIES_COLUMN_VARIANTS,
    DELIVERIES_RAW_PATH,
    MATCHES_COLUMN_VARIANTS,
    MATCHES_RAW_PATH,
    NEW_DELIVERIES_RAW_PATH,
    NEW_MATCHES_RAW_PATH,
    OUTPUTS_DIR,
    PLAYERS_DATA_PATH,
    REQUIRED_DELIVERIES_COLUMNS,
    REQUIRED_MATCHES_COLUMNS,
    SEASON_YEAR_MAP,
    TEAM_NAME_MAP,
    TEAMS_DATA_PATH,
    VENUE_NAME_MAP,
)

logger = logging.getLogger(__name__)


class DatasetValidationError(Exception):
    """Raised when dataset files are missing or fail schema validation."""


def _map_columns(df: pd.DataFrame, variant_map: Dict[str, str]) -> pd.DataFrame:
    """Rename variant column names to canonical names using a mapping dictionary."""
    # Step 1: Strip whitespace and lowercase column names for reliable matching
    cleaned_cols = {col: col.strip() for col in df.columns}
    df = df.rename(columns=cleaned_cols)

    rename_dict: Dict[str, str] = {}
    for col in df.columns:
        lower_col = col.lower()
        if lower_col in variant_map:
            target = variant_map[lower_col]
            # Avoid colliding if canonical column already exists
            if target not in rename_dict.values() and (
                target not in df.columns or col == target
            ):
                rename_dict[col] = target

    return df.rename(columns=rename_dict)


def validate_schema(
    df: pd.DataFrame,
    required_cols: List[str],
    dataset_name: str,
) -> None:
    """Verify that all required canonical columns exist in the DataFrame."""
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        raise DatasetValidationError(
            f"[{dataset_name}] Missing required column(s): {missing}.\n"
            f"Found columns: {list(df.columns)}.\n"
            "Please verify you downloaded the Kaggle 'IPL Complete Dataset (2008-2024)' "
            "and placed matches.csv and deliveries.csv inside dataset/."
        )


def _apply_lookup_maps(
    matches_df: pd.DataFrame,
    deliveries_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Map numeric team/player IDs to names when using the 2008-2026 relational schema."""
    if TEAMS_DATA_PATH.exists():
        teams_map_df = pd.read_csv(TEAMS_DATA_PATH)
        id_to_team = dict(zip(teams_map_df["team_id"], teams_map_df["team_name"]))
        for col in ["team1", "team2", "toss_winner", "winner"]:
            if col in matches_df.columns and pd.api.types.is_numeric_dtype(matches_df[col]):
                matches_df[col] = matches_df[col].map(id_to_team)
        for col in ["batting_team", "bowling_team"]:
            if col in deliveries_df.columns and pd.api.types.is_numeric_dtype(deliveries_df[col]):
                deliveries_df[col] = deliveries_df[col].map(id_to_team)

    if PLAYERS_DATA_PATH.exists() and "player_of_match" in matches_df.columns:
        if pd.api.types.is_numeric_dtype(matches_df["player_of_match"]):
            players_map_df = pd.read_csv(PLAYERS_DATA_PATH)
            id_to_player = dict(zip(players_map_df["player_id"], players_map_df["player_name"]))
            matches_df["player_of_match"] = matches_df["player_of_match"].map(id_to_player)

    return matches_df, deliveries_df


def _maybe_download_from_kaggle(target_dir: Path) -> Optional[str]:
    """Download dataset from Kaggle if CSVs are missing and KAGGLE_USERNAME/KAGGLE_KEY are set."""
    username = os.environ.get("KAGGLE_USERNAME", "").strip()
    key = os.environ.get("KAGGLE_KEY", "").strip()
    if not username or not key:
        return "KAGGLE_USERNAME / KAGGLE_KEY environment variables are not set."

    slug = os.environ.get("KAGGLE_DATASET", "maratheabhishek/ipl-dataset-2008-to-2025").strip()
    url = f"https://www.kaggle.com/api/v1/datasets/download/{slug}"
    target_dir.mkdir(parents=True, exist_ok=True)
    zip_path = target_dir / "kaggle_dataset.zip"

    logger.info("Downloading Kaggle dataset '%s' into %s...", slug, target_dir)
    try:
        # Step 1: Request Kaggle API without auto-following redirect (GCS rejects Basic Auth header)
        resp = requests.get(url, auth=(username, key), allow_redirects=False, timeout=60)
        if resp.status_code in (301, 302, 303, 307, 308) and "Location" in resp.headers:
            dl_resp = requests.get(resp.headers["Location"], stream=True, timeout=180)
        else:
            dl_resp = resp
        dl_resp.raise_for_status()

        with open(zip_path, "wb") as out_f:
            for chunk in dl_resp.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    out_f.write(chunk)

        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(target_dir)
        zip_path.unlink(missing_ok=True)
        logger.info("Kaggle dataset extracted to %s", target_dir)
        return None
    except Exception as exc:
        logger.warning("Kaggle auto-download failed: %s", exc)
        return f"Kaggle auto-download failed: {exc}"


def load_raw_datasets(
    matches_path: Path = MATCHES_RAW_PATH,
    deliveries_path: Path = DELIVERIES_RAW_PATH,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load raw CSV files with friendly error messages and schema validation."""
    dl_note = ""
    has_local = (
        (ALT_NEW_MATCHES_RAW_PATH.exists() and NEW_DELIVERIES_RAW_PATH.exists())
        or (NEW_MATCHES_RAW_PATH.exists() and NEW_DELIVERIES_RAW_PATH.exists())
        or (MATCHES_RAW_PATH.exists() and DELIVERIES_RAW_PATH.exists())
    )
    if not has_local:
        dl_err = _maybe_download_from_kaggle(matches_path.parent)
        if dl_err:
            dl_note = f"\nAuto-download status: {dl_err}"

    if matches_path == MATCHES_RAW_PATH and deliveries_path == DELIVERIES_RAW_PATH:
        if ALT_NEW_MATCHES_RAW_PATH.exists() and NEW_DELIVERIES_RAW_PATH.exists():
            matches_path = ALT_NEW_MATCHES_RAW_PATH
            deliveries_path = NEW_DELIVERIES_RAW_PATH
        elif NEW_MATCHES_RAW_PATH.exists() and NEW_DELIVERIES_RAW_PATH.exists():
            matches_path = NEW_MATCHES_RAW_PATH
            deliveries_path = NEW_DELIVERIES_RAW_PATH

    for label, path in [("matches CSV", matches_path), ("deliveries CSV", deliveries_path)]:
        if not path.exists():
            raise DatasetValidationError(
                f"Dataset file not found: {path}\n"
                f"Please download '{label}' from Kaggle and place it in: {path.parent}"
                f"{dl_note}"
            )

    try:
        matches_raw = pd.read_csv(matches_path)
        deliveries_raw = pd.read_csv(deliveries_path)
    except Exception as exc:
        raise DatasetValidationError(f"Failed to read CSV files: {exc}") from exc

    # Normalize column variants (e.g., id -> match_id, batsman -> batter)
    matches_raw = _map_columns(matches_raw, MATCHES_COLUMN_VARIANTS)
    deliveries_raw = _map_columns(deliveries_raw, DELIVERIES_COLUMN_VARIANTS)

    # Resolve numeric IDs if using the 2008-2026 relational dataset
    matches_raw, deliveries_raw = _apply_lookup_maps(matches_raw, deliveries_raw)

    validate_schema(matches_raw, REQUIRED_MATCHES_COLUMNS, matches_path.name)
    validate_schema(deliveries_raw, REQUIRED_DELIVERIES_COLUMNS, deliveries_path.name)

    logger.info(
        "Loaded raw datasets (%s, %s): matches=%s, deliveries=%s",
        matches_path.name,
        deliveries_path.name,
        matches_raw.shape,
        deliveries_raw.shape,
    )
    return matches_raw, deliveries_raw


def generate_missing_report(df: pd.DataFrame) -> Dict[str, Dict[str, Any]]:
    """Compute column-wise missing counts and percentages."""
    total_rows = len(df)
    report: Dict[str, Dict[str, Any]] = {}
    for col in df.columns:
        null_count = int(df[col].isna().sum())
        if null_count > 0:
            report[col] = {
                "missing_count": null_count,
                "missing_pct": round((null_count / total_rows) * 100, 3) if total_rows else 0.0,
            }
    return report


def _standardize_season(val: Any) -> int:
    """Convert season formats like '2007/08' or '2020/21' into integer year."""
    s = str(val).strip()
    if s in SEASON_YEAR_MAP:
        return SEASON_YEAR_MAP[s]
    if "/" in s:
        s = s.split("/")[0]
    return int(float(s))


def clean_matches(matches: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Clean and standardize matches.csv with step-by-step audit metadata."""
    df = matches.copy()
    audit: Dict[str, Any] = {
        "raw_shape": list(df.shape),
        "missing_before": generate_missing_report(df),
    }

    # Step 1: Remove exact duplicate rows and duplicate match_id entries
    before_dups = len(df)
    df = df.drop_duplicates()
    df = df.drop_duplicates(subset=["match_id"], keep="first")
    audit["duplicates_removed"] = int(before_dups - len(df))

    # Step 2: Standardize season formats (e.g., "2007/08" -> 2008) into integer year
    df["season_year"] = df["season"].apply(_standardize_season).astype(int)
    df["season"] = df["season_year"]

    # Step 3: Fix date dtype to datetime64[ns]
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    # Step 4: Standardize team names across all team-referencing columns
    for col in ["team1", "team2", "toss_winner", "winner"]:
        if col in df.columns:
            df[col] = df[col].astype("string").str.strip()
            df[col] = df[col].replace(TEAM_NAME_MAP)

    # Step 5: Standardize venue names so historical aliases map to one stadium
    df["venue"] = df["venue"].astype("string").str.strip().replace(VENUE_NAME_MAP)

    # Step 6: Justified missing-value handling per column
    # - city: infer from venue where possible, else 'Unknown' (UAE/neutral venues)
    if "city" in df.columns:
        venue_city_map = (
            df.dropna(subset=["city"])
            .groupby("venue")["city"]
            .agg(lambda s: s.mode().iloc[0] if not s.mode().empty else "Unknown")
            .to_dict()
        )
        df["city"] = df["city"].fillna(df["venue"].map(venue_city_map)).fillna("Unknown")

    # - player_of_match: missing only in abandoned/no-result matches -> 'Not Awarded'
    if "player_of_match" in df.columns:
        df["player_of_match"] = df["player_of_match"].fillna("Not Awarded")

    # - winner: missing in 'no result' matches -> 'No Result'
    df["result"] = df["result"].fillna("no result").astype(str).str.strip().str.lower()
    df["winner"] = df["winner"].fillna("No Result")

    # - method / dl_applied: missing means standard (non-DLS) match -> 'Normal'
    if "method" in df.columns:
        df["method"] = df["method"].fillna("Normal")
        df["is_dls"] = df["method"].str.upper().isin(["D/L", "DLS"])
    elif "dl_applied" in df.columns:
        df["is_dls"] = df["dl_applied"].fillna(0).astype(int) == 1
        df["method"] = np.where(df["is_dls"], "D/L", "Normal")
    else:
        df["is_dls"] = False
        df["method"] = "Normal"

    # - super_over: normalize to boolean flag
    if "super_over" in df.columns:
        df["is_super_over_match"] = (
            df["super_over"].astype(str).str.strip().str.upper().isin(["Y", "YES", "1", "TRUE"])
        )
    else:
        df["is_super_over_match"] = df["result"].eq("tie")

    # - result_margin / win_by_runs / win_by_wickets: fill 0 for tie/no-result
    for num_col in ["result_margin", "win_by_runs", "win_by_wickets", "target_runs", "target_overs"]:
        if num_col in df.columns:
            df[num_col] = pd.to_numeric(df[num_col], errors="coerce").fillna(0)

    # Normalize 'win' result (2008-2026 schema) into 'runs' / 'wickets' and populate result_margin
    if "win_by_runs" in df.columns and "win_by_wickets" in df.columns:
        is_runs_win = df["result"].eq("win") & (df["win_by_runs"] > 0)
        is_wkts_win = df["result"].eq("win") & (df["win_by_wickets"] > 0)
        df.loc[is_runs_win, "result"] = "runs"
        df.loc[is_wkts_win, "result"] = "wickets"
        if "result_margin" not in df.columns:
            df["result_margin"] = np.where(
                df["win_by_runs"] > 0, df["win_by_runs"], df["win_by_wickets"]
            )

    # - umpires & match_type: fill 'Unknown' / 'League'
    for cat_col, default_val in [("umpire1", "Unknown"), ("umpire2", "Unknown"), ("match_type", "League")]:
        if cat_col in df.columns:
            df[cat_col] = df[cat_col].fillna(default_val)

    # Step 7: Cast integer IDs and sort chronologically
    df["match_id"] = df["match_id"].astype(int)
    df = df.sort_values(["date", "match_id"]).reset_index(drop=True)

    audit["clean_shape"] = list(df.shape)
    audit["missing_after"] = generate_missing_report(df)
    return df, audit


def clean_deliveries(deliveries: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Clean and standardize deliveries.csv with justified imputations and IQR audit."""
    df = deliveries.copy()
    audit: Dict[str, Any] = {
        "raw_shape": list(df.shape),
        "missing_before": generate_missing_report(df),
    }

    # Step 1: Remove exact duplicate ball records
    before_dups = len(df)
    df = df.drop_duplicates()
    audit["duplicates_removed"] = int(before_dups - len(df))

    # Step 2: Standardize team names in batting_team and bowling_team
    for col in ["batting_team", "bowling_team"]:
        df[col] = df[col].astype("string").str.strip().replace(TEAM_NAME_MAP)

    # Step 3: Strip player name whitespace
    for col in ["batter", "bowler", "non_striker"]:
        df[col] = df[col].astype(str).str.strip()

    # Step 4: Justified missing-value handling per column
    # - extras_type: missing on legal deliveries with 0 extras -> 'none'
    if "extras_type" in df.columns:
        df["extras_type"] = df["extras_type"].fillna("none").astype(str).str.strip().str.lower()
    elif {"is_wide_ball", "is_no_ball", "is_leg_bye", "is_bye"}.issubset(df.columns):
        df["extras_type"] = np.select(
            [
                df["is_wide_ball"].fillna(False).astype(bool),
                df["is_no_ball"].fillna(False).astype(bool),
                df["is_leg_bye"].fillna(False).astype(bool),
                df["is_bye"].fillna(False).astype(bool),
            ],
            ["wides", "noballs", "legbyes", "byes"],
            default="none",
        )
    else:
        df["extras_type"] = "none"

    # - player_dismissed, dismissal_kind, fielder: missing when no wicket fell -> 'none'
    for col in ["player_dismissed", "dismissal_kind", "fielder"]:
        if col in df.columns:
            df[col] = df[col].fillna("none").astype(str).str.strip()

    df["dismissal_kind"] = df["dismissal_kind"].str.lower()

    # Step 5: Cast numeric and flag columns cleanly
    int_cols = ["match_id", "inning", "over", "ball", "batsman_runs", "extra_runs", "total_runs"]
    for col in int_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    if "is_wicket" in df.columns:
        df["is_wicket"] = pd.to_numeric(df["is_wicket"], errors="coerce").fillna(0).astype(int)
    else:
        df["is_wicket"] = (df["player_dismissed"] != "none").astype(int)

    if "is_super_over" in df.columns:
        df["is_super_over"] = pd.to_numeric(df["is_super_over"], errors="coerce").fillna(0).astype(int)
    else:
        # In Kaggle 2008-2024 schema, innings > 2 represent super overs
        df["is_super_over"] = (df["inning"] > 2).astype(int)

    # Step 6: Outlier detection using IQR on ball-level total_runs & match-level batter runs
    # Note: Genuine high scores (e.g., 175*, 140*) are domain-valid and MUST NOT be dropped.
    q1 = float(df["total_runs"].quantile(0.25))
    q3 = float(df["total_runs"].quantile(0.75))
    iqr = q3 - q1
    upper_bound = q3 + 1.5 * iqr
    df["is_run_outlier_iqr"] = df["total_runs"] > upper_bound
    audit["iqr_ball_runs"] = {
        "q1": q1,
        "q3": q3,
        "iqr": iqr,
        "upper_bound": upper_bound,
        "flagged_count": int(df["is_run_outlier_iqr"].sum()),
        "action": "Flagged only; retained because 4s/6s/no-ball boundaries are valid cricket events.",
    }

    audit["clean_shape"] = list(df.shape)
    audit["missing_after"] = generate_missing_report(df)
    return df, audit


def run_cleaning_pipeline(save_outputs: bool = True) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Execute full load, validation, cleaning, and quality-report export."""
    matches_raw, deliveries_raw = load_raw_datasets()
    matches_clean, matches_audit = clean_matches(matches_raw)
    deliveries_clean, deliveries_audit = clean_deliveries(deliveries_raw)

    quality_report: Dict[str, Any] = {
        "matches": matches_audit,
        "deliveries": deliveries_audit,
    }

    if save_outputs:
        try:
            OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
            matches_clean.to_csv(CLEANED_MATCHES_PATH, index=False)
            deliveries_clean.to_csv(CLEANED_DELIVERIES_PATH, index=False)
            with open(DATA_QUALITY_REPORT_PATH, "w", encoding="utf-8") as f:
                json.dump(quality_report, f, indent=2, default=str)
            logger.info("Saved cleaned datasets and quality report to %s", OUTPUTS_DIR)
        except OSError as exc:
            logger.error("Failed to save cleaned outputs: %s", exc)
            raise

    return matches_clean, deliveries_clean, quality_report
