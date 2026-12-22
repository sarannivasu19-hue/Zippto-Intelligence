"""Executable DuckDB SQL queries and answer table generator for all 12 business questions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.config import PROCESSED_DIR, RAW_DIR, REPORTS_DIR, SQL_DIR, ensure_directories

QUESTIONS: list[dict[str, str]] = [
    {
        "id": "Q1",
        "question": "How many delivered orders are there after cleaning (all 16 weeks)?",
        "sql": """
SELECT COUNT(*) AS delivered_orders_cleaned
FROM orders_cleaned;
""".strip(),
    },
    {
        "id": "Q2",
        "question": "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.",
        "sql": """
SELECT
    ROW_NUMBER() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refund_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM orders_cleaned
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv DESC;
""".strip(),
    },
    {
        "id": "Q3",
        "question": "What share of orders since launch are night orders (%)?",
        "sql": """
SELECT
    COUNT(*) AS total_orders_since_launch,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders_cleaned
WHERE since_launch = TRUE;
""".strip(),
    },
    {
        "id": "Q4",
        "question": "What is the average order value (GMV) of night orders and of day orders since launch?",
        "sql": """
SELECT
    day_or_night,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM orders_cleaned
WHERE since_launch = TRUE
GROUP BY day_or_night
ORDER BY day_or_night DESC;
""".strip(),
    },
    {
        "id": "Q5",
        "question": "What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?",
        "sql": """
SELECT
    day_or_night,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM orders_cleaned
WHERE since_launch = TRUE
GROUP BY day_or_night
ORDER BY day_or_night DESC;
""".strip(),
    },
    {
        "id": "Q6",
        "question": "What is the contribution margin per order for night and for day orders since launch (including store-nights with no orders)?",
        "sql": """
WITH order_econ AS (
    SELECT
        day_or_night,
        COUNT(*) AS orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM orders_cleaned
    WHERE since_launch = TRUE
    GROUP BY day_or_night
),
sn_cost AS (
    SELECT SUM(night_store_cost) AS total_night_store_cost
    FROM store_nights
)
SELECT
    o.day_or_night,
    o.orders,
    ROUND(o.net_revenue, 2) AS net_revenue,
    ROUND(o.rider_cost, 2) AS rider_cost,
    ROUND(o.packaging_cost, 2) AS packaging_cost,
    ROUND(CASE WHEN o.day_or_night = 'Night' THEN s.total_night_store_cost ELSE 0.0 END, 2) AS night_store_cost,
    ROUND(
        (o.net_revenue - o.rider_cost - o.packaging_cost
         - CASE WHEN o.day_or_night = 'Night' THEN s.total_night_store_cost ELSE 0.0 END) / o.orders,
        2
    ) AS contribution_margin_per_order
FROM order_econ o
CROSS JOIN sn_cost s
ORDER BY o.day_or_night DESC;
""".strip(),
    },
    {
        "id": "Q7",
        "question": "Which city has the most negative contribution margin per night order?",
        "sql": """
WITH night_city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM orders_cleaned
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city
),
night_city_stores AS (
    SELECT
        city,
        SUM(night_store_cost) AS night_store_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    ROUND(
        (o.net_revenue - o.rider_cost - o.packaging_cost - s.night_store_cost) / o.night_orders,
        2
    ) AS night_cm_per_order
FROM night_city_orders o
JOIN night_city_stores s USING (city)
ORDER BY night_cm_per_order ASC;
""".strip(),
    },
    {
        "id": "Q8",
        "question": "What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?",
        "sql": """
WITH night_customers AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_cleaned
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM night_customers;
""".strip(),
    },
    {
        "id": "Q9",
        "question": "What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?",
        "sql": """
SELECT
    day_or_night,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM orders_cleaned
WHERE since_launch = TRUE
GROUP BY day_or_night
ORDER BY day_or_night DESC;
""".strip(),
    },
    {
        "id": "Q10",
        "question": "How many duplicate order rows did you remove?",
        "sql": """
WITH non_refund_dups AS (
    SELECT COUNT(*) - COUNT(DISTINCT order_id) AS dup_order_rows
    FROM raw_orders
    WHERE status <> 'REFUNDED'
),
refund_dups AS (
    SELECT COUNT(*) - COUNT(DISTINCT order_id) AS dup_refund_rows
    FROM raw_orders
    WHERE status = 'REFUNDED'
)
SELECT
    n.dup_order_rows AS duplicate_order_rows_removed,
    r.dup_refund_rows AS duplicate_refund_rows_removed,
    n.dup_order_rows + r.dup_refund_rows AS total_duplicate_rows_removed
FROM non_refund_dups n
CROSS JOIN refund_dups r;
""".strip(),
    },
    {
        "id": "Q11",
        "question": "How many raw rows have timestamps stamped in UTC?",
        "sql": """
SELECT
    COUNT(*) AS raw_rows_total,
    SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS raw_rows_utc
FROM raw_orders;
""".strip(),
    },
    {
        "id": "Q12",
        "question": "Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?",
        "sql": """
WITH user_metrics AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders * 1.0) AS night_orders_per_user
    FROM experiment_users
    GROUP BY experiment_group
)
SELECT
    MAX(CASE WHEN experiment_group = 'free_delivery' THEN assigned_users END) AS free_delivery_users,
    MAX(CASE WHEN experiment_group = 'control' THEN assigned_users END) AS control_users,
    ROUND(MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END), 6) AS free_delivery_orders_per_user,
    ROUND(MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END), 6) AS control_orders_per_user,
    ROUND(
        100.0 * (
            MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END)
            - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END)
        ) / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END),
        2
    ) AS lift_pct
FROM user_metrics;
""".strip(),
    },
]


def _format_result_summary(df: pd.DataFrame) -> str:
    """Format a query result DataFrame into a compact readable string."""
    if len(df) == 1:
        return "; ".join(f"{col}={df.iloc[0][col]}" for col in df.columns)
    rows = []
    for _, row in df.iterrows():
        rows.append(", ".join(f"{col}={row[col]}" for col in df.columns))
    return " | ".join(rows)


def run_all_questions(
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
    sql_dir: Path = SQL_DIR,
    reports_dir: Path = REPORTS_DIR,
    save: bool = True,
) -> list[dict[str, Any]]:
    """Execute all 12 DuckDB SQL queries and save the answer table."""
    ensure_directories()

    con = duckdb.connect(database=":memory:")
    raw_orders_path = (raw_dir / "orders.csv").as_posix()
    orders_cleaned_path = (processed_dir / "orders_cleaned.parquet").as_posix()
    store_nights_path = (processed_dir / "store_nights.parquet").as_posix()
    exp_users_path = (processed_dir / "experiment_users.parquet").as_posix()

    con.execute(f"CREATE VIEW raw_orders AS SELECT * FROM read_csv_auto('{raw_orders_path}', types={{'created_at': 'VARCHAR'}});")
    con.execute(f"CREATE VIEW orders_cleaned AS SELECT * FROM read_parquet('{orders_cleaned_path}');")
    con.execute(f"CREATE VIEW store_nights AS SELECT * FROM read_parquet('{store_nights_path}');")
    con.execute(f"CREATE VIEW experiment_users AS SELECT * FROM read_parquet('{exp_users_path}');")

    answers: list[dict[str, Any]] = []
    sql_script_parts: list[str] = [
        "-- Zippto Night Owl: All 12 Business Questions (DuckDB SQL)",
        "-- Views expected: raw_orders, orders_cleaned, store_nights, experiment_users\n",
    ]

    for q in QUESTIONS:
        res_df = con.execute(q["sql"]).df()
        answers.append(
            {
                "question_id": q["id"],
                "question": q["question"],
                "answer_summary": _format_result_summary(res_df),
                "result_records": res_df.to_dict(orient="records"),
                "sql_query": q["sql"],
            }
        )
        sql_script_parts.append(f"-- {q['id']}: {q['question']}\n{q['sql']}\n")

    con.close()

    if save:
        with open(sql_dir / "12_questions.sql", "w", encoding="utf-8") as f:
            f.write("\n".join(sql_script_parts))

        flat_rows = [
            {
                "question_id": a["question_id"],
                "question": a["question"],
                "answer_summary": a["answer_summary"],
                "sql_query": a["sql_query"],
            }
            for a in answers
        ]
        pd.DataFrame(flat_rows).to_csv(reports_dir / "12_answers.csv", index=False)
        with open(reports_dir / "12_answers.json", "w", encoding="utf-8") as f:
            json.dump(answers, f, indent=2, default=str)

        md_lines = ["# Zippto Night Owl — 12 Business Questions & Answers\n"]
        for a in answers:
            md_lines.append(f"## {a['question_id']}. {a['question']}\n")
            md_lines.append(f"**Result:** `{a['answer_summary']}`\n")
            md_lines.append("```sql\n" + a["sql_query"] + "\n```\n")
        with open(reports_dir / "12_answers.md", "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))

    return answers
