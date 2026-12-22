"""Persistent filter state validation and serialization for Zippto Intelligence."""

from __future__ import annotations

import json
from typing import Any

CONFIG_VERSION = 1
STORAGE_KEY = "zippto_intelligence_filters_v1"

HOUR_BAND_ORDER = [
    "00-03 (Night)",
    "04-07",
    "08-11",
    "12-15",
    "16-19",
    "20-23",
]

PERIOD_OPTIONS = (
    "Since Launch (Weeks 9–16)",
    "All 16 Weeks (Weeks 1–16)",
)


def default_filter_state(
    all_weeks: list[int],
    all_cities: list[str],
    all_groups: list[str],
) -> dict[str, Any]:
    """Return the original default filter configuration."""
    return {
        "version": CONFIG_VERSION,
        "period_mode": "Since Launch (Weeks 9–16)",
        "weeks": [w for w in all_weeks if w >= 9],
        "cities": list(all_cities),
        "hour_bands": list(HOUR_BAND_ORDER),
        "groups": list(all_groups),
    }


def _validate_list_field(
    raw_val: Any,
    valid_options: list[Any],
    default_val: list[Any],
    cast_fn: Any = None,
) -> list[Any]:
    """Validate a saved list field against available options while preserving intentional []."""
    if not isinstance(raw_val, list):
        return list(default_val)
    if len(raw_val) == 0:
        return []
    valid_set = set(valid_options)
    cleaned: list[Any] = []
    for item in raw_val:
        try:
            val = cast_fn(item) if cast_fn is not None else item
        except (TypeError, ValueError):
            continue
        if val in valid_set and val not in cleaned:
            cleaned.append(val)
    if not cleaned:
        return list(default_val)
    return cleaned


def validate_filter_state(
    raw: str | dict[str, Any] | None,
    all_weeks: list[int],
    all_cities: list[str],
    all_groups: list[str],
) -> dict[str, Any]:
    """Parse and validate saved filter state; fall back safely on invalid/outdated data."""
    defaults = default_filter_state(all_weeks, all_cities, all_groups)
    if raw is None or raw == "":
        return defaults

    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return defaults
    elif isinstance(raw, dict):
        parsed = raw
    else:
        return defaults

    if not isinstance(parsed, dict) or parsed.get("version") != CONFIG_VERSION:
        return defaults

    period_mode = parsed.get("period_mode")
    if period_mode not in PERIOD_OPTIONS:
        period_mode = defaults["period_mode"]

    default_weeks_for_mode = (
        [w for w in all_weeks if w >= 9]
        if period_mode == "Since Launch (Weeks 9–16)"
        else list(all_weeks)
    )

    return {
        "version": CONFIG_VERSION,
        "period_mode": period_mode,
        "weeks": _validate_list_field(parsed.get("weeks"), all_weeks, default_weeks_for_mode, int),
        "cities": _validate_list_field(parsed.get("cities"), all_cities, defaults["cities"], str),
        "hour_bands": _validate_list_field(
            parsed.get("hour_bands"), HOUR_BAND_ORDER, defaults["hour_bands"], str
        ),
        "groups": _validate_list_field(parsed.get("groups"), all_groups, defaults["groups"], str),
    }


def serialize_filter_state(
    period_mode: str,
    weeks: list[int],
    cities: list[str],
    hour_bands: list[str],
    groups: list[str],
) -> str:
    """Serialize filter selections to deterministic JSON (no customer/dataset records)."""
    payload = {
        "version": CONFIG_VERSION,
        "period_mode": period_mode,
        "weeks": [int(w) for w in weeks],
        "cities": list(cities),
        "hour_bands": list(hour_bands),
        "groups": list(groups),
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)
