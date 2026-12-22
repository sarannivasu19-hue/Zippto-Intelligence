# Zippto Intelligence — Night Owl Analytics & Experimentation

A complete, reproducible data analytics, DuckDB SQL, statistical experimentation, and Streamlit dashboard project analyzing **Zippto's Night Owl** launch (00:00–04:00 IST delivery) and **Free-Delivery Experiment** across 16 weeks of data.

---

## Key Findings

- **Scale & Data Quality:** `340,249` raw rows cleaned to **`316,981` delivered orders** (`173,726` since launch on `2026-09-28 00:00 IST`), after converting `102,224` UTC (`legacy_pos`) timestamps to IST, standardizing `102,359` city spellings, separating `10,005` unique `-R` refunds, and removing `3,702` duplicate rows, `900` test orders, and `8,661` cancelled orders.
- **Unit Economics (Since Launch):** Night orders (`16.89%` share) lose **-₹21.52/order** (`-₹6.32 Lakh` total CM) vs **+₹97.17/order** for Day orders, driven by `₹2,300/store-night` fixed costs (`₹20.61 Lakh` across `896` store-nights) and `₹58/order` night rider payouts. **Hyderabad (-₹52.14/order)** and **Gurugram (-₹50.65/order)** account for 85% of night losses.
- **Strong Core Retention:** Night delivery achieves **80.31% on-time SLA** (vs `66.58%` day) and **85.72% repeat rate** among night buyers.
- **Free-Delivery Experiment (`42,000` Users):** Overall `+14.85%` lift in night orders/user (`p = 1.66e-10`), **but decayed from +36.57% in Week 9 to -0.03% in Week 16** (`-4.26 pp/week`, `p = 0.0022`) while worsening Night CM/order by **-₹24.60/order** (`p < 1e-298`).
- **Recommendation:** End blanket free night delivery; introduce a ₹499 minimum order threshold and consolidate Hyderabad/Gurugram night hubs.

---

## Public Deployment Data Strategy

Raw customer-level datasets (`zippto_Dataset(Exracted)/` and `data/processed/*.parquet`) are excluded via `.gitignore`. For **Streamlit Community Cloud**, `src/export_public.py` generates anonymized, aggregated datasets in `data/public/` containing **zero PII** (no `customer_id`, `order_id`, `rider_id`, or `store_id`):

- `data/public/orders_agg.parquet`: Aggregated by `(week_num, date_ist, hour_ist, hour_band, day_or_night, since_launch, city, experiment_group)`
- `data/public/store_nights_agg.parquet`: Aggregated by `(week_num, date_ist, city)`
- `data/public/repeat_overall_agg.parquet`, `repeat_dn_agg.parquet`, `repeat_buckets.parquet`: Aggregated repeat-buyer counts
- `data/public/experiment_weekly.csv`, `experiment_summary.json`, `cleaning_audit.csv`, `cleaning_audit.json`, `12_answers.json`

`dashboard/app.py` automatically uses `data/processed/orders_cleaned.parquet` when running locally and seamlessly falls back to `data/public/` on Streamlit Community Cloud, preserving all filters, KPIs, and drill-downs.

---

## Project Structure

```text
Zippto-Intelligence/
├── .streamlit/config.toml              # Dashboard theme
├── dashboard/app.py                    # Streamlit + Plotly dashboard (entry point)
├── data/
│   ├── public/                         # Anonymized, aggregated datasets for Cloud
│   ├── raw/.gitkeep                    # Raw placeholder (originals excluded)
│   └── processed/.gitkeep              # Local processed placeholder (excluded)
├── docs/ai_usage_and_checks.md         # AI usage, verification & genuine mistake log
├── reports/
│   ├── Zippto_Intelligence_Report.pdf  # Public-ready PDF (CFO Memo + Report + AI Log)
│   ├── 12_answers.{csv,json,md}        # All 12 business questions & SQL results
│   ├── analysis_report.md              # Full technical & business analysis
│   └── cfo_memo.md                     # One-page CFO decision memo
├── sql/12_questions.sql                # Executable DuckDB SQL queries
├── src/                                # Modular Python pipeline & PDF builder
├── tests/test_pipeline.py              # Automated pytest suite
├── .gitignore
├── pytest.ini
└── requirements.txt
```

---

## Setup & Local Execution

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python -m src.run_pipeline
pytest -v
streamlit run dashboard/app.py
```

---

## Streamlit Community Cloud Deployment

1. Push the public-ready files (with `data/public/` included and raw/processed data excluded by `.gitignore`) to your GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io), select your repository and branch.
3. Set **Main file path** to `dashboard/app.py`.
4. Click **Deploy** — the app reads `data/public/` directly with no local computer access or secrets required.
