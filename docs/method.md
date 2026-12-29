# Methodology

> **PROVISIONAL SIMULATION — NOT OFFICIAL DELIMITATION COMMISSION BOUNDARIES.**

## 1. Seat Allocation Formula (2026 Delimitation Rule)

Per the Constitution (107th Amendment) Act, 2026 and the Delimitation Act, 2026 (`config/seats_india.yaml`, `src/seats.py`):

```text
expanded_seats = ROUND_HALF_UP(existing_seats × 1.5)
```

Using exact `decimal.Decimal` arithmetic with `ROUND_HALF_UP` (half rounds up, e.g., Odisha `21 × 1.5 = 31.5 → 32`, Goa `2 × 1.5 = 3`, Tamil Nadu `39 × 1.5 = 58.5 → 59`, Delhi `7 × 1.5 = 10.5 → 11`):

- **28 States**: `524 → 792` seats
- **8 Union Territories**: `19 → 32` seats
- **All India**: **`543 → 824`** seats (`+281`)

Enforced by [`tests/test_seat_allocation.py`](../tests/test_seat_allocation.py).

## 2. Strict Validation Gate (`src/parse/validate.py`)

For every contested Parliamentary Constituency (PC) with assembly segments:

```text
sum(sub-unit EVM votes across PC) == ECI Report #33 EVM votes
sum(sub-unit EVM votes) + ECI Report #33 postal votes == ECI Report #33 total votes
```

for **every single candidate including NOTA**, with zero tolerance (`diff_evm == 0` and `diff_total == 0`).

- **Homonym candidate disambiguation:** In three Tamil Nadu PCs (`Chennai Central PC-4`, `Tiruvannamalai PC-11`, `Pollachi PC-21`), two distinct independent candidates shared an identical name and party label (`S.SATHISH KUMAR`, `ANNADURAI, S.`, `KARTHIKEYAN D`). Matching naively on `(candidate_name, party)` collapses them. `validate.py` disambiguates them via per-AC occurrence index (`cumcount`) aligned strictly by exact EVM vote total against Report #33.
- **Uncontested seats:** Surat (`Gujarat PC-24`, Report #2A) is tagged `UNCONTESTED_NO_VOTE_DATA` with `NaN` votes (never `0`) and `simulator_eligible = False`.
- **Non-assembly UTs:** 5 UTs (6 PCs) lack assembly segments (`NO_ASSEMBLY_SEGMENTS`).
- **Result:** Across all **543** PCs → **`536 PASS`**, **`0 FAIL`**, **`6 NO_ASSEMBLY_SEGMENTS`**, **`1 UNCONTESTED_NO_VOTE_DATA`**.
- **Postal votes:** Kept strictly separate at PC level (`data/processed/india_2024_postal_votes.csv`); never distributed across assembly segments or booths.

## 3. Booth / Unit Mapping Hierarchy (`src/geo/map_units.py`)

Every geographic unit is tagged with the highest working category:

- **`A_OFFICIAL`:** Official polling-area polygon.
- **`B_VILLAGE_WARD`:** Exact normalized match (case/punctuation/parenthetical strip only — **zero silent fuzzy matching**) against official village/ward boundaries; unmatched names go to manual review CSVs.
- **`C_APPROXIMATE`:** Clipped Voronoi cell around verified polling-station coordinates (only if A and B fail).
- **`D_UNMAPPED`:** No reliable booth-level location (or Form 20 unavailable). Votes stay attached to the validated parent assembly segment (AC), and the gap is reported per PC in `data/quality/mapping_coverage.csv`.

Because official CEO Form 20 PDFs were geo-blocked from the remote VM, **100% of contested legislative votes in this run enter as `D_UNMAPPED` (validated parent AC segments)** (`99.9947%` territorial AC match; 11 special camp EVM rows in J&K and Manipur totaling 34,179 votes logged separately).

## 4. Census 2011 Population & SC/ST Assignment (`src/geo/build_india_units.py`)

- **National baseline:** `Districts_2011.parquet` filtered to active `TOT_P > 0` rows (excluding 2 empty POK/Aksai Chin rows that duplicated Leh's SC/ST) and overridden with revised Census 2011 PCA (`640` districts; India = **`1,210,854,977`**, SC = **`201,378,372`**, ST = **`104,545,716`**). Post-2011 boundary updates mapped cleanly:
  - Telangana (10 districts) separated from Andhra Pradesh (13 districts)
  - Ladakh (`Leh`, `Kargil`) separated from Jammu & Kashmir (20 districts)
  - Dadra & Nagar Haveli + Daman & Diu merged (3 districts)
- **Goa exact village/town/ward PCA:** All `334` Census villages (`551,731`) + `70` towns (`906,814`) = exact **`1,458,545`** (North Goa dist `818,008` incl. Ponda taluka ACs 20–23; South Goa dist `640,537`; SC `25,449`; ST `149,275`). Three statutory towns spanning two urban ACs (`Panaji` → 11/12, `Mormugao` → 24/25, `Margao` → 30/31) are split proportionally to 2024 AC electors and tagged `CENSUS_2011_VILLAGE_TOWN_EXACT_ELECTOR_SPLIT_ULB`; `Sanquelim` maps to ULB `Sankhali` (AC 17). Zero Goa Census 2011 villages or towns remain unmatched.
- **Rest of India (district-weighted):** Each 2011 district's pop/SC/ST is allocated across overlapping LGD ACs in `EPSG:7755` weighted by `(overlap_area / ac_total_area) × vote_proxy` (`evm_votes`, or `0.65 × electors_ac` / AC-count multiplier for uncontested Surat units), with largest-remainder integer rounding preserving exact district and State/UT totals. Tagged `CENSUS_2011_DISTRICT_WEIGHTED`.
- **Gujarat LGD municipal gaps:** Both LGD and DataMeet omit Ahmedabad city ACs `45–56` and Surat city ACs `160–167`. Holes are extracted from `SOI_Districts` minus LGD ACs as 7 explicitly tagged `D_UNMAPPED_COMPOSITE_CITY` units (`9045, 9046, 9050, 9053, 9160 [uncontested], 9166 [uncontested], 9163`), preserving 100% of Gujarat Report #34 votes without dropping or fabricating votes.

## 5. SC/ST Reserved Seat Counts (`src/simulate/reservations.py`)

**Explicit provisional assumption:** Within each State/UT, `SC = ROUND_HALF_UP(expanded_seats × SC_2011 / Pop_2011)` and `ST = ROUND_HALF_UP(expanded_seats × ST_2011 / Pop_2011)`, capped so `SC + ST ≤ expanded_seats`. Actual constituency reservation is determined exclusively by the Delimitation Commission under Article 330.

## 6. GerryChain ReCom Ensemble (`src/simulate/recom.py`)

Each of the **31 legislative States/UTs** (`813` expanded seats) is simulated independently — **never crossing State/UT borders** — with deterministic seed `20261212 + state_idx × 97`:

- **Projection & speed:** Projected once to `EPSG:7755` (India Albers Equal Area Conic). Exact unit `area_m2`, `perim_m`, and edge `shared_len_m` are precomputed on the Queen adjacency graph so Polsby-Popper compactness is evaluated in `O(|E|)` without expensive polygon unions inside the MCMC loop.
- **Contiguity:** Enforced strictly via spanning-tree ReCom (`bipartition_tree`). Island/estuary disconnected components (e.g., Puducherry exclaves, Mumbai/Kutch/island segments) are connected via nearest-boundary bridges logged to `data/quality/contiguity_bridges.csv`.
- **Population balance:** Default **`±10%`** Census 2011 (`pop_tolerance: 0.10`). If initial partitioning is infeasible due to coarse AC sizes, logged fallback tolerances `[0.15, 0.20, 0.25, ...]` are attempted and recorded in `effective_epsilon`.
- **Compactness & splits:** Polsby-Popper guard (`min_polsby_popper: 0.05`; Goa override `0.12`, with fallback retaining ≥15 most compact plans if multi-enclave geometry blocks acceptance). SOI district (`dist_name_soi`) and subdistrict (`subdist_name_soi`) splits are tracked for every plan.
- **Adaptive MCMC schedule (`config/simulation.yaml`):** `target_seats ≤ 15`: 1000 steps / 200 burn-in / thin 2; `16–45`: 400 / 100 / 2; `>45`: 200 / 60 / 1; **Goa override**: 2000 steps / 400 burn-in / thin 2.
- **Scoring:** Plurality winner per simulated district on validated 2024 EVM votes (NOTA excluded from winning). **Party-wise** and **alliance-wise** (`NDA`, `INDIA`, `OTHER` in editable `config/alliances.yaml`) counts are recorded separately.
- **Sample maps:** 3 distinct maps per state — `sample_1_compact_median` (median seat count, fewest district splits, highest compactness), `sample_2_best_found_<top1>`, and `sample_3_best_found_<top2>`.

## 7. National Aggregation & Terminology (`src/simulate/evaluate.py`)

- **Monte Carlo ensemble:** `2,000` fixed-seed draws sampling one valid plan uniformly from each of the 31 state ensembles to summarize the **813 simulated legislative seats** (median, mean, p05–p95, min–max).
- **Non-assembly UTs (5 UTs, 6 → 11 seats):** Reported separately as `NO_SUB_PC_VOTE_UNITS` with 2024 ECI #33 PC winners for baseline context (never fabricated as ReCom seats).
- **Terminology:** Extreme outcomes (per-state or summed across states) are always labeled **`"best found (not maximum possible)"`**, because MCMC sampling explores valid plans rather than proving a global combinatorial optimum.

## 8. Plain-English Statistical Glossary

| Term | Formula / Rule | Plain-English Meaning |
|---|---|---|
| **50% Round-Half-Up** | `round_half_up(existing × 1.5)` | Each State/UT grows 50%, rounding `.5` up (e.g., `21 → 32`, total `543 → 824`). |
| **GerryChain ReCom (MCMC)** | Merge 2 seats → random spanning tree → balanced cut | Generates hundreds of contiguous, valid alternative maps without favoring any party. |
| **Median & Middle 90% Range** | 50th percentile; `p05–p95` | Shows the typical outcome and where 9 out of 10 random maps land. |
| **Best Found (not Max Possible)** | `max(ensemble)` | Highest seat count observed in our sample — never a proven mathematical ceiling. |
| **Population Tolerance (±%)** | `|seat − ideal| ÷ ideal ≤ tol` | Allowed distance from exact average Census 2011 population per seat (target `±10%`). |
| **Polsby-Popper Compactness** | `4π × Area ÷ Perimeter²` | Shape score from `0` (very stretched/jagged) to `1` (perfect circle). |
| **Fragile Seat (<5% Margin)** | `(top1 − top2) ÷ EVM total < 5%` | Close seat that could flip with modest shifts in turnout, candidates, or postal votes. |
| **Proportional Share** | `expanded_seats × 2024 EVM share` | Expected seats if seats matched vote share exactly; first-past-the-post adds a seat bonus. |
| **Outlier / Possible Gerrymandering** | `z ≥ 2.0` OR `> Q3 + 1.5 × IQR` | Flags maps unusually far above the typical ensemble — statistical alert only, not proof of intent. |
| **Validation Gate & A/B/C/D Tags** | `AC EVM + Postal == ECI #33 (diff = 0)` | Blocks unverified data. Tags show precision: A official, B village/ward, C Voronoi, D AC segment fallback. |
