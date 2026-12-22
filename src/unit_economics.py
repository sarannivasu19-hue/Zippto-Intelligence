"""Unit economics and store-night cost allocation for Zippto Intelligence."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import (
    HOUR_BAND_ORDER,
    LAUNCH_DATE_STR,
    PROCESSED_DIR,
    RAW_DIR,
    WEEK1_START_STR,
    ensure_directories,
    load_cost_sheet,
)


def build_store_nights(
    orders_cleaned: pd.DataFrame,
    stores: pd.DataFrame,
    cost_sheet: dict[str, Any],
) -> pd.DataFrame:
    """Create complete store-night grid since launch, including zero-order store-nights."""
    night_stores = stores[stores["night_enabled"].astype(bool)].copy()
    max_date = pd.to_datetime(orders_cleaned["date_ist"]).max().strftime("%Y-%m-%d")
    night_dates = pd.date_range(LAUNCH_DATE_STR, max_date, freq="D")

    grid = (
        night_stores[["store_id", "city"]]
        .assign(_key=1)
        .merge(
            pd.DataFrame({"date_ist": night_dates.strftime("%Y-%m-%d"), "_key": 1}),
            on="_key",
        )
        .drop(columns=["_key"])
    )

    week1_start = pd.Timestamp(WEEK1_START_STR)
    grid["week_num"] = ((pd.to_datetime(grid["date_ist"]) - week1_start).dt.days // 7 + 1).astype(int)

    night_orders = orders_cleaned[orders_cleaned["since_launch"] & orders_cleaned["is_night"]]
    sn_counts = (
        night_orders.groupby(["store_id", "date_ist"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
        )
    )

    store_nights = grid.merge(sn_counts, on=["store_id", "date_ist"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
    store_nights["night_gmv"] = store_nights["night_gmv"].fillna(0.0)
    store_nights["night_net_gmv"] = store_nights["night_net_gmv"].fillna(0.0)
    store_nights["is_zero_order_night"] = store_nights["night_orders"] == 0
    store_nights["night_store_cost"] = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    store_nights["cost_per_night_order"] = np.where(
        store_nights["night_orders"] > 0,
        store_nights["night_store_cost"] / store_nights["night_orders"],
        np.nan,
    )
    return store_nights.sort_values(["date_ist", "store_id"]).reset_index(drop=True)


def compute_unit_economics(
    orders_cleaned: pd.DataFrame,
    stores: pd.DataFrame,
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
    save: bool = True,
) -> dict[str, pd.DataFrame]:
    """Compute order-level unit economics and grouped summaries."""
    ensure_directories()
    cost_sheet = load_cost_sheet(raw_dir)
    rider_costs = pd.read_csv(raw_dir / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]

    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])

    df = orders_cleaned.copy()
    df["gross_margin_goods"] = gm_rate * (df["gmv"] - df["discount"])
    df["net_revenue"] = df["gross_margin_goods"] + df["delivery_fee"]
    df["net_revenue_after_refund"] = gm_rate * (df["net_gmv"] - df["discount"]) + df["delivery_fee"]
    df["rider_cost"] = df["hour_ist"].map(rider_costs).astype(float)
    df["packaging_cost"] = pkg_cost

    store_nights = build_store_nights(df, stores, cost_sheet)

    # Allocate store-night cost to night orders for order-level inspection;
    # group totals always sum store_nights directly so zero-order nights are never dropped.
    sn_alloc = store_nights[["store_id", "date_ist", "cost_per_night_order"]].rename(
        columns={"cost_per_night_order": "night_store_cost_allocated"}
    )
    df = df.merge(sn_alloc, on=["store_id", "date_ist"], how="left")
    df["night_store_cost_allocated"] = np.where(
        df["since_launch"] & df["is_night"],
        df["night_store_cost_allocated"].fillna(0.0),
        0.0,
    )
    df["contribution_margin"] = (
        df["net_revenue"] - df["rider_cost"] - df["packaging_cost"] - df["night_store_cost_allocated"]
    )
    df["contribution_margin_after_refund"] = (
        df["net_revenue_after_refund"] - df["rider_cost"] - df["packaging_cost"] - df["night_store_cost_allocated"]
    )

    sl = df[df["since_launch"]].copy()

    def _summarize(sub: pd.DataFrame, group_cols: list[str], sn_group_cols: list[str] | None = None) -> pd.DataFrame:
        agg = (
            sub.groupby(group_cols, as_index=False)
            .agg(
                orders=("order_id", "count"),
                gmv=("gmv", "sum"),
                refund_gmv=("refund_gmv", "sum"),
                net_gmv=("net_gmv", "sum"),
                discount=("discount", "sum"),
                delivery_fee=("delivery_fee", "sum"),
                net_revenue=("net_revenue", "sum"),
                net_revenue_after_refund=("net_revenue_after_refund", "sum"),
                rider_cost=("rider_cost", "sum"),
                packaging_cost=("packaging_cost", "sum"),
                on_time_orders=("is_on_time", "sum"),
                refunded_orders=("is_refunded", "sum"),
            )
        )
        if sn_group_cols is not None:
            sn_agg = store_nights.groupby(sn_group_cols, as_index=False).agg(
                night_store_cost=("night_store_cost", "sum"),
                store_nights=("store_id", "count"),
                zero_order_store_nights=("is_zero_order_night", "sum"),
            )
            agg = agg.merge(sn_agg, on=group_cols, how="left")
            agg["night_store_cost"] = agg["night_store_cost"].fillna(0.0)
        else:
            agg["night_store_cost"] = 0.0

        agg["contribution_margin"] = (
            agg["net_revenue"] - agg["rider_cost"] - agg["packaging_cost"] - agg["night_store_cost"]
        )
        agg["contribution_margin_after_refund"] = (
            agg["net_revenue_after_refund"] - agg["rider_cost"] - agg["packaging_cost"] - agg["night_store_cost"]
        )
        agg["aov"] = agg["gmv"] / agg["orders"]
        agg["cm_per_order"] = agg["contribution_margin"] / agg["orders"]
        agg["cm_after_refund_per_order"] = agg["contribution_margin_after_refund"] / agg["orders"]
        agg["on_time_pct"] = 100.0 * agg["on_time_orders"] / agg["orders"]
        agg["refund_rate_pct"] = 100.0 * agg["refund_gmv"] / agg["gmv"]
        return agg

    # Day vs Night since launch
    day_vs_night = _summarize(sl, ["day_or_night"])
    total_sn_cost = float(store_nights["night_store_cost"].sum())
    day_vs_night.loc[day_vs_night["day_or_night"] == "Night", "night_store_cost"] = total_sn_cost
    day_vs_night["contribution_margin"] = (
        day_vs_night["net_revenue"]
        - day_vs_night["rider_cost"]
        - day_vs_night["packaging_cost"]
        - day_vs_night["night_store_cost"]
    )
    day_vs_night["contribution_margin_after_refund"] = (
        day_vs_night["net_revenue_after_refund"]
        - day_vs_night["rider_cost"]
        - day_vs_night["packaging_cost"]
        - day_vs_night["night_store_cost"]
    )
    day_vs_night["cm_per_order"] = day_vs_night["contribution_margin"] / day_vs_night["orders"]
    day_vs_night["cm_after_refund_per_order"] = (
        day_vs_night["contribution_margin_after_refund"] / day_vs_night["orders"]
    )

    # By city & day_or_night since launch
    by_city_dn = _summarize(sl, ["city", "day_or_night"])
    sn_by_city = store_nights.groupby("city", as_index=False)["night_store_cost"].sum()
    by_city_dn = by_city_dn.merge(sn_by_city, on="city", how="left", suffixes=("", "_sn"))
    by_city_dn["night_store_cost"] = np.where(
        by_city_dn["day_or_night"] == "Night", by_city_dn["night_store_cost_sn"], 0.0
    )
    by_city_dn = by_city_dn.drop(columns=["night_store_cost_sn"])
    by_city_dn["contribution_margin"] = (
        by_city_dn["net_revenue"]
        - by_city_dn["rider_cost"]
        - by_city_dn["packaging_cost"]
        - by_city_dn["night_store_cost"]
    )
    by_city_dn["cm_per_order"] = by_city_dn["contribution_margin"] / by_city_dn["orders"]

    # By city overall since launch
    by_city = _summarize(sl, ["city"], sn_group_cols=["city"])

    # By hour band since launch
    by_hour_band = _summarize(sl, ["hour_band"])
    by_hour_band.loc[by_hour_band["hour_band"] == "00-03 (Night)", "night_store_cost"] = total_sn_cost
    by_hour_band["contribution_margin"] = (
        by_hour_band["net_revenue"]
        - by_hour_band["rider_cost"]
        - by_hour_band["packaging_cost"]
        - by_hour_band["night_store_cost"]
    )
    by_hour_band["cm_per_order"] = by_hour_band["contribution_margin"] / by_hour_band["orders"]
    by_hour_band["hour_band"] = pd.Categorical(by_hour_band["hour_band"], categories=HOUR_BAND_ORDER, ordered=True)
    by_hour_band = by_hour_band.sort_values("hour_band").reset_index(drop=True)

    if save:
        df.to_parquet(processed_dir / "orders_cleaned.parquet", index=False)
        store_nights.to_parquet(processed_dir / "store_nights.parquet", index=False)
        day_vs_night.to_csv(processed_dir / "unit_econ_day_vs_night.csv", index=False)
        by_city.to_csv(processed_dir / "unit_econ_by_city.csv", index=False)
        by_city_dn.to_csv(processed_dir / "unit_econ_by_city_day_night.csv", index=False)
        by_hour_band.to_csv(processed_dir / "unit_econ_by_hour_band.csv", index=False)

    return {
        "orders_enriched": df,
        "store_nights": store_nights,
        "day_vs_night": day_vs_night,
        "by_city": by_city,
        "by_city_day_night": by_city_dn,
        "by_hour_band": by_hour_band,
    }
