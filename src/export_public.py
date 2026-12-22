"""Export anonymized, aggregated public datasets for Streamlit Community Cloud."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import PROCESSED_DIR, PROJECT_ROOT, REPORTS_DIR

PUBLIC_DIR = PROJECT_ROOT / "data" / "public"


def export_public_data(
    processed_dir: Path = PROCESSED_DIR,
    reports_dir: Path = REPORTS_DIR,
    public_dir: Path = PUBLIC_DIR,
) -> dict[str, int]:
    """Generate aggregated, PII-free datasets in data/public/ for public deployment."""
    public_dir.mkdir(parents=True, exist_ok=True)

    orders = pd.read_parquet(processed_dir / "orders_cleaned.parquet")
    store_nights = pd.read_parquet(processed_dir / "store_nights.parquet")

    # 1. Aggregated order metrics (no customer_id, order_id, rider_id, store_id)
    group_cols = [
        "week_num",
        "date_ist",
        "hour_ist",
        "hour_band",
        "day_or_night",
        "since_launch",
        "city",
        "experiment_group",
    ]
    orders_agg = (
        orders.groupby(group_cols, as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost_allocated=("night_store_cost_allocated", "sum"),
            on_time_orders=("is_on_time", "sum"),
            refunded_orders=("is_refunded", "sum"),
        )
    )
    orders_agg.to_parquet(public_dir / "orders_agg.parquet", index=False)

    # 2. Aggregated store-nights (by week_num, date_ist, city)
    sn_agg = (
        store_nights.groupby(["week_num", "date_ist", "city"], as_index=False)
        .agg(
            night_orders=("night_orders", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            store_nights=("store_id", "count"),
            zero_order_store_nights=("is_zero_order_night", "sum"),
        )
    )
    sn_agg.to_parquet(public_dir / "store_nights_agg.parquet", index=False)

    # 3. Aggregated repeat behaviour across All 16 Weeks, Since Launch, and each individual Week 1..16
    # Customers never span multiple cities or experiment groups, so summing across cities/groups is exact.
    week_slices: list[tuple[str, pd.DataFrame]] = [
        ("Since Launch", orders[orders["since_launch"]]),
        ("All 16 Weeks", orders),
    ] + [(f"Week {w}", orders[orders["week_num"] == w]) for w in sorted(orders["week_num"].unique())]

    rep_slice_rows = []
    bucket_rows = []

    for slice_label, sub in week_slices:
        for period_scope, period_df in [
            ("All", sub),
            ("Night", sub[sub["day_or_night"] == "Night"]),
            ("Day", sub[sub["day_or_night"] == "Day"]),
        ]:
            if period_df.empty:
                continue
            c_agg = (
                period_df.groupby(["customer_id", "city", "experiment_group"], as_index=False)
                .agg(orders=("order_id", "count"))
                .groupby(["city", "experiment_group"], as_index=False)
                .agg(
                    unique_customers=("customer_id", "count"),
                    repeat_customers=("orders", lambda s: int((s >= 2).sum())),
                    total_orders=("orders", "sum"),
                )
            )
            c_agg["slice_scope"] = slice_label
            c_agg["period_scope"] = period_scope
            rep_slice_rows.append(c_agg)

            if period_scope == "Night":
                c_night = (
                    period_df.groupby(["customer_id", "city", "experiment_group"], as_index=False)
                    .agg(orders=("order_id", "count"))
                )
                c_night["order_bucket"] = np.where(
                    c_night["orders"] >= 5, "5+", c_night["orders"].astype(str)
                )
                b_agg = (
                    c_night.groupby(["city", "experiment_group", "order_bucket"], as_index=False)
                    .agg(customers=("customer_id", "count"))
                )
                b_agg["slice_scope"] = slice_label
                bucket_rows.append(b_agg)

    repeat_slice_df = pd.concat(rep_slice_rows, ignore_index=True)
    repeat_slice_df.to_parquet(public_dir / "repeat_slice_agg.parquet", index=False)
    pd.concat(bucket_rows, ignore_index=True).to_parquet(
        public_dir / "repeat_buckets.parquet", index=False
    )

    # 4. Copy non-PII summary files
    for fname in [
        "experiment_weekly.csv",
        "experiment_summary.json",
        "cleaning_audit.csv",
        "cleaning_audit.json",
    ]:
        shutil.copy2(processed_dir / fname, public_dir / fname)

    shutil.copy2(reports_dir / "12_answers.json", public_dir / "12_answers.json")

    return {
        "orders_agg_rows": len(orders_agg),
        "store_nights_agg_rows": len(sn_agg),
        "repeat_slice_rows": len(repeat_slice_df),
    }


if __name__ == "__main__":
    counts = export_public_data()
    print("Exported public aggregated datasets:", counts)
