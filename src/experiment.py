"""Experiment analysis: randomisation balance, treatment effects, and novelty decay."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.config import PROCESSED_DIR, ensure_directories


def _welch_diff_ci(x_treat: np.ndarray, x_ctrl: np.ndarray, alpha: float = 0.05) -> dict[str, float]:
    """Two-sample Welch's t-test and 95% confidence interval for difference in means."""
    n1, n0 = len(x_treat), len(x_ctrl)
    m1, m0 = float(np.mean(x_treat)), float(np.mean(x_ctrl))
    v1, v0 = float(np.var(x_treat, ddof=1)), float(np.var(x_ctrl, ddof=1))
    diff = m1 - m0
    se = np.sqrt(v1 / n1 + v0 / n0)
    if se == 0:
        return {
            "treat_mean": m1,
            "ctrl_mean": m0,
            "diff": diff,
            "rel_lift_pct": 0.0,
            "se": 0.0,
            "ci_low": diff,
            "ci_high": diff,
            "t_stat": 0.0,
            "p_value": 1.0,
        }
    t_stat, p_val = stats.ttest_ind(x_treat, x_ctrl, equal_var=False)
    # Welch-Satterthwaite degrees of freedom
    df_num = (v1 / n1 + v0 / n0) ** 2
    df_den = ((v1 / n1) ** 2) / (n1 - 1) + ((v0 / n0) ** 2) / (n0 - 1)
    df = df_num / df_den if df_den > 0 else min(n1, n0) - 1
    t_crit = float(stats.t.ppf(1 - alpha / 2, df))
    rel_lift = (100.0 * diff / m0) if m0 != 0 else np.nan
    return {
        "treat_mean": m1,
        "ctrl_mean": m0,
        "diff": diff,
        "rel_lift_pct": float(rel_lift),
        "se": float(se),
        "ci_low": float(diff - t_crit * se),
        "ci_high": float(diff + t_crit * se),
        "t_stat": float(t_stat),
        "p_value": float(p_val),
    }


def _proportion_z_test(k1: int, n1: int, k0: int, n0: int, alpha: float = 0.05) -> dict[str, float]:
    """Two-proportion z-test and Wald 95% CI for difference in proportions."""
    p1 = k1 / n1
    p0 = k0 / n0
    diff = p1 - p0
    p_pool = (k1 + k0) / (n1 + n0)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n0))
    se_unpooled = np.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
    z_stat = diff / se_pool if se_pool > 0 else 0.0
    p_val = float(2 * (1 - stats.norm.cdf(abs(z_stat))))
    z_crit = float(stats.norm.ppf(1 - alpha / 2))
    rel_lift = (100.0 * diff / p0) if p0 != 0 else np.nan
    return {
        "treat_rate": float(p1),
        "ctrl_rate": float(p0),
        "diff_pp": float(100.0 * diff),
        "rel_lift_pct": float(rel_lift),
        "ci_low_pp": float(100.0 * (diff - z_crit * se_unpooled)),
        "ci_high_pp": float(100.0 * (diff + z_crit * se_unpooled)),
        "z_stat": float(z_stat),
        "p_value": p_val,
    }


def analyze_experiment(
    orders_enriched: pd.DataFrame,
    customers: pd.DataFrame,
    experiment: pd.DataFrame,
    processed_dir: Path = PROCESSED_DIR,
    save: bool = True,
) -> dict[str, Any]:
    """Run user-level experiment analysis including pre-treatment balance and weekly novelty decay."""
    ensure_directories()

    users = experiment.merge(customers, on="customer_id", how="left")

    # Pre-treatment (Weeks 1-8, before 2026-09-28)
    pre_orders = orders_enriched[~orders_enriched["since_launch"]]
    pre_agg = (
        pre_orders.groupby("customer_id", as_index=False)
        .agg(
            pre_orders=("order_id", "count"),
            pre_gmv=("gmv", "sum"),
        )
    )

    # Since launch (Weeks 9-16)
    post_orders = orders_enriched[orders_enriched["since_launch"]]
    post_night = post_orders[post_orders["is_night"]]
    post_day = post_orders[~post_orders["is_night"]]

    night_agg = (
        post_night.groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
            night_cm=("contribution_margin", "sum"),
        )
    )
    day_agg = (
        post_day.groupby("customer_id", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            day_gmv=("gmv", "sum"),
            day_cm=("contribution_margin", "sum"),
        )
    )

    users = users.merge(pre_agg, on="customer_id", how="left")
    users = users.merge(night_agg, on="customer_id", how="left")
    users = users.merge(day_agg, on="customer_id", how="left")

    fill_zero_cols = [
        "pre_orders",
        "pre_gmv",
        "night_orders",
        "night_gmv",
        "night_net_gmv",
        "night_delivery_fee",
        "night_cm",
        "day_orders",
        "day_gmv",
        "day_cm",
    ]
    for col in fill_zero_cols:
        users[col] = users[col].fillna(0.0)

    users["pre_orders"] = users["pre_orders"].astype(int)
    users["night_orders"] = users["night_orders"].astype(int)
    users["day_orders"] = users["day_orders"].astype(int)
    users["pre_active"] = users["pre_orders"] > 0
    users["night_converted"] = users["night_orders"] > 0
    users["night_repeat"] = users["night_orders"] >= 2

    treat = users[users["experiment_group"] == "free_delivery"]
    ctrl = users[users["experiment_group"] == "control"]

    # 1. Randomisation & Pre-treatment balance
    n_treat, n_ctrl = len(treat), len(ctrl)
    srm_test = stats.chisquare([n_treat, n_ctrl], f_exp=[(n_treat + n_ctrl) / 2] * 2)
    city_ct = pd.crosstab(users["experiment_group"], users["city"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    balance = {
        "n_free_delivery": int(n_treat),
        "n_control": int(n_ctrl),
        "split_pct_free_delivery": float(100.0 * n_treat / (n_treat + n_ctrl)),
        "srm_chi2_p_value": float(srm_test.pvalue),
        "city_balance_chi2_p_value": float(city_p),
        "pre_orders_per_user": _welch_diff_ci(treat["pre_orders"].to_numpy(), ctrl["pre_orders"].to_numpy()),
        "pre_gmv_per_user": _welch_diff_ci(treat["pre_gmv"].to_numpy(), ctrl["pre_gmv"].to_numpy()),
        "pre_active_rate": _proportion_z_test(
            int(treat["pre_active"].sum()), n_treat, int(ctrl["pre_active"].sum()), n_ctrl
        ),
    }

    # 2. Primary & Secondary Treatment Effects (all 42,000 assigned users)
    night_orders_res = _welch_diff_ci(treat["night_orders"].to_numpy(), ctrl["night_orders"].to_numpy())
    _, mw_p_orders = stats.mannwhitneyu(
        treat["night_orders"].to_numpy(), ctrl["night_orders"].to_numpy(), alternative="two-sided"
    )
    night_orders_res["mann_whitney_p"] = float(mw_p_orders)

    night_conv_res = _proportion_z_test(
        int(treat["night_converted"].sum()), n_treat, int(ctrl["night_converted"].sum()), n_ctrl
    )
    night_cm_per_user_res = _welch_diff_ci(treat["night_cm"].to_numpy(), ctrl["night_cm"].to_numpy())
    day_orders_res = _welch_diff_ci(treat["day_orders"].to_numpy(), ctrl["day_orders"].to_numpy())

    # Conditional on night buyers: repeat rate & AOV (order-level + user-mean)
    treat_buyers = treat[treat["night_converted"]]
    ctrl_buyers = ctrl[ctrl["night_converted"]]
    night_repeat_res = _proportion_z_test(
        int(treat_buyers["night_repeat"].sum()),
        len(treat_buyers),
        int(ctrl_buyers["night_repeat"].sum()),
        len(ctrl_buyers),
    )

    treat_night_ord = post_night[post_night["experiment_group"] == "free_delivery"]
    ctrl_night_ord = post_night[post_night["experiment_group"] == "control"]
    night_aov_res = _welch_diff_ci(treat_night_ord["gmv"].to_numpy(), ctrl_night_ord["gmv"].to_numpy())
    night_cm_per_order_res = _welch_diff_ci(
        treat_night_ord["contribution_margin"].to_numpy(),
        ctrl_night_ord["contribution_margin"].to_numpy(),
    )

    effects = {
        "night_orders_per_user": night_orders_res,
        "night_conversion_rate": night_conv_res,
        "night_repeat_rate_among_buyers": night_repeat_res,
        "night_aov_order_level": night_aov_res,
        "night_cm_per_order": night_cm_per_order_res,
        "night_cm_per_assigned_user": night_cm_per_user_res,
        "day_orders_per_user_spillover": day_orders_res,
    }

    # 3. Weekly effects & Novelty decay (Weeks 9 to 16)
    weekly_rows = []
    for wk in sorted(post_orders["week_num"].unique()):
        wk_night = post_night[post_night["week_num"] == wk]
        wk_counts = wk_night.groupby("customer_id").size()
        t_vec = users.loc[users["experiment_group"] == "free_delivery", "customer_id"].map(wk_counts).fillna(0.0).to_numpy()
        c_vec = users.loc[users["experiment_group"] == "control", "customer_id"].map(wk_counts).fillna(0.0).to_numpy()
        res = _welch_diff_ci(t_vec, c_vec)
        t_conv = float(np.mean(t_vec > 0))
        c_conv = float(np.mean(c_vec > 0))
        weekly_rows.append(
            {
                "week_num": int(wk),
                "week_since_launch": int(wk - 8),
                "free_delivery_orders": int(t_vec.sum()),
                "control_orders": int(c_vec.sum()),
                "free_delivery_orders_per_user": res["treat_mean"],
                "control_orders_per_user": res["ctrl_mean"],
                "diff_orders_per_user": res["diff"],
                "lift_pct": res["rel_lift_pct"],
                "ci_low": res["ci_low"],
                "ci_high": res["ci_high"],
                "p_value": res["p_value"],
                "free_delivery_conv_pct": 100.0 * t_conv,
                "control_conv_pct": 100.0 * c_conv,
            }
        )
    weekly_df = pd.DataFrame(weekly_rows)

    # Novelty decay check: linear regression of lift_pct on week_since_launch
    slope, intercept, r_val, p_trend, std_err = stats.linregress(
        weekly_df["week_since_launch"], weekly_df["lift_pct"]
    )
    novelty_decay = {
        "lift_pct_slope_per_week": float(slope),
        "lift_pct_intercept": float(intercept),
        "r_squared": float(r_val**2),
        "trend_p_value": float(p_trend),
        "week9_lift_pct": float(weekly_df.iloc[0]["lift_pct"]),
        "week16_lift_pct": float(weekly_df.iloc[-1]["lift_pct"]),
    }

    summary = {
        "balance": balance,
        "effects": effects,
        "novelty_decay": novelty_decay,
    }

    if save:
        users.to_parquet(processed_dir / "experiment_users.parquet", index=False)
        weekly_df.to_csv(processed_dir / "experiment_weekly.csv", index=False)
        with open(processed_dir / "experiment_summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

    return {
        "users": users,
        "weekly": weekly_df,
        "summary": summary,
    }
