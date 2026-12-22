"""Zippto Intelligence — Executive & Analytics Dashboard (Local & Cloud Ready)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_DASHBOARD_DIR = Path(__file__).resolve().parent
if str(_DASHBOARD_DIR) not in sys.path:
    sys.path.insert(0, str(_DASHBOARD_DIR))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from filter_state import (
    HOUR_BAND_ORDER,
    PERIOD_OPTIONS,
    STORAGE_KEY,
    default_filter_state,
    serialize_filter_state,
    validate_filter_state,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
PUBLIC_DIR = PROJECT_ROOT / "data" / "public"
REPORTS_DIR = PROJECT_ROOT / "reports"

_local_storage = components.declare_component(
    "zippto_local_storage",
    path=str(Path(__file__).resolve().parent / "components" / "local_storage"),
)

PALETTE = {
    "day": "#397DDF",
    "night": "#E88A35",
    "positive": "#0A997C",
    "negative": "#D1495B",
    "slate": "#475569",
    "ink": "#0F172A",
}

st.set_page_config(
    page_title="Zippto Intelligence | Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)


FONT_STACK = '"Segoe UI", "Aptos", Arial, sans-serif'

THEMES = {
    "light": {
        "background": "#F4F7FB", "surface": "#FFFFFF", "sidebar": "#EAF0F7",
        "text": "#172B42", "muted": "#4F6278", "border": "#CBD7E4",
        "accent": "#007F80", "subtle": "#E2F1F0", "grid": "#E0E8F0",
        "nav_bg": "#203B54", "nav_hover": "#31536A", "nav_active": "#007575",
        "nav_border": "#426077", "nav_text": "#F1F6FC",
    },
    "dark": {
        "background": "#0D1726", "surface": "#172538", "sidebar": "#132033",
        "text": "#E6EEF8", "muted": "#ACBDD0", "border": "#31445A",
        "accent": "#48CBC2", "subtle": "#193D46", "grid": "#2A3B50",
        "nav_bg": "#20354A", "nav_hover": "#2B4A61", "nav_active": "#176D70",
        "nav_border": "#39546A", "nav_text": "#F1F6FC",
    },
}


def theme_colors() -> dict[str, str]:
    return THEMES["dark" if st.session_state.get("appearance_dark", False) else "light"]


def inject_custom_css() -> None:
    """Apply the selected appearance to the dashboard and its controls."""
    css = """
    <style>
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
        background-color: __background__ !important;
        color: __text__ !important;
    }
    .stApp, [data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"],
    [data-testid="stMetric"], [data-testid="stSidebar"] {
        font-family: "Segoe UI", "Aptos", Arial, sans-serif !important;
    }
    [data-testid="stSidebar"] {
        background: __sidebar__ !important;
        border-right: 1px solid __border__;
    }
    [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li,
    [data-testid="stMarkdownContainer"] h1, [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3, [data-testid="stWidgetLabel"] p {
        color: __text__;
    }
    [data-testid="stMarkdownContainer"] p, [data-testid="stWidgetLabel"] p {
        font-size: 0.95rem;
        line-height: 1.5;
    }
    .block-container { padding-top: 1.5rem; padding-bottom: 2.5rem; }
    .zippto-header {
        background: linear-gradient(120deg, #13263D 0%, #184A57 100%);
        color: #F1F6FC; padding: 1.5rem 1.7rem; border-radius: 14px;
        margin-bottom: 1.2rem; border-left: 5px solid #36C6B8;
        box-shadow: 0 4px 14px rgba(10, 28, 48, .12);
    }

    .zippto-header {
        position: relative; overflow: hidden;
        background: linear-gradient(115deg, #12263C 0%, #183A50 58%, #175E63 100%);
        padding: 1.65rem 1.8rem; border-left: 0; border-radius: 18px;
        border: 1px solid rgba(72, 203, 194, .35);
        box-shadow: 0 6px 20px rgba(12, 35, 53, .15);
    }
    .zippto-header::before {
        content: ""; position: absolute; inset: 0 0 0 auto; width: 43%;
        background: repeating-radial-gradient(ellipse at 100% 45%,
            transparent 0px, transparent 19px, rgba(120, 226, 212, .10) 20px,
            transparent 21px, transparent 35px);
        pointer-events: none;
    }
    .zippto-brand { position: relative; display: flex; align-items: center; gap: 1.15rem; }
    .zippto-mark {
        flex: 0 0 68px; width: 68px; height: 68px; display: grid; place-items: center;
        border: 1px solid rgba(105, 223, 211, .55); border-radius: 19px;
        background: rgba(72, 203, 194, .10);
    }
    .zippto-mark svg { width: 53px; height: 53px; }
    .zippto-eyebrow {
        color: #70DACE; font-size: .70rem; font-weight: 700;
        letter-spacing: .16em; text-transform: uppercase; margin-bottom: .25rem;
    }
    .zippto-header .zippto-subtitle { margin: .25rem 0 0; color: #D1E3EE !important; }
    .zippto-scope {
        position: relative; display: flex; flex-wrap: wrap; gap: .45rem;
        margin-top: 1.15rem; padding-top: .95rem; border-top: 1px solid rgba(209, 227, 238, .2);
    }
    .zippto-scope span {
        color: #DCEAF2; background: rgba(255, 255, 255, .07);
        border: 1px solid rgba(209, 227, 238, .2); border-radius: 999px;
        padding: .3rem .7rem; font-size: .78rem; line-height: 1.4;
    }
    .zippto-scope strong { color: #FFFFFF; }
    @media (max-width: 600px) {
        .zippto-header { padding: 1.15rem; }
        .zippto-brand { gap: .75rem; }
        .zippto-mark { flex-basis: 48px; width: 48px; height: 48px; border-radius: 13px; }
        .zippto-mark svg { width: 39px; height: 39px; }
    }
    .zippto-header h1 {
        margin: 0; font-size: clamp(1.4rem, 2.5vw, 2rem); font-weight: 700;
        line-height: 1.25; letter-spacing: -0.035em; color: #FFFFFF !important;
    }
    .zippto-header p { margin: .5rem 0 0; font-size: .94rem; color: #D1E3EE !important; }
    div[data-testid="stMetric"] {
        background: __surface__; border: 1px solid __border__; border-radius: 12px;
        padding: .9rem 1rem; box-shadow: 0 2px 6px rgba(10, 28, 48, .06);
    }
    div[data-testid="stMetricLabel"] p {
        color: __muted__ !important; font-size: .85rem !important; font-weight: 600;
    }
    div[data-testid="stMetricValue"] {
        color: __text__ !important; font-size: 1.55rem; font-weight: 700;
        font-variant-numeric: tabular-nums; letter-spacing: -.025em;
    }
    .insight-box {
        background: __subtle__ !important; border: 1px solid __border__;
        border-left: 4px solid __accent__; border-radius: 10px;
        padding: .85rem 1rem; margin: .5rem 0 1rem; color: __text__ !important;
        font-size: .94rem; line-height: 1.55;
    }
    .insight-box p, .insight-box strong { color: __text__ !important; }
    .topic-nav-heading { margin: .3rem 0 .65rem; color: __text__; }
    .topic-nav-heading strong { font-size: 1.15rem; font-weight: 700; }
    .topic-nav-heading span { display: block; color: __muted__; font-size: .88rem; margin-top: .15rem; }
    [role="tablist"]:has([data-testid="stTab"]) {
        display: grid !important; grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: .55rem; width: 100%; height: auto !important;
        overflow: visible !important; padding: .2rem !important;
        counter-reset: topic;
    }
    [data-testid="stTab"] {
        counter-increment: topic; position: relative; display: flex !important;
        align-items: center; gap: .65rem; min-width: 0; height: auto !important;
        min-height: 3.15rem; padding: .65rem .8rem !important;
        background: __nav_bg__ !important; border: 1px solid __nav_border__ !important;
        border-radius: 10px; cursor: pointer; color: __nav_text__ !important;
        transition: background-color .15s ease, border-color .15s ease;
    }
    [data-testid="stTab"]::before {
        content: counter(topic, decimal-leading-zero); flex: 0 0 auto;
        font-size: .72rem; font-weight: 700; color: __nav_text__;
        background: rgba(255, 255, 255, .11); border-radius: 6px;
        padding: .23rem .38rem; font-variant-numeric: tabular-nums;
    }
    [data-testid="stTab"]::after {
        content: "›"; margin-left: auto; font-size: 1.25rem;
        line-height: 1; color: __nav_text__; opacity: .8;
    }
    [data-testid="stTab"] [data-testid="stMarkdownContainer"] p {
        color: __nav_text__ !important; font-size: .94rem; font-weight: 650;
        line-height: 1.3; white-space: normal;
    }
    [data-testid="stTab"]:hover { background: __nav_hover__ !important; border-color: __accent__ !important; }
    [data-testid="stTab"][aria-selected="true"] {
        background: __nav_active__ !important; border-color: #48CBC2 !important;
        box-shadow: 0 2px 7px rgba(0, 90, 95, .2);
    }
    [data-testid="stTab"]:focus-visible { outline: 2px solid __accent__; outline-offset: 2px; }
    [data-testid="stTab"] .react-aria-SelectionIndicator { display: none !important; }
    @media (max-width: 900px) {
        [role="tablist"]:has([data-testid="stTab"]) { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (max-width: 480px) {
        [role="tablist"]:has([data-testid="stTab"]) { grid-template-columns: 1fr; }
    }
    @media (prefers-reduced-motion: reduce) {
        [data-testid="stTab"] { transition: none; }
    }
    [data-baseweb="select"] > div, [data-baseweb="input"] > div {
        background: __surface__ !important; color: __text__ !important;
        border-color: __border__ !important;
    }
    [data-baseweb="select"] input { color: __text__ !important; }
    [data-baseweb="tag"] { background: __subtle__ !important; color: __text__ !important; }
    [data-baseweb="tag"] span { color: __text__ !important; }
    [data-baseweb="popover"] [role="listbox"], [data-baseweb="popover"] li {
        background: __surface__ !important; color: __text__ !important;
    }
    [data-testid="stSidebar"] hr { border-color: __border__; }
    </style>
    """
    if st.session_state.get("appearance_dark", False):
        reset_button_css = """
        [data-testid="stSidebar"] [data-testid="stButton"] > button {
            background-color: __surface__ !important;
            border-color: __border__ !important;
            color: __text__ !important;
        }
        [data-testid="stSidebar"] [data-testid="stButton"] > button p {
            color: __text__ !important;
        }
        [data-testid="stSidebar"] [data-testid="stButton"] > button:hover,
        [data-testid="stSidebar"] [data-testid="stButton"] > button:focus,
        [data-testid="stSidebar"] [data-testid="stButton"] > button:focus-visible {
            background-color: __subtle__ !important;
            border-color: __accent__ !important;
            color: __text__ !important;
        }
        [data-testid="stSidebar"] [data-testid="stButton"] > button:active {
            background-color: __sidebar__ !important;
            border-color: __accent__ !important;
            color: __text__ !important;
        }
        [data-testid="stSidebar"] [data-testid="stButton"] > button:focus-visible {
            outline: 2px solid __accent__ !important;
            outline-offset: 2px;
        }
        """
        css = css.replace("</style>", reset_button_css + "</style>")
    if st.session_state.get("appearance_dark", False):
        delta_css = """
        [data-testid="stMetricDelta"] {
            background-color: color-mix(in srgb, __surface__ 82%, transparent) !important;
        }
        [data-testid="stMetricDelta"] > svg,
        [data-testid="stMetricDelta"] [data-testid="stMarkdownContainer"] {
            filter: brightness(2.35);
        }
        [data-testid="stMetricDelta"] [data-testid="stMarkdownContainer"],
        [data-testid="stMetricDelta"] [data-testid="stMarkdownContainer"] p {
            color: inherit !important;
        }
        """
        css = css.replace("</style>", delta_css + "</style>")
    for name, value in theme_colors().items():
        css = css.replace(f"__{name}__", value)
    st.markdown(css, unsafe_allow_html=True)


def style_fig(fig: go.Figure, title: str | None = None, unified_hover: bool = False) -> go.Figure:
    """Match chart typography and surfaces to the active appearance."""
    colors = theme_colors()
    dark = st.session_state.get("appearance_dark", False)
    layout_kwargs: dict = {
        "template": "plotly_dark" if dark else "plotly_white",
        "paper_bgcolor": colors["surface"],
        "plot_bgcolor": colors["surface"],
        "margin": dict(t=56, b=36, l=40, r=20),
        "font": dict(family=FONT_STACK, size=13, color=colors["text"]),
        "legend": dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0, title_text=""),
    }
    if title:
        layout_kwargs["title"] = dict(text=title, font=dict(size=16, color=colors["text"]))
    if unified_hover:
        layout_kwargs["hovermode"] = "x unified"
    fig.update_layout(**layout_kwargs)
    fig.update_xaxes(showgrid=False, linecolor=colors["border"])
    fig.update_yaxes(gridcolor=colors["grid"], zerolinecolor=colors["border"])
    return fig


def render_chart(fig: go.Figure, **kwargs) -> None:
    """Use the figure's appearance settings for both light and dark modes."""
    st.plotly_chart(fig, theme=None, **kwargs)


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
    answers_path = (
        (REPORTS_DIR / "12_answers.json")
        if (REPORTS_DIR / "12_answers.json").exists()
        else (PUBLIC_DIR / "12_answers.json")
    )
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


def format_weeks(weeks: list[int]) -> str:
    """Display selected weeks without implying gaps are included."""
    ordered = sorted(set(weeks))
    if not ordered:
        return "None"
    ranges = []
    first = last = ordered[0]
    for week in ordered[1:]:
        if week == last + 1:
            last = week
        else:
            ranges.append(str(first) if first == last else f"{first}–{last}")
            first = last = week
    ranges.append(str(first) if first == last else f"{first}–{last}")
    return ", ".join(ranges)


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
    inject_custom_css()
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

    all_weeks = sorted(orders_raw["week_num"].unique().tolist())
    launch_weeks = [w for w in all_weeks if w >= 9]
    all_cities = sorted(orders_raw["city"].unique().tolist())
    all_groups = sorted(orders_raw["experiment_group"].dropna().unique().tolist())

    # Hydrate filter state from browser localStorage before rendering widgets
    ls_res = None
    if not st.session_state.get("_ls_hydrated", False):
        ls_res = _local_storage(
            action="load", storage_key=STORAGE_KEY, payload="", key="zippto_ls_load"
        )
        if isinstance(ls_res, dict) and ls_res.get("status") == "loaded":
            restored = validate_filter_state(
                ls_res.get("raw"), all_weeks, all_cities, all_groups
            )
            st.session_state["filter_period_mode"] = restored["period_mode"]
            st.session_state["filter_weeks"] = restored["weeks"]
            st.session_state["filter_cities"] = restored["cities"]
            st.session_state["filter_hour_bands"] = restored["hour_bands"]
            st.session_state["filter_groups"] = restored["groups"]
            st.session_state["_ls_hydrated"] = True
            st.session_state["_ls_needs_save"] = ls_res.get("raw") is None

    # Ensure defaults exist on first SSR frame or headless AppTest (without marking hydrated)
    defaults = default_filter_state(all_weeks, all_cities, all_groups)
    if "filter_period_mode" not in st.session_state:
        st.session_state["filter_period_mode"] = defaults["period_mode"]
    if "filter_weeks" not in st.session_state:
        st.session_state["filter_weeks"] = defaults["weeks"]
    if "filter_cities" not in st.session_state:
        st.session_state["filter_cities"] = defaults["cities"]
    if "filter_hour_bands" not in st.session_state:
        st.session_state["filter_hour_bands"] = defaults["hour_bands"]
    if "filter_groups" not in st.session_state:
        st.session_state["filter_groups"] = defaults["groups"]

    def _on_period_change() -> None:
        mode = st.session_state["filter_period_mode"]
        st.session_state["filter_weeks"] = (
            launch_weeks if mode.startswith("Since Launch") else all_weeks
        )

    def _reset_filters() -> None:
        reset_vals = default_filter_state(all_weeks, all_cities, all_groups)
        st.session_state["filter_period_mode"] = reset_vals["period_mode"]
        st.session_state["filter_weeks"] = reset_vals["weeks"]
        st.session_state["filter_cities"] = reset_vals["cities"]
        st.session_state["filter_hour_bands"] = reset_vals["hour_bands"]
        st.session_state["filter_groups"] = reset_vals["groups"]
        st.session_state["_ls_needs_save"] = True

    # Organized Sidebar
    st.sidebar.markdown("## 🦉 Zippto Intelligence")
    st.sidebar.toggle("Dark mode", key="appearance_dark", help="Switch the dashboard appearance.")
    st.sidebar.button("↺ Reset Filters", on_click=_reset_filters, width="content")
    st.sidebar.divider()

    st.sidebar.markdown("**Time Horizon**")
    period_mode = st.sidebar.radio(
        "Time Window",
        list(PERIOD_OPTIONS),
        key="filter_period_mode",
        on_change=_on_period_change,
    )
    selected_weeks = st.sidebar.multiselect("Weeks", options=all_weeks, key="filter_weeks")
    if not selected_weeks:
        selected_weeks = launch_weeks if period_mode.startswith("Since Launch") else all_weeks

    st.sidebar.divider()
    st.sidebar.markdown("**Market & Daypart**")
    selected_cities = st.sidebar.multiselect("City", options=all_cities, key="filter_cities")
    if not selected_cities:
        selected_cities = all_cities

    selected_hour_bands = st.sidebar.multiselect(
        "Hour Band (IST)", options=HOUR_BAND_ORDER, key="filter_hour_bands"
    )
    if not selected_hour_bands:
        selected_hour_bands = HOUR_BAND_ORDER

    st.sidebar.divider()
    st.sidebar.markdown("**Experiment**")
    selected_groups = st.sidebar.multiselect(
        "Experiment Group", options=all_groups, key="filter_groups"
    )
    if not selected_groups:
        selected_groups = all_groups

    # Save current widget selections to localStorage once hydrated
    if st.session_state.get("_ls_hydrated", False):
        current_json = serialize_filter_state(
            st.session_state["filter_period_mode"],
            st.session_state["filter_weeks"],
            st.session_state["filter_cities"],
            st.session_state["filter_hour_bands"],
            st.session_state["filter_groups"],
        )
        if st.session_state.get("_ls_needs_save", False) or current_json != st.session_state.get("_ls_last_saved"):
            _local_storage(
                action="save",
                storage_key=STORAGE_KEY,
                payload=current_json,
                key="zippto_ls_save",
            )
            st.session_state["_ls_last_saved"] = current_json
            st.session_state["_ls_needs_save"] = False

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
        sn_cost_effective = float(
            df.loc[df["is_night"] if "is_night" in df else (df["day_or_night"] == "Night"), :]
            .loc[lambda x: x["since_launch"], "night_store_cost_allocated"]
            .sum()
        )
    else:
        sn_cost_effective = raw_sn_cost

    total_orders = int(df["orders"].sum())
    st.markdown(
        f"""
        <div class="zippto-header">
            <div class="zippto-brand">
                <div class="zippto-mark" aria-hidden="true">
                    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <path d="M7 12 L23 19 Q32 15 41 19 L57 12 L53 37 Q48 51 32 56 Q16 51 11 37 Z"
                              stroke="#66D7CA" stroke-width="2.6" stroke-linejoin="round"/>
                        <path d="M12 25 Q22 19 31 31 Q24 43 13 35 M52 25 Q42 19 33 31 Q40 43 51 35"
                              stroke="#66D7CA" stroke-width="2.4" stroke-linecap="round"/>
                        <circle cx="22" cy="31" r="4.5" fill="#FFB45B"/>
                        <circle cx="42" cy="31" r="4.5" fill="#FFB45B"/>
                        <path d="M28 39 L32 45 L36 39" stroke="#FFB45B" stroke-width="2.4" stroke-linejoin="round"/>
                    </svg>
                </div>
                <div>
                    <div class="zippto-eyebrow">Business Analytics</div>
                    <h1>Zippto Intelligence</h1>
                    <p class="zippto-subtitle">Night Owl Analytics</p>
                </div>
            </div>
            <div class="zippto-scope">
                <span><strong>{total_orders:,}</strong> delivered orders</span>
                <span>Cities: <strong>{', '.join(selected_cities)}</strong></span>
                <span>Weeks: <strong>{format_weeks(selected_weeks)}</strong></span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if df.empty or total_orders == 0:
        st.warning("No orders match the current filter selection. Click **Reset Filters** in the sidebar.")
        st.stop()

    # Top-level KPIs
    total_gmv = float(df["gmv"].sum())
    total_net_gmv = float(df["net_gmv"].sum())
    aov = total_gmv / total_orders
    total_cm = float(
        df["net_revenue"].sum() - df["rider_cost"].sum() - df["packaging_cost"].sum() - sn_cost_effective
    )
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

    st.markdown(
        '<div class="topic-nav-heading"><strong>Explore analytics</strong>'
        '<span>Select a topic to view its charts and insights.</span></div>',
        unsafe_allow_html=True,
    )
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
        night_orders_slice = int(df.loc[df["day_or_night"] == "Night", "orders"].sum())
        night_share_slice = 100.0 * night_orders_slice / total_orders
        st.markdown(
            f"<div class='insight-box'><strong>Executive Snapshot:</strong> In the active slice, "
            f"Night Owl accounts for <strong>{night_share_slice:.2f}%</strong> of volume "
            f"(<strong>{night_orders_slice:,}</strong> orders), with blended Net GMV of "
            f"<strong>{fmt_inr(total_net_gmv)}</strong> and contribution margin of "
            f"<strong>₹{cm_per_order:,.2f}/order</strong>.</div>",
            unsafe_allow_html=True,
        )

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
            labels={"week_num": "Week Number", "orders": "Delivered Orders", "day_or_night": "Period"},
            color_discrete_map={"Day": PALETTE["day"], "Night": PALETTE["night"]},
        )
        fig_wk.add_vline(x=8.5, line_dash="dash", line_color="#64748B", annotation_text="Night Owl Launch (Wk 9)")
        render_chart(style_fig(fig_wk, "Delivered Orders by Week (Day vs Night)", unified_hover=True), width="stretch")

        c1, c2 = st.columns(2)
        with c1:
            wk_gmv = df.groupby("week_num", as_index=False)[["gmv", "net_gmv"]].sum()
            fig_gmv = px.line(
                wk_gmv,
                x="week_num",
                y=["gmv", "net_gmv"],
                markers=True,
                labels={"week_num": "Week", "value": "INR (₹)", "variable": "Metric"},
                color_discrete_map={"gmv": theme_colors()["text"], "net_gmv": PALETTE["day"]},
            )
            render_chart(style_fig(fig_gmv, "Weekly Gross GMV vs Net GMV (₹)", unified_hover=True), width="stretch")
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
                labels={"week_num": "Week", "cm_per_order": "CM / Order (₹)"},
                color_discrete_sequence=[PALETTE["night"]],
            )
            render_chart(style_fig(fig_cm, "Blended Contribution Margin per Order by Week (₹)", unified_hover=True), width="stretch")

    # 2. Orders & GMV
    with tabs[1]:
        st.subheader("Daily Orders & Hourly Demand Profile")
        daily = df.groupby(["date_ist", "day_or_night"], as_index=False).agg(
            orders=("orders", "sum"), gmv=("gmv", "sum"), net_gmv=("net_gmv", "sum")
        )
        fig_daily = px.area(
            daily,
            x="date_ist",
            y="orders",
            color="day_or_night",
            labels={"date_ist": "Date (IST)", "orders": "Orders"},
            color_discrete_map={"Day": PALETTE["day"], "Night": PALETTE["night"]},
        )
        render_chart(style_fig(fig_daily, "Daily Delivered Orders (Day vs Night)", unified_hover=True), width="stretch")

        hr = df.groupby("hour_ist", as_index=False).agg(orders=("orders", "sum"), gmv=("gmv", "sum"))
        hr["Period"] = np.where(hr["hour_ist"].isin([0, 1, 2, 3]), "Night (00-03)", "Day (04-23)")
        fig_hr = px.bar(
            hr,
            x="hour_ist",
            y="orders",
            color="Period",
            labels={"hour_ist": "Hour of Day (IST)", "orders": "Orders"},
            color_discrete_map={"Day (04-23)": PALETTE["day"], "Night (00-03)": PALETTE["night"]},
        )
        render_chart(style_fig(fig_hr, "Hourly Order Volume Distribution (IST)"), width="stretch")

    # 3. City Performance
    with tabs[2]:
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

        top_city = city_agg.iloc[0]
        st.markdown(
            f"<div class='insight-box'><strong>City Takeaway:</strong> <strong>{top_city['city']}</strong> leads "
            f"with <strong>{fmt_inr(top_city['net_gmv'])}</strong> Net GMV across "
            f"<strong>{int(top_city['orders']):,}</strong> orders (blended CM: "
            f"<strong>₹{top_city['cm_per_order']:,.2f}/order</strong>).</div>",
            unsafe_allow_html=True,
        )

        c1, c2 = st.columns(2)
        with c1:
            fig_c1 = px.bar(
                city_agg,
                x="city",
                y="net_gmv",
                color="city",
                labels={"net_gmv": "Net GMV (₹)", "city": "City"},
            )
            render_chart(style_fig(fig_c1, "Net GMV by City (₹)"), width="stretch")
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
                    labels={"night_cm_per_order": "Night CM / Order (₹)", "city": "City"},
                )
                render_chart(style_fig(fig_c2, "Night Contribution Margin per Order by City (₹)"), width="stretch")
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
            labels={"hour_band": "Hour Band (IST)", "cm_per_order": "CM / Order (₹)"},
        )
        render_chart(style_fig(fig_hb, "Contribution Margin per Order by Hour Band (₹)"), width="stretch")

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

        if set(dn["day_or_night"]) == {"Day", "Night"}:
            d_row = dn[dn["day_or_night"] == "Day"].iloc[0]
            n_row = dn[dn["day_or_night"] == "Night"].iloc[0]
            st.markdown(
                f"<div class='insight-box'><strong>Day vs Night Tradeoff:</strong> Night orders deliver faster "
                f"(<strong>{n_row['on_time_pct']:.2f}%</strong> vs <strong>{d_row['on_time_pct']:.2f}%</strong> on-time), "
                f"but carry lower AOV (<strong>₹{n_row['aov']:,.2f}</strong> vs <strong>₹{d_row['aov']:,.2f}</strong>) and "
                f"higher fixed + rider costs, resulting in <strong>₹{n_row['cm_per_order']:,.2f}/order</strong> vs "
                f"<strong>₹{d_row['cm_per_order']:,.2f}/order</strong>.</div>",
                unsafe_allow_html=True,
            )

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
            color_discrete_map={"Day": PALETTE["day"], "Night": PALETTE["night"]},
        )
        fig_dn.update_yaxes(matches=None)
        render_chart(style_fig(fig_dn, "Day vs Night Key Metrics"), width="stretch")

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
                labels={"order_bucket": "Night Orders Placed", "customers": "Customers"},
                color_discrete_sequence=[PALETTE["night"]],
            )
            render_chart(style_fig(fig_rep, "Night Order Frequency Distribution per Night Buyer"), width="stretch")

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
                labels={"week_num": "Week", "refund_rate_pct": "Refund Rate (%)"},
                color_discrete_map={"Day": PALETTE["day"], "Night": PALETTE["night"]},
            )
            render_chart(style_fig(fig_ref, "Weekly Refund Rate (% of GMV)", unified_hover=True), width="stretch")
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
                labels={"week_num": "Week", "on_time_pct": "On-Time (%)"},
                color_discrete_map={"Day": PALETTE["day"], "Night": PALETTE["night"]},
            )
            render_chart(style_fig(fig_sla, "Weekly On-Time Delivery %", unified_hover=True), width="stretch")

    # 8. Free-Delivery Experiment
    with tabs[7]:
        st.subheader("Free-Delivery Experiment (42,000 Assigned Users)")
        bal = exp_summary["balance"]
        eff = exp_summary["effects"]
        nov = exp_summary["novelty_decay"]

        st.markdown(
            f"<div class='insight-box'><strong>Experiment Verdict:</strong> Free night delivery lifted overall "
            f"night orders/user by <strong>+{eff['night_orders_per_user']['rel_lift_pct']:.2f}%</strong>, "
            f"but the effect decayed at <strong>{nov['lift_pct_slope_per_week']:.2f} pp/week</strong> from "
            f"<strong>+{nov['week9_lift_pct']:.1f}%</strong> (Week 9) to <strong>{nov['week16_lift_pct']:.2f}%</strong> "
            f"(Week 16, p = 0.994), while worsening Night CM by <strong>₹{eff['night_cm_per_order']['diff']:.2f}/order</strong>.</div>",
            unsafe_allow_html=True,
        )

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
                line=dict(color=PALETTE["night"], width=3),
                marker=dict(size=8),
            )
        )
        fig_nov.add_hline(y=0, line_dash="dash", line_color="#64748B")
        fig_nov.update_layout(xaxis_title="Week Number (Launch = Week 9)", yaxis_title="Lift vs Control (%)")
        render_chart(
            style_fig(fig_nov, "Weekly Free-Delivery Lift in Night Orders per Assigned User (%) — Novelty Decay", unified_hover=True),
            width="stretch",
        )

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
