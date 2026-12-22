# Zippto Night Owl — Comprehensive Analytics Report

**Project:** Zippto Intelligence  
**Scope:** 16 weeks of order, store, customer, rider, and experiment data (3 August 2026 – 22 November 2026 IST; Night Owl launch on 28 September 2026, Week 9)

---

## 1. Business Problem

Zippto launched **Night Owl** (00:00–04:00 IST delivery across 16 night-enabled dark stores in Bengaluru, Mumbai, Gurugram, and Hyderabad) on **28 September 2026 (Week 9)**. Alongside the launch, Zippto ran a 42,000-user randomized controlled experiment offering **free night delivery** (waiving the ₹25 night delivery fee) to 50% of customers.

Leadership needs to know:
1. Whether Night Owl is unit-economically viable after accounting for elevated night rider payouts (₹58/order vs ₹34/order daytime) and fixed dark-store operating costs (₹2,300/store-night).
2. Whether the free-delivery promotion drives sustainable incremental demand or erodes contribution margin.
3. Which cities, hour bands, and operational levers (AOV, delivery fee, store hours, refunds) should guide the next quarter's strategy.

---

## 2. Dataset Description

| File | Rows | Description |
| --- | ---: | --- |
| `orders.csv` | 340,249 | Raw order and refund rows across 16 weeks (`app` and `legacy_pos`) |
| `customers.csv` | 42,000 | Customer dimension with city and signup date |
| `stores.csv` | 28 | Dark stores across 4 cities (7 per city; 4 `night_enabled=True` per city = 16 total) |
| `riders.csv` | 240 | Rider dimension across 4 cities |
| `experiment_assignment.csv` | 42,000 | User-level randomization (`free_delivery`: 21,098; `control`: 20,902) |
| `cost_sheet.json` | — | Gross margin on goods (22%), packaging (₹7/order), night store cost (₹2,300/store-night) |
| `cost_rider_by_hour.csv` | 24 | Hourly rider cost: ₹58 (00–03), ₹42 (04–05, 22–23), ₹34 (06–21) |

---

## 3. Data Cleaning & Audit Summary

Original raw files were preserved untouched. Cleaning was executed deterministically in [cleaning.py](file:///d:/saran/Zippto-Intelligence/src/cleaning.py):

| Step | Rows Before | Affected | Removed | Rows After | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| Raw Load | 340,249 | 0 | 0 | 340,249 | Read-only load of `orders.csv` |
| UTC → IST Conversion | 340,249 | 102,224 | 0 | 340,249 | All `legacy_pos` timestamps ended in `Z` (UTC); converted to IST |
| City Standardization | 340,249 | 102,359 | 0 | 340,249 | Normalized `mumbai`/`Bombay` → `Mumbai`, `BLR`/`Bangalore`/`bengaluru ` → `Bengaluru`, etc. |
| Separate Refund Rows | 340,249 | 10,128 | 10,128 | 330,121 | Negative `REFUNDED` rows (`-R`) moved to supporting refunds table |
| Deduplicate Orders | 330,121 | 3,579 | 3,579 | 326,542 | Removed cross-system duplicates (`3,579` order + `123` refund = `3,702` total) |
| Remove Test Orders | 326,542 | 900 | 900 | 325,642 | Removed `is_test == True` |
| Keep Delivered Only | 325,642 | 8,661 | 8,661 | 316,981 | Removed `CANCELLED` rows |
| Value & FK Validation | 316,981 | 0 | 0 | 316,981 | Verified positive GMV/delivery times and 100% FK match |

All **10,005** unique deduplicated refund rows matched valid `DELIVERED`, non-test orders (`66` full refunds, `9,939` partial refunds).

---

## 4. Unit Economics (Since Launch: Weeks 9–16)

Per `cost_sheet.json`:
- **Net Revenue** = `0.22 × (GMV − Discount) + Delivery Fee`
- **Contribution Margin (CM)** = `Net Revenue − Rider Cost − Packaging Cost (₹7) − Night Store Cost (₹2,300/store-night)`
- **Store-Night Grid**: All `16 night-enabled stores × 56 nights = 896 store-nights` (`₹2,060,800` total fixed night store cost) are explicitly modeled so zero-order store-nights are never dropped and fixed costs are never double-counted. (In the observed 8 weeks, `0` store-nights had zero orders.)

### Day vs Night Unit Economics (Since Launch)

| Period | Orders | AOV (₹) | Net Revenue (₹) | Rider Cost (₹) | Packaging (₹) | Night Store Cost (₹) | Total CM (₹) | CM / Order (₹) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Night (00–03)** | 29,343 | ₹475.08 | ₹3,336,581.57 | ₹1,701,894.00 | ₹205,401.00 | ₹2,060,800.00 | -₹631,513.43 | **-₹21.52** |
| **Day (04–23)** | 144,383 | ₹575.30 | ₹20,067,264.76 | ₹5,026,270.00 | ₹1,010,681.00 | ₹0.00 | ₹14,030,313.76 | **+₹97.17** |

*Sensitivity note:* If `Net Revenue` is computed on `Net GMV (GMV − Refund)` rather than gross `GMV`, Night CM/order is **-₹24.36** and Day CM/order is **+₹94.88**.

### City Performance Since Launch

| City | Total Orders | Net GMV (₹) | Blended CM / Order (₹) | Night Orders | Night CM / Order (₹) | On-Time % | Refund Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Bengaluru** | 58,749 | ₹32,123,771.74 | ₹80.06 | 10,070 | **-₹1.77** | 68.82% | 1.97% |
| **Mumbai** | 53,326 | ₹29,164,027.49 | ₹79.21 | 8,973 | **-₹9.41** | 69.16% | 1.97% |
| **Gurugram** | 31,009 | ₹17,017,372.66 | ₹72.57 | 5,239 | **-₹50.65** | 68.52% | 1.93% |
| **Hyderabad** | 30,642 | ₹16,815,852.52 | ₹72.48 | 5,061 | **-₹52.14** | 69.00% | 1.85% |

---

## 5. All 12 Business Questions & Verified Answers

Full executable DuckDB SQL queries are stored in [12_questions.sql](file:///d:/saran/Zippto-Intelligence/sql/12_questions.sql) and [12_answers.md](file:///d:/saran/Zippto-Intelligence/reports/12_answers.md).

1. **Delivered orders after cleaning (16 weeks):** `316,981`
2. **Net GMV by city since launch (ranked):** `1. Bengaluru (₹32,123,771.74)`, `2. Mumbai (₹29,164,027.49)`, `3. Gurugram (₹17,017,372.66)`, `4. Hyderabad (₹16,815,852.52)`
3. **Night order share since launch:** `16.8904%` (`29,343 / 173,726`)
4. **Average order value (GMV) since launch:** Night = `₹475.08`, Day = `₹575.30`
5. **On-time % since launch:** Night = `80.31%`, Day = `66.58%`
6. **Contribution margin per order since launch:** Night = `-₹21.52`, Day = `+₹97.17`
7. **City with most negative night CM/order:** `Hyderabad (-₹52.14/order)`, followed by `Gurugram (-₹50.65/order)`
8. **Night customer repeat rate:** `85.72%` (`7,687 / 8,968` night buyers placed ≥2 night orders)
9. **Refund rate (refunded GMV % of GMV) since launch:** Night = `2.72%`, Day = `1.81%`
10. **Duplicate rows removed:** `3,579` duplicate order rows (`+ 123` duplicate refund rows = `3,702` total)
11. **Raw rows stamped in UTC:** `102,224`
12. **Free-delivery experiment (night orders/assigned user):** `free_delivery = 0.746706`, `control = 0.650129`, **lift = `+14.85%`**

---

## 6. Free-Delivery Experiment & Uncertainty

### Randomisation & Pre-Treatment Balance (Weeks 1–8)
- **Sample Ratio:** `21,098` (`50.23%`) `free_delivery` vs `20,902` (`49.77%`) `control` (Chi-square `p = 0.3389` — no SRM).
- **City Balance:** Chi-square `p = 0.4925` — balanced across all 4 cities.
- **Pre-Treatment Orders/User:** `3.4076` vs `3.4141` (`p = 0.8257`).
- **Pre-Treatment GMV/User:** `₹1,961.78` vs `₹1,972.91` (`p = 0.5337`).

### Treatment Effects (All 42,000 Assigned Users, Weeks 9–16)

| Metric | Free Delivery | Control | Difference (95% CI) | Relative Lift | p-value |
| --- | ---: | ---: | --- | ---: | ---: |
| **Night Orders / Assigned User** | 0.7467 | 0.6501 | +0.0966 [+0.0670, +0.1262] | **+14.85%** | `1.66e-10` |
| **Night Conversion Rate** | 21.53% | 21.18% | +0.35 pp [-0.43, +1.14 pp] | +1.67% | `0.3773` |
| **Night Repeat Rate (Buyers)** | 88.11% | 83.26% | +4.85 pp [+3.41, +6.30 pp] | +5.83% | `5.15e-11` |
| **Night AOV (Order-Level)** | ₹475.54 | ₹474.54 | +₹0.99 [-₹4.19, +₹6.18] | +0.21% | `0.7072` |
| **Night CM / Order** | -₹32.91 | -₹8.31 | **-₹24.60** [-₹25.89, -₹23.31] | — | `<1e-298` |
| **Day Orders / User (Spillover)** | 3.4539 | 3.4213 | +0.0326 [-0.0260, +0.0912] | +0.95% | `0.2752` |

### Weekly Novelty Decay
The experiment lift decayed sharply from **+36.57%** in Week 9 (`p = 5.6e-17`) to **+7.47%** in Week 15 (`p = 0.062`) and **-0.03%** in Week 16 (`p = 0.994`), with a linear trend slope of **-4.26 pp/week** (`R² = 0.814`, `p = 0.0022`).

---

## 7. Findings & Recommendations

1. **Discontinue blanket free night delivery immediately.** It failed to lift AOV (+₹0.99, `p = 0.71`), lost all volume lift by Week 16 (-0.03%), and worsened night contribution margin by **-₹24.60/order**.
2. **Introduce a ₹499–₹599 minimum order value (MOV) for free night delivery** (or retain the ₹25 delivery fee below ₹499) to bring Night AOV (₹475.08) closer to Day AOV (₹575.30).
3. **Right-size night store footprint in Hyderabad (-₹52.14/order) and Gurugram (-₹50.65/order).** Consolidate night coverage from 4 stores/city to 2–3 high-density hubs per city, which can cut fixed store-night costs by 25–50% while preserving coverage.
4. **Investigate night refund drivers** (2.72% night vs 1.81% day) to recover ~₹90–₹130k in 8-week refunded GMV.
