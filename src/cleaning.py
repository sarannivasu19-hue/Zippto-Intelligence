"""Data cleaning and audit pipeline for Zippto Night Owl dataset."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import (
    CITY_MAP,
    LAUNCH_TS_IST,
    NIGHT_HOURS,
    PROCESSED_DIR,
    RAW_DIR,
    WEEK1_START_STR,
    ensure_directories,
)


def _assign_hour_band(hour: int) -> str:
    if hour in NIGHT_HOURS:
        return "00-03 (Night)"
    if 4 <= hour <= 7:
        return "04-07"
    if 8 <= hour <= 11:
        return "08-11"
    if 12 <= hour <= 15:
        return "12-15"
    if 16 <= hour <= 19:
        return "16-19"
    return "20-23"


def standardize_timestamps(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Convert mixed UTC ('...Z') and IST timestamps into naive IST datetimes."""
    out = df.copy()
    ts_str = out["created_at"].astype(str)
    is_utc = ts_str.str.endswith("Z")
    utc_count = int(is_utc.sum())

    created_ist = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns]")
    if utc_count > 0:
        utc_parsed = (
            pd.to_datetime(ts_str[is_utc], utc=True)
            .dt.tz_convert("Asia/Kolkata")
            .dt.tz_localize(None)
        )
        created_ist.loc[is_utc] = utc_parsed

    if (~is_utc).any():
        ist_parsed = pd.to_datetime(ts_str[~is_utc])
        created_ist.loc[~is_utc] = ist_parsed

    out["created_ist"] = created_ist
    out["is_utc_raw"] = is_utc
    return out, utc_count


def standardize_cities(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Normalize city spelling variations to canonical names."""
    out = df.copy()
    raw_city = out["city"].astype(str)
    canonical = raw_city.str.strip().str.lower().map(CITY_MAP)
    if canonical.isna().any():
        unknown = raw_city[canonical.isna()].unique().tolist()
        raise ValueError(f"Unmapped city values encountered: {unknown}")
    affected = int((raw_city != canonical).sum())
    out["city"] = canonical
    return out, affected


def clean_dataset(
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
    save: bool = True,
) -> dict[str, Any]:
    """Run full cleaning & audit pipeline without modifying raw files."""
    ensure_directories()

    orders_raw = pd.read_csv(raw_dir / "orders.csv")
    customers = pd.read_csv(raw_dir / "customers.csv")
    stores = pd.read_csv(raw_dir / "stores.csv")
    riders = pd.read_csv(raw_dir / "riders.csv")
    experiment = pd.read_csv(raw_dir / "experiment_assignment.csv")

    raw_count = len(orders_raw)
    audit_steps: list[dict[str, Any]] = []

    def log_step(step: str, rows_before: int, affected: int, removed: int, rows_after: int, notes: str) -> None:
        audit_steps.append(
            {
                "step": step,
                "rows_before": int(rows_before),
                "affected_rows": int(affected),
                "removed_rows": int(removed),
                "rows_after": int(rows_after),
                "notes": notes,
            }
        )

    log_step("01_raw_load", raw_count, 0, 0, raw_count, "Loaded raw orders.csv (read-only)")

    # 1. Timestamp standardization (UTC -> IST)
    orders, utc_count = standardize_timestamps(orders_raw)
    log_step(
        "02_timestamp_ist_conversion",
        raw_count,
        utc_count,
        0,
        len(orders),
        "Converted legacy_pos UTC ('Z') timestamps to Asia/Kolkata IST",
    )

    # 2. City spelling standardization
    orders, city_affected = standardize_cities(orders)
    log_step(
        "03_city_standardization",
        len(orders),
        city_affected,
        0,
        len(orders),
        "Standardized city spellings (e.g., mumbai/Bombay -> Mumbai, BLR/Bangalore -> Bengaluru)",
    )

    # 3. Separate refund rows (status == REFUNDED)
    is_refund_row = orders["status"] == "REFUNDED"
    refunds_raw = orders[is_refund_row].copy()
    non_refunds = orders[~is_refund_row].copy()
    log_step(
        "04_separate_refund_rows",
        len(orders),
        len(refunds_raw),
        len(refunds_raw),
        len(non_refunds),
        "Separated negative REFUNDED rows (-R) into supporting refunds table",
    )

    # Deduplicate refund rows by order_id
    refund_dups = int(refunds_raw.duplicated(subset=["order_id"], keep="first").sum())
    refunds_clean = refunds_raw.drop_duplicates(subset=["order_id"], keep="first").copy()
    refunds_clean["original_order_id"] = refunds_clean["order_id"].astype(str).str.removesuffix("-R")
    refunds_clean["refund_gmv"] = refunds_clean["gmv"].abs()

    # 4. Deduplicate order rows by order_id
    before_dedup = len(non_refunds)
    order_dups = int(non_refunds.duplicated(subset=["order_id"], keep="first").sum())
    non_refunds = non_refunds.drop_duplicates(subset=["order_id"], keep="first").copy()
    total_dups_removed = order_dups + refund_dups
    log_step(
        "05_deduplicate_orders",
        before_dedup,
        order_dups,
        order_dups,
        len(non_refunds),
        f"Removed {order_dups} duplicate order rows (plus {refund_dups} duplicate refund rows = {total_dups_removed} total duplicates)",
    )

    # 5. Remove test orders
    before_test = len(non_refunds)
    test_mask = non_refunds["is_test"].astype(bool)
    test_removed = int(test_mask.sum())
    non_refunds = non_refunds[~test_mask].copy()
    log_step(
        "06_remove_test_orders",
        before_test,
        test_removed,
        test_removed,
        len(non_refunds),
        "Removed rows with is_test == True",
    )

    # 6. Keep DELIVERED orders only (remove CANCELLED / non-delivered)
    before_status = len(non_refunds)
    delivered_mask = non_refunds["status"] == "DELIVERED"
    non_delivered_removed = int((~delivered_mask).sum())
    cleaned = non_refunds[delivered_mask].copy()
    log_step(
        "07_keep_delivered_only",
        before_status,
        non_delivered_removed,
        non_delivered_removed,
        len(cleaned),
        "Removed CANCELLED / non-delivered orders",
    )

    # 7. Validate missing or invalid numeric / referential values
    before_valid = len(cleaned)
    invalid_mask = (
        cleaned["created_ist"].isna()
        | (cleaned["gmv"] <= 0)
        | (cleaned["discount"] < 0)
        | (cleaned["delivery_fee"] < 0)
        | cleaned["delivered_minutes"].isna()
        | (cleaned["delivered_minutes"] <= 0)
        | (cleaned["promised_minutes"] <= 0)
        | (~cleaned["customer_id"].isin(customers["customer_id"]))
        | (~cleaned["store_id"].isin(stores["store_id"]))
        | (~cleaned["rider_id"].isin(riders["rider_id"]))
    )
    invalid_removed = int(invalid_mask.sum())
    cleaned = cleaned[~invalid_mask].copy()
    log_step(
        "08_validate_values_and_fk",
        before_valid,
        invalid_removed,
        invalid_removed,
        len(cleaned),
        "Validated non-null timestamps, positive GMV/delivery times, non-negative fees/discounts, and FK integrity",
    )

    # 8. Join supporting refund, store, customer, and experiment attributes
    refund_agg = (
        refunds_clean.groupby("original_order_id", as_index=False)["refund_gmv"]
        .sum()
        .rename(columns={"original_order_id": "order_id"})
    )
    cleaned = cleaned.merge(refund_agg, on="order_id", how="left")
    cleaned["refund_gmv"] = cleaned["refund_gmv"].fillna(0.0)
    cleaned["is_refunded"] = cleaned["refund_gmv"] > 0
    cleaned["net_gmv"] = cleaned["gmv"] - cleaned["refund_gmv"]

    cleaned = cleaned.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    cleaned = cleaned.merge(customers[["customer_id", "signup_date"]], on="customer_id", how="left")
    cleaned = cleaned.merge(
        experiment[["customer_id", "experiment_group", "assigned_at"]],
        on="customer_id",
        how="left",
    )

    # 9. Derived time & delivery flags
    cleaned["date_ist"] = cleaned["created_ist"].dt.strftime("%Y-%m-%d")
    cleaned["hour_ist"] = cleaned["created_ist"].dt.hour.astype(int)
    cleaned["is_night"] = cleaned["hour_ist"].isin(NIGHT_HOURS)
    cleaned["day_or_night"] = np.where(cleaned["is_night"], "Night", "Day")
    cleaned["hour_band"] = cleaned["hour_ist"].map(_assign_hour_band)

    week1_start = pd.Timestamp(WEEK1_START_STR)
    cleaned["week_num"] = ((cleaned["created_ist"] - week1_start).dt.days // 7 + 1).astype(int)
    cleaned["since_launch"] = cleaned["created_ist"] >= pd.Timestamp(LAUNCH_TS_IST)
    cleaned["is_on_time"] = cleaned["delivered_minutes"] <= cleaned["promised_minutes"]

    # Sort deterministically
    cleaned = cleaned.sort_values(["created_ist", "order_id"]).reset_index(drop=True)

    summary = {
        "raw_rows": int(raw_count),
        "raw_utc_rows": int(utc_count),
        "city_spellings_fixed": int(city_affected),
        "raw_refund_rows": int(len(refunds_raw)),
        "duplicate_refund_rows_removed": int(refund_dups),
        "unique_refund_rows": int(len(refunds_clean)),
        "duplicate_order_rows_removed": int(order_dups),
        "total_duplicate_rows_removed": int(total_dups_removed),
        "test_orders_removed": int(test_removed),
        "cancelled_orders_removed": int(non_delivered_removed),
        "invalid_rows_removed": int(invalid_removed),
        "final_cleaned_delivered_orders": int(len(cleaned)),
        "since_launch_delivered_orders": int(cleaned["since_launch"].sum()),
        "audit_steps": audit_steps,
    }

    if save:
        cleaned.to_parquet(processed_dir / "orders_cleaned.parquet", index=False)
        refunds_clean.to_parquet(processed_dir / "refunds_cleaned.parquet", index=False)
        pd.DataFrame(audit_steps).to_csv(processed_dir / "cleaning_audit.csv", index=False)
        with open(processed_dir / "cleaning_audit.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

    return {
        "orders_cleaned": cleaned,
        "refunds_cleaned": refunds_clean,
        "audit": summary,
        "stores": stores,
        "customers": customers,
        "riders": riders,
        "experiment": experiment,
    }
