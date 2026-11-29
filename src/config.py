"""Central configuration constants, mappings, and thresholds for IPL Data Analysis."""

from pathlib import Path
from typing import Dict, List, Tuple

# ---------------------------------------------------------------------------
# Project Paths
# ---------------------------------------------------------------------------
BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATASET_DIR: Path = BASE_DIR / "dataset"
OUTPUTS_DIR: Path = BASE_DIR / "outputs"
NOTEBOOKS_DIR: Path = BASE_DIR / "notebooks"

MATCHES_RAW_PATH: Path = DATASET_DIR / "matches.csv"
DELIVERIES_RAW_PATH: Path = DATASET_DIR / "deliveries.csv"
ALT_NEW_MATCHES_RAW_PATH: Path = DATASET_DIR / "IPL_Matches_Data_2008_2026.csv"
NEW_MATCHES_RAW_PATH: Path = DATASET_DIR / "ipl_matches_data.csv"
NEW_DELIVERIES_RAW_PATH: Path = DATASET_DIR / "ball_by_ball_data.csv"
TEAMS_DATA_PATH: Path = DATASET_DIR / "teams_data.csv"
PLAYERS_DATA_PATH: Path = DATASET_DIR / "players-data-updated.csv"
PLAYER_IMAGES_PATH: Path = DATASET_DIR / "ipl_player_images.csv"

CLEANED_MATCHES_PATH: Path = OUTPUTS_DIR / "cleaned_matches.csv"
CLEANED_DELIVERIES_PATH: Path = OUTPUTS_DIR / "cleaned_deliveries.csv"
WRANGLED_DATA_PATH: Path = OUTPUTS_DIR / "wrangled_deliveries.csv"
DATA_QUALITY_REPORT_PATH: Path = OUTPUTS_DIR / "data_quality_report.json"

# ---------------------------------------------------------------------------
# Schema Validation & Column Variant Mappings
# ---------------------------------------------------------------------------
# Maps variant column names (from different Kaggle IPL releases) -> canonical name
MATCHES_COLUMN_VARIANTS: Dict[str, str] = {
    "id": "match_id",
    "match_id": "match_id",
    "season": "season",
    "city": "city",
    "date": "date",
    "match_date": "date",
    "match_type": "match_type",
    "player_of_match": "player_of_match",
    "venue": "venue",
    "team1": "team1",
    "team2": "team2",
    "toss_winner": "toss_winner",
    "toss_decision": "toss_decision",
    "winner": "winner",
    "match_winner": "winner",
    "result": "result",
    "result_margin": "result_margin",
    "target_runs": "target_runs",
    "target_overs": "target_overs",
    "super_over": "super_over",
    "method": "method",
    "dl_applied": "dl_applied",
    "win_by_runs": "win_by_runs",
    "win_by_wickets": "win_by_wickets",
    "umpire1": "umpire1",
    "umpire2": "umpire2",
}

DELIVERIES_COLUMN_VARIANTS: Dict[str, str] = {
    "match_id": "match_id",
    "id": "match_id",
    "inning": "inning",
    "innings": "inning",
    "batting_team": "batting_team",
    "team_batting": "batting_team",
    "bowling_team": "bowling_team",
    "team_bowling": "bowling_team",
    "over": "over",
    "over_number": "over",
    "ball": "ball",
    "ball_number": "ball",
    "batter": "batter",
    "batsman": "batter",
    "bowler": "bowler",
    "non_striker": "non_striker",
    "batsman_runs": "batsman_runs",
    "batter_runs": "batsman_runs",
    "extra_runs": "extra_runs",
    "extras": "extra_runs",
    "total_runs": "total_runs",
    "extras_type": "extras_type",
    "is_wicket": "is_wicket",
    "player_dismissed": "player_dismissed",
    "player_out": "player_dismissed",
    "dismissal_kind": "dismissal_kind",
    "wicket_kind": "dismissal_kind",
    "fielder": "fielder",
    "fielders_involved": "fielder",
    "is_super_over": "is_super_over",
    "wide_runs": "wide_runs",
    "wide_ball_runs": "wide_runs",
    "bye_runs": "bye_runs",
    "legbye_runs": "legbye_runs",
    "leg_bye_runs": "legbye_runs",
    "noball_runs": "noball_runs",
    "no_ball_runs": "noball_runs",
    "penalty_runs": "penalty_runs",
}

# Minimum canonical columns required after variant mapping
REQUIRED_MATCHES_COLUMNS: List[str] = [
    "match_id",
    "season",
    "date",
    "venue",
    "team1",
    "team2",
    "toss_winner",
    "toss_decision",
    "winner",
    "result",
]

REQUIRED_DELIVERIES_COLUMNS: List[str] = [
    "match_id",
    "inning",
    "batting_team",
    "bowling_team",
    "over",
    "ball",
    "batter",
    "bowler",
    "non_striker",
    "batsman_runs",
    "extra_runs",
    "total_runs",
    "player_dismissed",
    "dismissal_kind",
]

# ---------------------------------------------------------------------------
# Standardization Maps (Teams, Venues, Seasons)
# ---------------------------------------------------------------------------
TEAM_NAME_MAP: Dict[str, str] = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiant": "Rising Pune Supergiants",
    "Rising Pune Supergiants": "Rising Pune Supergiants",
    "Deccan Chargers": "Deccan Chargers",
    "Gujarat Lions": "Gujarat Lions",
    "Gujarat Titans": "Gujarat Titans",
    "Lucknow Super Giants": "Lucknow Super Giants",
    "Pune Warriors": "Pune Warriors India",
    "Pune Warriors India": "Pune Warriors India",
    "Kochi Tuskers Kerala": "Kochi Tuskers Kerala",
    "Chennai Super Kings": "Chennai Super Kings",
    "Mumbai Indians": "Mumbai Indians",
    "Kolkata Knight Riders": "Kolkata Knight Riders",
    "Rajasthan Royals": "Rajasthan Royals",
    "Sunrisers Hyderabad": "Sunrisers Hyderabad",
}

VENUE_NAME_MAP: Dict[str, str] = {
    "M Chinnaswamy Stadium": "M. Chinnaswamy Stadium",
    "M Chinnaswamy Stadium, Bengaluru": "M. Chinnaswamy Stadium",
    "M.Chinnaswamy Stadium": "M. Chinnaswamy Stadium",
    "MA Chidambaram Stadium, Chepauk": "MA Chidambaram Stadium",
    "MA Chidambaram Stadium, Chepauk, Chennai": "MA Chidambaram Stadium",
    "Wankhede Stadium, Mumbai": "Wankhede Stadium",
    "Eden Gardens, Kolkata": "Eden Gardens",
    "Feroz Shah Kotla": "Arun Jaitley Stadium",
    "Arun Jaitley Stadium, Delhi": "Arun Jaitley Stadium",
    "Sawai Mansingh Stadium, Jaipur": "Sawai Mansingh Stadium",
    "Rajiv Gandhi International Stadium, Uppal": "Rajiv Gandhi International Stadium",
    "Rajiv Gandhi International Stadium, Uppal, Hyderabad": "Rajiv Gandhi International Stadium",
    "Punjab Cricket Association Stadium, Mohali": "IS Bindra Stadium, Mohali",
    "Punjab Cricket Association IS Bindra Stadium, Mohali": "IS Bindra Stadium, Mohali",
    "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh": "IS Bindra Stadium, Mohali",
    "Punjab Cricket Association IS Bindra Stadium": "IS Bindra Stadium, Mohali",
    "Dr DY Patil Sports Academy, Mumbai": "Dr DY Patil Sports Academy",
    "Brabourne Stadium, Mumbai": "Brabourne Stadium",
    "Maharashtra Cricket Association Stadium, Pune": "Maharashtra Cricket Association Stadium",
    "Subrata Roy Sahara Stadium": "Maharashtra Cricket Association Stadium",
    "Sardar Patel Stadium, Motera": "Narendra Modi Stadium",
    "Narendra Modi Stadium, Ahmedabad": "Narendra Modi Stadium",
    "Himachal Pradesh Cricket Association Stadium, Dharamsala": "HPCA Stadium, Dharamsala",
    "Himachal Pradesh Cricket Association Stadium": "HPCA Stadium, Dharamsala",
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium, Visakhapatnam": "ACA-VDCA Stadium, Visakhapatnam",
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium": "ACA-VDCA Stadium, Visakhapatnam",
    "Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium, Lucknow": "Ekana Cricket Stadium, Lucknow",
    "Barsapara Cricket Stadium, Guwahati": "Barsapara Cricket Stadium",
    "Maharaja Yadavindra Singh International Cricket Stadium, Mullanpur": "Mullanpur Cricket Stadium",
    "Zayed Cricket Stadium, Abu Dhabi": "Sheikh Zayed Stadium",
}

SEASON_YEAR_MAP: Dict[str, int] = {
    "2007/08": 2008,
    "2009/10": 2010,
    "2020/21": 2020,
}

# ---------------------------------------------------------------------------
# Color Palettes (Team Colors + Color-Blind Safe Palette)
# ---------------------------------------------------------------------------
TEAM_COLORS: Dict[str, str] = {
    "Chennai Super Kings": "#F9CD05",
    "Mumbai Indians": "#004BA0",
    "Royal Challengers Bengaluru": "#EC1C24",
    "Kolkata Knight Riders": "#3A225D",
    "Sunrisers Hyderabad": "#FF822A",
    "Rajasthan Royals": "#EA1A85",
    "Delhi Capitals": "#17479E",
    "Punjab Kings": "#DD1F2D",
    "Gujarat Titans": "#1B2133",
    "Lucknow Super Giants": "#00AEEF",
    "Deccan Chargers": "#4A607A",
    "Rising Pune Supergiants": "#8E3A59",
    "Gujarat Lions": "#E04F16",
    "Pune Warriors India": "#2F9BE3",
    "Kochi Tuskers Kerala": "#6E4B9E",
}

# Okabe-Ito color-blind-safe palette for non-team categorical charts
COLORBLIND_PALETTE: List[str] = [
    "#0072B2",
    "#E69F00",
    "#009E73",
    "#CC79A7",
    "#56B4E9",
    "#D55E00",
    "#F0E442",
    "#332288",
]

PRIMARY_COLOR: str = "#0B2545"
ACCENT_COLOR: str = "#F57C00"

# ---------------------------------------------------------------------------
# Cricket Rules & Analytics Thresholds
# ---------------------------------------------------------------------------
NON_BOWLER_DISMISSALS: Tuple[str, ...] = (
    "run out",
    "retired hurt",
    "retired out",
    "obstructing the field",
)

# Match phases (0-indexed overs in Kaggle deliveries.csv: 0..5, 6..14, 15..19)
POWERPLAY_MAX_OVER: int = 5
MIDDLE_MAX_OVER: int = 14

DEFAULT_MIN_RUNS_BATTING: int = 500
DEFAULT_MIN_BALLS_BATTING: int = 300
DEFAULT_MIN_OVERS_BOWLING: int = 30
DEFAULT_MIN_BALLS_CLUSTERING: int = 300

# ---------------------------------------------------------------------------
# Data Mining Hyperparameters
# ---------------------------------------------------------------------------
RANDOM_STATE: int = 42
KMEANS_K_RANGE: Tuple[int, int] = (2, 8)
DECISION_TREE_TEST_RATIO: float = 0.20
APRIORI_MIN_SUPPORT: float = 0.05
APRIORI_MIN_CONFIDENCE: float = 0.55
