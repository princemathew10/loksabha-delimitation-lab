# All-India State & UT Delimitation Analysis (All 36 Entities)

> **PROVISIONAL SIMULATION — NOT OFFICIAL DELIMITATION COMMISSION BOUNDARIES.**
> Every legislative State/UT (31 entities, `813` expanded seats) uses the upgraded uniform GerryChain ReCom ensemble (`config/simulation.yaml`); the 5 non-assembly UTs (`11` expanded seats) show proportional scaled baselines labelled **ILLUSTRATIVE, NOT A FORECAST**.

## Why Goa Originally Had Extra Detail — And What Was Upgraded

Goa was the initial pilot requested in the original project brief (`2 → 3` seats), so it received an earlier `2,000`-step override and village+town LGD crosswalk lookups (`publicmap/amche-atlas`, Unlicense) because those small crosswalk CSVs were publicly available in one clean file. After scaling to all 36 States/UTs, **every legislative State/UT now runs on a uniform, deep MCMC schedule** (`500–1,000` steps across all 31 entities, compactness fallback expanded to preserve healthy plan counts), and **all 36 States & UTs receive identical structured analysis and 3 plain-English insight cards** below and inside the interactive dashboard.

*(Village+town Census 2011 crosswalks remain Goa-only solely because nationwide village-to-AC official crosswalks are not uniformly published in open machine-readable form; for the other 30 legislative States/UTs, exact revised Census 2011 district totals are apportioned across overlapping ACs.)*

## Top 10 States by Boundary-Driven Seat Swing

| Rank | State / UT | Seats | Max Swing (Alliance) | Range (Min–Best Found*) | Fragile Seats (<5%) | Plans | Balance Tol. |
|---:|---|---:|---:|---|---:|---:|---:|
| 1 | **Uttar Pradesh** | 80→120 | NDA: **6** | 50–56 | 38 | 401 | ±39% |
| 2 | **Odisha** | 21→32 | OTHER: **5** | 2–7 | 14 | 581 | ±15% |
| 3 | **Telangana** | 17→26 | NDA: **5** | 9–14 | 6 | 581 | ±11% |
| 4 | **Haryana** | 10→15 | NDA: **5** | 4–9 | 4 | 401 | ±11% |
| 5 | **Maharashtra** | 48→72 | NDA: **4** | 27–31 | 28 | 401 | ±17% |
| 6 | **Rajasthan** | 25→38 | NDA: **4** | 21–25 | 7 | 506 | ±11% |
| 7 | **Gujarat** | 26→39 | NDA: **4** | 34–38 | 2 | 415 | ±24% |
| 8 | **Karnataka** | 28→42 | NDA: **3** | 27–30 | 14 | 581 | ±14% |
| 9 | **Punjab** | 13→20 | INDIA: **3** | 16–19 | 13 | 581 | ±10% |
| 10 | **Andhra Pradesh** | 25→38 | NDA: **3** | 31–34 | 6 | 581 | ±18% |

*\*'Best found' is the highest seat count seen in our sampled maps, never 'maximum possible'.*

## North India

| State / UT | Seats | SC/ST (Prov.) | 2024 Actual (N/I/O) | Expanded Med. (N/I/O) | Swing | Fragile (<5%) | Plans | Tol. | Compact. |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| **Uttar Pradesh** | 80→120 | 25/1 | 36/43/1 | 53/66/1 | ±6 | 38 | 401 | ±39% | 0.18 |
| **Rajasthan** | 25→38 | 7/5 | 14/9/2 | 23/13/2 | ±4 | 7 | 506 | ±11% | 0.16 |
| **Haryana** | 10→15 | 3/0 | 5/5/0 | 7/8/0 | ±5 | 4 | 401 | ±11% | 0.19 |
| **Punjab** | 13→20 | 6/0 | 0/10/3 | 0/18/2 | ±3 | 13 | 581 | ±10% | 0.14 |
| **Himachal Pradesh** | 4→6 | 2/0 | 4/0/0 | 6/0/0 | ±1 | 2 | 401 | ±10% | 0.15 |
| **Uttarakhand** | 5→8 | 2/0 | 5/0/0 | 7/1/0 | ±1 | 1 | 401 | ±11% | 0.18 |

### Uttar Pradesh (80 → 120 seats)
- **Seats & Leading Force** *(80 → 120 SEATS)*: Uttar Pradesh expands from 80 to 120 seats (+40), averaging 1,665,103 people per seat (Census 2011). In 2024, INDIA led with 43/80; across 401 valid redrawn maps, INDIA leads with a median of 66/120 (NDA 53, INDIA 66, OTHER 1).
- **Boundary Swing & Fragile Seats** *(±6 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 6 seat(s) (from 50 to 56 best found — not max possible). The compact median map contains 38 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±39% TOL.)*: Provisional SC/ST reservation: 25 SC, 1 ST, 94 GEN. Mean compactness 0.18/1.00; 236,508 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (3.36 ACs/seat) required a ±39% balance floor instead of ±10%.

### Rajasthan (25 → 38 seats)
- **Seats & Leading Force** *(25 → 38 SEATS)*: Rajasthan expands from 25 to 38 seats (+13), averaging 1,803,906 people per seat (Census 2011). In 2024, NDA led with 14/25; across 506 valid redrawn maps, NDA leads with a median of 23/38 (NDA 23, INDIA 13, OTHER 2).
- **Boundary Swing & Fragile Seats** *(±4 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 4 seat(s) (from 21 to 25 best found — not max possible). The compact median map contains 7 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 7 SC, 5 ST, 26 GEN. Mean compactness 0.16/1.00; 332,413 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (5.26 ACs/seat) required a ±11% balance floor instead of ±10%.

### Haryana (10 → 15 seats)
- **Seats & Leading Force** *(10 → 15 SEATS)*: Haryana expands from 10 to 15 seats (+5), averaging 1,690,097 people per seat (Census 2011). In 2024, NDA led with 5/10; across 401 valid redrawn maps, INDIA leads with a median of 8/15 (NDA 7, INDIA 8, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±5 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 5 seat(s) (from 4 to 9 best found — not max possible). The compact median map contains 4 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 3 SC, 0 ST, 12 GEN. Mean compactness 0.19/1.00; 51,237 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (6.0 ACs/seat) required a ±11% balance floor instead of ±10%.

### Punjab (13 → 20 seats)
- **Seats & Leading Force** *(13 → 20 SEATS)*: Punjab expands from 13 to 20 seats (+7), averaging 1,387,167 people per seat (Census 2011). In 2024, INDIA led with 10/13; across 581 valid redrawn maps, INDIA leads with a median of 18/20 (NDA 0, INDIA 18, OTHER 2).
- **Boundary Swing & Fragile Seats** *(±3 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, INDIA swings by 3 seat(s) (from 16 to 19 best found — not max possible). The compact median map contains 13 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 6 SC, 0 ST, 14 GEN. Mean compactness 0.14/1.00; 54,799 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (5.85 ACs/seat).

### Himachal Pradesh (4 → 6 seats)
- **Seats & Leading Force** *(4 → 6 SEATS)*: Himachal Pradesh expands from 4 to 6 seats (+2), averaging 1,144,100 people per seat (Census 2011). In 2024, NDA led with 4/4; across 401 valid redrawn maps, NDA leads with a median of 6/6 (NDA 6, INDIA 0, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 1 seat(s) (from 5 to 6 best found — not max possible). The compact median map contains 2 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 2 SC, 0 ST, 4 GEN. Mean compactness 0.15/1.00; 71,135 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (11.33 ACs/seat).

### Uttarakhand (5 → 8 seats)
- **Seats & Leading Force** *(5 → 8 SEATS)*: Uttarakhand expands from 5 to 8 seats (+3), averaging 1,260,786 people per seat (Census 2011). In 2024, NDA led with 5/5; across 401 valid redrawn maps, NDA leads with a median of 7/8 (NDA 7, INDIA 1, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 1 seat(s) (from 7 to 8 best found — not max possible). The compact median map contains 1 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 2 SC, 0 ST, 6 GEN. Mean compactness 0.18/1.00; 71,635 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (8.75 ACs/seat) required a ±11% balance floor instead of ±10%.

## West India

| State / UT | Seats | SC/ST (Prov.) | 2024 Actual (N/I/O) | Expanded Med. (N/I/O) | Swing | Fragile (<5%) | Plans | Tol. | Compact. |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| **Maharashtra** | 48→72 | 9/7 | 17/30/1 | 29/42/1 | ±4 | 28 | 401 | ±17% | 0.19 |
| **Gujarat** | 26→39 | 3/6 | 25/1/0 | 36/2/0 | ±4 | 2 | 415 | ±24% | 0.16 |
| **Goa** | 2→3 | 0/0 | 1/1/0 | 2/1/0 | ±2 | 0 | 393 | ±10% | 0.24 |

### Maharashtra (48 → 72 seats)
- **Seats & Leading Force** *(48 → 72 SEATS)*: Maharashtra expands from 48 to 72 seats (+24), averaging 1,560,755 people per seat (Census 2011). In 2024, INDIA led with 30/48; across 401 valid redrawn maps, INDIA leads with a median of 42/72 (NDA 29, INDIA 42, OTHER 1).
- **Boundary Swing & Fragile Seats** *(±4 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 4 seat(s) (from 27 to 31 best found — not max possible). The compact median map contains 28 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±17% TOL.)*: Provisional SC/ST reservation: 9 SC, 7 ST, 56 GEN. Mean compactness 0.19/1.00; 209,423 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (4.0 ACs/seat) required a ±17% balance floor instead of ±10%.

### Gujarat (26 → 39 seats)
- **Seats & Leading Force** *(26 → 39 SEATS)*: Gujarat expands from 26 to 39 seats (+13), averaging 1,549,736 people per seat (Census 2011). In 2024, NDA led with 25/26; across 415 valid redrawn maps, NDA leads with a median of 36/39 (NDA 36, INDIA 2, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±4 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 4 seat(s) (from 34 to 38 best found — not max possible). The compact median map contains 2 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±24% TOL.)*: Provisional SC/ST reservation: 3 SC, 6 ST, 30 GEN. Mean compactness 0.16/1.00; 276,839 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (4.33 ACs/seat) required a ±24% balance floor instead of ±10%. Surat PC-24 is uncontested (NaN votes, never 0); 7 composite urban clusters fill missing LGD city polygons. 1 island/estuary contiguity bridge(s) used.

### Goa (2 → 3 seats)
- **Seats & Leading Force** *(2 → 3 SEATS)*: Goa expands from 2 to 3 seats (+1), averaging 486,182 people per seat (Census 2011). In 2024, NDA led with 1/2; across 393 valid redrawn maps, NDA leads with a median of 2/3 (NDA 2, INDIA 1, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±2 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 2 seat(s) (from 1 to 3 best found — not max possible). The compact median map contains 0 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 0 SC, 0 ST, 3 GEN. Mean compactness 0.24/1.00; 10,312 postal votes kept separate. Uses exact village+town Census 2011 PCA (1,458,545; 3 urban towns split by electors). Strictly balanced within ±10% (13.33 ACs/seat).

## South India

| State / UT | Seats | SC/ST (Prov.) | 2024 Actual (N/I/O) | Expanded Med. (N/I/O) | Swing | Fragile (<5%) | Plans | Tol. | Compact. |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| **Tamil Nadu** | 39→59 | 12/1 | 0/39/0 | 1/49/9 | ±2 | 14 | 194 | ±19% | 0.18 |
| **Karnataka** | 28→42 | 7/3 | 19/9/0 | 29/13/0 | ±3 | 14 | 581 | ±14% | 0.15 |
| **Andhra Pradesh** | 25→38 | 6/2 | 21/0/4 | 33/0/5 | ±3 | 6 | 581 | ±18% | 0.19 |
| **Telangana** | 17→26 | 4/2 | 8/8/1 | 11/13/2 | ±5 | 6 | 581 | ±11% | 0.22 |
| **Kerala** | 20→30 | 3/0 | 1/19/0 | 0/30/0 | ±0 | 8 | 581 | ±30% | 0.20 |

### Tamil Nadu (39 → 59 seats)
- **Seats & Leading Force** *(39 → 59 SEATS)*: Tamil Nadu expands from 39 to 59 seats (+20), averaging 1,222,831 people per seat (Census 2011). In 2024, INDIA led with 39/39; across 194 valid redrawn maps, INDIA leads with a median of 49/59 (NDA 1, INDIA 49, OTHER 9).
- **Boundary Swing & Fragile Seats** *(±2 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, INDIA swings by 2 seat(s) (from 49 to 51 best found — not max possible). The compact median map contains 14 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±19% TOL.)*: Provisional SC/ST reservation: 12 SC, 1 ST, 46 GEN. Mean compactness 0.18/1.00; 264,623 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (3.97 ACs/seat) required a ±19% balance floor instead of ±10%.

### Karnataka (28 → 42 seats)
- **Seats & Leading Force** *(28 → 42 SEATS)*: Karnataka expands from 28 to 42 seats (+14), averaging 1,454,650 people per seat (Census 2011). In 2024, NDA led with 19/28; across 581 valid redrawn maps, NDA leads with a median of 29/42 (NDA 29, INDIA 13, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±3 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 3 seat(s) (from 27 to 30 best found — not max possible). The compact median map contains 14 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±14% TOL.)*: Provisional SC/ST reservation: 7 SC, 3 ST, 32 GEN. Mean compactness 0.15/1.00; 149,948 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (5.33 ACs/seat) required a ±14% balance floor instead of ±10%.

### Andhra Pradesh (25 → 38 seats)
- **Seats & Leading Force** *(25 → 38 SEATS)*: Andhra Pradesh expands from 25 to 38 seats (+13), averaging 1,299,653 people per seat (Census 2011). In 2024, NDA led with 21/25; across 581 valid redrawn maps, NDA leads with a median of 33/38 (NDA 33, INDIA 0, OTHER 5).
- **Boundary Swing & Fragile Seats** *(±3 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 3 seat(s) (from 31 to 34 best found — not max possible). The compact median map contains 6 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±18% TOL.)*: Provisional SC/ST reservation: 6 SC, 2 ST, 30 GEN. Mean compactness 0.19/1.00; 471,119 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (4.61 ACs/seat) required a ±18% balance floor instead of ±10%.

### Telangana (17 → 26 seats)
- **Seats & Leading Force** *(17 → 26 SEATS)*: Telangana expands from 17 to 26 seats (+9), averaging 1,353,615 people per seat (Census 2011). In 2024, NDA led with 8/17; across 581 valid redrawn maps, INDIA leads with a median of 13/26 (NDA 11, INDIA 13, OTHER 2).
- **Boundary Swing & Fragile Seats** *(±5 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 5 seat(s) (from 9 to 14 best found — not max possible). The compact median map contains 6 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 4 SC, 2 ST, 20 GEN. Mean compactness 0.22/1.00; 209,233 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (4.58 ACs/seat) required a ±11% balance floor instead of ±10%.

### Kerala (20 → 30 seats)
- **Seats & Leading Force** *(20 → 30 SEATS)*: Kerala expands from 20 to 30 seats (+10), averaging 1,113,535 people per seat (Census 2011). In 2024, INDIA led with 19/20; across 581 valid redrawn maps, INDIA leads with a median of 30/30 (NDA 0, INDIA 30, OTHER 0).
- **Boundary Swing & Fragile Seats** *(STABLE OUTCOME)*: Redrawing lines produced zero seat swings (0-seat spread across all 581 maps), meaning 2024 support is geographically decisive under these building units. The compact median map has 8 fragile seat(s) won by less than 5% of EVM votes.
- **Balance, SC/ST & Data Notes** *(±30% TOL.)*: Provisional SC/ST reservation: 3 SC, 0 ST, 27 GEN. Mean compactness 0.20/1.00; 222,031 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (4.67 ACs/seat) required a ±30% balance floor instead of ±10%.

## East India

| State / UT | Seats | SC/ST (Prov.) | 2024 Actual (N/I/O) | Expanded Med. (N/I/O) | Swing | Fragile (<5%) | Plans | Tol. | Compact. |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| **West Bengal** | 42→63 | 15/4 | 12/30/0 | 8/55/0 | ±1 | 20 | 250 | ±13% | 0.16 |
| **Bihar** | 40→60 | 10/1 | 30/9/1 | 47/12/1 | ±2 | 14 | 296 | ±22% | 0.14 |
| **Odisha** | 21→32 | 5/7 | 20/1/0 | 26/1/5 | ±5 | 14 | 581 | ±15% | 0.16 |
| **Jharkhand** | 14→21 | 3/6 | 9/5/0 | 15/6/0 | ±3 | 2 | 581 | ±12% | 0.21 |

### West Bengal (42 → 63 seats)
- **Seats & Leading Force** *(42 → 63 SEATS)*: West Bengal expands from 42 to 63 seats (+21), averaging 1,448,827 people per seat (Census 2011). In 2024, INDIA led with 30/42; across 250 valid redrawn maps, INDIA leads with a median of 55/63 (NDA 8, INDIA 55, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 1 seat(s) (from 7 to 8 best found — not max possible). The compact median map contains 20 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±13% TOL.)*: Provisional SC/ST reservation: 15 SC, 4 ST, 44 GEN. Mean compactness 0.16/1.00; 248,598 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (4.67 ACs/seat) required a ±13% balance floor instead of ±10%. Compactness filter relaxed to retain a larger valid plan sample.

### Bihar (40 → 60 seats)
- **Seats & Leading Force** *(40 → 60 SEATS)*: Bihar expands from 40 to 60 seats (+20), averaging 1,734,991 people per seat (Census 2011). In 2024, NDA led with 30/40; across 296 valid redrawn maps, NDA leads with a median of 47/60 (NDA 47, INDIA 12, OTHER 1).
- **Boundary Swing & Fragile Seats** *(±2 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 2 seat(s) (from 45 to 47 best found — not max possible). The compact median map contains 14 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±22% TOL.)*: Provisional SC/ST reservation: 10 SC, 1 ST, 49 GEN. Mean compactness 0.14/1.00; 138,978 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (4.05 ACs/seat) required a ±22% balance floor instead of ±10%.

### Odisha (21 → 32 seats)
- **Seats & Leading Force** *(21 → 32 SEATS)*: Odisha expands from 21 to 32 seats (+11), averaging 1,311,694 people per seat (Census 2011). In 2024, NDA led with 20/21; across 581 valid redrawn maps, NDA leads with a median of 26/32 (NDA 26, INDIA 1, OTHER 5).
- **Boundary Swing & Fragile Seats** *(±5 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, OTHER swings by 5 seat(s) (from 2 to 7 best found — not max possible). The compact median map contains 14 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±15% TOL.)*: Provisional SC/ST reservation: 5 SC, 7 ST, 20 GEN. Mean compactness 0.16/1.00; 127,031 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (4.59 ACs/seat) required a ±15% balance floor instead of ±10%.

### Jharkhand (14 → 21 seats)
- **Seats & Leading Force** *(14 → 21 SEATS)*: Jharkhand expands from 14 to 21 seats (+7), averaging 1,570,864 people per seat (Census 2011). In 2024, NDA led with 9/14; across 581 valid redrawn maps, NDA leads with a median of 15/21 (NDA 15, INDIA 6, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±3 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 3 seat(s) (from 14 to 17 best found — not max possible). The compact median map contains 2 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±12% TOL.)*: Provisional SC/ST reservation: 3 SC, 6 ST, 12 GEN. Mean compactness 0.21/1.00; 169,875 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (3.86 ACs/seat) required a ±12% balance floor instead of ±10%.

## Central India

| State / UT | Seats | SC/ST (Prov.) | 2024 Actual (N/I/O) | Expanded Med. (N/I/O) | Swing | Fragile (<5%) | Plans | Tol. | Compact. |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| **Madhya Pradesh** | 29→44 | 7/9 | 29/0/0 | 43/1/0 | ±1 | 4 | 192 | ±11% | 0.16 |
| **Chhattisgarh** | 11→17 | 2/5 | 10/1/0 | 15/2/0 | ±2 | 5 | 581 | ±11% | 0.18 |

### Madhya Pradesh (29 → 44 seats)
- **Seats & Leading Force** *(29 → 44 SEATS)*: Madhya Pradesh expands from 29 to 44 seats (+15), averaging 1,650,609 people per seat (Census 2011). In 2024, NDA led with 29/29; across 192 valid redrawn maps, NDA leads with a median of 43/44 (NDA 43, INDIA 1, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 1 seat(s) (from 43 to 44 best found — not max possible). The compact median map contains 4 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 7 SC, 9 ST, 28 GEN. Mean compactness 0.16/1.00; 101,785 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (5.23 ACs/seat) required a ±11% balance floor instead of ±10%.

### Chhattisgarh (11 → 17 seats)
- **Seats & Leading Force** *(11 → 17 SEATS)*: Chhattisgarh expands from 11 to 17 seats (+6), averaging 1,502,659 people per seat (Census 2011). In 2024, NDA led with 10/11; across 581 valid redrawn maps, NDA leads with a median of 15/17 (NDA 15, INDIA 2, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±2 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 2 seat(s) (from 14 to 16 best found — not max possible). The compact median map contains 5 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 2 SC, 5 ST, 10 GEN. Mean compactness 0.18/1.00; 37,323 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (5.29 ACs/seat) required a ±11% balance floor instead of ±10%.

## Northeast India

| State / UT | Seats | SC/ST (Prov.) | 2024 Actual (N/I/O) | Expanded Med. (N/I/O) | Swing | Fragile (<5%) | Plans | Tol. | Compact. |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| **Assam** | 14→21 | 2/3 | 11/3/0 | 13/8/0 | ±3 | 3 | 247 | ±11% | 0.11 |
| **Arunachal Pradesh** | 2→3 | 0/2 | 2/0/0 | 3/0/0 | ±0 | 0 | 401 | ±10% | 0.23 |
| **Manipur** | 2→3 | 0/1 | 0/2/0 | 0/2/1 | ±1 | 0 | 401 | ±10% | 0.17 |
| **Meghalaya** | 2→3 | 0/3 | 0/1/1 | 0/1/2 | ±1 | 0 | 401 | ±11% | 0.23 |
| **Mizoram** | 1→2 | 0/2 | 0/0/1 | 0/0/2 | ±1 | 0 | 401 | ±10% | 0.18 |
| **Nagaland** | 1→2 | 0/2 | 0/1/0 | 1/1/0 | ±1 | 0 | 401 | ±10% | 0.18 |
| **Sikkim** | 1→2 | 0/1 | 1/0/0 | 0/0/2 | ±1 | 0 | 401 | ±10% | 0.11 |
| **Tripura** | 2→3 | 1/1 | 2/0/0 | 3/0/0 | ±0 | 0 | 401 | ±10% | 0.19 |

### Assam (14 → 21 seats)
- **Seats & Leading Force** *(14 → 21 SEATS)*: Assam expands from 14 to 21 seats (+7), averaging 1,485,980 people per seat (Census 2011). In 2024, NDA led with 11/14; across 247 valid redrawn maps, NDA leads with a median of 13/21 (NDA 13, INDIA 8, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±3 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 3 seat(s) (from 12 to 15 best found — not max possible). The compact median map contains 3 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 2 SC, 3 ST, 16 GEN. Mean compactness 0.11/1.00; 106,611 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (6.0 ACs/seat) required a ±11% balance floor instead of ±10%.

### Arunachal Pradesh (2 → 3 seats)
- **Seats & Leading Force** *(2 → 3 SEATS)*: Arunachal Pradesh expands from 2 to 3 seats (+1), averaging 461,242 people per seat (Census 2011). In 2024, NDA led with 2/2; across 401 valid redrawn maps, NDA leads with a median of 3/3 (NDA 3, INDIA 0, OTHER 0).
- **Boundary Swing & Fragile Seats** *(STABLE OUTCOME)*: Redrawing lines produced zero seat swings (0-seat spread across all 401 maps), meaning 2024 support is geographically decisive under these building units. The compact median map has 0 fragile seat(s) won by less than 5% of EVM votes.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 0 SC, 2 ST, 1 GEN. Mean compactness 0.23/1.00; 33,423 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (20.0 ACs/seat).

### Manipur (2 → 3 seats)
- **Seats & Leading Force** *(2 → 3 SEATS)*: Manipur expands from 2 to 3 seats (+1), averaging 951,931 people per seat (Census 2011). In 2024, INDIA led with 2/2; across 401 valid redrawn maps, INDIA leads with a median of 2/3 (NDA 0, INDIA 2, OTHER 1).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, INDIA swings by 1 seat(s) (from 2 to 3 best found — not max possible). The compact median map contains 0 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 0 SC, 1 ST, 2 GEN. Mean compactness 0.17/1.00; 12,477 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (20.0 ACs/seat). 10,664 special camp EVM votes logged separately (no polygon).

### Meghalaya (2 → 3 seats)
- **Seats & Leading Force** *(2 → 3 SEATS)*: Meghalaya expands from 2 to 3 seats (+1), averaging 988,963 people per seat (Census 2011). In 2024, INDIA led with 1/2; across 401 valid redrawn maps, OTHER leads with a median of 2/3 (NDA 0, INDIA 1, OTHER 2).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, INDIA swings by 1 seat(s) (from 1 to 2 best found — not max possible). The compact median map contains 0 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 0 SC, 3 ST, 0 GEN. Mean compactness 0.23/1.00; 8,075 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (20.0 ACs/seat) required a ±11% balance floor instead of ±10%.

### Mizoram (1 → 2 seats)
- **Seats & Leading Force** *(1 → 2 SEATS)*: Mizoram expands from 1 to 2 seats (+1), averaging 548,603 people per seat (Census 2011). In 2024, OTHER led with 1/1; across 401 valid redrawn maps, OTHER leads with a median of 2/2 (NDA 0, INDIA 0, OTHER 2).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 1 seat(s) (from 0 to 1 best found — not max possible). The compact median map contains 0 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 0 SC, 2 ST, 0 GEN. Mean compactness 0.18/1.00; 4,447 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (20.0 ACs/seat).

### Nagaland (1 → 2 seats)
- **Seats & Leading Force** *(1 → 2 SEATS)*: Nagaland expands from 1 to 2 seats (+1), averaging 989,251 people per seat (Census 2011). In 2024, INDIA led with 1/1; across 401 valid redrawn maps, NDA leads with a median of 1/2 (NDA 1, INDIA 1, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 1 seat(s) (from 0 to 1 best found — not max possible). The compact median map contains 0 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 0 SC, 2 ST, 0 GEN. Mean compactness 0.18/1.00; 3,642 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (30.0 ACs/seat).

### Sikkim (1 → 2 seats)
- **Seats & Leading Force** *(1 → 2 SEATS)*: Sikkim expands from 1 to 2 seats (+1), averaging 305,288 people per seat (Census 2011). In 2024, NDA led with 1/1; across 401 valid redrawn maps, OTHER leads with a median of 2/2 (NDA 0, INDIA 0, OTHER 2).
- **Boundary Swing & Fragile Seats** *(±1 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 1 seat(s) (from 0 to 1 best found — not max possible). The compact median map contains 0 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 0 SC, 1 ST, 1 GEN. Mean compactness 0.11/1.00; 16,024 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (15.5 ACs/seat).

### Tripura (2 → 3 seats)
- **Seats & Leading Force** *(2 → 3 SEATS)*: Tripura expands from 2 to 3 seats (+1), averaging 1,224,639 people per seat (Census 2011). In 2024, NDA led with 2/2; across 401 valid redrawn maps, NDA leads with a median of 3/3 (NDA 3, INDIA 0, OTHER 0).
- **Boundary Swing & Fragile Seats** *(STABLE OUTCOME)*: Redrawing lines produced zero seat swings (0-seat spread across all 401 maps), meaning 2024 support is geographically decisive under these building units. The compact median map has 0 fragile seat(s) won by less than 5% of EVM votes.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 1 SC, 1 ST, 1 GEN. Mean compactness 0.19/1.00; 30,003 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (20.0 ACs/seat).

## Union Territories

| State / UT | Seats | SC/ST (Prov.) | 2024 Actual (N/I/O) | Expanded Med. (N/I/O) | Swing | Fragile (<5%) | Plans | Tol. | Compact. |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| **NCT of Delhi** | 7→11 | 2/0 | 7/0/0 | 9/2/0 | ±3 | 2 | 401 | ±11% | 0.26 |
| **Jammu and Kashmir** | 5→8 | 1/1 | 2/0/3 | 2/0/5 | ±2 | 2 | 399 | ±11% | 0.16 |
| **Puducherry** | 1→2 | 0/0 | 0/1/0 | 0/2/0 | ±0 | 0 | 250 | ±10% | 0.04 |
| **Andaman and Nicobar Islands** | 1→2 | 0/0 | 1/0/0 | 1/1/0* | N/A | N/A | 0 | N/A | N/A |
| **Chandigarh** | 1→2 | 0/0 | 0/1/0 | 1/1/0* | N/A | N/A | 0 | N/A | N/A |
| **Dadra and Nagar Haveli and Daman and Diu** | 2→3 | 0/1 | 1/0/1 | 2/1/0* | N/A | N/A | 0 | N/A | N/A |
| **Ladakh** | 1→2 | 0/2 | 0/0/1 | 0/1/1* | N/A | N/A | 0 | N/A | N/A |
| **Lakshadweep** | 1→2 | 0/2 | 0/1/0 | 0/2/0* | N/A | N/A | 0 | N/A | N/A |

### NCT of Delhi (7 → 11 seats)
- **Seats & Leading Force** *(7 → 11 SEATS)*: NCT of Delhi expands from 7 to 11 seats (+4), averaging 1,526,176 people per seat (Census 2011). In 2024, NDA led with 7/7; across 401 valid redrawn maps, NDA leads with a median of 9/11 (NDA 9, INDIA 2, OTHER 0).
- **Boundary Swing & Fragile Seats** *(±3 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, NDA swings by 3 seat(s) (from 8 to 11 best found — not max possible). The compact median map contains 2 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 2 SC, 0 ST, 9 GEN. Mean compactness 0.26/1.00; 24,713 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (6.36 ACs/seat) required a ±11% balance floor instead of ±10%.

### Jammu and Kashmir (5 → 8 seats)
- **Seats & Leading Force** *(5 → 8 SEATS)*: Jammu and Kashmir expands from 5 to 8 seats (+3), averaging 1,533,377 people per seat (Census 2011). In 2024, OTHER led with 3/5; across 399 valid redrawn maps, OTHER leads with a median of 5/8 (NDA 2, INDIA 0, OTHER 5).
- **Boundary Swing & Fragile Seats** *(±2 SEAT SWING)*: Purely from redrawing boundaries on identical 2024 votes, OTHER swings by 2 seat(s) (from 4 to 6 best found — not max possible). The compact median map contains 2 fragile seat(s) with EVM margins under 5%.
- **Balance, SC/ST & Data Notes** *(±11% TOL.)*: Provisional SC/ST reservation: 1 SC, 1 ST, 6 GEN. Mean compactness 0.16/1.00; 42,867 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Coarse AC segments (11.25 ACs/seat) required a ±11% balance floor instead of ±10%. 23,515 special camp EVM votes logged separately (no polygon).

### Puducherry (1 → 2 seats)
- **Seats & Leading Force** *(1 → 2 SEATS)*: Puducherry expands from 1 to 2 seats (+1), averaging 623,976 people per seat (Census 2011). In 2024, INDIA led with 1/1; across 250 valid redrawn maps, INDIA leads with a median of 2/2 (NDA 0, INDIA 2, OTHER 0).
- **Boundary Swing & Fragile Seats** *(STABLE OUTCOME)*: Redrawing lines produced zero seat swings (0-seat spread across all 250 maps), meaning 2024 support is geographically decisive under these building units. The compact median map has 0 fragile seat(s) won by less than 5% of EVM votes.
- **Balance, SC/ST & Data Notes** *(±10% TOL.)*: Provisional SC/ST reservation: 0 SC, 0 ST, 2 GEN. Mean compactness 0.04/1.00; 3,451 postal votes kept separate. Uses revised district-weighted Census 2011 totals preserving exact state population. Strictly balanced within ±10% (15.0 ACs/seat). 4 island/estuary contiguity bridge(s) used. Compactness filter relaxed to retain a larger valid plan sample.

### Andaman and Nicobar Islands (1 → 2 seats)
- **Seat Expansion & 2024 Baseline** *(ILLUSTRATIVE, NOT A FORECAST)*: Andaman and Nicobar Islands grows from 1 to 2 seats (+1), averaging 190,290 people per seat (Census 2011). In 2024, NDA won 1/1; scaling 2024 vote share proportionally puts NDA at 1/2 (illustrative only, not a forecast).
- **Why No Map Redraw Was Simulated** *(NO SUB-PC VOTE UNITS)*: This Union Territory has no Legislative Assembly segments, and official booth-level Form 20 PDFs returned HTTP 403 (geo-blocked) from cloud servers. We refuse to invent fake split-seat boundaries without verified sub-constituency vote data.
- **SC/ST Assumption & Postal Ballots** *(PROVISIONAL)*: Proportional Census 2011 reservation gives 0 SC and 0 ST reserved seat(s) out of 2 (assumption only — Delimitation Commission decides). 522 postal votes are kept separate at UT level.

### Chandigarh (1 → 2 seats)
- **Seat Expansion & 2024 Baseline** *(ILLUSTRATIVE, NOT A FORECAST)*: Chandigarh grows from 1 to 2 seats (+1), averaging 527,725 people per seat (Census 2011). In 2024, INDIA won 1/1; scaling 2024 vote share proportionally puts NDA at 1/2 (illustrative only, not a forecast).
- **Why No Map Redraw Was Simulated** *(NO SUB-PC VOTE UNITS)*: This Union Territory has no Legislative Assembly segments, and official booth-level Form 20 PDFs returned HTTP 403 (geo-blocked) from cloud servers. We refuse to invent fake split-seat boundaries without verified sub-constituency vote data.
- **SC/ST Assumption & Postal Ballots** *(PROVISIONAL)*: Proportional Census 2011 reservation gives 0 SC and 0 ST reserved seat(s) out of 2 (assumption only — Delimitation Commission decides). 727 postal votes are kept separate at UT level.

### Dadra and Nagar Haveli and Daman and Diu (2 → 3 seats)
- **Seat Expansion & 2024 Baseline** *(ILLUSTRATIVE, NOT A FORECAST)*: Dadra and Nagar Haveli and Daman and Diu grows from 2 to 3 seats (+1), averaging 195,652 people per seat (Census 2011). In 2024, NDA won 1/2; scaling 2024 vote share proportionally puts NDA at 2/3 (illustrative only, not a forecast).
- **Why No Map Redraw Was Simulated** *(NO SUB-PC VOTE UNITS)*: This Union Territory has no Legislative Assembly segments, and official booth-level Form 20 PDFs returned HTTP 403 (geo-blocked) from cloud servers. We refuse to invent fake split-seat boundaries without verified sub-constituency vote data.
- **SC/ST Assumption & Postal Ballots** *(PROVISIONAL)*: Proportional Census 2011 reservation gives 0 SC and 1 ST reserved seat(s) out of 3 (assumption only — Delimitation Commission decides). 462 postal votes are kept separate at UT level.

### Ladakh (1 → 2 seats)
- **Seat Expansion & 2024 Baseline** *(ILLUSTRATIVE, NOT A FORECAST)*: Ladakh grows from 1 to 2 seats (+1), averaging 137,144 people per seat (Census 2011). In 2024, OTHER won 1/1; scaling 2024 vote share proportionally puts INDIA at 1/2 (illustrative only, not a forecast).
- **Why No Map Redraw Was Simulated** *(NO SUB-PC VOTE UNITS)*: This Union Territory has no Legislative Assembly segments, and official booth-level Form 20 PDFs returned HTTP 403 (geo-blocked) from cloud servers. We refuse to invent fake split-seat boundaries without verified sub-constituency vote data.
- **SC/ST Assumption & Postal Ballots** *(PROVISIONAL)*: Proportional Census 2011 reservation gives 0 SC and 2 ST reserved seat(s) out of 2 (assumption only — Delimitation Commission decides). 2,910 postal votes are kept separate at UT level.

### Lakshadweep (1 → 2 seats)
- **Seat Expansion & 2024 Baseline** *(ILLUSTRATIVE, NOT A FORECAST)*: Lakshadweep grows from 1 to 2 seats (+1), averaging 32,236 people per seat (Census 2011). In 2024, INDIA won 1/1; scaling 2024 vote share proportionally puts INDIA at 2/2 (illustrative only, not a forecast).
- **Why No Map Redraw Was Simulated** *(NO SUB-PC VOTE UNITS)*: This Union Territory has no Legislative Assembly segments, and official booth-level Form 20 PDFs returned HTTP 403 (geo-blocked) from cloud servers. We refuse to invent fake split-seat boundaries without verified sub-constituency vote data.
- **SC/ST Assumption & Postal Ballots** *(PROVISIONAL)*: Proportional Census 2011 reservation gives 0 SC and 2 ST reserved seat(s) out of 2 (assumption only — Delimitation Commission decides). 570 postal votes are kept separate at UT level.

## Statistical Methods & Terms (Plain-English Guide)

- **50% Round-Half-Up Seat Rule** (`New seats = round half up (2024 seats × 1.5)`): Every State and UT grows by half its current Lok Sabha seats, rounding .5 upward. *Example:* Odisha has 21 seats; 21 × 1.5 = 31.5, which rounds up to 32. Across India, 543 becomes 824 (792 States + 32 UTs).
- **GerryChain ReCom (MCMC Ensemble)** (`Merge 2 neighboring seats → draw a random spanning tree → cut into 2 balanced seats`): A computer algorithm (ReCombination Markov Chain Monte Carlo) that repeatedly redraws pairs of neighboring constituencies to generate hundreds of valid, contiguous alternative maps without favoring any party. *Example:* After a warm-up period ('burn-in'), every saved map represents a valid alternative layout that obeys contiguity and population limits.
- **Ensemble, Median & Typical Range (middle 90%)** (`Median = 50th percentile; Typical range = 5th to 95th percentile (p05–p95)`): Instead of trusting one single map, we look at the whole batch (ensemble) of valid maps. The median is the middle outcome, and the middle 90% range shows what happens on 9 out of 10 random maps. *Example:* If an alliance has median 421 and middle 90% range 414–427, typical redraws move it by only about ±6 seats.
- **'Best Found' vs 'Maximum Possible'** (`Best found = highest seat count observed inside our sampled maps`): Because there are astronomically many ways to draw maps, a sample can never prove the absolute theoretical maximum. We always report 'best found', never 'maximum possible'. *Example:* Adding up each state's single luckiest map gives a theoretical high across states that is unlikely to occur all at once.
- **Population Tolerance (±%)** (`|Seat Pop − Ideal Pop| ÷ Ideal Pop ≤ Tolerance`): How far a simulated seat's Census 2011 population is allowed to differ from the state's exact average (state population ÷ new seat count). Default target is ±10%. *Example:* When only large assembly segments (ACs) are available — e.g., UP has 403 ACs for 120 seats (3.4 per seat) — hitting ±10% is mathematically rigid, so the algorithm logs a wider feasible tolerance.
- **Polsby-Popper Compactness (0 to 1)** (`4 × π × Area ÷ (Perimeter²)`): A shape score comparing a seat's area to its border length. A perfect circle scores 1.0; stretched, jagged, or heavily winding shapes score closer to 0.0. *Example:* Coastal or island states naturally score lower (0.10–0.20) than compact landlocked states (0.20–0.30).
- **Fragile Seat (<5% Margin)** (`(Winner votes − Runner-up votes) ÷ Total EVM votes < 5%`): A close constituency where less than 5% of EVM voters separate first and second place. Small shifts in turnout, candidates, or postal ballots could flip these seats. *Example:* A seat won by 12,000 votes out of 400,000 (3.0% margin) is flagged fragile.
- **Proportional Share & Seat Bonus** (`Expected seats = Expanded seats × 2024 EVM vote share`): Shows how many seats a party or alliance would win if seats matched its exact statewide vote share. Winner-take-all voting usually gives the leading force a 'seat bonus' above this number. *Example:* Winning 45% of votes in a 40-seat state gives a proportional share of 18 seats, though geographically widespread support can yield 28+ seats.
- **Statistical Outlier / Possible Gerrymandering** (`z-score = (Best − Mean) ÷ SD ≥ 2.0  OR  Best > Q3 + 1.5 × IQR`): A red warning flag when a map's seat count for one party sits unusually far above the normal batch of valid maps (2+ standard deviations above the mean, or beyond the Tukey IQR fence). *Example:* An outlier flag is a statistical alert that a specific map looks unusually lopsided — it is not proof of political intent.
- **Validation Gate & Mapping Confidence (A / B / C / D)** (`Sum of AC EVM votes + PC postal votes == Official ECI PC total (diff = 0)`): Only constituencies whose sub-unit totals match official ECI results with zero error enter the simulator. Mapping tags show spatial precision: A (official booth area), B (exact village/ward), C (Voronoi approx.), D (parent assembly segment fallback). *Example:* All 536 contested assembly-segment PCs pass with 0 vote difference. Because CEO Form 20 booth PDFs returned HTTP 403 from cloud IPs, votes sit at Category D.
