"""Zippto Intelligence — Executive & Analytics Dashboard (Local & Cloud Ready)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
PUBLIC_DIR = PROJECT_ROOT / "data" / "public"
REPORTS_DIR = PROJECT_ROOT / "reports"

HOUR_BAND_ORDER = [
    "00-03 (Night)",
    "04-07",
    "08-11",
    "12-15",
    "16-19",
    "20-23",
]

st.set_page_config(
    page_title="Zippto Intelligence | Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner="Loading Zippto analytics data...")
def load_data(force_public: bool = False) -> dict:
    local_orders = PROCESSED_DIR / "orders_cleaned.parquet"
    use_local = (not force_public) and local_orders.exists()
    base_dir = PROCESSED_DIR if use_local else PUBLIC_DIR

    if not use_local and not (PUBLIC_DIR / "orders_agg.parquet").exists():
        return {}

    if use_local:
        orders = pd.read_parquet(local_orders)
        store_nights = pd.read_parquet(PROCESSED_DIR / "store_nights.parquet")
        data_mode = "local_full"
    else:
        orders = pd.read_parquet(PUBLIC_DIR / "orders_agg.parquet")
        store_nights = pd.read_parquet(PUBLIC_DIR / "store_nights_agg.parquet")
        data_mode = "public_aggregated"

    exp_weekly = pd.read_csv(base_dir / "experiment_weekly.csv")
    audit_df = pd.read_csv(base_dir / "cleaning_audit.csv")

    with open(base_dir / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit_json = json.load(f)
    with open(base_dir / "experiment_summary.json", "r", encoding="utf-8") as f:
        exp_summary = json.load(f)

    answers = []
    answers_path = (REPORTS_DIR / "12_answers.json") if (REPORTS_DIR / "12_answers.json").exists() else (PUBLIC_DIR / "12_answers.json")
    if answers_path.exists():
        with open(answers_path, "r", encoding="utf-8") as f:
            answers = json.load(f)

    out = {
        "mode": data_mode,
        "orders": orders,
        "store_nights": store_nights,
        "exp_weekly": exp_weekly,
        "audit_df": audit_df,
        "audit_json": audit_json,
        "exp_summary": exp_summary,
        "answers": answers,
    }
    if not use_local:
        out["repeat_slice_agg"] = pd.read_parquet(PUBLIC_DIR / "repeat_slice_agg.parquet")
        out["repeat_buckets"] = pd.read_parquet(PUBLIC_DIR / "repeat_buckets.parquet")
    return out


def resolve_public_week_slice(selected_weeks: list[int]) -> str | None:
    """Map selected week numbers to an exact pre-aggregated slice_scope, or None if custom multi-week."""
    wks = sorted(set(selected_weeks))
    if wks == list(range(1, 17)):
        return "All 16 Weeks"
    if wks == list(range(9, 17)):
        return "Since Launch"
    if len(wks) == 1:
        return f"Week {wks[0]}"
    return None


def resolve_public_period_scope(selected_hour_bands: list[str]) -> str | None:
    """Map selected hour bands to All / Night / Day, or None if custom partial hour bands."""
    hb_set = set(selected_hour_bands)
    if hb_set == set(HOUR_BAND_ORDER):
        return "All"
    if hb_set == {"00-03 (Night)"}:
        return "Night"
    if hb_set == set(HOUR_BAND_ORDER) - {"00-03 (Night)"}:
        return "Day"
    return None


def fmt_inr(val: float, decimals: int = 0) -> str:
    if pd.isna(val):
        return "—"
    if abs(val) >= 1e7:
        return f"₹{val / 1e7:,.2f} Cr"
    if abs(val) >= 1e5:
        return f"₹{val / 1e5:,.2f} L"
    return f"₹{val:,.{decimals}f}"


def to_order_metrics_df(df: pd.DataFrame, is_public: bool) -> pd.DataFrame:
    """Normalize order-level or pre-aggregated DataFrame so downstream aggregations are identical."""
    if is_public:
        return df
    out = df.copy()
    out["orders"] = 1
    out["on_time_orders"] = out["is_on_time"].astype(int)
    out["refunded_orders"] = out["is_refunded"].astype(int)
    return out


def compute_filtered_store_night_cost(
    store_nights: pd.DataFrame,
    cities: list[str],
    weeks: list[int],
    hour_bands: list[str],
    is_public: bool,
) -> tuple[float, int, int]:
    if "00-03 (Night)" not in hour_bands:
        return 0.0, 0, 0
    sn = store_nights[store_nights["city"].isin(cities) & store_nights["week_num"].isin(weeks)]
    total_sn = int(sn["store_nights"].sum()) if is_public else int(len(sn))
    zero_sn = int(sn["zero_order_store_nights"].sum()) if is_public else int(sn["is_zero_order_night"].sum())
    return float(sn["night_store_cost"].sum()), total_sn, zero_sn


def main() -> None:
    force_public = os.environ.get("ZIPPTO_PUBLIC_MODE", "0") == "1"
    data = load_data(force_public=force_public)
    if not data:
        st.title("🦉 Zippto Intelligence")
        st.warning(
            "No dataset found in `data/processed/` or `data/public/`. "
            "Run `python -m src.run_pipeline` locally to generate the datasets."
        )
        st.stop()

    is_public = data["mode"] == "public_aggregated"
    orders_raw: pd.DataFrame = data["orders"]
    store_nights: pd.DataFrame = data["store_nights"]
    exp_weekly: pd.DataFrame = data["exp_weekly"]
    audit_df: pd.DataFrame = data["audit_df"]
    audit_json: dict = data["audit_json"]
    exp_summary: dict = data["exp_summary"]
    answers: list = data["answers"]

    # Sidebar Filters
    st.sidebar.title("🦉 Zippto Intelligence")
    st.sidebar.caption(
        "Night Owl Analytics • "
        + ("Public Aggregated Data" if is_public else "Local Full Dataset")
    )

    period_mode = st.sidebar.radio(
        "Time Window",
        ["Since Launch (Weeks 9–16)", "All 16 Weeks (Weeks 1–16)"],
        index=0,
    )
    all_weeks = sorted(orders_raw["week_num"].unique().tolist())
    default_weeks = [w for w in all_weeks if w >= 9] if period_mode.startswith("Since Launch") else all_weeks

    selected_weeks = st.sidebar.multiselect("Weeks", options=all_weeks, default=default_weeks)
    if not selected_weeks:
        selected_weeks = default_weeks

    all_cities = sorted(orders_raw["city"].unique().tolist())
    selected_cities = st.sidebar.multiselect("City", options=all_cities, default=all_cities)
    if not selected_cities:
        selected_cities = all_cities

    selected_hour_bands = st.sidebar.multiselect(
        "Hour Band (IST)", options=HOUR_BAND_ORDER, default=HOUR_BAND_ORDER
    )
    if not selected_hour_bands:
        selected_hour_bands = HOUR_BAND_ORDER

    all_groups = sorted(orders_raw["experiment_group"].dropna().unique().tolist())
    selected_groups = st.sidebar.multiselect(
        "Experiment Group", options=all_groups, default=all_groups
    )
    if not selected_groups:
        selected_groups = all_groups

    # Filter orders
    mask = (
        orders_raw["week_num"].isin(selected_weeks)
        & orders_raw["city"].isin(selected_cities)
        & orders_raw["hour_band"].isin(selected_hour_bands)
        & orders_raw["experiment_group"].isin(selected_groups)
    )
    df = to_order_metrics_df(orders_raw[mask], is_public=is_public)

    raw_sn_cost, total_sn_count, zero_sn_count = compute_filtered_store_night_cost(
        store_nights, selected_cities, selected_weeks, selected_hour_bands, is_public=is_public
    )
    if len(selected_groups) == 1:
        sn_cost_effective = float(df.loc[df["is_night"] if "is_night" in df else (df["day_or_night"] == "Night"), :].loc[lambda x: x["since_launch"], "night_store_cost_allocated"].sum())
    else:
        sn_cost_effective = raw_sn_cost

    st.title("Zippto Intelligence — Night Owl Analytics")
    total_orders = int(df["orders"].sum())
    st.caption(
        f"Showing **{total_orders:,}** cleaned delivered orders | "
        f"Cities: {', '.join(selected_cities)} | Weeks: {min(selected_weeks)}–{max(selected_weeks)}"
    )

    if df.empty or total_orders == 0:
        st.warning("No orders match the current filter selection. Adjust filters in the sidebar.")
        st.stop()

    # Top-level KPIs
    total_gmv = float(df["gmv"].sum())
    total_net_gmv = float(df["net_gmv"].sum())
    aov = total_gmv / total_orders
    total_cm = float(df["net_revenue"].sum() - df["rider_cost"].sum() - df["packaging_cost"].sum() - sn_cost_effective)
    cm_per_order = total_cm / total_orders
    on_time_pct = 100.0 * float(df["on_time_orders"].sum()) / total_orders

    repeat_delta = None
    if not is_public:
        cust_counts = df.groupby("customer_id").size()
        repeat_rate_str = f"{(100.0 * float((cust_counts >= 2).mean())):.2f}%" if len(cust_counts) > 0 else "0.00%"
    else:
        slice_scope = resolve_public_week_slice(selected_weeks)
        period_scope = resolve_public_period_scope(selected_hour_bands)
        if slice_scope is not None and period_scope is not None:
            rep_all = data["repeat_slice_agg"]
            rep_sub = rep_all[
                (rep_all["slice_scope"] == slice_scope)
                & (rep_all["period_scope"] == period_scope)
                & (rep_all["city"].isin(selected_cities))
                & (rep_all["experiment_group"].isin(selected_groups))
            ]
            u_cust = float(rep_sub["unique_customers"].sum())
            r_cust = float(rep_sub["repeat_customers"].sum())
            repeat_rate_str = f"{(100.0 * r_cust / u_cust):.2f}%" if u_cust > 0 else "0.00%"
        else:
            repeat_rate_str = "Unavailable"
            repeat_delta = "Custom slice (no PII)"

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Delivered Orders", f"{total_orders:,}")
    k2.metric("Net GMV", fmt_inr(total_net_gmv), delta=f"Gross {fmt_inr(total_gmv)}", delta_color="off")
    k3.metric("AOV (GMV)", f"₹{aov:,.2f}")
    k4.metric("CM / Order", f"₹{cm_per_order:,.2f}")
    k5.metric("Repeat Rate", repeat_rate_str, delta=repeat_delta, delta_color="off")
    k6.metric("On-Time %", f"{on_time_pct:.2f}%")

    tabs = st.tabs(
        [
            "Business Overview",
            "Orders & GMV",
            "City Performance",
            "Profitability & Costs",
            "Day vs Night",
            "Repeat Behaviour",
            "Refunds & Delivery",
            "Free-Delivery Experiment",
            "Data Quality & 12 Qs",
        ]
    )

    # 1. Business Overview
    with tabs[0]:
        st.subheader("Weekly Trajectory: Orders & Contribution Margin")
        wk = df.groupby(["week_num", "day_or_night"], as_index=False).agg(
            orders=("orders", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
        )
        fig_wk = px.bar(
            wk,
            x="week_num",
            y="orders",
            color="day_or_night",
            barmode="stack",
            title="Delivered Orders by Week (Day vs Night)",
            labels={"week_num": "Week Number", "orders": "Delivered Orders", "day_or_night": "Period"},
            color_discrete_map={"Day": "#2563EB", "Night": "#FF5A1F"},
        )
        fig_wk.add_vline(x=8.5, line_dash="dash", line_color="#64748B", annotation_text="Night Owl Launch (Wk 9)")
        st.plotly_chart(fig_wk, width="stretch")

        c1, c2 = st.columns(2)
        with c1:
            wk_gmv = df.groupby("week_num", as_index=False)[["gmv", "net_gmv"]].sum()
            fig_gmv = px.line(
                wk_gmv,
                x="week_num",
                y=["gmv", "net_gmv"],
                markers=True,
                title="Weekly Gross GMV vs Net GMV (₹)",
                labels={"week_num": "Week", "value": "INR (₹)", "variable": "Metric"},
            )
            st.plotly_chart(fig_gmv, width="stretch")
        with c2:
            wk_tot = df.groupby("week_num", as_index=False).agg(
                orders=("orders", "sum"),
                net_revenue=("net_revenue", "sum"),
                rider_cost=("rider_cost", "sum"),
                packaging_cost=("packaging_cost", "sum"),
            )
            if len(selected_groups) == 1:
                wk_sn = (
                    df[(df["day_or_night"] == "Night") & df["since_launch"]]
                    .groupby("week_num", as_index=False)["night_store_cost_allocated"]
                    .sum()
                    .rename(columns={"night_store_cost_allocated": "night_store_cost"})
                )
            else:
                sn_sub = (
                    store_nights[store_nights["city"].isin(selected_cities)]
                    if "00-03 (Night)" in selected_hour_bands
                    else store_nights.iloc[0:0]
                )
                wk_sn = sn_sub.groupby("week_num", as_index=False)["night_store_cost"].sum()
            wk_tot = wk_tot.merge(wk_sn, on="week_num", how="left").fillna(0.0)
            wk_tot["cm_per_order"] = (
                wk_tot["net_revenue"] - wk_tot["rider_cost"] - wk_tot["packaging_cost"] - wk_tot["night_store_cost"]
            ) / wk_tot["orders"]
            fig_cm = px.line(
                wk_tot,
                x="week_num",
                y="cm_per_order",
                markers=True,
                title="Blended Contribution Margin per Order by Week (₹)",
                labels={"week_num": "Week", "cm_per_order": "CM / Order (₹)"},
            )
            st.plotly_chart(fig_cm, width="stretch")

    # 2. Orders & GMV
    with tabs[1]:
        st.subheader("Daily Orders & GMV Drill-Down")
        daily = df.groupby(["date_ist", "day_or_night"], as_index=False).agg(
            orders=("orders", "sum"), gmv=("gmv", "sum"), net_gmv=("net_gmv", "sum")
        )
        fig_daily = px.area(
            daily,
            x="date_ist",
            y="orders",
            color="day_or_night",
            title="Daily Delivered Orders (Day vs Night)",
            color_discrete_map={"Day": "#2563EB", "Night": "#FF5A1F"},
        )
        st.plotly_chart(fig_daily, width="stretch")

        hr = df.groupby("hour_ist", as_index=False).agg(orders=("orders", "sum"), gmv=("gmv", "sum"))
        hr["Period"] = np.where(hr["hour_ist"].isin([0, 1, 2, 3]), "Night (00-03)", "Day (04-23)")
        fig_hr = px.bar(
            hr,
            x="hour_ist",
            y="orders",
            color="Period",
            title="Hourly Order Volume Distribution (IST)",
            labels={"hour_ist": "Hour of Day (IST)", "orders": "Orders"},
            color_discrete_map={"Day (04-23)": "#2563EB", "Night (00-03)": "#FF5A1F"},
        )
        st.plotly_chart(fig_hr, width="stretch")

    # 3. City Performance
    with tabs[2]:
        st.subheader("City Performance & Drill-Down")
        city_agg = df.groupby("city", as_index=False).agg(
            orders=("orders", "sum"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            on_time_orders=("on_time_orders", "sum"),
        )
        city_agg["aov"] = city_agg["gross_gmv"] / city_agg["orders"]
        city_agg["on_time_pct"] = 100.0 * city_agg["on_time_orders"] / city_agg["orders"]

        if len(selected_groups) == 1:
            sn_c = (
                df[(df["day_or_night"] == "Night") & df["since_launch"]]
                .groupby("city", as_index=False)["night_store_cost_allocated"]
                .sum()
                .rename(columns={"night_store_cost_allocated": "night_store_cost"})
            )
        else:
            sn_sub = (
                store_nights[store_nights["week_num"].isin(selected_weeks)]
                if "00-03 (Night)" in selected_hour_bands
                else store_nights.iloc[0:0]
            )
            sn_c = sn_sub.groupby("city", as_index=False)["night_store_cost"].sum()
        city_agg = city_agg.merge(sn_c, on="city", how="left").fillna(0.0)
        city_agg["contribution_margin"] = (
            city_agg["net_revenue"] - city_agg["rider_cost"] - city_agg["packaging_cost"] - city_agg["night_store_cost"]
        )
        city_agg["cm_per_order"] = city_agg["contribution_margin"] / city_agg["orders"]
        city_agg["refund_rate_pct"] = 100.0 * city_agg["refund_gmv"] / city_agg["gross_gmv"]
        city_agg = city_agg.sort_values("net_gmv", ascending=False)

        c1, c2 = st.columns(2)
        with c1:
            fig_c1 = px.bar(
                city_agg,
                x="city",
                y="net_gmv",
                color="city",
                title="Net GMV by City (₹)",
                labels={"net_gmv": "Net GMV (₹)", "city": "City"},
            )
            st.plotly_chart(fig_c1, width="stretch")
        with c2:
            night_sub = df[df["day_or_night"] == "Night"]
            if not night_sub.empty:
                nc = (
                    night_sub.groupby("city", as_index=False)
                    .agg(
                        night_orders=("orders", "sum"),
                        net_revenue=("net_revenue", "sum"),
                        rider_cost=("rider_cost", "sum"),
                        packaging_cost=("packaging_cost", "sum"),
                    )
                    .merge(sn_c, on="city", how="left")
                    .fillna(0.0)
                )
                nc["night_cm_per_order"] = (
                    nc["net_revenue"] - nc["rider_cost"] - nc["packaging_cost"] - nc["night_store_cost"]
                ) / nc["night_orders"]
                nc = nc.sort_values("night_cm_per_order")
                fig_c2 = px.bar(
                    nc,
                    x="city",
                    y="night_cm_per_order",
                    color="night_cm_per_order",
                    color_continuous_scale="RdYlGn",
                    title="Night Contribution Margin per Order by City (₹)",
                    labels={"night_cm_per_order": "Night CM / Order (₹)", "city": "City"},
                )
                st.plotly_chart(fig_c2, width="stretch")
            else:
                st.info("No night orders in current filter selection.")

        st.dataframe(
            city_agg[
                [
                    "city",
                    "orders",
                    "gross_gmv",
                    "refund_gmv",
                    "net_gmv",
                    "aov",
                    "cm_per_order",
                    "on_time_pct",
                    "refund_rate_pct",
                ]
            ].style.format(
                {
                    "orders": "{:,}",
                    "gross_gmv": "₹{:,.0f}",
                    "refund_gmv": "₹{:,.0f}",
                    "net_gmv": "₹{:,.0f}",
                    "aov": "₹{:,.2f}",
                    "cm_per_order": "₹{:,.2f}",
                    "on_time_pct": "{:.2f}%",
                    "refund_rate_pct": "{:.2f}%",
                }
            ),
            width="stretch",
        )

    # 4. Profitability & Costs
    with tabs[3]:
        st.subheader("Unit Economics & Cost Structure")
        hb = df.groupby("hour_band", as_index=False).agg(
            orders=("orders", "sum"),
            gmv=("gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
        )
        hb["night_store_cost"] = np.where(hb["hour_band"] == "00-03 (Night)", sn_cost_effective, 0.0)
        hb["contribution_margin"] = (
            hb["net_revenue"] - hb["rider_cost"] - hb["packaging_cost"] - hb["night_store_cost"]
        )
        hb["cm_per_order"] = hb["contribution_margin"] / hb["orders"]
        hb["rev_per_order"] = hb["net_revenue"] / hb["orders"]
        hb["rider_per_order"] = hb["rider_cost"] / hb["orders"]
        hb["pkg_per_order"] = hb["packaging_cost"] / hb["orders"]
        hb["store_per_order"] = hb["night_store_cost"] / hb["orders"]
        hb["hour_band"] = pd.Categorical(hb["hour_band"], categories=HOUR_BAND_ORDER, ordered=True)
        hb = hb.sort_values("hour_band")

        fig_hb = px.bar(
            hb,
            x="hour_band",
            y="cm_per_order",
            color="cm_per_order",
            color_continuous_scale="RdYlGn",
            title="Contribution Margin per Order by Hour Band (₹)",
            labels={"hour_band": "Hour Band (IST)", "cm_per_order": "CM / Order (₹)"},
        )
        st.plotly_chart(fig_hb, width="stretch")

        st.markdown("**Per-Order Economics Breakdown by Hour Band (₹)**")
        st.dataframe(
            hb[
                [
                    "hour_band",
                    "orders",
                    "rev_per_order",
                    "rider_per_order",
                    "pkg_per_order",
                    "store_per_order",
                    "cm_per_order",
                ]
            ].style.format(
                {
                    "orders": "{:,}",
                    "rev_per_order": "₹{:,.2f}",
                    "rider_per_order": "₹{:,.2f}",
                    "pkg_per_order": "₹{:,.2f}",
                    "store_per_order": "₹{:,.2f}",
                    "cm_per_order": "₹{:,.2f}",
                }
            ),
            width="stretch",
        )
        st.caption(
            f"Store-night audit for active filter: **{total_sn_count}** eligible store-nights, "
            f"**{zero_sn_count}** zero-order store-nights, total night store cost = **{fmt_inr(sn_cost_effective, 2)}**."
        )

    # 5. Day vs Night
    with tabs[4]:
        st.subheader("Day vs Night Comparison")
        dn = df.groupby("day_or_night", as_index=False).agg(
            orders=("orders", "sum"),
            gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            on_time_orders=("on_time_orders", "sum"),
        )
        dn["night_store_cost"] = np.where(dn["day_or_night"] == "Night", sn_cost_effective, 0.0)
        dn["cm"] = dn["net_revenue"] - dn["rider_cost"] - dn["packaging_cost"] - dn["night_store_cost"]
        dn["aov"] = dn["gmv"] / dn["orders"]
        dn["cm_per_order"] = dn["cm"] / dn["orders"]
        dn["on_time_pct"] = 100.0 * dn["on_time_orders"] / dn["orders"]
        dn["refund_rate_pct"] = 100.0 * dn["refund_gmv"] / dn["gmv"]
        dn["order_share_pct"] = 100.0 * dn["orders"] / dn["orders"].sum()

        st.dataframe(
            dn[
                [
                    "day_or_night",
                    "orders",
                    "order_share_pct",
                    "aov",
                    "cm_per_order",
                    "on_time_pct",
                    "refund_rate_pct",
                ]
            ].style.format(
                {
                    "orders": "{:,}",
                    "order_share_pct": "{:.2f}%",
                    "aov": "₹{:,.2f}",
                    "cm_per_order": "₹{:,.2f}",
                    "on_time_pct": "{:.2f}%",
                    "refund_rate_pct": "{:.2f}%",
                }
            ),
            width="stretch",
        )

        melted = dn.melt(
            id_vars="day_or_night",
            value_vars=["aov", "cm_per_order", "on_time_pct", "refund_rate_pct"],
            var_name="metric",
            value_name="value",
        )
        fig_dn = px.bar(
            melted,
            x="day_or_night",
            y="value",
            color="day_or_night",
            facet_col="metric",
            facet_col_wrap=2,
            title="Day vs Night Key Metrics",
            color_discrete_map={"Day": "#2563EB", "Night": "#FF5A1F"},
        )
        fig_dn.update_yaxes(matches=None)
        st.plotly_chart(fig_dn, width="stretch")

    # 6. Customer Repeat Behaviour
    with tabs[5]:
        st.subheader("Customer Repeat Behaviour")
        if not is_public:
            cust_freq = df.groupby(["customer_id", "day_or_night"], as_index=False).agg(
                orders=("orders", "sum"), gmv=("gmv", "sum")
            )
            rep_summary = cust_freq.groupby("day_or_night", as_index=False).agg(
                unique_customers=("customer_id", "count"),
                repeat_customers=("orders", lambda s: int((s >= 2).sum())),
                avg_orders_per_buyer=("orders", "mean"),
            )
            rep_summary["repeat_rate_pct"] = 100.0 * rep_summary["repeat_customers"] / rep_summary["unique_customers"]

            night_freq = cust_freq[cust_freq["day_or_night"] == "Night"].copy()
            if not night_freq.empty:
                night_freq["order_bucket"] = np.where(night_freq["orders"] >= 5, "5+", night_freq["orders"].astype(str))
                bucket_df = night_freq.groupby("order_bucket", as_index=False)["customer_id"].count().rename(
                    columns={"customer_id": "customers"}
                )
            else:
                bucket_df = pd.DataFrame(columns=["order_bucket", "customers"])
        else:
            slice_scope = resolve_public_week_slice(selected_weeks)
            period_scope = resolve_public_period_scope(selected_hour_bands)
            if slice_scope is None or period_scope is None:
                st.info(
                    "Exact customer repeat metrics are unavailable for custom multi-week or partial hour-band "
                    "selections in Public Aggregated Mode (customer IDs are excluded for privacy). "
                    "Select 'All 16 Weeks', 'Since Launch', or a single week (with All, Night, or Day hour bands) "
                    "for exact repeat metrics."
                )
                rep_summary = pd.DataFrame()
                bucket_df = pd.DataFrame()
            else:
                rep_dn = data["repeat_slice_agg"]
                allowed_dn = ["Night", "Day"] if period_scope == "All" else [period_scope]
                rep_sub = rep_dn[
                    (rep_dn["slice_scope"] == slice_scope)
                    & (rep_dn["period_scope"].isin(allowed_dn))
                    & (rep_dn["city"].isin(selected_cities))
                    & (rep_dn["experiment_group"].isin(selected_groups))
                ]
                rep_summary = rep_sub.groupby("period_scope", as_index=False).agg(
                    unique_customers=("unique_customers", "sum"),
                    repeat_customers=("repeat_customers", "sum"),
                    total_orders=("total_orders", "sum"),
                ).rename(columns={"period_scope": "day_or_night"})
                rep_summary["avg_orders_per_buyer"] = rep_summary["total_orders"] / rep_summary["unique_customers"]
                rep_summary["repeat_rate_pct"] = 100.0 * rep_summary["repeat_customers"] / rep_summary["unique_customers"]
                rep_summary = rep_summary.drop(columns=["total_orders"])

                if "00-03 (Night)" in selected_hour_bands:
                    b_all = data["repeat_buckets"]
                    b_sub = b_all[
                        (b_all["slice_scope"] == slice_scope)
                        & (b_all["city"].isin(selected_cities))
                        & (b_all["experiment_group"].isin(selected_groups))
                    ]
                    bucket_df = b_sub.groupby("order_bucket", as_index=False)["customers"].sum()
                else:
                    bucket_df = pd.DataFrame()

        if not rep_summary.empty:
            st.dataframe(
                rep_summary.style.format(
                    {
                        "unique_customers": "{:,}",
                        "repeat_customers": "{:,}",
                        "avg_orders_per_buyer": "{:.2f}",
                        "repeat_rate_pct": "{:.2f}%",
                    }
                ),
                width="stretch",
            )

        if not bucket_df.empty:
            fig_rep = px.bar(
                bucket_df,
                x="order_bucket",
                y="customers",
                title="Night Order Frequency Distribution per Night Buyer",
                labels={"order_bucket": "Night Orders Placed", "customers": "Customers"},
                color_discrete_sequence=["#FF5A1F"],
            )
            st.plotly_chart(fig_rep, width="stretch")

    # 7. Refunds & Delivery Performance
    with tabs[6]:
        st.subheader("Refunds & Delivery SLA Performance")
        c1, c2 = st.columns(2)
        with c1:
            ref_wk = df.groupby(["week_num", "day_or_night"], as_index=False).agg(
                gmv=("gmv", "sum"), refund_gmv=("refund_gmv", "sum")
            )
            ref_wk["refund_rate_pct"] = 100.0 * ref_wk["refund_gmv"] / ref_wk["gmv"]
            fig_ref = px.line(
                ref_wk,
                x="week_num",
                y="refund_rate_pct",
                color="day_or_night",
                markers=True,
                title="Weekly Refund Rate (% of GMV)",
                color_discrete_map={"Day": "#2563EB", "Night": "#FF5A1F"},
            )
            st.plotly_chart(fig_ref, width="stretch")
        with c2:
            sla_wk = df.groupby(["week_num", "day_or_night"], as_index=False).agg(
                orders=("orders", "sum"), on_time_orders=("on_time_orders", "sum")
            )
            sla_wk["on_time_pct"] = 100.0 * sla_wk["on_time_orders"] / sla_wk["orders"]
            fig_sla = px.line(
                sla_wk,
                x="week_num",
                y="on_time_pct",
                color="day_or_night",
                markers=True,
                title="Weekly On-Time Delivery %",
                color_discrete_map={"Day": "#2563EB", "Night": "#FF5A1F"},
            )
            st.plotly_chart(fig_sla, width="stretch")

    # 8. Free-Delivery Experiment
    with tabs[7]:
        st.subheader("Free-Delivery Experiment (42,000 Assigned Users)")
        bal = exp_summary["balance"]
        eff = exp_summary["effects"]
        nov = exp_summary["novelty_decay"]

        e1, e2, e3, e4 = st.columns(4)
        e1.metric(
            "Night Orders / User",
            f"{eff['night_orders_per_user']['treat_mean']:.4f} vs {eff['night_orders_per_user']['ctrl_mean']:.4f}",
            delta=f"+{eff['night_orders_per_user']['rel_lift_pct']:.2f}% (p={eff['night_orders_per_user']['p_value']:.2e})",
        )
        e2.metric(
            "Night Conversion %",
            f"{100*eff['night_conversion_rate']['treat_rate']:.2f}% vs {100*eff['night_conversion_rate']['ctrl_rate']:.2f}%",
            delta=f"{eff['night_conversion_rate']['diff_pp']:+.2f} pp (p={eff['night_conversion_rate']['p_value']:.3f})",
        )
        e3.metric(
            "Night CM / Order",
            f"₹{eff['night_cm_per_order']['treat_mean']:.2f} vs ₹{eff['night_cm_per_order']['ctrl_mean']:.2f}",
            delta=f"₹{eff['night_cm_per_order']['diff']:.2f} (p={eff['night_cm_per_order']['p_value']:.1e})",
            delta_color="inverse",
        )
        e4.metric(
            "Novelty Decay Slope",
            f"{nov['lift_pct_slope_per_week']:.2f} pp/wk",
            delta=f"Wk9 {nov['week9_lift_pct']:.1f}% -> Wk16 {nov['week16_lift_pct']:.1f}%",
            delta_color="inverse",
        )

        fig_nov = go.Figure()
        fig_nov.add_trace(
            go.Scatter(
                x=exp_weekly["week_num"],
                y=exp_weekly["lift_pct"],
                mode="lines+markers",
                name="Weekly Lift (%)",
                line=dict(color="#FF5A1F", width=3),
            )
        )
        fig_nov.add_hline(y=0, line_dash="dash", line_color="#64748B")
        fig_nov.update_layout(
            title="Weekly Free-Delivery Lift in Night Orders per Assigned User (%) — Novelty Decay",
            xaxis_title="Week Number (Launch = Week 9)",
            yaxis_title="Lift vs Control (%)",
        )
        st.plotly_chart(fig_nov, width="stretch")

        st.markdown("**Pre-Treatment Randomisation Balance (Weeks 1–8)**")
        bal_rows = [
            {"Check": "Sample Ratio (50/50 split)", "Free Delivery": f"{bal['n_free_delivery']:,}", "Control": f"{bal['n_control']:,}", "p-value": f"{bal['srm_chi2_p_value']:.4f}"},
            {"Check": "City Distribution (Chi-Square)", "Free Delivery": "4 cities", "Control": "4 cities", "p-value": f"{bal['city_balance_chi2_p_value']:.4f}"},
            {"Check": "Pre-Treatment Orders / User", "Free Delivery": f"{bal['pre_orders_per_user']['treat_mean']:.4f}", "Control": f"{bal['pre_orders_per_user']['ctrl_mean']:.4f}", "p-value": f"{bal['pre_orders_per_user']['p_value']:.4f}"},
            {"Check": "Pre-Treatment GMV / User", "Free Delivery": f"₹{bal['pre_gmv_per_user']['treat_mean']:.2f}", "Control": f"₹{bal['pre_gmv_per_user']['ctrl_mean']:.2f}", "p-value": f"{bal['pre_gmv_per_user']['p_value']:.4f}"},
        ]
        st.table(pd.DataFrame(bal_rows))

    # 9. Data Quality & 12 Business Questions
    with tabs[8]:
        st.subheader("Data Quality & Cleaning Audit")
        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Raw Rows", f"{audit_json['raw_rows']:,}")
        a2.metric("UTC Rows Fixed", f"{audit_json['raw_utc_rows']:,}")
        a3.metric("Duplicates Removed", f"{audit_json['total_duplicate_rows_removed']:,}")
        a4.metric("Final Cleaned Orders", f"{audit_json['final_cleaned_delivered_orders']:,}")

        st.dataframe(audit_df, width="stretch")

        st.subheader("12 Business Questions — Executable SQL & Verified Answers")
        if answers:
            ans_table = pd.DataFrame(
                [
                    {
                        "ID": a["question_id"],
                        "Question": a["question"],
                        "Answer": a["answer_summary"],
                    }
                    for a in answers
                ]
            )
            st.dataframe(ans_table, width="stretch")
            selected_q = st.selectbox("Inspect SQL Query", [f"{a['question_id']}: {a['question']}" for a in answers])
            q_obj = next(a for a in answers if f"{a['question_id']}: {a['question']}" == selected_q)
            st.code(q_obj["sql_query"], language="sql")


if __name__ == "__main__":
    main()
