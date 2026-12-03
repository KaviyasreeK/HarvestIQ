from __future__ import annotations

from typing import Dict

from .crop_aliases import normalize_crop_key
from .source_db import lookup_yield_row


WATER_INTENSIVE_CROPS = {"rice", "banana", "sugarcane"}


def get_baseline_yield(crop_name: str, district: str, taluk: str, internal_tract: str, month: int) -> Dict:
    row = lookup_yield_row(crop_name, district, taluk, internal_tract, month)
    if row is None:
        return {
            "crop_key": normalize_crop_key(crop_name),
            "baseline_yield_qtl_per_acre": 0.0,
            "yield_min_qtl": 0.0,
            "yield_max_qtl": 0.0,
            "source_level": "missing",
            "confidence_score": 0.0,
            "crop_duration_days": None,
            "irrigation_type": None,
            "rainfall_dependency": None,
        }
    return {
        "crop_key": row.crop_key,
        "baseline_yield_qtl_per_acre": float(row.yield_per_acre_qtl or 0.0),
        "yield_min_qtl": float(row.yield_min_qtl or row.yield_per_acre_qtl or 0.0),
        "yield_max_qtl": float(row.yield_max_qtl or row.yield_per_acre_qtl or 0.0),
        "source_level": row.source_level,
        "confidence_score": float(row.confidence_score or 0.0),
        "crop_duration_days": row.crop_duration_days,
        "irrigation_type": row.irrigation_type,
        "rainfall_dependency": row.rainfall_dependency,
    }


def adjust_yield_by_conditions(
    baseline_yield: float,
    crop_name: str,
    effective_rainfall_mm: float,
    rainfall_score: float,
    temp_score: float,
    humidity_score: float,
    water_score: float,
    season_score: float,
) -> Dict:
    weather_factor = (
        rainfall_score * 0.35
        + temp_score * 0.20
        + humidity_score * 0.10
        + water_score * 0.20
        + season_score * 0.15
    )
    weather_factor = max(0.55, min(weather_factor, 1.15))

    crop_key = normalize_crop_key(crop_name)
    adjustment_notes = []

    if crop_key in WATER_INTENSIVE_CROPS and water_score < 0.5:
        if effective_rainfall_mm < 60:
            weather_factor *= 0.75
            adjustment_notes.append("Reduced yield for severe water stress in a water-intensive crop.")
        elif effective_rainfall_mm < 100:
            weather_factor *= 0.84
            adjustment_notes.append("Reduced yield for low effective rainfall in a water-intensive crop.")
        elif effective_rainfall_mm < 140:
            weather_factor *= 0.90
            adjustment_notes.append("Reduced yield slightly for moderate rainfall pressure in a water-intensive crop.")

    if crop_key in WATER_INTENSIVE_CROPS and water_score >= 0.9 and rainfall_score >= 0.75:
        weather_factor = min(max(weather_factor, 1.02), 1.10 if crop_key == "rice" else 1.15)
        adjustment_notes.append("Strong irrigation and climate support kept yield near or above baseline.")

    adjusted_yield = baseline_yield * weather_factor
    return {
        "adjusted_yield_qtl_per_acre": adjusted_yield,
        "yield_adjustment_factor": weather_factor,
        "adjustment_notes": adjustment_notes,
    }
