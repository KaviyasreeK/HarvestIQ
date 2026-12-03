from __future__ import annotations

from math import isfinite
from typing import Dict, Optional

from .crop_aliases import normalize_crop_key
from .source_db import lookup_cost_row


COST_COMPONENTS = (
    "seed_cost",
    "fertilizer_cost",
    "pesticide_cost",
    "labour_cost",
    "irrigation_cost",
    "harvest_cost",
    "transport_cost",
    "other_cost",
)

COST_COMPONENT_ALIASES = {
    "seed": "seed_cost",
    "seeds": "seed_cost",
    "seed_cost": "seed_cost",
    "fertilizer": "fertilizer_cost",
    "fertiliser": "fertilizer_cost",
    "fertilizer_cost": "fertilizer_cost",
    "fertiliser_cost": "fertilizer_cost",
    "pesticide": "pesticide_cost",
    "pesticides": "pesticide_cost",
    "pesticide_cost": "pesticide_cost",
    "labour": "labour_cost",
    "labor": "labour_cost",
    "labour_cost": "labour_cost",
    "labor_cost": "labour_cost",
    "irrigation": "irrigation_cost",
    "irrigation_cost": "irrigation_cost",
    "harvest": "harvest_cost",
    "harvesting": "harvest_cost",
    "harvest_cost": "harvest_cost",
    "transport": "transport_cost",
    "transportation": "transport_cost",
    "transport_cost": "transport_cost",
    "other": "other_cost",
    "misc": "other_cost",
    "miscellaneous": "other_cost",
    "other_cost": "other_cost",
}


def get_baseline_cost(crop_name: str, district: str, taluk: str, internal_tract: str, month: int) -> Dict:
    row = lookup_cost_row(crop_name, district, taluk, internal_tract, month)
    if row is None:
        return {
            "crop_key": normalize_crop_key(crop_name),
            "cost_per_acre": 0.0,
            "cost_unit": "INR_per_acre",
            "source_level": "missing",
            "confidence_score": 0.0,
            **{component: 0.0 for component in COST_COMPONENTS},
        }
    payload = {
        "crop_key": row.crop_key,
        "cost_per_acre": float(row.cost_per_acre or 0.0),
        "cost_unit": row.cost_unit or "INR_per_acre",
        "source_level": row.source_level,
        "confidence_score": float(row.confidence_score or 0.0),
        "editable_cost_flag": bool(row.editable_cost_flag),
    }
    for component in COST_COMPONENTS:
        payload[component] = float(getattr(row, component) or 0.0)
    if sum(float(payload.get(component) or 0.0) for component in COST_COMPONENTS) <= 0 and payload["cost_per_acre"] > 0:
        payload["other_cost"] = payload["cost_per_acre"]
    return payload


def apply_user_cost_overrides(baseline_cost: Dict, user_cost_overrides: Optional[Dict]) -> Dict:
    result = dict(baseline_cost)
    if sum(float(result.get(component) or 0.0) for component in COST_COMPONENTS) <= 0 and float(result.get("cost_per_acre") or 0.0) > 0:
        result["other_cost"] = float(result.get("cost_per_acre") or 0.0)
    user_override_used = False
    overridden_components = {}
    ignored_override_keys = []
    normalized_overrides = {}
    overrides = user_cost_overrides or {}
    for raw_key, raw_value in overrides.items():
        component = COST_COMPONENT_ALIASES.get(str(raw_key).strip().lower())
        if not component:
            ignored_override_keys.append(str(raw_key))
            continue
        normalized_overrides[component] = raw_value

    for component in COST_COMPONENTS:
        value = normalized_overrides.get(component)
        if value is None or value == "":
            continue
        number = float(value)
        if not isfinite(number):
            raise ValueError(f"{component} override must be a finite number")
        if number < 0:
            raise ValueError(f"{component} override must be non-negative")
        original = float(result.get(component) or 0.0)
        result[component] = number
        overridden_components[component] = {
            "baseline": round(original, 2),
            "override": round(number, 2),
        }
        user_override_used = True

    result["cost_per_acre"] = sum(float(result.get(component) or 0.0) for component in COST_COMPONENTS)
    result["user_override_used"] = user_override_used
    result["overridden_components"] = overridden_components
    result["ignored_override_keys"] = ignored_override_keys
    result["user_cost_overrides"] = {
        component: data["override"]
        for component, data in overridden_components.items()
    }
    if user_override_used:
        result["source_level"] = "user_override"
        result["confidence_score"] = max(float(result.get("confidence_score") or 0.0), 0.92)
    return result
