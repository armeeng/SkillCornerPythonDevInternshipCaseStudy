# SkillCorner Basketball Explorer

Streamlit app for exploring 2024-2025 Liga ACB (Spain) season-level offensive
aggregates -- pick-and-roll creation and shooting efficiency, per player.

## Setup & Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

No external services, API keys, or databases required -- all data is read
from the CSVs in `data/`.

## Repository Structure

```
app.py                              # Home page: dataset overview, navigation
pages/
  1_Shooting_Efficiency.py
  2_Pick_and_Roll_Creation.py
  3_Player_Profile.py
  4_Admin.py                        # bonus, not part of the graded scope
core/
  loader.py                         # cached CSV loading + the picks/shots join
  glossary.py                       # MetricRegistry -- glossary-driven metadata lookups
  filters.py                        # sidebar filter widgets + sample-size thresholds
  charts.py                         # reusable chart builders
  tables.py                         # comprehensive glossary-driven metric table
data/
  season_aggregates/                # the two provided source CSVs, unmodified
  glossary/metric_glossary.csv
```

Pages contain layout only -- they call into `core/` for data and never touch
pandas/CSV logic directly, and `core/` never calls `st.*` outside of cached
widget/loader functions. That split is deliberate: it's what lets the data
layer be tested or reused independently of the UI.

## Data Model

The two source files are joined into one player-level table at runtime
(`core/loader.py:load_merged`, outer join on `player_id`) rather than shipped
as a pre-merged CSV, so there's a single source of truth and nothing can go
stale. Every `picks_offense` column is prefixed `picks_` and every
`shots_offense` column `shots_` in the merged table, so provenance is always
unambiguous.

- 292 players in `picks_offense`, 295 in `shots_offense`, 288 in both.
- 4 players have pick-and-roll data but no shot data; 7 have shot data but no
  pick-and-roll data. The join keeps all of them (`has_picks_data` /
  `has_shots_data` flags mark which) rather than dropping to an inner join,
  so a player who simply never used an on-ball screen doesn't disappear.
- Shared identifier columns (`player_name`, `team_name`, `games_played`,
  `appearances`, `is_traded`, etc.) were checked for disagreement between the
  two source files before merging -- they agree for 100% of the 288
  overlapping players, so no reconciliation logic was needed.

## Metric Selection & Rationale

_TODO -- fill in once the hero charts on each page are finalized. Summary of
the plan: `metric_glossary.csv` (827 rows) collapses into ~20-30 headline
metrics per dataset, each repeated across a small number of "slicer"
dimensions (defensive coverage, screen location, shot zone, shot type,
contest level, shot creation type). Curated headline metrics get dedicated
charts on each page; every other glossary column is reachable through a
searchable, glossary-powered table at the bottom of the page, so the app
uses close to 100% of the documented metrics without cluttering the primary
charts._

## Data Filtering, Thresholds & Normalization

_TODO -- document final default thresholds once tuned against real chart
output. Current defaults (`core/filters.py`): minimum 10 games played,
minimum 20 events (picks or shot attempts, depending on page) -- chosen from
the actual distributions (games played ranges 1-44, median 28, 10th
percentile 5; shot attempts range 1-471, median 131), so a handful of games
or attempts can't produce a misleadingly clean 100% rate stat._

## Assumptions & Limitations

- `player_id` is treated as the canonical join key and is unique within each
  source file (verified).
- Players present in only one of the two source files are kept in the
  merged table with the other dataset's columns as `NaN`; pages must filter
  on `has_picks_data` / `has_shots_data` before computing anything from that
  dataset, rather than treating missing values as zero.
- `is_traded` and the gap between `appearances` and `games_played` are
  present in the data but not yet reconciled against team-level splits --
  a traded player's `team_name` reflects a single team even though the
  underlying events may span more than one.
