# AI Usage, Verification, and Genuine Mistake Log

## Where AI Helped
- **Exploratory Data Profiling:** Rapidly profiled 340,249 raw rows across `orders.csv`, `stores.csv`, `customers.csv`, `riders.csv`, and `experiment_assignment.csv` to uncover cross-system duplicates (`app` vs `legacy_pos`), `-R` refund linkage, and city spelling variants.
- **Pipeline & SQL Engineering:** Scaffolded modular Python modules (`src/cleaning.py`, `src/unit_economics.py`, `src/experiment.py`, `src/sql_questions.py`), DuckDB SQL queries for all 12 business questions, and the interactive Streamlit + Plotly dashboard (`dashboard/app.py`).
- **Statistical Testing:** Implemented Welch's t-tests, two-proportion z-tests, Mann-Whitney U tests, chi-square balance checks, and weekly linear trend regression for novelty decay across all 42,000 assigned users.

## How Output Was Checked
1. **Cross-Method Reconciliation:** Every key metric (delivered order count, Net GMV, night order share, AOV, on-time %, contribution margin, refund rate, duplicate count, UTC count, and experiment lift) was computed independently in both Pandas (`src/unit_economics.py`, `src/experiment.py`) and DuckDB SQL (`src/sql_questions.py`) and verified to match.
2. **Invariant & Edge-Case Verification:** Checked that `0` night orders occurred before launch (`2026-09-28`), `0` night orders occurred at `night_enabled=False` stores, `100%` of the `10,005` unique refund rows linked to valid delivered non-test orders, and all `896` store-nights (`16 stores × 56 nights`) were accounted for without double counting.
3. **Automated Test Suite:** Verified with `pytest` unit and integration tests covering timestamp boundaries (`23:59:59` Day vs `00:00:00` Night vs `04:00:00` Day), refund netting, duplicate removal, zero-order store-nights, and 42,000-user experiment denominators.

## Genuine Mistake Encountered & Fixed
- **What happened:** On the first run of `src/run_pipeline.py`, DuckDB's `read_csv_auto('orders.csv')` automatically inferred the `created_at` column as `TIMESTAMP WITH TIME ZONE` because some rows had ISO-8601 `...Z` suffixes. As a result, Question 11's SQL query (`WHERE created_at LIKE '%Z'`) raised a `duckdb.BinderException`: `No function matches '~~(TIMESTAMP WITH TIME ZONE, STRING_LITERAL)'`.
- **How it was caught & fixed:** Caught immediately during pipeline execution; fixed by passing `types={'created_at': 'VARCHAR'}` to `read_csv_auto(...)` in `src/sql_questions.py` so the raw timestamp string is preserved for exact UTC suffix detection (`102,224` rows).
