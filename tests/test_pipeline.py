"""Automated validation tests for Zippto Intelligence."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from src.cleaning import standardize_cities, standardize_timestamps
from src.config import NIGHT_HOURS, PROCESSED_DIR, REPORTS_DIR, load_cost_sheet
from src.unit_economics import build_store_nights


def test_utc_to_ist_boundary_crossing():
    """Verify 18:30:00Z converts to 00:00:00 IST (Night) and 22:29:59Z -> 03:59:59 IST (Night), 22:30:00Z -> 04:00:00 IST (Day)."""
    df = pd.DataFrame(
        {
            "created_at": [
                "2026-09-27T18:29:59Z",  # 2026-09-27 23:59:59 IST (pre-launch, Day)
                "2026-09-27T18:30:00Z",  # 2026-09-28 00:00:00 IST (launch, Night)
                "2026-09-27T22:29:59Z",  # 2026-09-28 03:59:59 IST (launch, Night)
                "2026-09-27T22:30:00Z",  # 2026-09-28 04:00:00 IST (launch, Day)
                "2026-09-28 00:00:00",   # Already IST (launch, Night)
            ]
        }
    )
    out, utc_cnt = standardize_timestamps(df)
    assert utc_cnt == 4
    hours = out["created_ist"].dt.hour.tolist()
    assert hours == [23, 0, 3, 4, 0]
    is_night = [h in NIGHT_HOURS for h in hours]
    assert is_night == [False, True, True, False, True]
    since_launch = (out["created_ist"] >= pd.Timestamp("2026-09-28 00:00:00")).tolist()
    assert since_launch == [False, True, True, True, True]


def test_city_standardization():
    df = pd.DataFrame({"city": ["bengaluru ", "BLR", "Bangalore", "mumbai", "Bombay", "Gurgaon", "Hyd"]})
    out, affected = standardize_cities(df)
    assert affected == 7
    assert out["city"].tolist() == [
        "Bengaluru",
        "Bengaluru",
        "Bengaluru",
        "Mumbai",
        "Mumbai",
        "Gurugram",
        "Hyderabad",
    ]


def test_zero_order_store_nights_included():
    """Verify build_store_nights creates rows for eligible store-nights with 0 orders."""
    stores = pd.DataFrame(
        {
            "store_id": ["S1", "S2", "S3"],
            "city": ["Bengaluru", "Mumbai", "Mumbai"],
            "night_enabled": [True, True, False],
        }
    )
    orders = pd.DataFrame(
        {
            "order_id": ["O1"],
            "store_id": ["S1"],
            "date_ist": ["2026-09-29"],
            "since_launch": [True],
            "is_night": [True],
            "gmv": [500.0],
            "net_gmv": [500.0],
        }
    )
    cost_sheet = {"night_store_cost_per_store_per_night_inr": 2300.0}
    sn = build_store_nights(orders, stores, cost_sheet)
    # 2 night-enabled stores * 2 nights (2026-09-28, 2026-09-29) = 4 store-nights
    assert len(sn) == 4
    assert int(sn["is_zero_order_night"].sum()) == 3
    assert sn["night_store_cost"].sum() == pytest.approx(4 * 2300.0)


def test_processed_outputs_and_invariants():
    """Verify all processed files exist and key invariants hold."""
    orders = pd.read_parquet(PROCESSED_DIR / "orders_cleaned.parquet")
    refunds = pd.read_parquet(PROCESSED_DIR / "refunds_cleaned.parquet")
    store_nights = pd.read_parquet(PROCESSED_DIR / "store_nights.parquet")
    exp_users = pd.read_parquet(PROCESSED_DIR / "experiment_users.parquet")

    with open(PROCESSED_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)

    # 1. No duplicate order_ids in cleaned orders
    assert orders["order_id"].is_unique
    assert len(orders) == audit["final_cleaned_delivered_orders"] == 316981

    # 2. All cleaned orders are DELIVERED & non-test & valid
    assert (orders["status"] == "DELIVERED").all()
    assert (~orders["is_test"].astype(bool)).all()
    assert (orders["gmv"] > 0).all()
    assert (orders["net_gmv"] >= -1e-6).all()

    # 3. Refunds linked cleanly
    assert refunds["original_order_id"].isin(orders["order_id"]).all()
    assert orders["refund_gmv"].sum() == pytest.approx(refunds["refund_gmv"].sum(), rel=1e-6)

    # 4. Store-nights: 16 night-enabled stores * 56 nights = 896
    assert len(store_nights) == 896
    cost_sheet = load_cost_sheet()
    assert store_nights["night_store_cost"].sum() == pytest.approx(
        896 * cost_sheet["night_store_cost_per_store_per_night_inr"]
    )
    # Allocated night store cost across night orders equals total store-night cost when no zero-order nights exist
    night_sl = orders[orders["since_launch"] & orders["is_night"]]
    assert night_sl["night_store_cost_allocated"].sum() == pytest.approx(store_nights["night_store_cost"].sum())

    # 5. Experiment denominator includes all 42,000 assigned users
    assert len(exp_users) == 42000
    assert (exp_users["night_orders"] == 0).sum() > 30000
    assert exp_users["night_orders"].sum() == len(night_sl)


def test_sql_answers_match_processed_data():
    """Verify all 12 SQL answers were generated and reconcile with processed tables."""
    with open(REPORTS_DIR / "12_answers.json", "r", encoding="utf-8") as f:
        answers = json.load(f)
    assert len(answers) == 12
    q_map = {a["question_id"]: a["result_records"] for a in answers}

    assert q_map["Q1"][0]["delivered_orders_cleaned"] == 316981
    assert q_map["Q10"][0]["total_duplicate_rows_removed"] == 3702
    assert q_map["Q11"][0]["raw_rows_utc"] == 102224
    assert q_map["Q12"][0]["free_delivery_users"] == 21098
    assert q_map["Q12"][0]["control_users"] == 20902


def test_public_cloud_mode_parity(monkeypatch):
    """Verify data/public/ has zero PII and dashboard public mode matches local mode KPIs."""
    import os
    from src.config import PROJECT_ROOT
    from streamlit.testing.v1 import AppTest

    public_dir = PROJECT_ROOT / "data" / "public"
    app_path = PROJECT_ROOT / "dashboard" / "app.py"
    pii_cols = {"customer_id", "order_id", "rider_id", "store_id"}
    for pq in public_dir.glob("*.parquet"):
        cols = set(pd.read_parquet(pq).columns)
        assert cols.isdisjoint(pii_cols), f"PII column found in {pq}: {cols & pii_cols}"

    at_local = AppTest.from_file(app_path, default_timeout=30).run()
    assert not at_local.exception

    monkeypatch.setenv("ZIPPTO_PUBLIC_MODE", "1")
    at_public = AppTest.from_file(app_path, default_timeout=30).run()
    assert not at_public.exception

    # Compare all 6 top-level KPIs in default Since Launch view
    for i in range(6):
        assert at_public.metric[i].value == at_local.metric[i].value

    # Compare Night + Hyderabad filter in public mode vs local mode (including Repeat Rate)
    at_local.sidebar.multiselect[2].set_value(["00-03 (Night)"]).run()
    at_local.sidebar.multiselect[1].set_value(["Hyderabad"]).run()

    at_public.sidebar.multiselect[2].set_value(["00-03 (Night)"]).run()
    assert at_public.metric[0].value == "29,343"
    assert at_public.metric[3].value == "₹-21.52"
    at_public.sidebar.multiselect[1].set_value(["Hyderabad"]).run()
    assert at_public.metric[0].value == "5,061"
    assert at_public.metric[3].value == "₹-52.14"
    assert at_public.metric[4].value == at_local.metric[4].value

    # Compare single-week (Week 9) Repeat Rate parity
    at_local.sidebar.multiselect[0].set_value([9]).run()
    at_public.sidebar.multiselect[0].set_value([9]).run()
    assert at_public.metric[4].value == at_local.metric[4].value

    # Custom multi-week subset ([9, 10]) should clearly mark Repeat Rate as Unavailable in public mode
    at_public.sidebar.multiselect[0].set_value([9, 10]).run()
    assert at_public.metric[4].value == "Unavailable"

    # Reset Filters button restores default Since Launch state (173,726 orders)
    at_public.sidebar.button[0].click().run()
    assert not at_public.exception
    assert at_public.metric[0].value == "173,726"


def test_filter_state_validation_and_versioning():
    """Verify saved filter state validation, outdated version fallback, and empty [] preservation."""
    from dashboard.filter_state import (
        CONFIG_VERSION,
        HOUR_BAND_ORDER,
        default_filter_state,
        serialize_filter_state,
        validate_filter_state,
    )

    all_weeks = list(range(1, 17))
    all_cities = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]
    all_groups = ["control", "free_delivery"]
    defaults = default_filter_state(all_weeks, all_cities, all_groups)

    # 1. Missing / corrupted JSON -> defaults
    assert validate_filter_state(None, all_weeks, all_cities, all_groups) == defaults
    assert validate_filter_state("{bad json", all_weeks, all_cities, all_groups) == defaults

    # 2. Outdated version -> defaults
    outdated = json.dumps({"version": 999, "cities": ["Hyderabad"], "weeks": [12]})
    assert validate_filter_state(outdated, all_weeks, all_cities, all_groups) == defaults

    # 3. Valid custom selection + unknown item ignored
    raw = serialize_filter_state(
        "All 16 Weeks (Weeks 1–16)",
        [12, 99],  # 99 is invalid
        ["Hyderabad", "Atlantis"],  # Atlantis is invalid
        ["00-03 (Night)"],
        ["free_delivery"],
    )
    # Manually inject invalid items to test filtering
    restored = validate_filter_state(raw, all_weeks, all_cities, all_groups)
    assert restored["version"] == CONFIG_VERSION
    assert restored["period_mode"] == "All 16 Weeks (Weeks 1–16)"
    assert restored["weeks"] == [12]
    assert restored["cities"] == ["Hyderabad"]
    assert restored["hour_bands"] == ["00-03 (Night)"]
    assert restored["groups"] == ["free_delivery"]

    # 4. Intentionally empty [] selection is preserved
    empty_raw = serialize_filter_state(
        "Since Launch (Weeks 9–16)", [], ["Bengaluru"], HOUR_BAND_ORDER, all_groups
    )
    restored_empty = validate_filter_state(empty_raw, all_weeks, all_cities, all_groups)
    assert restored_empty["weeks"] == []
    assert restored_empty["cities"] == ["Bengaluru"]

