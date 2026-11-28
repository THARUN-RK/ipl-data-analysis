# IPL Cricket Data Analysis Using Data Mining and Data Wrangling Techniques

An undergraduate BE CSE mini-project demonstrating **end-to-end data wrangling**, **cricket-rule-accurate domain analytics**, **data mining algorithms** (K-Means, Decision Tree, Apriori), **static Matplotlib/Seaborn charts**, and an **interactive 9-page Flask + Plotly.js Web UI**.

---

## Project Structure

```text
IPL-Data-Analysis/
├── dataset/                    # Place Kaggle matches.csv & deliveries.csv here
├── notebooks/
│   └── IPL_Analysis.ipynb      # Generated via src/generate_notebook.py
├── src/
│   ├── config.py               # Central constants, mappings, team colors, thresholds
│   ├── data_cleaning.py        # Schema validator, missing-value audit, IQR outliers
│   ├── data_wrangling.py       # Merge, cricket-rule flags, derived columns, sanity checks
│   ├── data_mining.py          # Batting/Bowling/Team/Match analytics + K-Means/DT/Apriori
│   ├── visualization.py        # 8 static PNG charts saved to outputs/
│   └── generate_notebook.py    # nbformat script generating notebooks/IPL_Analysis.ipynb
├── web/
│   ├── server.py               # Flask REST API & static Web UI server
│   └── static/                 # index.html, styles.css, app.js (Plotly.js SPA)
├── outputs/                    # Cleaned CSVs, quality JSON, and 8 PNG charts
├── main.py                     # CLI pipeline runner
└── requirements.txt
```

---

## Dataset Setup

Place either of these supported IPL dataset pairs inside `dataset/`:
- **2008–2026 Relational Dataset**: `IPL_Matches_Data_2008_2026.csv` (or `ipl_matches_data.csv`) + `ball_by_ball_data.csv` (with `teams_data.csv` & `players-data-updated.csv` for ID resolution).
- **Classic Kaggle Dataset (2008–2024)**: `matches.csv` + `deliveries.csv` (`https://www.kaggle.com/datasets/patrickb1912/ipl-complete-dataset-20082020`).

The schema validator in `src/data_cleaning.py` automatically detects the files, resolves numeric IDs, and maps column variants (`id`↔`match_id`, `batsman`↔`batter`, `over_number`↔`over`, `win_by_runs`↔`result_margin`, etc.).

---

## Quickstart

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the full wrangling, data mining, and chart-generation pipeline
python main.py

# 3. (Optional) Regenerate the Jupyter Notebook
python -m src.generate_notebook

# 4. Launch the interactive Web UI (http://127.0.0.1:5000)
python web/server.py
```

---

## Cricket Rules & Data Mining Highlights

- **Cricket Accuracy**:
  - Batting Average = `runs / dismissals` (using `player_dismissed` for non-striker run-outs).
  - Strike Rate excludes wides; Economy excludes byes/leg-byes; Bowler wickets exclude `run out`, `retired hurt`, `retired out`, and `obstructing the field`.
  - Super Overs are excluded from career averages/economies; No-Result matches are excluded from win-% and ML targets; DLS matches are flagged via `is_dls`.
- **Data Mining**:
  - **K-Means Clustering**: Segments batters (`StandardScaler`, Elbow + Silhouette) into plain-English archetypes.
  - **Decision Tree**: Predicts match winners using **strictly pre-match features** (`team1`, `team2`, `toss_winner`, `toss_decision`, `venue`, `season_year`) with chronological train/test split and majority-class baseline comparison.
  - **Apriori Association Rules (`mlxtend`)**: Discovers innings-level tactical patterns (e.g., Powerplay runs, early wickets, death overs, toss, and match outcome).
