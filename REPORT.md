# IPL Cricket Data Analysis Using Data Mining and Data Wrangling Techniques
### Undergraduate Mini-Project Report (BE Computer Science & Engineering)

---

## 1. Abstract
The Indian Premier League (IPL) generates rich, high-granularity ball-by-ball and match-level data across seasons, teams, and venues. Raw sports datasets frequently suffer from missing values, duplicate entries, inconsistent franchise and stadium naming, mixed season formats, and non-standard schema variants. This project presents an end-to-end **Data Wrangling and Data Mining** pipeline built in Python (`pandas`, `numpy`, `scikit-learn`, `mlxtend`, `matplotlib`, `seaborn`, `Flask`, and `Plotly.js`) using the Kaggle *IPL Complete Dataset (2008–2024)*. After rigorous schema validation, cleaning, and cricket-domain feature engineering, the system performs domain analytics across batting, bowling, teams, and venues, and applies three core data mining algorithms: **K-Means Clustering** for batsman segmentation, **Decision Tree Classification** for pre-match winner prediction (with chronological splitting and zero data leakage), and **Apriori Association Rule Mining** for innings-level tactical pattern discovery. Results are exported as static publication-ready charts and served through an interactive 9-page Web UI.

---

## 2. Introduction
Sports analytics has evolved from basic scorekeeping into a data-driven discipline combining data engineering, statistical modeling, and machine learning. In T20 cricket—specifically the IPL—every delivery records contextual metadata (over, ball, batter, bowler, extras, dismissal type, venue, and toss). However, meaningful insights cannot be extracted directly from raw CSV exports without resolving historical franchise renames (e.g., *Delhi Daredevils* → *Delhi Capitals*, *Royal Challengers Bangalore* → *Royal Challengers Bengaluru*), venue aliases, and strict cricket-law calculations (e.g., excluding wides from balls faced and excluding run-outs from bowler wickets). This project demonstrates how systematic data wrangling enables trustworthy data mining and interactive decision-support visualization.

---

## 3. Problem Statement
Raw IPL ball-by-ball and match datasets contain structural inconsistencies, missing values in contextual columns, and schema variations across releases. Furthermore, naive statistical aggregations often violate official cricket scoring rules, producing misleading player averages, strike rates, and economy rates. Many student dashboards stop at descriptive bar charts without demonstrating genuine **data wrangling audits** or **machine learning / pattern mining**. There is a need for an end-to-end, reproducible pipeline that:
1. Cleans, validates, and standardizes raw IPL data with transparent before/after quality metrics.
2. Enforces official cricket rules during feature engineering and aggregation.
3. Applies unsupervised, supervised, and association-rule data mining techniques with honest evaluation.

---

## 4. Objectives
- **Schema Validation & Cleaning**: Validate `matches.csv` and `deliveries.csv` using a column-variant mapping dictionary, remove duplicates, standardize team/venue/season names, cast data types, and audit missing values and outliers.
- **Cricket-Accurate Data Wrangling**: Merge match and delivery tables and derive domain-specific flags (`match_phase`, `is_batter_ball`, `is_legal_delivery`, `bowler_runs`, `is_bowler_wicket`, `is_boundary`, `batting_first`, `toss_winner_won_match`, `is_dls`, `is_no_result`).
- **Domain Analytics**: Compute leaderboards for batting, bowling, franchises, toss decisions, home/away splits, and venues using configurable minimum qualification thresholds.
- **Data Mining**:
  - Segment batters into tactical archetypes via **K-Means** (`StandardScaler`, Elbow + Silhouette).
  - Predict match winners using **Decision Tree** on strictly pre-match features with chronological train/test splitting.
  - Discover innings-level winning patterns using **Apriori Association Rule Mining**.
- **Visualization & Web UI**: Generate 8 static PNG charts (`outputs/`) and serve a responsive, light/dark-mode interactive 9-page Web UI (`Flask + Plotly.js`).

---

## 5. Existing System
Existing IPL analytics portals and basic mini-projects typically suffer from the following limitations:
- **Stats-Only Focus**: Display static leaderboards without demonstrating data cleaning, missing-value justification, or data mining algorithms.
- **Cricket Rule Violations**: Count wides as balls faced, include byes/leg-byes in bowler runs conceded, or credit run-outs to bowler wickets.
- **Data Leakage in ML**: Train match-prediction models using in-match or post-match features (such as `result_margin` or `player_of_match`), resulting in artificially inflated accuracy.
- **Hardcoded or Unstandardized Teams**: Treat *Delhi Daredevils* and *Delhi Capitals* as separate franchises, fragmenting historical records.

---

## 6. Proposed System
The proposed system is a modular Python pipeline (`src/`) paired with a Flask + Plotly.js Web UI (`web/`):
- **Automated Schema Validator**: Maps Kaggle column variants (`id`↔`match_id`, `batsman`↔`batter`, `win_by_runs`↔`result_margin`) and raises clear, user-friendly errors if files or columns are missing.
- **Transparent Wrangling Audit**: Produces before/after missing-value reports and flags ball-level run outliers via IQR without deleting legitimate boundaries or high scores.
- **Strict Cricket & ML Integrity**: Enforces official cricket definitions, excludes Super Overs from career averages/economies, excludes No-Result matches from win percentages, and restricts the Decision Tree strictly to pre-match features.
- **Interactive Web UI**: Offers global filters (season range, teams, venues), configurable qualification thresholds, Light/Dark mode, computed insight callouts, and CSV exports.

---

## 7. System Architecture
```text
dataset/ (matches.csv, deliveries.csv)
   │
   ▼
src/data_cleaning.py
   • Schema validation & column-variant mapping
   • Missing-value audit (before/after) & justified imputation
   • Deduplication, team/venue/season standardization, IQR outlier flagging
   │
   ▼
src/data_wrangling.py
   • Inner join on match_id
   • Super Over / DLS / No-Result explicit tagging
   • Derived cricket-rule features (match_phase, is_batter_ball, bowler_runs, is_bowler_wicket)
   │
   ├──────────────────────────────────────┐
   ▼                                      ▼
src/data_mining.py                 src/visualization.py
   • Batting, Bowling, Team, Match    • 8 Matplotlib/Seaborn PNGs -> outputs/
   • K-Means, Decision Tree, Apriori
   │                                      │
   └──────────────────┬───────────────────┘
                      ▼
web/server.py (Flask REST API) ──▶ web/static/ (9-Page Plotly.js Web UI)
```

---

## 8. Methodology
1. **Data Acquisition**: Load `matches.csv` and `deliveries.csv` from `dataset/`.
2. **Data Cleaning**: Normalize column names, deduplicate rows, standardize categorical labels, cast dates and integers, impute missing values with column-specific justifications, and flag IQR outliers.
3. **Data Wrangling**: Merge deliveries with match metadata on `match_id`, derive phase and legality flags, and export `outputs/wrangled_deliveries.csv`.
4. **Exploratory & Domain Analytics**: Aggregate batting, bowling, team, toss, venue, and season statistics with configurable thresholds.
5. **Data Mining**: Execute K-Means clustering, chronological Decision Tree classification, and Apriori rule mining.
6. **Evaluation & Visualization**: Export 8 static charts, run sanity checks against official IPL records, and serve interactive views via Flask + Plotly.js.

---

## 9. Data Wrangling Techniques
- **Schema Normalization**: Dictionary-driven renaming handles Kaggle schema differences (`batsman` → `batter`, `id` → `match_id`).
- **Missing-Value Handling**:
  - `city`: Inferred from `venue` mode where possible, otherwise `"Unknown"`.
  - `player_of_match` & `winner`: Filled with `"Not Awarded"` and `"No Result"` for abandoned matches.
  - `method` / `dl_applied`: Missing filled as `"Normal"` (`is_dls = False`).
  - `extras_type`, `player_dismissed`, `dismissal_kind`, `fielder`: Missing filled with `"none"` on normal/non-wicket deliveries.
- **Inconsistency Resolution**:
  - Merged renamed franchises (*Delhi Daredevils* → *Delhi Capitals*, *Kings XI Punjab* → *Punjab Kings*, *Royal Challengers Bangalore* → *Royal Challengers Bengaluru*).
  - Unified stadium aliases (e.g., *Feroz Shah Kotla* → *Arun Jaitley Stadium*, *Sardar Patel Stadium, Motera* → *Narendra Modi Stadium*).
  - Parsed season formats like `"2007/08"` and `"2020/21"` into integer years (`2008`, `2020`).
- **Outlier Handling**: Applied Interquartile Range (`Q3 + 1.5 × IQR`) on `total_runs` to flag outliers (`is_run_outlier_iqr`) without removing genuine 4s, 6s, or high individual scores.

---

## 10. Data Mining Algorithms
1. **K-Means Player Segmentation (Unsupervised)**:
   - Filters batters with `balls >= 300` (configurable).
   - Uses 4 standardized features (`StandardScaler`): `runs`, `strike_rate`, `average`, `boundary_pct`.
   - Evaluates `K` from `2` to `8` using Elbow inertia and Silhouette score, then labels clusters in plain English from centroid ranks.
2. **Decision Tree Match-Winner Prediction (Supervised)**:
   - Uses **strictly pre-match features**: `team1`, `team2`, `toss_winner`, `toss_decision`, `venue`, `season_year`.
   - Applies `OneHotEncoder(handle_unknown="ignore")` and `DecisionTreeClassifier(max_depth=5, min_samples_leaf=10)`.
   - Uses a chronological 80/20 train/test split and compares against a majority-class baseline using Accuracy, Precision, Recall, F1, and Confusion Matrix.
3. **Apriori Association Rule Mining (Pattern Discovery)**:
   - Models each regular match innings (`inning` 1 or 2) as a transaction with boolean items (`Powerplay_Runs_High`, `Early_Wickets`, `Death_Runs_High`, `High_Boundaries`, `Batting_First`/`Chasing`, `Toss_Won_By_Batting_Team`, `Won`/`Lost`).
   - Uses `mlxtend.frequent_patterns.apriori` and `association_rules` to rank rules by **Lift**, **Confidence**, and **Support**.

---

## 11. Results and Discussion
*(Run `python main.py` on your local Kaggle dataset and replace the placeholders below with your observed outputs.)*

### 11.1 Dataset & Sanity Checks
- **Total Matches Processed**: `[INSERT RESULT FROM OUTPUT: sanity.total_matches]`
- **Seasons Covered**: `[INSERT RESULT FROM OUTPUT: sanity.season_range]` (`[INSERT RESULT FROM OUTPUT: sanity.total_seasons]` seasons)
- **Total Deliveries**: `[INSERT RESULT FROM OUTPUT: sanity.total_deliveries]`
- **DLS Matches / No-Result Matches / Super Over Deliveries Excluded**: `[INSERT RESULT FROM OUTPUT: dls_matches]` / `[INSERT RESULT FROM OUTPUT: no_result_matches]` / `[INSERT RESULT FROM OUTPUT: super_over_deliveries_excluded_from_career]`
- **Top Run Scorer (Sanity Check)**: `[INSERT RESULT FROM OUTPUT: top_run_scorer]` with `[INSERT RESULT FROM OUTPUT: top_run_scorer_runs]` runs
- **Top Wicket Taker (Sanity Check)**: `[INSERT RESULT FROM OUTPUT: top_wicket_taker]` with `[INSERT RESULT FROM OUTPUT: top_wicket_taker_wickets]` wickets

### 11.2 Domain Analytics Summary
- **Top Franchise by Wins**: `[INSERT RESULT FROM OUTPUT: team_stats row 0]`
- **Overall Toss-Winner Win %**: `[INSERT RESULT FROM OUTPUT: overall_toss_win_pct]%`
- **Highest-Scoring Match**: `[INSERT RESULT FROM OUTPUT: highest_scoring_matches row 0]`
- **Reference Figures**: See generated charts `outputs/01_top_10_batsmen.png` through `outputs/08_venue_performance.png`.

### 11.3 K-Means Player Segmentation Results
- **Optimal K Selected**: `[INSERT RESULT FROM OUTPUT: km_res.optimal_k]` (Peak Silhouette Score: `[INSERT RESULT FROM OUTPUT: max silhouette]`)
- **Cluster Summary**: `[INSERT RESULT FROM OUTPUT: cluster_summary table — player_count, mean runs, strike_rate, average, boundary_pct, and plain-English cluster_label]`

### 11.4 Decision Tree Match-Winner Prediction Results
- **Chronological Split**: Train size = `[INSERT RESULT FROM OUTPUT: train_size]`, Test size = `[INSERT RESULT FROM OUTPUT: test_size]`
- **Test Accuracy vs Majority-Class Baseline**: `[INSERT RESULT FROM OUTPUT: accuracy]` vs `[INSERT RESULT FROM OUTPUT: baseline_accuracy]`
- **Precision / Recall / F1**: `[INSERT RESULT FROM OUTPUT: precision]` / `[INSERT RESULT FROM OUTPUT: recall]` / `[INSERT RESULT FROM OUTPUT: f1]`
- **Top Pre-Match Feature**: `[INSERT RESULT FROM OUTPUT: feature_importance row 0]`
- **Discussion**: Pre-match accuracy is naturally modest because pre-toss/pre-ball metadata cannot observe live batting collapses, death-over execution, injuries, or dew conditions without introducing target leakage.

### 11.5 Apriori Association Rules Results
- **Transactions (Innings Analyzed)**: `[INSERT RESULT FROM OUTPUT: transactions_count]`
- **Top 3 Tactical Rules**:
  1. `[INSERT RESULT FROM OUTPUT: Rule 1 — antecedents -> consequents | Support, Confidence, Lift]`
  2. `[INSERT RESULT FROM OUTPUT: Rule 2 — antecedents -> consequents | Support, Confidence, Lift]`
  3. `[INSERT RESULT FROM OUTPUT: Rule 3 — antecedents -> consequents | Support, Confidence, Lift]`

---

## 12. Advantages and Limitations
### Advantages
- Enforces official cricket rules (accurate batting average, strike rate, economy, and bowler wickets).
- Prevents data leakage in match prediction via strictly pre-match features and chronological splitting.
- Provides full wrangling transparency (before/after missing-value and outlier audits).
- Interactive, responsive Web UI with Light/Dark mode and CSV/PNG exports.

### Limitations
- Pre-match Decision Tree accuracy is bounded by the absence of player-form, squad-XI, and weather/pitch-moisture data.
- Home-vs-Away mapping uses primary franchise home cities and treats neutral/UAE seasons as Away/Neutral.
- Static GitHub Pages hosting cannot run the Python/Flask backend directly; live interactive analysis runs locally.

---

## 13. Future Scope
- Integrate **player-level rolling form** (last 5 matches) and **playing-XI ratings** using Gradient Boosting / XGBoost for stronger pre-match prediction.
- Add **live ball-by-ball win probability** estimation during an innings.
- Deploy the Flask + Plotly.js application to a Python cloud host (e.g., Render, Railway, or Azure App Service) for public live access.

---

## 14. Conclusion
This project successfully demonstrates how structured **Data Wrangling** transforms raw, inconsistent sports logs into an analysis-ready dataset, and how **Data Mining** (K-Means, Decision Tree, Apriori) extracts actionable cricket insights—player archetypes, realistic pre-match predictability limits, and innings-level winning patterns—delivered through both reproducible scripts and an interactive Web UI.

---

## 15. References
1. Patrick B., *IPL Complete Dataset (2008–2024)*, Kaggle: https://www.kaggle.com/datasets/patrickb1912/ipl-complete-dataset-20082020
2. Han, J., Kamber, M., & Pei, J., *Data Mining: Concepts and Techniques*, Morgan Kaufmann.
3. Pedregosa et al., *Scikit-learn: Machine Learning in Python*, JMLR 12, pp. 2825–2830 (2011).
4. Raschka, S., *MLxtend: Providing machine learning and data science utilities and extensions to Python's scientific computing stack*, JOSS (2018).
5. McKinney, W., *Data Structures for Statistical Computing in Python (pandas)*, SciPy (2010).
6. Pallets Projects, *Flask Web Framework Documentation*: https://flask.palletsprojects.com/
7. Plotly Technologies Inc., *Plotly.js Graphing Library*: https://plotly.com/javascript/

---

## 10 Likely Viva Questions & Answers

1. **Q: What is the difference between Data Cleaning and Data Wrangling in your project?**
   - **A:** Data Cleaning (`src/data_cleaning.py`) fixes raw quality issues—schema validation, duplicates, missing values, inconsistent team/venue names, data types, and outlier flagging. Data Wrangling (`src/data_wrangling.py`) transforms and enriches the cleaned data for analysis by merging `matches` + `deliveries` and engineering domain features (`match_phase`, `is_batter_ball`, `bowler_runs`, `is_bowler_wicket`, `toss_winner_won_match`).

2. **Q: How is Batting Average calculated in cricket, and how did you handle non-striker run-outs?**
   - **A:** Batting average is `total_runs / dismissals` (not innings played). In ball-by-ball data, a non-striker can be run out while another batter is on strike, so we count dismissals by grouping on `player_dismissed` (rather than `batter`) and merging onto the batter stats.

3. **Q: Why do wides and byes/leg-byes need special handling?**
   - **A:** Wides are not legal deliveries faced by the batter, so they are excluded from `balls` in Strike Rate. Byes and leg-byes are team extras not scored off the bat and not charged to the bowler, so they are excluded from `batsman_runs` and `bowler_runs` (economy rate).

4. **Q: Which dismissals are excluded from a bowler's wicket tally?**
   - **A:** `run out`, `retired hurt`, `retired out`, and `obstructing the field` are excluded via `NON_BOWLER_DISMISSALS` in `src/config.py`.

5. **Q: Why did you flag IQR outliers instead of deleting them?**
   - **A:** In cricket, 4s, 6s, and rare 150+ individual scores exceed `Q3 + 1.5 × IQR` statistically, but they are genuine domain events—not sensor errors. Removing them would corrupt player totals and averages.

6. **Q: How did you handle Super Overs, DLS, and No-Result matches?**
   - **A:** Super Over deliveries (`is_super_over == 1`) are excluded from career batting/bowling aggregates so they don't distort averages or economies. DLS matches are retained with an `is_dls` flag. No-Result matches are excluded from win-percentage calculations and ML prediction targets.

7. **Q: Why did you use `StandardScaler` before K-Means clustering, and how did you choose `K`?**
   - **A:** `runs` ranges up to thousands while `average` and `strike_rate` are in tens/hundreds; without `StandardScaler`, `runs` would dominate Euclidean distance. We evaluated `K` from 2 to 8 using both Elbow inertia and Silhouette score to pick a well-separated `K`.

8. **Q: Why is your Decision Tree accuracy modest, and why did you use a chronological split instead of a random split?**
   - **A:** We used strictly pre-match features (`team1`, `team2`, `toss_winner`, `toss_decision`, `venue`, `season_year`) with zero leakage (no `result_margin` or `player_of_match`). A chronological 80/20 split prevents future seasons from leaking into past predictions and reflects real-world forecasting. Modest accuracy is expected because pre-match metadata cannot capture in-match performance.

9. **Q: Explain Support, Confidence, and Lift in your Apriori Association Rules.**
   - **A:** **Support** is the fraction of innings containing both antecedent and consequent; **Confidence** is `P(Consequent | Antecedent)`; **Lift** measures how much more likely the consequent is given the antecedent compared to baseline (`Lift > 1` indicates positive association).

10. **Q: Why does the live interactive Web UI run on Flask (`127.0.0.1:5000`) while GitHub Pages shows a static portal?**
    - **A:** GitHub Pages only hosts static HTML/CSS/JS files and cannot execute Python (`pandas`, `scikit-learn`, `mlxtend`). Our Flask backend (`web/server.py`) runs the Python data mining pipeline dynamically and serves the interactive Plotly.js Web UI locally.
