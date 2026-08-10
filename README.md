# SkillCorner Basketball Explorer


## Setup & Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Pages

- **Shooting** — every player scored on Efficiency, Free Throws, Scoring, and
  Volume, plus an Overall score that combines all four, so shooters can be
  reasonably ranked from best to worst. The idea is to make it easy to
  quantify how good an opposing player is as a shooter for pregame
  scouting, and to compare shooters against each other for roster building.
  Click **Open →** on a row for the depth view: half-court zone shot chart,
  contest-level efficiency, creation splits, points breakdown, shot-type mix.
- **Pick & Roll** — the same idea applied to pick-and-roll play, with a Ball
  Handler / Screener toggle: Efficiency, Playmaking, Scoring, Shooting, and
  Volume, plus an Overall score. The depth view is built for pregame
  scouting — exactly how a player likes to run the pick-and-roll, where he
  excels, and where he struggles, so an opponent can game-plan around it.
  Depth view: performance vs defensive coverage (switch/blitz/ice/...),
  screen location, playmaking and shooting out of the pick.
- **Player Comparison** — any number of players side by side, so an analyst
  can put two or more players' metrics next to each other for roster-building
  decisions. Each card can show any of the four views (shooting/PnR ×
  card/depth). Cards sit in a wrapping row; Depth views always render full
  width, stacked.
- **Admin** — the engagement-monitoring bonus: session/event counts, activity
  over time, most-viewed players, page and filter usage, and which players
  get compared together, all read back from a local SQLite log
  (`data/engagement.db`) that every page writes to as it's used.
## How every number is computed

Stats are per-game and every rate metric is
**shrunk toward a replacement-level baseline** (the 20th percentile of
performance leaguewide) in proportion to its sample size. This is done to account for
players with a small sample in any given stat, so a guy who is 2/2 on three point attempts isn't given abnormally high values. Shrinkage only affects the
score/percentile; the **Value** shown anywhere in the app is always the
player's real, unshrunk number.

**Formula**, applied to every member below:

```
replacement = 20th-percentile value of that metric across the league
shrunk      = (n · raw + k · replacement) / (n + k)
z           = standardize(shrunk, direction)        # mean 0, std 1 across the league

Group score = percentile_rank( mean(z of each member in the group) )
Overall     = percentile_rank( mean(each group's score) )
```

### Shooting — columns from `SPAIN_2024-2025_shots_offense.csv`

| Group | Member | Column(s) used | k | Calculation |
|---|---|---|---|---|
| Efficiency | eFG% | `efg_percentage`; n = `attempts` | 20 | `(attempts × efg_percentage + 20 × replacement) / (attempts + 20)` |
| Efficiency | Points Per Shot | `points_per_shot`; n = `attempts` | 20 | `(attempts × points_per_shot + 20 × replacement) / (attempts + 20)` |
| Efficiency | 2PT% | `two_pt_percentage`; n = `two_attempts` | 20 | `(two_attempts × two_pt_percentage + 20 × replacement) / (two_attempts + 20)` |
| Efficiency | 3PT% | `three_pt_percentage`; n = `three_attempts` | 20 | `(three_attempts × three_pt_percentage + 20 × replacement) / (three_attempts + 20)` |
| Free Throws | FT% | `ft_percentage`; n = `ft_attempts` | 20 | `(ft_attempts × ft_percentage + 20 × replacement) / (ft_attempts + 20)` |
| Free Throws | FT Rate (FTA/FGA) | `ft_attempts`, `attempts` | 20 | `(ft_attempts + 20 × replacement) / (attempts + 20)` |
| Scoring | Points / Game | `total_points`, `games_played` | 10 | `(total_points + 10 × replacement) / (games_played + 10)` |
| Volume | Attempts / Game | `attempts`, `games_played` | 10 | `(attempts + 10 × replacement) / (games_played + 10)` |

### Pick & Roll — columns from `SPAIN_2024-2025_picks_offense.csv`

`{role}_` below is `handler_` or `screener_`, matching the selected role (e.g.
`handler_ppp` / `screener_ppp`).

| Group | Member | Column(s) used | k | Calculation |
|---|---|---|---|---|
| Efficiency | Team Points Per Pick | `{role}_ppp`; n = `{role}_total_picks` | 25 | `({role}_total_picks × {role}_ppp + 25 × replacement) / ({role}_total_picks + 25)` |
| Efficiency | Individual Points Per Pick | `{role}_field_points_in_pick`, `{role}_ft_mades_in_pick`; n = `{role}_total_picks` | 25 | `({role}_field_points_in_pick + {role}_ft_mades_in_pick + 25 × replacement) / ({role}_total_picks + 25)` |
| Efficiency | Pick Success Rate | `{role}_success_rate`; n = `{role}_total_picks` | 25 | `({role}_total_picks × {role}_success_rate + 25 × replacement) / ({role}_total_picks + 25)` |
| Efficiency | Turnover Rate (−)* | `{role}_turnover_rate`; n = `{role}_total_picks` | 25 | `({role}_total_picks × {role}_turnover_rate + 25 × replacement) / ({role}_total_picks + 25)` |
| Efficiency | Points Per Shot in Picks | `{role}_points_per_shot_in_pick`; n = `{role}_fga_in_pick` | 15 | `({role}_fga_in_pick × {role}_points_per_shot_in_pick + 15 × replacement) / ({role}_fga_in_pick + 15)` |
| Playmaking | Assist Rate | `{role}_assist_rate`; n = `{role}_total_picks` | 25 | `({role}_total_picks × {role}_assist_rate + 25 × replacement) / ({role}_total_picks + 25)` |
| Playmaking | Assist Opportunity Rate / % | `handler_assist_opportunity_rate` (handler) or `screener_assist_opportunity_pct` (screener); n = `{role}_total_picks` | 25 | `({role}_total_picks × assist_opportunity + 25 × replacement) / ({role}_total_picks + 25)` |
| Scoring | Individual Points in Picks / Game | `{role}_field_points_in_pick`, `{role}_ft_mades_in_pick`, `games_played` | 10 | `({role}_field_points_in_pick + {role}_ft_mades_in_pick + 10 × replacement) / (games_played + 10)` |
| Shooting | 2PT% in Picks | `{role}_fg2_pct`; n = `{role}_score_2pt` + `{role}_miss_2pt` | 15 | `((score_2pt + miss_2pt) × fg2_pct + 15 × replacement) / ((score_2pt + miss_2pt) + 15)` |
| Shooting | 3PT% in Picks | `{role}_fg3_pct`; n = `{role}_score_3pt` + `{role}_miss_3pt` | 15 | `((score_3pt + miss_3pt) × fg3_pct + 15 × replacement) / ((score_3pt + miss_3pt) + 15)` |
| Shooting | FT% in Picks | `{role}_ft_mades_in_pick`, `{role}_ft_attempts_in_pick` | 10 | `(ft_mades_in_pick + 10 × replacement) / (ft_attempts_in_pick + 10)` |
| Volume | Picks / Game | `{role}_total_picks`, `games_played` | 10 | `(total_picks + 10 × replacement) / (games_played + 10)` |

**Team vs Individual points per pick**: Team Points Per Pick (`{role}_ppp`) is his own
scoring *plus* the points his teammates scored off his assists out of the pick.
Individual Points Per Pick is his own scoring only (field points + FTs, no assist
credit). The gap between the two is exactly the value he creates for others without
scoring himself — a high-assist player can show a much higher Team PPP than
Individual PPP. This same split appears in the Pick & Roll depth view's "Performance
vs defensive coverage" chart, computed per coverage type from made-shot points only
(`2×score_2pt + 3×score_3pt`) since free throws aren't tracked split by coverage.

\*  For Turnover Rate its `replacement` is the
80th percentile of raw turnover rate.

Where a `Calculation` cell shows plain column names with no `n ×` in front,
that's because the member is already `x / n` for that same `n` (e.g. Points /
Game = `total_points / games_played`), so `n × raw` cancels down to `x` —
shown simplified rather than as `games_played × (total_points / games_played)`.

Notes: `Points Per Shot` includes free throws (`total_points / (attempts + 0.44
× ft_attempts)`). PnR Scoring uses own points only (`field_points_in_pick +
ft_mades_in_pick`), not the dataset's `{role}_points` column, since that also
includes teammates' points off this player's assists — already credited in
Playmaking.

Depth-view slice charts (coverage type, screen location, contest level) use a
separate, simpler rule: grey out any slice under 10 events (5 for shot chart
zones) rather than shrinking it towards replacement level.

## Assumptions & limitations

- **No minutes data** → per-game is the finest normalization possible.
- **No position data** → percentiles compare every player against the whole
  league, not against positional peers; a center's 3PT gap and a guard's
  rim volume are judged on the same scale.
- Shrinkage can't tell *why* a sample is small — a player who missed the first
  two months to injury looks the same to the model as one who's simply
  unproven, so his shrunk score may understate his true level until his
  sample grows.
- A traded player (`is_traded`) shows one `team_name` even though his season
  spans two teams; splits by team are not available in the aggregates.
- Replacement level (20th percentile) and the shrinkage `k` values above are
  reasoned defaults, not fit to any external benchmark — worth revisiting if a
  stakeholder has a different definition of "replacement" in mind.


