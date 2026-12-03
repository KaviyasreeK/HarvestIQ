"""
Final database suitability verification layer.

After ML prediction, agronomic scoring, and profit calculation, every crop
that is about to enter the final recommendations list is checked against the
source database to confirm local support.
"""
from __future__ import annotations

import logging
from typing import Dict, List, Optional

from .crop_aliases import normalize_crop_key
from .crop_rules_service import (
    load_rules_frame,
    normalize_crop_name,
    normalize_soil_type,
    parse_sowing_months,
)
from .source_db import (
    NEARBY_DISTRICTS,
    _norm,
    lookup_cost_row,
    lookup_fallback_price_row,
    lookup_yield_row,
)

logger = logging.getLogger(__name__)

# ─── Verification level metadata ─────────────────────────────────────────────

_LEVEL_META = {
    "exact_tract":    {"rule_match_score": 1.00, "confidence_bonus": +0.15, "confidence_penalty": 0.00},
    "taluk":          {"rule_match_score": 0.85, "confidence_bonus": +0.10, "confidence_penalty": 0.00},
    "district":       {"rule_match_score": 0.65, "confidence_bonus": +0.06, "confidence_penalty": 0.00},
    "nearby_region":  {"rule_match_score": 0.55, "confidence_bonus": +0.02, "confidence_penalty": 0.00},
    "state_only":     {"rule_match_score": 0.40, "confidence_bonus": 0.00,  "confidence_penalty": 0.06},
    "not_supported":  {"rule_match_score": 0.15, "confidence_bonus": 0.00,  "confidence_penalty": 0.15},
}


def _nearby_district_list(district: str) -> List[str]:
    return NEARBY_DISTRICTS.get(_norm(district), [])


def _check_crop_rules(
    crop: str,
    district: str,
    taluk: str,
    internal_tract: str,
    soil_type: str,
    month: int,
) -> tuple[str, bool, List[str]]:
    """
    Check crop_rules table for local suitability.
    Returns (verification_level, soil_ok, warnings_list).
    """
    frame = load_rules_frame()
    crop_key = normalize_crop_name(crop)
    rows = frame[frame["normalized_crop"] == crop_key]

    district_key = _norm(district)
    taluk_key    = _norm(taluk)
    tract_key    = _norm(internal_tract)
    norm_soil    = normalize_soil_type(soil_type)
    warnings: List[str] = []

    def _month_ok(subset) -> bool:
        for months_set in subset["sowing_months"]:
            if month in months_set:
                return True
        return False

    def _soil_ok(subset) -> bool:
        return norm_soil in set(subset["normalized_soil"])

    if rows.empty:
        # Check nearby districts as fallback
        nearby = _nearby_district_list(district)
        for nbr in nearby:
            nearby_rows = frame[
                (frame["normalized_crop"] == crop_key) &
                (frame["district_key"] == _norm(nbr))
            ]
            if not nearby_rows.empty:
                warnings.append(f"No local crop rule for {district}; nearest support found in {nbr.title()}.")
                return "nearby_region", _soil_ok(nearby_rows), warnings
        warnings.append("Final database check found no local crop rule support for this crop.")
        return "not_supported", False, warnings

    # ── Exact tract match ────────────────────────────────────────────────────
    exact = rows[
        (rows["district_key"] == district_key) &
        (rows["taluk_key"]    == taluk_key) &
        (rows["tract_key"]    == tract_key)
    ]
    if not exact.empty and _month_ok(exact):
        return "exact_tract", _soil_ok(exact), warnings

    # ── Taluk match ──────────────────────────────────────────────────────────
    taluk_rows = rows[
        (rows["district_key"] == district_key) &
        (rows["taluk_key"]    == taluk_key)
    ]
    if not taluk_rows.empty and _month_ok(taluk_rows):
        return "taluk", _soil_ok(taluk_rows), warnings

    # ── District match ───────────────────────────────────────────────────────
    district_rows = rows[rows["district_key"] == district_key]
    if not district_rows.empty and _month_ok(district_rows):
        return "district", _soil_ok(district_rows), warnings

    # ── State-level / generic match ──────────────────────────────────────────
    if _month_ok(rows):
        return "state_only", _soil_ok(rows), warnings

    # Crop exists in DB but this month is not a sowing month — check if district at least supports crop
    if not district_rows.empty:
        warnings.append("Crop is locally known but sowing month is not ideal for this district.")
        return "state_only", _soil_ok(district_rows), warnings

    # ── Nearby district fallback ─────────────────────────────────────────────
    nearby = _nearby_district_list(district)
    for nbr in nearby:
        nearby_rows = frame[
            (frame["normalized_crop"] == crop_key) &
            (frame["district_key"] == _norm(nbr))
        ]
        if not nearby_rows.empty and _month_ok(nearby_rows):
            warnings.append(f"Crop is supported in nearby region ({nbr.title()}), not exact tract.")
            return "nearby_region", _soil_ok(nearby_rows), warnings

    # State-only fallback (crop exists somewhere in DB but no geographic match)
    warnings.append("Crop exists in the database but has no local district/region support record.")
    return "state_only", False, warnings


def _check_yield_data(crop: str, district: str, taluk: str, internal_tract: str, month: int) -> bool:
    try:
        row = lookup_yield_row(crop, district, taluk, internal_tract, month)
        if row is None:
            return False
        src = _norm(str(row.source_level or ""))
        # Reject only if completely missing; state/default fallbacks still count
        return src not in {"missing", ""}
    except Exception as exc:
        logger.debug("yield_check_error crop=%s error=%s", crop, exc)
        return False


def _check_cost_data(crop: str, district: str, taluk: str, internal_tract: str, month: int) -> bool:
    try:
        row = lookup_cost_row(crop, district, taluk, internal_tract, month)
        if row is None:
            return False
        src = _norm(str(row.source_level or ""))
        return src not in {"missing", ""}
    except Exception as exc:
        logger.debug("cost_check_error crop=%s error=%s", crop, exc)
        return False


def _check_price_data(crop: str, district: str, taluk: str, internal_tract: str, month: int) -> bool:
    try:
        row = lookup_fallback_price_row(crop, district, taluk, internal_tract, month)
        return row is not None
    except Exception as exc:
        logger.debug("price_check_error crop=%s error=%s", crop, exc)
        return False


# ─── Public API ──────────────────────────────────────────────────────────────

def verify_recommended_crop_against_database(
    crop_name: str,
    district: str,
    taluk: str,
    internal_tract: str,
    soil_type: str,
    month: int,
    nearby_radius: bool = True,
) -> Dict:
    """
    Final safety and confidence verification layer.

    Checks crop_rules, crop_yield_baselines, crop_cost_baselines, and
    crop_market_price_fallbacks to confirm the crop is actually suitable for the
    detected location before it enters the final top-3.

    Returns a dict with:
      verified, verification_level, rule_match_score,
      yield_data_available, cost_data_available, price_data_available,
      confidence_bonus, confidence_penalty, warnings
    """
    crop = normalize_crop_name(crop_name)
    warnings: List[str] = []

    # ── 1. Crop rules check (primary) ────────────────────────────────────────
    verification_level, soil_ok, rule_warnings = _check_crop_rules(
        crop, district, taluk, internal_tract, soil_type, month
    )
    warnings.extend(rule_warnings)

    # ── 2. Supporting data availability checks ───────────────────────────────
    yield_ok = _check_yield_data(crop, district, taluk, internal_tract, month)
    cost_ok  = _check_cost_data(crop, district, taluk, internal_tract, month)
    price_ok = _check_price_data(crop, district, taluk, internal_tract, month)

    # ── 3. Build result from level metadata ──────────────────────────────────
    meta = _LEVEL_META[verification_level]
    rule_match_score   = meta["rule_match_score"]
    confidence_bonus   = meta["confidence_bonus"]
    confidence_penalty = meta["confidence_penalty"]

    verified = verification_level in {"exact_tract", "taluk", "district", "nearby_region"}

    # ── 4. Adjust penalty if supporting data is absent ───────────────────────
    if not yield_ok:
        confidence_penalty += 0.03
        warnings.append("Yield baseline not found for this location; profit estimate uses state-level data.")
    if not cost_ok:
        confidence_penalty += 0.02
        warnings.append("Cost baseline not found for this location; cost estimate uses state-level data.")
    if not price_ok:
        confidence_penalty += 0.02
        warnings.append("No local market price fallback found; profit uses generic price baseline.")

    # ── 5. Soil mismatch note ─────────────────────────────────────────────────
    if verified and not soil_ok:
        confidence_penalty += 0.02
        warnings.append("Crop is locally supported but the detected soil type is not in the database rules for this location.")

    logger.debug(
        "db_verification crop=%s district=%s taluk=%s tract=%s level=%s "
        "rule_score=%.2f bonus=%.2f penalty=%.2f yield=%s cost=%s price=%s",
        crop, district, taluk, internal_tract, verification_level,
        rule_match_score, confidence_bonus, confidence_penalty,
        yield_ok, cost_ok, price_ok,
    )

    return {
        "verified":             verified,
        "verification_level":   verification_level,
        "rule_match_score":     round(rule_match_score, 4),
        "yield_data_available": yield_ok,
        "cost_data_available":  cost_ok,
        "price_data_available": price_ok,
        "confidence_bonus":     round(confidence_bonus, 4),
        "confidence_penalty":   round(confidence_penalty, 4),
        "warnings":             warnings,
    }
