from __future__ import annotations

from functools import lru_cache
import logging
from math import log1p
import os
from pathlib import Path
import pickle
import time
from typing import Dict, List, Optional, Tuple

import joblib
import pandas as pd

from .crop_aliases import canonical_crop_name
from .database import SessionLocal
from .crop_rules_service import (
    best_duration_category,
    canonical_water_category,
    evaluate_local_rule_score,
    evaluate_season_score,
    evaluate_soil_score,
    load_rules_frame,
    month_label,
    month_to_int,
    normalize_crop_name,
)
from .models import PredictionRecord
from .location_service import find_nearest_location
from .performance import current_request_id, request_elapsed_seconds, timed_step
from .profit_service import calculate_crop_profit, log_profit_calculation
from .db_verification import verify_recommended_crop_against_database
from .train_model import ENCODER_PATH, FEATURE_COLUMNS_PATH, MODEL_PATH, PROFILE_RANGES_PATH, load_artifact_metadata
from .weather_service import get_weather


BASE_DIR = Path(__file__).resolve().parent
logger = logging.getLogger(__name__)

NPK_SPREADS = {"n": 18.0, "p": 8.0, "k": 14.0}
MIN_RECOMMENDATION_CONFIDENCE = 0.45
STRICT_MIN_FINAL_SCORE = 0.25
PROFIT_GOVERNANCE_VIABILITY_THRESHOLD = 0.35
BASE_CONFIDENCE_WEIGHTS = {
    "local_rule": 0.22,
    "climate_soil": 0.28,
    "season": 0.14,
    "water": 0.28,
    "ml": 0.08,
}
ML_CANDIDATE_LIMIT = 12
MAX_PROFIT_CANDIDATES = 10
IRRIGATION_PRIORITY_CROPS = ("rice", "banana", "sugarcane", "coconut")
TIRUNELVELI_RIVER_IRRIGATED_CROPS = ("rice", "banana", "coconut")
TIRUNELVELI_RIVER_DRYLAND_DAMPEN_CROPS = {"sorghum", "groundnut", "pearl_millet", "black_gram", "finger_millet"}
WETLAND_TRACT_TERMS = ("wetland", "lowland", "canal", "river", "delta")
HIGH_WATER_INTENSIVE_CROPS = {"coconut", "rice", "sugarcane", "banana"}
HIGH_PROFIT_RISK_CROPS = {"moringa", "chilli", "brinjal", "watermelon"}
IRRIGATED_DELTA_DISTRICTS = {"thanjavur", "tiruvarur", "nagapattinam", "mayiladuthurai"}
IRRIGATED_DELTA_CROPS = {"rice", "sugarcane", "banana", "coconut"}
DRYLAND_PRIORITY_CROPS = {"groundnut", "sorghum", "cotton", "maize", "black_gram", "finger_millet", "pearl_millet"}
DELTA_DRYLAND_DAMPEN_CROPS = {"sorghum", "pearl_millet", "black_gram", "groundnut"}
DELTA_ML_ONLY_DAMPEN_CROPS = {"sorghum", "watermelon", "moringa"}
IRRIGATED_CONTEXT_CROPS = {"rice", "banana", "coconut", "sugarcane", "turmeric", "cotton", "groundnut"}
IRRIGATED_CONTEXT_ML_ONLY_DRY_CROPS = {"sorghum", "pearl_millet", "black_gram", "maize"}
IRRIGATED_CONTEXT_SOURCE_TERMS = ("river", "canal", "tank")
IRRIGATED_CONTEXT_TRACT_TERMS = ("garden", "well irrigated", "coastal", "delta", "wetland", "lowland", "canal", "river", "tank")
HILL_DISTRICT_TERMS = {"the nilgiris", "nilgiris"}
HILL_CONTEXT_TRACT_TERMS = ("hilly", "high altitude", "hill", "dense forest")
HILL_TOP_CROPS = {"tea", "coffee"}
HILL_VEGETABLE_CROPS = {"potato", "cabbage", "carrot", "beans", "peas"}
HUMID_COASTAL_DISTRICTS = {"kanyakumari", "nagapattinam", "cuddalore"}
HUMID_COASTAL_CROPS = {"coconut", "banana", "rice", "tapioca"}
CUDDALORE_COASTAL_TANK_CROPS = {"rice", "sugarcane", "banana"}
DRYLAND_TOLERANT_CROPS = {"groundnut", "sorghum", "black_gram", "green_gram", "red_gram", "finger_millet", "pearl_millet", "maize"}
LOW_IRRIGATION_DEPENDENCY_CROPS = {"sorghum", "pearl_millet", "sesame", "black_gram", "groundnut"}
BOREWELL_RESPONSIVE_CROPS = {"groundnut", "cotton", "maize", "sorghum", "black_gram", "finger_millet", "pearl_millet"}
PULSE_CROPS = {"black_gram", "green_gram", "red_gram"}
CEREAL_MILLET_CROPS = {"sorghum", "maize", "finger_millet", "pearl_millet", "rice"}
OILSEED_CROPS = {"groundnut", "sesame", "coconut"}
DRYLAND_FOCUS_DISTRICTS = {"coimbatore", "erode", "dindigul"}
HISTORICAL_DRYLAND_BONUS_DISTRICTS = {"coimbatore", "erode", "dindigul", "salem", "karur"}
LOCAL_RULE_ORIGIN_RANK_BONUSES = {
    "exact": 0.08,
    "district_taluk": 0.06,
    "district": 0.035,
}
RAINFALL_HARD_PENALTY = 0.45
HIGH_WATER_TOP3_THRESHOLD_MM = 650.0
SUSTAINABILITY_MULTIPLIER = 1.15
SEVERE_WATER_STRESS_RATIO = 0.35
MODERATE_WATER_STRESS_RATIO = 0.55
LOW_VIABILITY_THRESHOLD = 0.38
AGRONOMIC_VIABILITY_FLOOR = 0.20
SEVERE_RAINFALL_MISMATCH_SCORE = 0.12
DURATION_LONG = {"annual", "long", "perennial"}
DURATION_SHORT = {"short"}
WATER_SCORE_TABLE = {
    ("High", "Low"): 1.0,
    ("High", "Medium"): 1.0,
    ("High", "High"): 1.0,
    ("Medium", "Low"): 1.0,
    ("Medium", "Medium"): 1.0,
    ("Medium", "High"): 0.5,
    ("Low", "Low"): 1.0,
    ("Low", "Medium"): 0.4,
    ("Low", "High"): 0.1,
}

PROFIT_FALLBACKS = {
    "Rice": {"price": 24, "yield": 24, "cost": 36000},
    "Banana": {"price": 18, "yield": 95, "cost": 90000},
    "Sugarcane": {"price": 3.2, "yield": 380, "cost": 70000},
    "Groundnut": {"price": 68, "yield": 10, "cost": 28000},
    "Finger Millet": {"price": 34, "yield": 12, "cost": 22000},
    "Pearl Millet": {"price": 28, "yield": 11, "cost": 21000},
    "Sorghum": {"price": 30, "yield": 13, "cost": 22000},
    "Cotton": {"price": 72, "yield": 8, "cost": 34000},
    "Black Gram": {"price": 86, "yield": 5.5, "cost": 18000},
    "Green Gram": {"price": 84, "yield": 5.2, "cost": 18000},
    "Red Gram": {"price": 92, "yield": 6.2, "cost": 20000},
    "Maize": {"price": 22, "yield": 22, "cost": 26000},
    "Chilli": {"price": 70, "yield": 14, "cost": 52000},
    "Onion": {"price": 24, "yield": 70, "cost": 44000},
    "Tomato": {"price": 18, "yield": 85, "cost": 48000},
    "Bhendi": {"price": 26, "yield": 48, "cost": 38000},
    "Brinjal": {"price": 22, "yield": 52, "cost": 40000},
    "Turmeric": {"price": 48, "yield": 28, "cost": 62000},
    "Coconut": {"price": 16, "yield": 110, "cost": 30000},
    "Cashew": {"price": 110, "yield": 4, "cost": 22000},
    "Jasmine": {"price": 150, "yield": 3.4, "cost": 65000},
}


@lru_cache(maxsize=1)
def load_artifacts():
    with FEATURE_COLUMNS_PATH.open("rb") as handle:
        feature_columns = pickle.load(handle)
    with PROFILE_RANGES_PATH.open("rb") as handle:
        profiles = pickle.load(handle)
    return {
        "model": joblib.load(MODEL_PATH),
        "label_encoder": joblib.load(ENCODER_PATH),
        "feature_columns": feature_columns,
        "profiles": profiles,
    }


def clear_artifact_cache():
    load_artifacts.cache_clear()


def range_fit(value: float, low: float, high: float, spread: float) -> float:
    if low <= value <= high:
        return 1.0
    delta = low - value if value < low else value - high
    return float(pow(2.718281828, -delta / max(spread, 1.0)))


def npk_score(profile: dict, n: float, p: float, k: float) -> float:
    return (
        range_fit(n, profile["n_min"], profile["n_max"], NPK_SPREADS["n"]) * 0.34
        + range_fit(p, profile["p_min"], profile["p_max"], NPK_SPREADS["p"]) * 0.33
        + range_fit(k, profile["k_min"], profile["k_max"], NPK_SPREADS["k"]) * 0.33
    )


def hard_climate_filter(profile: dict, temperature: float, rainfall: float, ph: float, soil_score: float) -> Tuple[float, List[str]]:
    failures: List[str] = []
    if temperature < profile["temperature_min"] - 5 or temperature > profile["temperature_max"] + 5:
        failures.append("temperature")

    rain_low = profile["rainfall_min"]
    rain_high = profile["rainfall_max"]
    severe_rain_low = rain_low * 0.60 if rain_low >= 140 else rain_low * 0.65 if rain_low >= 100 else max(rain_low * 0.45, rain_low - 55)
    if rainfall < severe_rain_low or rainfall > rain_high + 80:
        failures.append("rainfall")

    if ph < profile["ph_min"] - 1.0 or ph > profile["ph_max"] + 1.0:
        failures.append("ph")

    if soil_score <= 0.2:
        failures.append("soil")

    if {"temperature", "rainfall"} <= set(failures):
        return 0.0, failures
    if len(failures) >= 3:
        return 0.40, failures
    if len(failures) == 2:
        return 0.60, failures
    if len(failures) == 1:
        return 0.80, failures
    return 1.0, failures


def rainfall_gap(profile: dict, effective_rainfall: float, adjusted_irrigation_bonus_mm: float = 0.0) -> Optional[str]:
    rain_low = profile["rainfall_min"]
    rain_high = profile["rainfall_max"]
    severe_rain_low = rain_low * 0.60 if rain_low >= 140 else rain_low * 0.65 if rain_low >= 100 else max(rain_low * 0.45, rain_low - 55)
    if adjusted_irrigation_bonus_mm >= 80 and effective_rainfall >= severe_rain_low:
        return None
    if effective_rainfall < severe_rain_low:
        return "far_below"
    if effective_rainfall > rain_high + 80:
        return "far_above"
    return None


def water_score(area_status: str, crop_status: str) -> float:
    return WATER_SCORE_TABLE[(canonical_water_category(area_status), canonical_water_category(crop_status))]


def confidence_band(value: float) -> str:
    if value >= 0.75:
        return "Excellent"
    if value >= 0.60:
        return "Good"
    if value >= 0.45:
        return "Moderate"
    if value >= 0.30:
        return "Standard"
    return "Standard"


def explicit_irrigation_surplus(field_profile: dict, weather: dict) -> bool:
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    return (
        canonical_water_category(field_profile.get("water_availability_status")) == "High"
        and weather.get("adjusted_irrigation_bonus_mm", 0.0) >= 100.0
        and any(token in source_text for token in ("canal", "river", "delta"))
    )


def water_hard_block_exempt(field_profile: dict, weather: dict) -> bool:
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    high_status = canonical_water_category(field_profile.get("water_availability_status")) == "High"
    return (
        any(token in source_text for token in ("canal", "river", "delta"))
        or explicit_irrigation_surplus(field_profile, weather)
        or (high_status and float(weather.get("adjusted_irrigation_bonus_mm") or 0.0) >= 100.0)
    )


def high_assurance_irrigation(field_profile: dict, weather: dict) -> bool:
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    irrigation_source = str(weather.get("irrigation_source") or "").strip().lower()
    irrigation_confidence = float(weather.get("irrigation_source_confidence") or 0.0)
    return (
        water_status == "High"
        and irrigation_confidence >= 0.90
        and (
            any(token in source_text for token in ("canal", "river", "delta"))
            or irrigation_source == "canal_river_delta"
        )
    )


def effective_water_availability_score(
    rainfall_score: float,
    water_match_score_value: float,
    field_profile: dict,
    weather: dict,
) -> float:
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    status_score = {"High": 1.0, "Medium": 0.65, "Low": 0.30}.get(water_status, 0.45)
    irrigation_confidence = float(weather.get("irrigation_source_confidence") or 0.0)
    irrigation_bonus = 1.0 if high_assurance_irrigation(field_profile, weather) else irrigation_confidence * status_score
    score = (
        0.35 * max(0.0, min(rainfall_score, 1.0))
        + 0.30 * irrigation_bonus
        + 0.20 * status_score
        + 0.15 * max(0.0, min(water_match_score_value, 1.0))
    )
    return max(0.0, min(score, 1.0))


def is_irrigated_delta_context(field_profile: dict, weather: dict) -> bool:
    district_text = str(field_profile.get("district") or "").strip().lower()
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    irrigation_source = str(weather.get("irrigation_source") or "").strip().lower()
    has_delta_irrigation = (
        any(token in source_text for token in ("canal", "river", "tank", "delta"))
        or irrigation_source == "canal_river_delta"
    )
    return (
        district_text in IRRIGATED_DELTA_DISTRICTS
        and water_status in {"Medium", "High"}
        and has_delta_irrigation
    )


def is_humid_coastal_irrigated_context(field_profile: dict, weather: dict) -> bool:
    district_text = str(field_profile.get("district") or "").strip().lower()
    return (
        district_text in HUMID_COASTAL_DISTRICTS
        and float(weather.get("humidity") or 0.0) > 65.0
        and high_assurance_irrigation(field_profile, weather)
        and str(weather.get("monsoon_phase") or "") == "northeast_monsoon"
    )


def is_tirunelveli_river_irrigated_context(field_profile: dict, weather: dict) -> bool:
    district_text = str(field_profile.get("district") or "").strip().lower()
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    irrigation_source = str(weather.get("irrigation_source") or "").strip().lower()
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    has_river_or_canal = (
        any(token in source_text for token in ("river", "canal"))
        or irrigation_source == "canal_river_delta"
    )
    return district_text == "tirunelveli" and water_status in {"Medium", "High"} and has_river_or_canal


def _has_river_canal_tank_source(field_profile: dict, weather: dict) -> bool:
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    irrigation_source = str(weather.get("irrigation_source") or "").strip().lower()
    return (
        any(token in source_text for token in IRRIGATED_CONTEXT_SOURCE_TERMS)
        or irrigation_source == "canal_river_delta"
    )


def _has_irrigated_tract_context(field_profile: dict) -> bool:
    tract_text = " ".join(
        str(field_profile.get(key) or "").strip().lower()
        for key in ("district", "taluk", "internal_tract")
    )
    return any(token in tract_text for token in IRRIGATED_CONTEXT_TRACT_TERMS)


def _is_irrigated_balancing_context(field_profile: dict, weather: dict) -> bool:
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    return (
        water_status in {"Medium", "High"}
        and _has_river_canal_tank_source(field_profile, weather)
        and _has_irrigated_tract_context(field_profile)
    )


def _is_hill_context(field_profile: dict) -> bool:
    district_text = str(field_profile.get("district") or "").strip().lower()
    tract_text = " ".join(
        str(field_profile.get(key) or "").strip().lower()
        for key in ("district", "taluk", "internal_tract")
    )
    return district_text in HILL_DISTRICT_TERMS or any(token in tract_text for token in HILL_CONTEXT_TRACT_TERMS)


def _is_northeast_monsoon_month(month: int) -> bool:
    return month in {10, 11, 12}


def _is_tirunelveli_garden_river_monsoon_context(field_profile: dict, weather: dict, month: int) -> bool:
    tract_text = str(field_profile.get("internal_tract") or "").strip().lower()
    return (
        is_tirunelveli_river_irrigated_context(field_profile, weather)
        and _is_northeast_monsoon_month(month)
        and ("garden" in tract_text or "well irrigated" in tract_text)
    )


def _is_cuddalore_coastal_tank_monsoon_context(field_profile: dict, month: int) -> bool:
    district_text = str(field_profile.get("district") or "").strip().lower()
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    tract_text = str(field_profile.get("internal_tract") or "").strip().lower()
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    return (
        district_text == "cuddalore"
        and water_status in {"Medium", "High"}
        and _is_northeast_monsoon_month(month)
        and ("tank" in source_text or "coastal" in tract_text)
    )


def crop_water_stress_ratio(effective_rainfall_mm: float, required_water_mm: float) -> float:
    if required_water_mm <= 0:
        return 1.0
    return max(0.0, float(effective_rainfall_mm) / float(required_water_mm))


def water_sustainability_score(
    crop: str,
    profile: dict,
    effective_rainfall_mm: float,
    water_match_score_value: float,
    irrigation_surplus: bool,
) -> Tuple[float, float]:
    required_water_mm = max(float(profile.get("avg_water_needed") or 0.0), 1.0)
    stress_ratio = crop_water_stress_ratio(effective_rainfall_mm, required_water_mm)
    if irrigation_surplus and crop in HIGH_WATER_INTENSIVE_CROPS:
        normalized_ratio = min(stress_ratio / 0.80, 1.0)
    else:
        normalized_ratio = min(stress_ratio / 0.95, 1.0)
    score = (normalized_ratio * 0.75) + (water_match_score_value * 0.25)
    return max(0.0, min(score, 1.0)), stress_ratio


def local_realism_adjustment(
    crop: str,
    field_profile: dict,
    weather: dict,
    soil_score: float,
) -> Tuple[float, List[str]]:
    district_text = str(field_profile.get("district") or "").strip().lower()
    soil_text = str(field_profile.get("soil_type") or "").strip().lower()
    low_rainfall = float(weather.get("effective_rainfall_mm") or 0.0) <= 140.0
    non_surplus_irrigation = not explicit_irrigation_surplus(field_profile, weather)
    loamy_dryland_soil = any(token in soil_text for token in ("loamy", "red", "black cotton"))
    notes: List[str] = []

    if district_text == "coimbatore" and low_rainfall and non_surplus_irrigation and loamy_dryland_soil:
        if crop in DRYLAND_PRIORITY_CROPS and soil_score >= 0.35:
            notes.append("Local dryland pattern support is strong for this district and rainfall context.")
            return 1.12, notes
        if crop in HIGH_WATER_INTENSIVE_CROPS:
            notes.append("Local dryland realism suppresses long-duration water-intensive crops in this district context.")
            return 0.78, notes
    return 1.0, notes


def irrigation_compensation_factor(crop: str, field_profile: dict) -> Tuple[float, float, List[str]]:
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    notes: List[str] = []
    if "borewell" in source_text and water_status == "High" and crop in BOREWELL_RESPONSIVE_CROPS:
        notes.append("Reliable borewell access partially offsets rainfall stress for this crop.")
        return 0.16, 0.08, notes
    return 0.0, 0.0, notes


def rainfall_penalty_multiplier(
    crop: str,
    rainfall_score: float,
    rainfall_failure: bool,
    rainfall_status: Optional[str],
) -> float:
    if crop in HIGH_WATER_INTENSIVE_CROPS:
        base = max(0.22, 0.15 + (0.85 * rainfall_score))
        if rainfall_failure or rainfall_status == "far_below":
            return min(base, 0.42)
        return base
    if crop in DRYLAND_TOLERANT_CROPS:
        base = max(0.65, 0.60 + (0.40 * rainfall_score))
        if rainfall_failure or rainfall_status == "far_below":
            return max(base, 0.70)
        return base
    base = max(0.35, rainfall_score)
    if rainfall_failure or rainfall_status == "far_below":
        return max(base, 0.45)
    return base


def calibrate_confidence(raw_confidence: float) -> float:
    value = max(0.0, min(raw_confidence, 1.0))
    if value >= 0.75:
        return min(0.90, 0.72 + ((value - 0.75) * 0.72))
    if value >= 0.55:
        return min(0.72, 0.56 + ((value - 0.55) * 0.80))
    if value >= 0.35:
        return min(0.56, 0.40 + ((value - 0.35) * 0.80))
    if value >= 0.20:
        return min(0.40, 0.22 + ((value - 0.20) * 1.20))
    return value * 0.90


def recommendation_category(
    confidence: float,
    agronomic_viability: float,
    total_profit: float,
    rainfall_failure: bool,
    unsustainable_high_water: bool,
    top3_blocked: bool,
) -> str:
    if top3_blocked or agronomic_viability < AGRONOMIC_VIABILITY_FLOOR or unsustainable_high_water:
        return "High Risk"
    if total_profit < 0 or confidence < 0.40 or rainfall_failure:
        return "Use with caution"
    if confidence >= MIN_RECOMMENDATION_CONFIDENCE and agronomic_viability >= 0.35:
        return "Recommended"
    return "Moderate Risk"


def _risk_level(item: dict) -> str:
    details = item.get("reason_details", {})
    if item.get("recommendation_category") in {"Avoid Currently", "High Risk"}:
        return "High"
    if (
        item.get("financial_risk_level") == "High Financial Risk"
        or details.get("severe_rainfall_mismatch")
        or details.get("severe_water_hard_block")
        or item.get("season_score", 1.0) < 0.40
    ):
        return "High"
    if item.get("agronomic_confidence", 0.0) < 0.60 or details.get("water_stress_ratio", 1.0) < 0.55:
        return "Medium"
    return "Low"


def _recommendation_strength(confidence: float, final_score: float, local_rule_score: float = 0.0) -> str:
    if confidence >= 0.60:
        return "Good"
    if confidence >= 0.45:
        return "Moderate"
    if confidence >= 0.30:
        return "Standard"
    return "Standard"


def _dependency_label(score: float, stress_ratio: float) -> str:
    if stress_ratio < 0.35:
        return "Very High"
    if stress_ratio < 0.55 or score < 0.45:
        return "High"
    if stress_ratio < 0.85 or score < 0.65:
        return "Medium"
    return "Low"


def _irrigation_dependency_label(crop: str, score: float, stress_ratio: float) -> str:
    if crop in HIGH_WATER_INTENSIVE_CROPS:
        return "Very High"
    if crop in LOW_IRRIGATION_DEPENDENCY_CROPS:
        return "Moderate" if stress_ratio < 0.55 or score < 0.65 else "Low"
    return _dependency_label(score, stress_ratio)


def _sowing_window(month: int, season_score_value: float) -> str:
    current = month_label(month)
    if season_score_value >= 0.70:
        return f"{current} is within the suitable sowing window."
    if season_score_value >= 0.45:
        return f"{current} is a marginal sowing window; confirm with local extension advice."
    return f"{current} is not an ideal sowing window for this crop."


def _confidence_explanation(item: dict) -> str:
    band = confidence_band(item.get("agronomic_confidence", 0.0)).lower()
    details = item.get("reason_details", {})
    issues = []
    if details.get("severe_rainfall_mismatch"):
        issues.append("rainfall mismatch")
    if details.get("water_stress_ratio", 1.0) < 0.55:
        issues.append("water stress")
    if item.get("season_score", 1.0) < 0.45:
        issues.append("season fit")
    if not issues:
        return f"{band.title()} confidence because local rules, water, weather, and soil are reasonably aligned."
    return f"{band.title()} confidence after accounting for {', '.join(issues)}."


def _farmer_explanation(item: dict, month: int) -> Tuple[Dict, Dict]:
    crop = canonical_crop_name(item["crop"])
    details = item.get("reason_details", {})
    water_risk = "High" if details.get("water_stress_ratio", 1.0) < 0.55 else "Moderate" if details.get("water_stress_ratio", 1.0) < 0.85 else "Low"
    profit_risk = item.get("financial_risk_level") or ("High Financial Risk" if _risk_level(item) == "High" else "Normal")
    weather_risk = "High" if details.get("severe_rainfall_mismatch") or "rainfall" in details.get("hard_climate_failures", []) else "Moderate" if details.get("rainfall_score", 1.0) < 0.45 else "Low"
    irrigation_method = "Use assured canal or river irrigation." if details.get("required_water_mm", 0.0) > 650 else "Prefer drip or sprinkler irrigation where possible."
    why_not = []
    if details.get("severe_water_hard_block"):
        why_not.append("High-water crops are blocked because rainfall covers less than 25% of crop water demand.")
    if details.get("severe_rainfall_mismatch"):
        why_not.append("Some crops were rejected because rainfall is far outside their safe range.")
    if item.get("season_score", 1.0) < 0.45:
        why_not.append("Crops with poor sowing-season fit were ranked lower.")
    explanation = {
        "why_this_crop": f"{crop} is shown because its agronomic fit passed the advisory filters.",
        "why_not_other_crops": why_not or ["Other crops had different water or season requirements."],
        "water_risk": water_risk,
        "profit_risk": profit_risk,
        "weather_risk": weather_risk,
        "suggested_irrigation_method": irrigation_method,
        "suggested_sowing_window": _sowing_window(month, item.get("season_score", 0.0)),
    }
    tamil_ready = {
        "why_this_crop_ta_key": "why_this_crop",
        "why_not_other_crops_ta_key": "why_not_other_crops",
        "water_risk_ta_key": "water_risk",
        "profit_risk_ta_key": "profit_risk",
        "weather_risk_ta_key": "weather_risk",
        "suggested_irrigation_method_ta_key": "suggested_irrigation_method",
        "suggested_sowing_window_ta_key": "suggested_sowing_window",
    }
    return explanation, tamil_ready


def _simple_farmer_fields(item: dict, month: int) -> Dict[str, str]:
    details = item.get("reason_details", {})
    profit = item.get("profit", {})
    warnings = item.get("warnings", [])
    water_ratio = float(details.get("water_stress_ratio") or 1.0)
    if details.get("high_assurance_irrigation"):
        water_advice = "Use assured canal or river irrigation and avoid long dry gaps."
    elif water_ratio < 0.55:
        water_advice = "Irrigation support is important; monitor soil moisture closely."
    else:
        water_advice = "Current water support is acceptable with normal irrigation planning."

    if profit.get("price_source") == "fallback_dataset":
        profit_note = "Estimated price used, live mandi unavailable."
    elif profit.get("financial_risk_level") == "High Financial Risk":
        profit_note = "Profit is possible but financial risk is high."
    else:
        profit_note = "Profit estimate is based on yield, price, and cost assumptions."
    if profit.get("warning_messages"):
        for warning in profit["warning_messages"]:
            if "uncertainty" in warning.lower() or "first-year" in warning.lower() or "negative" in warning.lower():
                profit_note = warning
                break

    if item.get("season_score", 1.0) <= 0.40:
        sowing_note = "This month is not ideal, but crop is still shown as a fallback option."
    else:
        sowing_note = _sowing_window(month, item.get("season_score", 0.0))

    main_risk = "Low risk"
    if item.get("risk_level") == "High" or item.get("recommendation_category") == "High Risk":
        main_risk = "High risk due to water, season, climate, or profit uncertainty."
    elif warnings:
        main_risk = warnings[0]

    return {
        "why_this_crop": f"{canonical_crop_name(item['crop'])} ranks well after combining model, local rules, irrigation, season, and profit signals.",
        "main_risk": main_risk,
        "water_advice": water_advice,
        "profit_note": profit_note,
        "sowing_note": sowing_note,
    }


def _warning_category(message: str) -> str:
    text = message.lower()
    if any(token in text for token in ("rainfall", "rain", "not ideal", "currently not ideal")):
        return "rainfall"
    if "temperature" in text or "heat" in text:
        return "temperature"
    if any(token in text for token in ("water", "irrigation", "canal", "river", "groundwater")):
        return "water"
    if any(token in text for token in ("profit", "financial", "price", "cost", "loss", "uncertainty")):
        return "financial"
    if any(token in text for token in ("season", "sowing", "month")):
        return "season"
    if any(token in text for token in ("use with care", "best available", "fallback", "standard", "potential")):
        return "general_risk"
    return text[:48]


def _clean_warnings(warnings: List[str], limit: int = 6) -> List[str]:
    priority = {
        "rainfall": 0,
        "temperature": 1,
        "water": 2,
        "financial": 3,
        "season": 4,
        "general_risk": 5,
    }
    best_by_category: Dict[str, Tuple[int, str]] = {}
    seen_caution_phrases = set()
    for index, raw in enumerate(warnings):
        message = str(raw or "").strip()
        if not message:
            continue
        text = message.lower()
        caution_phrase = None
        if "currently not ideal" in text:
            caution_phrase = "currently_not_ideal"
        elif "best available option" in text or "best available options" in text:
            caution_phrase = "best_available"
        elif "use with caution" in text:
            caution_phrase = "use_with_caution"
        if caution_phrase:
            if caution_phrase in seen_caution_phrases:
                continue
            seen_caution_phrases.add(caution_phrase)
        category = _warning_category(message)
        rank = priority.get(category, 10)
        existing = best_by_category.get(category)
        if existing is None or rank < existing[0]:
            best_by_category[category] = (rank, message)

    ordered = sorted(best_by_category.values(), key=lambda item: item[0])
    result = []
    seen = set()
    for _, message in ordered:
        normalized = message.lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        result.append(message)
        if len(result) >= limit:
            break
    return result


def apply_profit_governance(
    profit: dict,
    crop: str,
    agronomic_viability: float,
    rainfall_failure: bool,
    hard_climate_failures: List[str],
    severe_water_stress: bool,
) -> dict:
    governed = dict(profit)
    raw_total_profit = float(governed.get("total_profit") or 0.0)
    raw_profit_per_acre = float(governed.get("profit_per_acre") or 0.0)
    raw_total_revenue = float(governed.get("total_revenue") or 0.0)
    raw_total_cost = float(governed.get("total_cost") or 0.0)
    
    governed["raw_total_profit"] = round(raw_total_profit, 2)
    governed["raw_profit_per_acre"] = round(raw_profit_per_acre, 2)
    governed["raw_total_revenue"] = round(raw_total_revenue, 2)

    high_risk = (
        agronomic_viability < PROFIT_GOVERNANCE_VIABILITY_THRESHOLD
        or rainfall_failure
        or len(hard_climate_failures) >= 2
    )
    unrealistic_high_profit = crop in HIGH_PROFIT_RISK_CROPS and (rainfall_failure or severe_water_stress)
    
    if not high_risk and not unrealistic_high_profit:
        governed["financial_risk_level"] = "Normal"
        governed["profit_governance_multiplier"] = 1.0
        governed["risk_adjusted_total_profit"] = round(raw_total_profit, 2)
        governed["risk_adjusted_profit_per_acre"] = round(raw_profit_per_acre, 2)
        return governed

    # If it was already a loss, governance shouldn't make the loss smaller
    if raw_total_profit <= 0:
        governed["financial_risk_level"] = "High Financial Risk"
        governed["profit_status"] = "Loss"
        governed["profit_governance_multiplier"] = 1.0
        return governed

    multiplier = 0.25
    if agronomic_viability < 0.25 or severe_water_stress:
        multiplier = 0.15
    if len(hard_climate_failures) >= 2:
        multiplier = min(multiplier, 0.12)
    if unrealistic_high_profit:
        multiplier = min(multiplier, 0.10)

    # Risk-Adjusted Profit
    target_profit = round(raw_total_profit * multiplier, 2)
    
    # To keep Revenue - Cost = Profit consistent, we must adjust Revenue
    # New Revenue = Target Profit + Existing Cost
    governed["total_profit"] = target_profit
    governed["total_revenue"] = round(target_profit + raw_total_cost, 2)
    
    # Update per-acre metrics to match total scaling
    land_acres = float(governed.get("land_acres") or 1.0)
    if land_acres > 0:
        governed["profit_per_acre"] = round(target_profit / land_acres, 2)
        governed["revenue_per_acre"] = round(governed["total_revenue"] / land_acres, 2)
        
        # Also adjust Yield to reflect the lower predicted revenue
        price_per_quintal = float(governed.get("modal_price_per_quintal") or 1.0)
        if price_per_quintal > 0:
            governed["adjusted_yield_qtl_per_acre"] = round(governed["revenue_per_acre"] / price_per_quintal, 3)

    governed["risk_adjusted_total_profit"] = governed["total_profit"]
    governed["risk_adjusted_profit_per_acre"] = governed["profit_per_acre"]
    governed["worst_case_profit"] = min(float(governed.get("worst_case_profit") or 0.0), governed["total_profit"])
    governed["best_case_profit"] = round(float(governed.get("best_case_profit") or 0.0) * multiplier, 2)
    
    governed["price_confidence"] = round(float(governed.get("price_confidence") or 0.0) * 0.45, 3)
    governed["yield_confidence"] = round(float(governed.get("yield_confidence") or 0.0) * 0.50, 3)
    governed["source_confidence"] = round(float(governed.get("source_confidence") or 0.0) * 0.45, 3)
    
    governed["financial_risk_level"] = "High Financial Risk"
    governed["profit_governance_multiplier"] = multiplier
    governed["profit_status"] = "High Financial Risk" if governed["total_profit"] > 0 else "Loss"
    
    warnings = list(governed.get("warning_messages") or [])
    warnings.append("High Financial Risk: revenue was reduced because agronomic viability is standard.")
    governed["warning_messages"] = list(dict.fromkeys(warnings))
    
    explanation = dict(governed.get("explanation") or {})
    explanation["profit_governance"] = "Revenue and profit were reduced because agronomic viability, rainfall, or climate risk is unsafe."
    governed["explanation"] = explanation
    return governed



def _mandatory_trust_message(item: dict) -> Optional[str]:
    details = item.get("reason_details", {})
    if (
        details.get("severe_rainfall_mismatch")
        or float(details.get("effective_rainfall_mm") or 0.0) < 80.0
        or details.get("severe_water_hard_block")
        or item.get("season_score", 1.0) < 0.35
    ):
        return "Currently not ideal for safe cultivation. Consider short-duration dryland crops or wait for improved rainfall."
    return None


def _has_dryland_conditions(field_profile: dict, weather: dict) -> bool:
    soil_text = str(field_profile.get("soil_type") or "").strip().lower()
    return (
        float(weather.get("effective_rainfall_mm") or 0.0) < 250.0
        and any(token in soil_text for token in ("loamy", "red", "black"))
    )


def _dryland_bonus_allowed(field_profile: dict, weather: dict, effective_water_score: Optional[float] = None) -> bool:
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    tract_text = str(field_profile.get("internal_tract") or "").strip().lower()
    water_status = canonical_water_category(field_profile.get("water_availability_status"))

    if (
        _has_river_canal_tank_source(field_profile, weather)
        and water_status in {"Medium", "High"}
        and _has_irrigated_tract_context(field_profile)
    ):
        return False
    if "rainfed" in source_text:
        return True
    if "borewell" in source_text and water_status in {"Low", "Medium"}:
        return True
    if effective_water_score is not None and effective_water_score < 0.45:
        return True
    if "dryland" in tract_text or "semi-arid" in tract_text:
        return True
    return False


def _is_dryland_context(field_profile: dict, weather: dict) -> bool:
    district_text = str(field_profile.get("district") or "").strip().lower()
    return (
        district_text in DRYLAND_FOCUS_DISTRICTS
        and _has_dryland_conditions(field_profile, weather)
        and _dryland_bonus_allowed(field_profile, weather)
    )


def _expanded_dryland_candidates(field_profile: dict, weather: dict) -> List[str]:
    if not _is_dryland_context(field_profile, weather):
        return []
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    has_borewell = "borewell" in source_text
    candidates = ["groundnut", "sorghum", "maize", "black_gram", "green_gram", "finger_millet", "pearl_millet"]
    if has_borewell:
        candidates.extend(["cotton", "sesame"])
    return list(dict.fromkeys(candidates))


def _local_historical_dryland_weight(
    crop: str,
    field_profile: dict,
    local_rule_level: str,
    weather: dict,
) -> Tuple[float, List[str]]:
    district_text = str(field_profile.get("district") or "").strip().lower()
    if (
        district_text not in HISTORICAL_DRYLAND_BONUS_DISTRICTS
        or not _has_dryland_conditions(field_profile, weather)
        or not _dryland_bonus_allowed(field_profile, weather)
    ):
        return 1.0, []
    priority_map = {
        "coimbatore": {"groundnut": 1.18, "sorghum": 1.16, "cotton": 1.12, "maize": 1.12, "finger_millet": 1.10, "pearl_millet": 1.10},
        "erode": {"groundnut": 1.14, "sorghum": 1.14, "maize": 1.12, "cotton": 1.10, "finger_millet": 1.08, "pearl_millet": 1.08},
        "dindigul": {"groundnut": 1.12, "sorghum": 1.12, "maize": 1.10, "black_gram": 1.10, "finger_millet": 1.10, "pearl_millet": 1.08},
        "salem": {"groundnut": 1.09, "sorghum": 1.07, "pearl_millet": 1.07},
        "karur": {"groundnut": 1.08, "sorghum": 1.08, "pearl_millet": 1.07},
    }
    multiplier = priority_map.get(district_text, {}).get(crop, 1.0)
    if multiplier <= 1.0:
        return 1.0, []
    rule_bonus = 0.03 if local_rule_level in {"district_taluk_tract", "district_taluk", "district"} else 0.0
    notes = [f"This crop is historically common in {field_profile.get('district')} dryland systems."]
    return multiplier + rule_bonus, notes


def _local_rule_origin_rank_bonus(candidate_origin: dict) -> float:
    if candidate_origin.get("from_exact_rule"):
        return LOCAL_RULE_ORIGIN_RANK_BONUSES["exact"]
    if candidate_origin.get("from_district_taluk_rule"):
        return LOCAL_RULE_ORIGIN_RANK_BONUSES["district_taluk"]
    if candidate_origin.get("from_district_rule"):
        return LOCAL_RULE_ORIGIN_RANK_BONUSES["district"]
    return 0.0


def _has_local_rule_support(item: dict) -> bool:
    origin = item.get("candidate_origin", {})
    return (
        bool(origin.get("from_exact_rule"))
        or bool(origin.get("from_district_taluk_rule"))
        or bool(origin.get("from_district_rule"))
        or float(item.get("local_rule_score") or 0.0) >= 0.65
    )


def _is_local_rule_candidate(item: dict) -> bool:
    origin = item.get("candidate_origin", {})
    return (
        bool(origin.get("from_exact_rule"))
        or bool(origin.get("from_district_taluk_rule"))
        or bool(origin.get("from_district_rule"))
    )


def _is_non_loss_making(item: dict) -> bool:
    profit = item.get("profit") or {}
    total_profit = float(profit.get("total_profit") or 0.0)
    profit_per_acre = float(profit.get("profit_per_acre", total_profit) or 0.0)
    return (
        total_profit >= 0
        and profit_per_acre >= 0
        and str(profit.get("profit_status", "")).strip().lower() != "loss"
    )


def _tirunelveli_irrigation_rank_bonus(item: dict, field_profile: dict, weather: dict, month: int) -> float:
    if not is_tirunelveli_river_irrigated_context(field_profile, weather):
        return 0.0
    crop = item.get("crop")
    if crop not in TIRUNELVELI_RIVER_IRRIGATED_CROPS:
        return 0.0

    bonus = {
        "rice": 0.95,
        "banana": 0.78,
        "coconut": 0.72,
    }.get(crop, 0.0)
    origin = item.get("candidate_origin", {})
    if origin.get("from_tirunelveli_irrigation"):
        bonus += 0.35
    if _has_local_rule_support(item):
        bonus += 0.18
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    bonus += 0.20 if water_status == "High" else 0.14
    if _is_non_loss_making(item):
        bonus += 0.20
    bonus += 0.14 * max(0.0, min(float(item.get("profit_score") or 0.0), 1.0))
    if item.get("season_score", 0.0) >= 0.60:
        bonus += 0.12
    elif item.get("season_score", 0.0) >= 0.40:
        bonus += 0.08
    if _is_tirunelveli_garden_river_monsoon_context(field_profile, weather, month):
        bonus += 0.25
    return bonus


def _cuddalore_coastal_tank_rank_bonus(item: dict, field_profile: dict, month: int) -> float:
    if not _is_cuddalore_coastal_tank_monsoon_context(field_profile, month):
        return 0.0
    if item.get("crop") not in CUDDALORE_COASTAL_TANK_CROPS:
        return 0.0
    if not _is_local_rule_candidate(item):
        return 0.0

    bonus = {
        "rice": 0.08,
        "sugarcane": 0.07,
        "banana": 0.07,
    }.get(item.get("crop"), 0.0)
    if item.get("season_score", 0.0) >= 0.60:
        bonus += 0.03
    return bonus


def _irrigated_context_rank_bonus(item: dict, field_profile: dict, weather: dict) -> float:
    if not _is_irrigated_balancing_context(field_profile, weather):
        return 0.0
    if item.get("crop") not in IRRIGATED_CONTEXT_CROPS or not _is_local_rule_candidate(item):
        return 0.0
    if item.get("reason_details", {}).get("severe_rainfall_mismatch") or item.get("reason_details", {}).get("severe_water_hard_block"):
        return 0.0

    bonus = {
        "rice": 0.16,
        "banana": 0.14,
        "coconut": 0.13,
        "sugarcane": 0.13,
        "turmeric": 0.10,
        "cotton": 0.09,
        "groundnut": 0.07,
    }.get(item.get("crop"), 0.0)
    water_status = canonical_water_category(field_profile.get("water_availability_status"))
    bonus += 0.04 if water_status == "High" else 0.025
    if item.get("season_score", 0.0) >= 0.60:
        bonus += 0.04
    elif item.get("season_score", 0.0) >= 0.40:
        bonus += 0.02
    if _is_non_loss_making(item):
        bonus += 0.03
    return bonus


def _irrigated_context_selection(ranked: List[dict], field_profile: dict, weather: dict, limit: int = 3) -> List[dict]:
    top = ranked[:limit]
    if not _is_irrigated_balancing_context(field_profile, weather) or len(top) < limit:
        return top
    if any(
        item.get("crop") in IRRIGATED_CONTEXT_CROPS
        and _is_local_rule_candidate(item)
        and _is_non_loss_making(item)
        and not item.get("reason_details", {}).get("severe_rainfall_mismatch")
        and not item.get("reason_details", {}).get("severe_water_hard_block")
        for item in top
    ):
        return top

    selected_crops = {item.get("crop") for item in top}
    irrigated_candidate = next(
        (
            item
            for item in ranked
            if item.get("crop") not in selected_crops
            and item.get("crop") in IRRIGATED_CONTEXT_CROPS
            and _is_local_rule_candidate(item)
            and _is_non_loss_making(item)
            and not item.get("reason_details", {}).get("severe_rainfall_mismatch")
            and not item.get("reason_details", {}).get("severe_water_hard_block")
        ),
        None,
    )
    if irrigated_candidate is None:
        return top

    replacement_index = min(
        range(len(top)),
        key=lambda index: (
            0 if (
                top[index].get("crop") in IRRIGATED_CONTEXT_ML_ONLY_DRY_CROPS
                and not _is_local_rule_candidate(top[index])
            ) else 1,
            0 if not _is_non_loss_making(top[index]) else 1,
            top[index].get("final_score", 0.0),
        ),
    )
    top = list(top)
    top[replacement_index] = irrigated_candidate
    top.sort(key=lambda item: item.get("final_score", 0.0), reverse=True)
    return top[:limit]


def _hill_vegetable_candidate(item: dict) -> bool:
    return (
        item.get("crop") in HILL_VEGETABLE_CROPS
        and _is_non_loss_making(item)
        and not item.get("reason_details", {}).get("severe_rainfall_mismatch")
        and not item.get("reason_details", {}).get("severe_water_hard_block")
    )


def _apply_hill_vegetable_preference(scored: List[dict], field_profile: dict) -> None:
    if not _is_hill_context(field_profile):
        return
    provisional = sorted(scored, key=lambda item: item.get("final_score", 0.0), reverse=True)
    if not any(item.get("crop") in HILL_TOP_CROPS for item in provisional[:3]):
        return
    if not any(_hill_vegetable_candidate(item) for item in scored):
        return

    for item in scored:
        details = item.get("reason_details", {})
        if _hill_vegetable_candidate(item):
            bonus = 0.16 if _is_local_rule_candidate(item) else 0.10
            item["final_score"] += bonus
            details["hill_vegetable_rank_bonus"] = round(bonus, 4)
            item["warnings"].append("Hill vegetable is preferred over maize in tea/coffee hill context.")
        elif item.get("crop") == "maize":
            dampen = 0.88 if not _is_local_rule_candidate(item) else 0.94
            item["final_score"] *= dampen
            details["hill_maize_dampen"] = round(dampen, 4)
            item["warnings"].append("Maize priority is reduced because hill vegetables are available in this hill context.")


def _hill_vegetable_selection(ranked: List[dict], field_profile: dict, limit: int = 3) -> List[dict]:
    top = ranked[:limit]
    if not _is_hill_context(field_profile) or len(top) < limit:
        return top
    if not any(item.get("crop") in HILL_TOP_CROPS for item in top):
        return top
    maize_indexes = [index for index, item in enumerate(top) if item.get("crop") == "maize"]
    if not maize_indexes:
        return top

    selected_crops = {item.get("crop") for item in top}
    hill_vegetable = next(
        (
            item
            for item in ranked
            if item.get("crop") not in selected_crops and _hill_vegetable_candidate(item)
        ),
        None,
    )
    if hill_vegetable is None:
        return top

    replacement_index = min(maize_indexes, key=lambda index: top[index].get("final_score", 0.0))
    top = list(top)
    top[replacement_index] = hill_vegetable
    top.sort(key=lambda item: item.get("final_score", 0.0), reverse=True)
    return top[:limit]


def _tirunelveli_irrigated_mix_selection(ranked: List[dict], field_profile: dict, weather: dict, month: int, limit: int = 3) -> List[dict]:
    top = ranked[:limit]
    if not is_tirunelveli_river_irrigated_context(field_profile, weather) or len(top) < limit:
        return top
    eligible_irrigated = [
        item
        for item in ranked
        if item.get("crop") in TIRUNELVELI_RIVER_IRRIGATED_CROPS
        and item.get("season_score", 0.0) >= 0.15
        and _is_non_loss_making(item)
    ]
    desired_irrigated_count = min(2, len(eligible_irrigated))
    current_irrigated_count = sum(
        1
        for item in top
        if item.get("crop") in TIRUNELVELI_RIVER_IRRIGATED_CROPS
        and item.get("season_score", 0.0) >= 0.15
        and _is_non_loss_making(item)
    )
    has_replaceable_loss_dryland = any(
        item.get("crop") in TIRUNELVELI_RIVER_DRYLAND_DAMPEN_CROPS and not _is_non_loss_making(item)
        for item in top
    )
    if current_irrigated_count >= desired_irrigated_count and not has_replaceable_loss_dryland:
        return top

    top = list(top)
    selected_crops = {item.get("crop") for item in top}
    for irrigated_candidate in eligible_irrigated:
        if current_irrigated_count >= desired_irrigated_count and not any(
            item.get("crop") in TIRUNELVELI_RIVER_DRYLAND_DAMPEN_CROPS and not _is_non_loss_making(item)
            for item in top
        ):
            break
        if irrigated_candidate.get("crop") in selected_crops:
            continue
        replacement_index = min(
            range(len(top)),
            key=lambda index: (
                0 if top[index].get("crop") in TIRUNELVELI_RIVER_DRYLAND_DAMPEN_CROPS and not _is_non_loss_making(top[index]) else
                1 if top[index].get("crop") in TIRUNELVELI_RIVER_DRYLAND_DAMPEN_CROPS else
                2,
                top[index].get("final_score", 0.0),
            ),
        )
        selected_crops.discard(top[replacement_index].get("crop"))
        top[replacement_index] = irrigated_candidate
        selected_crops.add(irrigated_candidate.get("crop"))
        current_irrigated_count += 1
    top.sort(key=lambda item: item.get("final_score", 0.0), reverse=True)
    return top[:limit]


def _crop_family(crop: str) -> str:
    if crop in PULSE_CROPS:
        return "pulse"
    if crop in CEREAL_MILLET_CROPS:
        return "cereal_millet"
    if crop in OILSEED_CROPS:
        return "oilseed"
    return "other"


def estimate_water_needed(area_water_status: str, profiles: dict) -> float:
    mapping = profiles["__meta__"]["water_needed_by_category"]
    return float(mapping.get(canonical_water_category(area_water_status), sum(mapping.values()) / max(len(mapping), 1)))


def convert_to_acres(acres: Optional[float] = None, cents: Optional[float] = None, hectares: Optional[float] = None) -> float:
    if acres is not None:
        return float(acres)
    if cents is not None:
        return float(cents) / 100.0
    if hectares is not None:
        return float(hectares) * 2.47105
    raise ValueError("land size is required")


def _location_rule_candidates(district: str, taluk: str, internal_tract: str) -> Dict[str, List[str]]:
    frame = load_rules_frame()
    district_key = district.strip().lower()
    taluk_key = taluk.strip().lower()
    tract_key = internal_tract.strip().lower()

    exact_rows = frame[
        (frame["district_key"] == district_key)
        & (frame["taluk_key"] == taluk_key)
        & (frame["tract_key"] == tract_key)
    ]
    taluk_rows = frame[(frame["district_key"] == district_key) & (frame["taluk_key"] == taluk_key)]
    district_rows = frame[frame["district_key"] == district_key]

    return {
        "exact_candidates": sorted(set(exact_rows["normalized_crop"])) if not exact_rows.empty else [],
        "district_taluk_candidates": sorted(set(taluk_rows["normalized_crop"])) if not taluk_rows.empty else [],
        "district_candidates": sorted(set(district_rows["normalized_crop"])) if not district_rows.empty else [],
    }


def _is_irrigated_priority_zone(field_profile: dict, month: int) -> bool:
    source_text = str(field_profile.get("primary_water_source") or "").strip().lower()
    tract_text = " ".join(
        str(field_profile.get(key) or "").strip().lower()
        for key in ("district", "taluk", "internal_tract")
    )
    has_irrigation = any(token in source_text for token in ("canal", "river", "delta"))
    has_wetland_context = any(token in tract_text for token in WETLAND_TRACT_TERMS)
    high_water = canonical_water_category(field_profile.get("water_availability_status")) == "High"
    return has_irrigation and high_water and (has_wetland_context or month == 8)


def _seasonal_irrigation_priority_bonus(crop: str, field_profile: dict, month: int, local_rule_level: str, season_status: str) -> float:
    if crop not in IRRIGATION_PRIORITY_CROPS:
        return 0.0
    if not _is_irrigated_priority_zone(field_profile, month):
        return 0.0
    if local_rule_level not in {"district_taluk_tract", "district_taluk", "district"}:
        return 0.0

    bonus = 0.0
    if crop == "rice":
        bonus += 0.18
    elif crop == "banana":
        bonus += 0.10
    elif crop == "sugarcane":
        bonus += 0.08

    if month == 8 and season_status in {"exact_month_match", "taluk_month_match", "district_month_match"}:
        bonus += 0.08 if crop == "rice" else 0.04
    return bonus


def _build_candidate_sources(
    class_names: List[str],
    probabilities,
    field_profile: dict,
    month: int,
) -> Dict[str, List[str]]:
    ml_ranked = sorted(
        ((normalize_crop_name(crop), float(probability)) for crop, probability in zip(class_names, probabilities)),
        key=lambda item: item[1],
        reverse=True,
    )
    ml_candidates = []
    for crop, _ in ml_ranked:
        if crop and crop not in ml_candidates:
            ml_candidates.append(crop)
        if len(ml_candidates) >= ML_CANDIDATE_LIMIT:
            break

    rule_candidates = _location_rule_candidates(
        field_profile["district"],
        field_profile["taluk"],
        field_profile["internal_tract"],
    )
    irrigation_candidates = list(IRRIGATION_PRIORITY_CROPS) if _is_irrigated_priority_zone(field_profile, month) else []
    tirunelveli_irrigation_candidates = (
        list(TIRUNELVELI_RIVER_IRRIGATED_CROPS)
        if is_tirunelveli_river_irrigated_context(field_profile, {})
        else []
    )

    final_pool = []
    for group in (
        ml_candidates,
        rule_candidates["exact_candidates"],
        rule_candidates["district_taluk_candidates"],
        rule_candidates["district_candidates"],
        irrigation_candidates,
        tirunelveli_irrigation_candidates,
    ):
        for crop in group:
            if crop and crop not in final_pool:
                final_pool.append(crop)

    return {
        "ml_candidates": ml_candidates,
        "exact_rule_candidates": rule_candidates["exact_candidates"],
        "district_taluk_rule_candidates": rule_candidates["district_taluk_candidates"],
        "district_rule_candidates": rule_candidates["district_candidates"],
        "local_rule_candidates": list(
            dict.fromkeys(
                rule_candidates["exact_candidates"]
                + rule_candidates["district_taluk_candidates"]
                + rule_candidates["district_candidates"]
            )
        ),
        "irrigation_priority_candidates": irrigation_candidates,
        "tirunelveli_irrigation_candidates": tirunelveli_irrigation_candidates,
        "final_candidate_pool": final_pool,
    }


def build_reason(
    crop: str,
    detected_soil: str,
    water_score_value: float,
    season_score_value: float,
    climate_score: float,
    warnings: List[str],
    irrigation_reason: str,
) -> Tuple[List[str], Dict, str]:
    display_crop = canonical_crop_name(crop)
    if climate_score >= 0.75:
        climate_reason = f"{display_crop} has a strong weather fit under the current climate."
    elif climate_score >= 0.55:
        climate_reason = f"{display_crop} has a usable but moderate climate fit."
    else:
        climate_reason = f"{display_crop} has a standard climate fit under the current conditions."
    reasons = [
        climate_reason,
        f"{display_crop} matches the detected soil context of {detected_soil}.",
        irrigation_reason,
        f"Water compatibility score is {water_score_value:.2f}.",
    ]
    for note in warnings:
        if any(
            phrase in note
            for phrase in (
                "historically common",
                "partially offsets rainfall stress",
                "tolerates low rainfall better",
            )
        ):
            reasons.append(note)
            break
    if climate_score < 0.55:
        warnings.append("Climate fit is standard.")

    return reasons[:5], {
        "climate_summary": reasons[0],
        "soil_summary": reasons[1] if len(reasons) > 1 else "",
        "rainfall_summary": reasons[2] if len(reasons) > 2 else "",
        "water_summary": reasons[3] if len(reasons) > 3 else "",
        "season_summary": f"Season suitability score is {season_score_value:.2f}.",
        "warnings": warnings,
    }, reasons[0]


def _diverse_recommendation_selection(ranked: List[dict], limit: int = 3) -> List[dict]:
    if not ranked:
        return []
    chosen: List[dict] = []
    covered_families = set()
    family_priority = ("oilseed", "cereal_millet", "pulse")

    for family in family_priority:
        for item in ranked:
            if item in chosen:
                continue
            if item.get("recommendation_category") == "Avoid Currently":
                continue
            if _crop_family(item["crop"]) != family:
                continue
            chosen.append(item)
            covered_families.add(family)
            break
        if len(chosen) >= limit:
            return chosen[:limit]

    for item in ranked:
        if item in chosen:
            continue
        if item["profit"].get("profit_per_acre", item["profit"].get("total_profit", 0.0)) < 0:
            continue
        if item.get("recommendation_category") == "Avoid Currently" and len(chosen) >= 1:
            continue
        chosen.append(item)
        if len(chosen) >= limit:
            break
    return chosen[:limit]


def save_prediction_record(
    payload,
    month: int,
    land: float,
    field_profile: dict,
    weather: dict,
    recommendations: List[dict],
    profit_analysis: List[dict],
    input_quality: dict,
) -> int:
    top1 = recommendations[0] if len(recommendations) > 0 else {}
    top2 = recommendations[1] if len(recommendations) > 1 else {}
    top3 = recommendations[2] if len(recommendations) > 2 else {}
    profit_by_crop = {row.get("crop"): row for row in profit_analysis}
    top1_profit = profit_by_crop.get(top1.get("crop"), {})
    top2_profit = profit_by_crop.get(top2.get("crop"), {})
    top3_profit = profit_by_crop.get(top3.get("crop"), {})
    location_parts = [
        field_profile.get("district"),
        field_profile.get("taluk"),
        field_profile.get("internal_tract"),
    ]
    record = PredictionRecord(
        location=", ".join(part for part in location_parts if part),
        month=month_label(month),
        soil_type=field_profile["soil_type"],
        ph=round(field_profile["ph"], 2),
        nitrogen=round(field_profile["n"], 2),
        phosphorus=round(field_profile["p"], 2),
        potassium=round(field_profile["k"], 2),
        land_size=round(land, 4),
        water_level=field_profile["water_availability_status"],
        temperature=weather["temperature"],
        humidity=weather["humidity"],
        rainfall=weather["effective_rainfall_mm"],
        top_crop_1=top1.get("crop"),
        top_crop_1_confidence=top1.get("confidence_percent"),
        top_crop_1_revenue=top1_profit.get("total_revenue"),
        top_crop_1_cost=top1_profit.get("total_cost"),
        top_crop_1_profit=top1_profit.get("total_profit"),
        top_crop_2=top2.get("crop"),
        top_crop_2_confidence=top2.get("confidence_percent"),
        top_crop_2_revenue=top2_profit.get("total_revenue"),
        top_crop_2_cost=top2_profit.get("total_cost"),
        top_crop_2_profit=top2_profit.get("total_profit"),
        top_crop_3=top3.get("crop"),
        top_crop_3_confidence=top3.get("confidence_percent"),
        top_crop_3_revenue=top3_profit.get("total_revenue"),
        top_crop_3_cost=top3_profit.get("total_cost"),
        top_crop_3_profit=top3_profit.get("total_profit"),
    )
    db = SessionLocal()
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
        return int(record.id)
    finally:
        db.close()


def generate_recommendations(payload) -> dict:
    artifacts = load_artifacts()
    model = artifacts["model"]
    label_encoder = artifacts["label_encoder"]
    feature_columns = artifacts["feature_columns"]
    profiles = artifacts["profiles"]

    latitude = float(payload.latitude)
    longitude = float(payload.longitude)
    month = month_to_int(payload.month)
    land = convert_to_acres(payload.acres, payload.cents, payload.hectares)

    with timed_step("location_lookup", logger):
        detected_location = find_nearest_location(latitude, longitude, district_hint=payload.district)
    using_manual_profile = any(
        value is not None
        for value in (
            payload.soil_type,
            payload.n,
            payload.p,
            payload.k,
            payload.ph,
            payload.primary_water_source,
            payload.water_availability_status,
        )
    )
    field_profile = dict(detected_location)
    if payload.soil_type is not None:
        field_profile["soil_type"] = payload.soil_type
    if payload.n is not None:
        field_profile["n"] = float(payload.n)
    if payload.p is not None:
        field_profile["p"] = float(payload.p)
    if payload.k is not None:
        field_profile["k"] = float(payload.k)
    if payload.ph is not None:
        field_profile["ph"] = float(payload.ph)
    if payload.primary_water_source is not None:
        field_profile["primary_water_source"] = payload.primary_water_source
    if payload.water_availability_status is not None:
        field_profile["water_availability_status"] = payload.water_availability_status

    with timed_step("weather_fetch_total", logger):
        weather = get_weather(
            latitude,
            longitude,
            district=field_profile["district"],
            month=month,
            primary_water_source=field_profile["primary_water_source"],
            water_availability_status=field_profile["water_availability_status"],
            taluk=field_profile["taluk"],
        )

    estimated_water_needed = estimate_water_needed(field_profile["water_availability_status"], profiles)
    feature_row = pd.DataFrame(
        [[
            field_profile["n"],
            field_profile["p"],
            field_profile["k"],
            field_profile["ph"],
            weather["temperature"],
            weather["humidity"],
            weather["effective_rainfall_mm"],
            estimated_water_needed,
        ]],
        columns=feature_columns,
    )

    with timed_step("ml_inference", logger):
        probabilities = model.predict_proba(feature_row[feature_columns].values)[0]
        class_names = label_encoder.inverse_transform(range(len(probabilities)))
        ml_probability_map = {
            normalize_crop_name(crop): float(probability)
            for crop, probability in zip(class_names, probabilities)
        }
    with timed_step("candidate_construction", logger):
        candidate_sources = _build_candidate_sources(list(class_names), probabilities, field_profile, month)
    expanded_dryland_candidates = _expanded_dryland_candidates(field_profile, weather)
    if expanded_dryland_candidates:
        candidate_sources["dryland_priority_candidates"] = expanded_dryland_candidates
        candidate_sources["final_candidate_pool"] = list(
            dict.fromkeys(candidate_sources["final_candidate_pool"] + expanded_dryland_candidates)
        )
    else:
        candidate_sources["dryland_priority_candidates"] = []

    scored: List[dict] = []
    irrigation_surplus = water_hard_block_exempt(field_profile, weather)
    agronomic_start = time.perf_counter()
    for crop in candidate_sources["final_candidate_pool"]:
        ml_probability = ml_probability_map.get(crop, 0.0)
        profile = profiles.get(crop)
        if not profile:
            continue

        temp_score = range_fit(weather["temperature"], profile["temperature_min"], profile["temperature_max"], 4.0)
        humidity_score = range_fit(weather["humidity"], profile["humidity_min"], profile["humidity_max"], 10.0)
        rainfall_score = range_fit(weather["effective_rainfall_mm"], profile["rainfall_min"], profile["rainfall_max"], 35.0)
        ph_score = range_fit(field_profile["ph"], profile["ph_min"], profile["ph_max"], 0.6)
        soil_score = evaluate_soil_score(
            crop,
            field_profile["district"],
            field_profile["taluk"],
            field_profile["internal_tract"],
            field_profile["soil_type"],
        )
        water_match_score = water_score(field_profile["water_availability_status"], profile["water_category"])
        effective_water_score = effective_water_availability_score(
            rainfall_score,
            water_match_score,
            field_profile,
            weather,
        )
        assured_irrigation = high_assurance_irrigation(field_profile, weather)
        irrigated_delta_context = is_irrigated_delta_context(field_profile, weather)
        humid_coastal_context = is_humid_coastal_irrigated_context(field_profile, weather)
        local_rule_score, local_rule_level = evaluate_local_rule_score(
            crop,
            field_profile["district"],
            field_profile["taluk"],
            field_profile["internal_tract"],
        )
        season_score_value, season_status = evaluate_season_score(
            crop,
            field_profile["district"],
            field_profile["taluk"],
            field_profile["internal_tract"],
            month,
        )
        nutrient_score = npk_score(profile, field_profile["n"], field_profile["p"], field_profile["k"])
        required_water_mm = float(profile.get("avg_water_needed") or 0.0)
        sustainability_score, water_stress_ratio = water_sustainability_score(
            crop,
            profile,
            weather["effective_rainfall_mm"],
            water_match_score,
            irrigation_surplus,
        )
        duration_category = best_duration_category(
            crop,
            field_profile["district"],
            field_profile["taluk"],
            field_profile["internal_tract"],
        )
        duration_text = str(duration_category or "").strip().lower()
        duration_is_long = any(token in duration_text for token in DURATION_LONG) or crop in HIGH_WATER_INTENSIVE_CROPS
        duration_is_short = any(token in duration_text for token in DURATION_SHORT) or crop in {"black_gram", "green_gram", "groundnut", "sorghum"}

        irrigation_adjusted_rainfall_score = rainfall_score
        if assured_irrigation and crop in HIGH_WATER_INTENSIVE_CROPS:
            irrigation_adjusted_rainfall_score = max(rainfall_score, effective_water_score * 0.92)
        climate_soil_score = (
            irrigation_adjusted_rainfall_score * 0.36
            + temp_score * 0.18
            + ph_score * 0.14
            + humidity_score * 0.10
            + soil_score * 0.22
        )
        agronomic_viability = (
            climate_soil_score * 0.34
            + max(sustainability_score, effective_water_score if crop in HIGH_WATER_INTENSIVE_CROPS else sustainability_score) * 0.24
            + soil_score * 0.14
            + season_score_value * 0.11
            + local_rule_score * 0.11
            + water_match_score * 0.04
            + nutrient_score * 0.02
        )

        hard_multiplier, climate_failures = hard_climate_filter(
            profile,
            weather["temperature"],
            weather["effective_rainfall_mm"],
            field_profile["ph"],
            soil_score,
        )
        rainfall_status = rainfall_gap(
            profile,
            weather["effective_rainfall_mm"],
            weather["adjusted_irrigation_bonus_mm"],
        )
        irrigation_protected_rainfall = assured_irrigation and crop in HIGH_WATER_INTENSIVE_CROPS
        if irrigation_protected_rainfall:
            climate_failures = [failure for failure in climate_failures if failure != "rainfall"]
            if rainfall_status == "far_below":
                rainfall_status = None
        irrigation_support_bonus, irrigation_confidence_bonus, irrigation_notes = irrigation_compensation_factor(crop, field_profile)
        realism_multiplier, realism_notes = local_realism_adjustment(crop, field_profile, weather, soil_score)
        historical_multiplier, historical_notes = _local_historical_dryland_weight(
            crop,
            field_profile,
            local_rule_level,
            weather,
        )
        agronomic_viability *= realism_multiplier
        agronomic_viability *= historical_multiplier
        climate_has_rainfall_failure = (
            not irrigation_protected_rainfall
            and rainfall_score <= SEVERE_RAINFALL_MISMATCH_SCORE
            or rainfall_status == "far_below"
            or "rainfall" in climate_failures
        )
        rainfall_penalty = rainfall_penalty_multiplier(crop, rainfall_score, climate_has_rainfall_failure, rainfall_status)
        if irrigation_protected_rainfall:
            rainfall_penalty = max(rainfall_penalty, 0.82)
            sustainability_score = max(sustainability_score, effective_water_score, 0.72)
        unsustainable_high_water = (
            crop in HIGH_WATER_INTENSIVE_CROPS
            and required_water_mm > (weather["effective_rainfall_mm"] * SUSTAINABILITY_MULTIPLIER)
            and not irrigation_surplus
        )
        severe_water_stress = water_stress_ratio <= SEVERE_WATER_STRESS_RATIO
        if irrigation_protected_rainfall and effective_water_score >= 0.70:
            severe_water_stress = False
        severe_water_hard_block = (
            crop in HIGH_WATER_INTENSIVE_CROPS
            and water_stress_ratio < 0.25
            and not irrigation_surplus
        )
        if severe_water_hard_block:
            unsustainable_high_water = True
        moderate_water_stress = water_stress_ratio <= MODERATE_WATER_STRESS_RATIO
        severe_season_mismatch = season_score_value < 0.40
        low_climate_viability = climate_soil_score < LOW_VIABILITY_THRESHOLD
        effective_rainfall_low = weather["effective_rainfall_mm"] < 250.0
        dryland_bonus_allowed = _dryland_bonus_allowed(field_profile, weather, effective_water_score)

        if crop in DRYLAND_TOLERANT_CROPS and effective_rainfall_low and dryland_bonus_allowed:
            agronomic_viability *= 1.05
            sustainability_score = min(1.0, sustainability_score + 0.04)
        if crop in DRYLAND_PRIORITY_CROPS and _is_dryland_context(field_profile, weather):
            agronomic_viability *= 1.03
        if crop in {"coconut", "rice", "sugarcane"} and effective_rainfall_low and not irrigation_surplus:
            sustainability_score *= 0.66
        if duration_is_long and effective_rainfall_low and weather["adjusted_irrigation_bonus_mm"] < 95:
            sustainability_score *= 0.72
            agronomic_viability *= 0.82
        if duration_is_short and effective_rainfall_low:
            sustainability_score = min(1.0, sustainability_score + 0.05)
            agronomic_viability *= 1.04
        if irrigation_support_bonus > 0.0:
            sustainability_score = min(1.0, sustainability_score + irrigation_support_bonus)
            agronomic_viability *= 1.08
        if irrigated_delta_context and crop in IRRIGATED_DELTA_CROPS:
            delta_crop_bonus = {
                "rice": 1.22,
                "sugarcane": 1.14,
                "banana": 1.12,
                "coconut": 1.08,
            }.get(crop, 1.0)
            soil_text = str(field_profile.get("soil_type") or "").strip().lower()
            if crop == "rice" and "clay" in soil_text:
                delta_crop_bonus += 0.10
            sustainability_score = min(1.0, max(sustainability_score, effective_water_score) + 0.08)
            agronomic_viability *= delta_crop_bonus
            irrigation_confidence_bonus += 0.08 if crop == "rice" else 0.05
            irrigation_notes.append("Assured canal irrigation supports this delta crop despite low rainfall.")
        if humid_coastal_context and crop in HUMID_COASTAL_CROPS:
            sustainability_score = min(1.0, max(sustainability_score, effective_water_score) + 0.06)
            agronomic_viability *= 1.10 if crop in {"coconut", "banana"} else 1.06
            irrigation_confidence_bonus += 0.05
            irrigation_notes.append("Humid coastal conditions with assured irrigation support this crop.")

        viability_penalty = rainfall_penalty
        confidence_penalty = max(0.45, 0.60 + (0.40 * rainfall_penalty))
        if unsustainable_high_water:
            viability_penalty *= 0.52 if severe_water_stress else 0.66
            confidence_penalty *= 0.74 if severe_water_stress else 0.84
        if severe_water_hard_block:
            viability_penalty *= 0.30
            confidence_penalty *= 0.45
        if severe_water_stress:
            viability_penalty *= 0.78 if crop in DRYLAND_TOLERANT_CROPS else 0.58
            confidence_penalty *= 0.92 if crop in DRYLAND_TOLERANT_CROPS else 0.76
        elif moderate_water_stress:
            viability_penalty *= 0.94 if crop in DRYLAND_TOLERANT_CROPS else 0.78
            confidence_penalty *= 0.96 if crop in DRYLAND_TOLERANT_CROPS else 0.84
        if irrigation_protected_rainfall:
            viability_penalty = max(viability_penalty, 0.86)
            confidence_penalty = max(confidence_penalty, 0.90)
        if low_climate_viability:
            viability_penalty *= 0.75
            confidence_penalty *= 0.88
        if severe_season_mismatch:
            viability_penalty *= 0.78
            confidence_penalty *= 0.88
        agronomic_viability = max(0.0, min(agronomic_viability * viability_penalty, 1.0))

        base_confidence = (
            local_rule_score * BASE_CONFIDENCE_WEIGHTS["local_rule"]
            + climate_soil_score * BASE_CONFIDENCE_WEIGHTS["climate_soil"]
            + season_score_value * BASE_CONFIDENCE_WEIGHTS["season"]
            + sustainability_score * BASE_CONFIDENCE_WEIGHTS["water"]
            + float(ml_probability) * BASE_CONFIDENCE_WEIGHTS["ml"]
        )
        base_confidence = min(1.0, base_confidence + irrigation_confidence_bonus)
        base_confidence += _seasonal_irrigation_priority_bonus(
            crop,
            field_profile,
            month,
            local_rule_level,
            season_status,
        )
        base_confidence = max(0.0, min(base_confidence, 1.0))

        source_penalty = weather["source_confidence"]
        fallback_support_only = float(ml_probability) == 0.0 and local_rule_score < 0.85
        if fallback_support_only:
            confidence_penalty *= 0.82
        if len(climate_failures) >= 2:
            confidence_penalty *= 0.86
        raw_confidence = (
            base_confidence * 0.45
            + agronomic_viability * 0.35
            + climate_soil_score * 0.10
            + local_rule_score * 0.05
            + source_penalty * 0.05
        )
        raw_confidence *= (0.82 + (0.18 * hard_multiplier))
        raw_confidence *= confidence_penalty
        raw_confidence *= (0.92 + 0.08 * nutrient_score)
        if crop in DRYLAND_TOLERANT_CROPS and _is_dryland_context(field_profile, weather):
            raw_confidence = min(1.0, raw_confidence + 0.04)
        if irrigation_support_bonus > 0.0:
            raw_confidence = min(1.0, raw_confidence + 0.04)
        agronomic_confidence = calibrate_confidence(raw_confidence)
        agronomic_confidence = max(0.0, min(agronomic_confidence, 1.0))

        profit = None

        warnings: List[str] = []
        if water_match_score < 0.5:
            warnings.append("Water availability is limited for this crop.")
        if season_score_value <= 0.40:
            warnings.append("This month is not ideal, but crop is still shown as a fallback option.")
        elif season_score_value < 0.58:
            warnings.append("Sowing month support is limited.")
        non_rainfall_failures = [failure for failure in climate_failures if failure != "rainfall"]
        if non_rainfall_failures:
            warnings.append(f"Hard filter pressure: {', '.join(non_rainfall_failures)}.")
        if rainfall_status == "far_below":
            warnings.append("Effective rainfall is far below this crop's required rainfall range.")
        elif rainfall_status is None and weather["adjusted_irrigation_bonus_mm"] >= 55:
            warnings = [warning for warning in warnings if warning != "Effective rainfall is far below this crop's required rainfall range."]
        if irrigation_protected_rainfall and rainfall_score < 0.45:
            warnings.append("Rainfall is low, but assured canal or river irrigation improves seasonal water support.")
        if fallback_support_only:
            warnings.append("Candidate is standard because both ML support and local rule support are limited.")
        if len(climate_failures) >= 2:
            warnings.append("Multiple hard climate failures reduce suitability.")
        if climate_has_rainfall_failure:
            warnings.append("Rainfall conditions are unsuitable for this crop under the current seasonal context.")
        if unsustainable_high_water:
            warnings.append("This crop may require unsustainable groundwater extraction.")
            warnings.append("Rainfall conditions are unsuitable for long-duration water-intensive crops.")
        if severe_water_hard_block:
            warnings.append("Rainfall covers less than 25% of this crop's water requirement without assured irrigation.")
        if severe_water_stress:
            if humid_coastal_context and crop in HUMID_COASTAL_CROPS:
                warnings.append("Manageable with assured irrigation.")
            else:
                warnings.append("Water stress is severe relative to this crop's seasonal demand.")
        elif moderate_water_stress:
            warnings.append("Water stress is moderate relative to this crop's seasonal demand.")
        warnings.extend(irrigation_notes)
        warnings.extend(realism_notes)
        warnings.extend(historical_notes)
        if crop in DRYLAND_TOLERANT_CROPS and effective_rainfall_low and dryland_bonus_allowed:
            warnings.append("This crop tolerates low rainfall better than long-duration crops.")

        irrigation_reason = (
            f"Effective rainfall includes irrigation compensation from {field_profile['primary_water_source']} infrastructure."
            if weather["adjusted_irrigation_bonus_mm"] > 0
            else "Rainfall score is based on seasonal rainfall context, not only today's rainfall."
        )

        reasons, reason_details, summary_reason = build_reason(
            crop,
            field_profile["soil_type"],
            water_match_score,
            season_score_value,
            climate_soil_score,
            warnings,
            irrigation_reason,
        )

        scored.append(
            {
                "crop": crop,
                "agronomic_confidence": agronomic_confidence,
                "ml_probability": round(float(ml_probability), 4),
                "water_score": round(water_match_score, 4),
                "season_score": round(season_score_value, 4),
                "local_rule_score": round(local_rule_score, 4),
                "agronomic_viability": round(agronomic_viability, 4),
                "water_sustainability_score": round(sustainability_score, 4),
                "climate_soil_score": round(climate_soil_score, 4),
                "soil_match": round(soil_score, 4),
                "nutrient_score": round(nutrient_score, 4),
                "season_status": season_status,
                "local_rule_level": local_rule_level,
                "financial_risk_level": None,
                "profit_inputs": {
                    "rainfall_score": rainfall_score,
                    "temp_score": temp_score,
                    "humidity_score": humidity_score,
                    "water_score": water_match_score,
                    "season_score": season_score_value,
                    "rainfall_failure": climate_has_rainfall_failure,
                    "severe_water_stress": severe_water_stress,
                    "hard_climate_failures": climate_failures,
                },
                "reason_details": {
                    **reason_details,
                    "temperature_score": round(temp_score, 4),
                    "humidity_score": round(humidity_score, 4),
                    "rainfall_score": round(rainfall_score, 4),
                    "live_rainfall_mm": weather["live_rainfall_mm"],
                    "rainfall_baseline_mm": weather["rainfall_baseline_mm"],
                    "recent_rainfall_mm": weather["recent_rainfall_mm"],
                    "irrigation_bonus_mm": weather["irrigation_bonus_mm"],
                    "adjusted_irrigation_bonus_mm": weather["adjusted_irrigation_bonus_mm"],
                    "irrigation_source": weather["irrigation_source"],
                    "irrigation_source_confidence": weather["irrigation_source_confidence"],
                    "water_availability_multiplier": weather["water_availability_multiplier"],
                    "effective_rainfall_mm": weather["effective_rainfall_mm"],
                    "rainfall_source": weather["rainfall_source"],
                    "required_water_mm": round(required_water_mm, 2),
                    "water_stress_ratio": round(water_stress_ratio, 4),
                    "water_sustainability_score": round(sustainability_score, 4),
                    "effective_water_availability_score": round(effective_water_score, 4),
                    "rainfall_penalty_multiplier": round(rainfall_penalty, 4),
                    "unsustainable_high_water_crop": unsustainable_high_water,
                    "severe_water_hard_block": severe_water_hard_block,
                    "severe_rainfall_mismatch": climate_has_rainfall_failure,
                    "explicit_irrigation_surplus": irrigation_surplus,
                    "high_assurance_irrigation": assured_irrigation,
                    "irrigation_protected_rainfall": irrigation_protected_rainfall,
                    "irrigated_delta_context": irrigated_delta_context,
                    "humid_coastal_irrigated_context": humid_coastal_context,
                    "irrigation_compensation_bonus": round(irrigation_support_bonus, 4),
                    "ph_score": round(ph_score, 4),
                    "npk_score": round(nutrient_score, 4),
                    "soil_score": round(soil_score, 4),
                    "climate_soil_score": round(climate_soil_score, 4),
                    "agronomic_viability": round(agronomic_viability, 4),
                    "ml_probability": round(float(ml_probability), 4),
                    "hard_climate_failures": climate_failures,
                },
                "reasons": reasons,
                "reason": summary_reason,
                "warnings": warnings,
                "profit": profit,
                "candidate_origin": {
                    "from_ml": crop in candidate_sources["ml_candidates"],
                    "from_exact_rule": crop in candidate_sources["exact_rule_candidates"],
                    "from_district_taluk_rule": crop in candidate_sources["district_taluk_rule_candidates"],
                    "from_district_rule": crop in candidate_sources["district_rule_candidates"],
                    "from_irrigation_priority": crop in candidate_sources["irrigation_priority_candidates"],
                    "from_tirunelveli_irrigation": crop in candidate_sources["tirunelveli_irrigation_candidates"],
                    "from_dryland_priority": crop in candidate_sources["dryland_priority_candidates"],
                },
            }
        )
        logger.debug(
            "recommendation_crop crop_name=%s normalized_crop_name=%s soil_score=%s water_score=%s rainfall_score=%s season_score=%s climate_failures=%s ml_probability=%s final_confidence=%s adjusted_yield=%s market_price=%s price_source=%s cost_per_acre=%s total_cost=%s revenue=%s profit=%s warnings=%s hidden_status=%s hide_reason=%s",
            canonical_crop_name(crop),
            crop,
            round(soil_score, 4),
            round(water_match_score, 4),
            round(rainfall_score, 4),
            round(season_score_value, 4),
            ",".join(climate_failures),
            round(float(ml_probability), 4),
            round(agronomic_confidence, 4),
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            " | ".join(warnings),
            False,
            "",
        )

    if os.getenv("ENABLE_TIMING_LOGS", "false").lower() == "true":
        logger.info(
            "timing step=agronomic_scoring request_id=%s duration_ms=%s elapsed_ms=%s candidates=%s",
            current_request_id(),
            round((time.perf_counter() - agronomic_start) * 1000, 2),
            round(request_elapsed_seconds() * 1000, 2),
            len(scored),
        )

    scored = sorted(
        scored,
        key=lambda row: (
            row.get("agronomic_viability", 0.0),
            row.get("agronomic_confidence", 0.0),
            row.get("climate_soil_score", 0.0),
        ),
        reverse=True,
    )
    profit_candidates = [
        item for item in scored
        if (
            item["agronomic_confidence"] >= MIN_RECOMMENDATION_CONFIDENCE
            and item.get("agronomic_viability", 0.0) >= 0.25
            and not item["reason_details"].get("severe_water_hard_block")
            and not item["reason_details"].get("severe_rainfall_mismatch")
        )
    ][:MAX_PROFIT_CANDIDATES]
    if len(profit_candidates) < min(MAX_PROFIT_CANDIDATES, len(scored)):
        selected = {item["crop"] for item in profit_candidates}
        for item in scored:
            if item["crop"] not in selected:
                profit_candidates.append(item)
                selected.add(item["crop"])
            if len(profit_candidates) >= min(MAX_PROFIT_CANDIDATES, len(scored)):
                break

    with timed_step("profit_calculation", logger, candidates=len(profit_candidates)):
        for item in profit_candidates:
            inputs = item["profit_inputs"]
            profit = calculate_crop_profit(
                crop=item["crop"],
                district=field_profile["district"],
                taluk=field_profile["taluk"],
                internal_tract=field_profile["internal_tract"],
                month=month,
                land_acres=land,
                effective_rainfall_mm=weather["effective_rainfall_mm"],
                rainfall_score=inputs["rainfall_score"],
                temp_score=inputs["temp_score"],
                humidity_score=inputs["humidity_score"],
                water_score=inputs["water_score"],
                season_score=inputs["season_score"],
                preferred_market=field_profile["taluk"],
                user_cost_overrides=getattr(payload, "user_cost_overrides", None),
                allow_live_market=os.getenv("ENABLE_LIVE_MARKET_IN_RECOMMEND", "false").lower() == "true",
            )
            item["profit"] = profit
            item["financial_risk_level"] = profit.get("financial_risk_level")
            if profit["total_profit"] <= 0 and item["agronomic_confidence"] >= MIN_RECOMMENDATION_CONFIDENCE:
                item["warnings"].append("Suitable crop but currently low profit.")


    scored = [item for item in profit_candidates if item.get("profit") is not None]

    # ── Final database suitability verification ───────────────────────────────
    # Runs AFTER profit calculation, BEFORE final scoring & ranking.
    # Acts as a safety/confidence layer: does not replace ML or agronomic logic.
    with timed_step("db_suitability_verification", logger, candidates=len(scored)):
        for item in scored:
            try:
                db_result = verify_recommended_crop_against_database(
                    crop_name=item["crop"],
                    district=field_profile["district"],
                    taluk=field_profile["taluk"],
                    internal_tract=field_profile["internal_tract"],
                    soil_type=field_profile["soil_type"],
                    month=month,
                )
            except Exception as exc:
                logger.warning("db_verification_error crop=%s error=%s", item["crop"], exc)
                db_result = {
                    "verified": True,
                    "verification_level": "state_only",
                    "rule_match_score": 0.40,
                    "yield_data_available": False,
                    "cost_data_available": False,
                    "price_data_available": False,
                    "confidence_bonus": 0.0,
                    "confidence_penalty": 0.05,
                    "warnings": ["Database verification could not be completed."],
                }

            item["database_verification"] = db_result

            # Apply confidence adjustment from DB verification
            bonus   = db_result["confidence_bonus"]
            penalty = db_result["confidence_penalty"]
            item["agronomic_confidence"] = max(
                0.0, min(1.0, item["agronomic_confidence"] + bonus - penalty)
            )

            level = db_result["verification_level"]

            # Add verification warnings to item warnings
            item["warnings"].extend(db_result["warnings"])

            # Attach verification level to reason_details for transparency
            item["reason_details"]["db_verification_level"] = level
            item["reason_details"]["db_rule_match_score"] = db_result["rule_match_score"]

            # Mark items that must be blocked from top 3
            if level == "not_supported":
                item["db_blocked"] = True
                item["recommendation_category"] = "Avoid Currently"
                item["final_score"] = item.get("final_score", 0.0) * 0.10  # heavily suppress
            elif level == "state_only":
                item["db_state_only"] = True
                # Will be allowed only as a last-resort fill-in
                item["final_score"] = item.get("final_score", 0.0) * 0.55
            elif level == "nearby_region":
                item["db_nearby_only"] = True
                # Allowed only if already strong enough on its own
                if item["agronomic_confidence"] < 0.65 or item["profit"].get("total_profit", 0) <= 0:
                    item["final_score"] = item.get("final_score", 0.0) * 0.70
            else:
                item["db_blocked"] = False
                item["db_state_only"] = False
                item["db_nearby_only"] = False
                if level in {"exact_tract", "taluk"}:
                    item["warnings"] = [
                        w for w in item["warnings"]
                        if w != "Confirmed by local crop rule database."
                    ]
                    item["warnings"].append("Confirmed by local crop rule database.")

    profits = [max(item["profit"]["total_profit"], 0) for item in scored] or [0]
    max_profit = max(profits) if profits else 0

    recommendations = []
    other_crops_checked = []
    profit_analysis = []
    for item in scored:
        profit_score = 0.0 if max_profit <= 0 else log1p(max(item["profit"]["total_profit"], 0)) / log1p(max_profit)
        if item["agronomic_confidence"] < 0.40:
            profit_score *= 0.35
        rainfall_failure = (
            item["reason_details"].get("rainfall_score", 1.0) <= SEVERE_RAINFALL_MISMATCH_SCORE
            or "rainfall" in item["reason_details"].get("hard_climate_failures", [])
        )
        severe_water_stress = item["reason_details"].get("water_stress_ratio", 1.0) <= SEVERE_WATER_STRESS_RATIO
        severe_season_mismatch = item["season_score"] < 0.40
        low_viability = item.get("agronomic_viability", 1.0) < AGRONOMIC_VIABILITY_FLOOR
        loss_making = item["profit"].get("profit_per_acre", item["profit"]["total_profit"]) < 0
        strong_reject = (
            item["ml_probability"] == 0.0
            and item["local_rule_score"] < 0.85
            and len(item["reason_details"]["hard_climate_failures"]) >= 2
        )
        viability_reject = rainfall_failure and (severe_water_stress or severe_season_mismatch or low_viability)
        if strong_reject:
            item["agronomic_confidence"] *= 0.55
            profit_score *= 0.20
        if rainfall_failure:
            profit_score *= 0.55
        if item["reason_details"].get("unsustainable_high_water_crop"):
            profit_score *= 0.35
        if loss_making:
            profit_score = 0.0
        item["profit_score"] = profit_score
        water_irrigation_score = max(
            item["water_sustainability_score"],
            item["reason_details"].get("effective_water_availability_score", 0.0) * 0.95,
        )
        item["final_score"] = (
            0.52 * item.get("agronomic_viability", item["agronomic_confidence"])
            + 0.20 * item["climate_soil_score"]
            + 0.14 * water_irrigation_score
            + 0.08 * item["local_rule_score"]
            + 0.04 * profit_score
            + 0.02 * item["ml_probability"]
        )
        item["reason_details"]["water_irrigation_rank_score"] = round(water_irrigation_score, 4)
        if rainfall_failure:
            item["final_score"] *= max(0.45, item["reason_details"].get("rainfall_penalty_multiplier", 0.45))
        if item["reason_details"].get("unsustainable_high_water_crop"):
            item["final_score"] *= 0.55 if not item["reason_details"].get("explicit_irrigation_surplus") else 0.80
        if item["reason_details"].get("severe_water_hard_block"):
            item["final_score"] *= 0.35
            item["warnings"].append("High water requirement.")
            item["warnings"].append("Not ideal under current rainfall.")
            item["warnings"].append("Requires assured irrigation.")
        if loss_making:
            item["final_score"] *= 0.52
            item["warnings"].append("Current economics indicate likely loss under present assumptions.")
            item["warnings"].append("Expected loss under current assumptions; not advised for top recommendations.")
        if item["agronomic_confidence"] < 0.40:
            item["final_score"] = min(item["final_score"], 0.42)
        if viability_reject:
            item["final_score"] *= 0.55
            item["warnings"].append("Use with caution because agronomic viability is standard for current rainfall, water stress, or season conditions.")
        item["profit_score"] = profit_score
        if strong_reject:
            item["final_score"] *= 0.65
            item["warnings"].append("Low support from ML, local rules, and climate checks; use with caution.")
        high_water_top3_block = (
            rainfall_failure
            and item["reason_details"].get("required_water_mm", 0.0) > HIGH_WATER_TOP3_THRESHOLD_MM
            and not item["reason_details"].get("explicit_irrigation_surplus")
        ) or item["reason_details"].get("severe_water_hard_block", False)
        if item["crop"] in HIGH_PROFIT_RISK_CROPS and (rainfall_failure or severe_water_stress):
            item["final_score"] *= 0.55
            item["warnings"].append("High-profit crop economics are unreliable under severe rainfall or water stress.")
        item["top3_blocked"] = high_water_top3_block
        if high_water_top3_block:
            item["final_score"] *= 0.55
            item["warnings"].append("High water requirement.")
            item["warnings"].append("Not ideal under current rainfall.")
            item["warnings"].append("Requires assured irrigation.")
        if low_viability and not strong_reject:
            item["warnings"].append("Agronomic viability is below the advisory floor for top recommendations.")
        item["recommendation_category"] = recommendation_category(
            confidence=item["agronomic_confidence"],
            agronomic_viability=item.get("agronomic_viability", 0.0),
            total_profit=item["profit"].get("profit_per_acre", item["profit"]["total_profit"]),
            rainfall_failure=rainfall_failure,
            unsustainable_high_water=item["reason_details"].get("unsustainable_high_water_crop", False),
            top3_blocked=high_water_top3_block or low_viability,
        )
        if loss_making or str(item["profit"].get("profit_status", "")).strip().lower() == "loss":
            item["recommendation_category"] = "High Risk"

    for item in scored:
        details = item.get("reason_details", {})
        local_rule_rank_bonus = _local_rule_origin_rank_bonus(item.get("candidate_origin", {}))
        if local_rule_rank_bonus > 0.0:
            item["final_score"] += local_rule_rank_bonus
            details["local_rule_origin_rank_bonus"] = round(local_rule_rank_bonus, 4)
        tirunelveli_irrigation_bonus = _tirunelveli_irrigation_rank_bonus(item, field_profile, weather, month)
        if tirunelveli_irrigation_bonus > 0.0:
            item["final_score"] += tirunelveli_irrigation_bonus
            details["tirunelveli_river_irrigation_rank_bonus"] = round(tirunelveli_irrigation_bonus, 4)
            item["warnings"].append("River or canal irrigation improves this crop's ranking in Tirunelveli.")
            if canonical_water_category(field_profile.get("water_availability_status")) == "Medium":
                item["warnings"].append("Irrigation support is only Medium, so water scheduling still needs caution.")
        if (
            _is_tirunelveli_garden_river_monsoon_context(field_profile, weather, month)
            and item["crop"] in TIRUNELVELI_RIVER_DRYLAND_DAMPEN_CROPS
        ):
            dryland_dampen = 0.58 if not _is_non_loss_making(item) else 0.74
            item["final_score"] *= dryland_dampen
            details["tirunelveli_river_dryland_dampen"] = round(dryland_dampen, 4)
            item["warnings"].append("River irrigation in garden land reduces dryland crop priority.")
        cuddalore_coastal_tank_bonus = _cuddalore_coastal_tank_rank_bonus(item, field_profile, month)
        if cuddalore_coastal_tank_bonus > 0.0:
            item["final_score"] += cuddalore_coastal_tank_bonus
            details["cuddalore_coastal_tank_rank_bonus"] = round(cuddalore_coastal_tank_bonus, 4)
            item["warnings"].append("Northeast monsoon tank or coastal irrigation improves this locally supported crop's ranking.")
        irrigated_context_bonus = _irrigated_context_rank_bonus(item, field_profile, weather)
        if irrigated_context_bonus > 0.0:
            item["final_score"] += irrigated_context_bonus
            details["irrigated_context_local_rank_bonus"] = round(irrigated_context_bonus, 4)
            item["warnings"].append("Local irrigation context improves this crop's ranking.")
        if (
            _is_irrigated_balancing_context(field_profile, weather)
            and item["crop"] in IRRIGATED_CONTEXT_ML_ONLY_DRY_CROPS
            and bool(item.get("candidate_origin", {}).get("from_ml"))
            and not _is_local_rule_candidate(item)
        ):
            ml_only_dry_dampen = 0.82
            item["final_score"] *= ml_only_dry_dampen
            details["irrigated_context_ml_only_dry_dampen"] = round(ml_only_dry_dampen, 4)
            item["warnings"].append("ML-only dry crop priority is reduced because local irrigation support exists.")
        if details.get("irrigated_delta_context"):
            delta_rank_bonus = 0.0
            origin = item.get("candidate_origin", {})
            has_local_rule_support = (
                bool(origin.get("from_exact_rule"))
                or bool(origin.get("from_district_taluk_rule"))
                or bool(origin.get("from_district_rule"))
            )
            if item["crop"] in IRRIGATED_DELTA_CROPS:
                delta_rank_bonus = {
                    "rice": 0.36,
                    "sugarcane": 0.26,
                    "banana": 0.20,
                    "coconut": 0.18,
                }.get(item["crop"], 0.0)
                if origin.get("from_district_taluk_rule"):
                    delta_rank_bonus += 0.12
                elif origin.get("from_district_rule"):
                    delta_rank_bonus += 0.08
                if item["crop"] == "rice" and item["local_rule_score"] >= 0.80:
                    delta_rank_bonus += 0.12
                if item["crop"] == "rice" and item["agronomic_confidence"] >= 0.60:
                    delta_rank_bonus += 0.06
                item["warnings"].append("Assured delta irrigation improves this crop's ranking.")
            else:
                ml_only = bool(origin.get("from_ml")) and not has_local_rule_support
                if item["crop"] in DELTA_DRYLAND_DAMPEN_CROPS:
                    item["final_score"] *= 0.68
                    item["warnings"].append("Dryland crop priority is reduced because canal irrigation supports water-intensive delta crops.")
                if ml_only:
                    dampen = 0.62 if item["crop"] in DELTA_ML_ONLY_DAMPEN_CROPS else 0.78
                    if item["agronomic_confidence"] >= 0.75:
                        dampen = max(dampen, 0.88)
                    item["final_score"] *= dampen
                    item["warnings"].append("ML-only crop is ranked lower because local delta crop rules do not support it strongly.")
            item["final_score"] += delta_rank_bonus
            item["reason_details"]["delta_irrigation_rank_bonus"] = round(delta_rank_bonus, 4)
        if details.get("humid_coastal_irrigated_context"):
            coastal_bonus = 0.0
            if item["crop"] in HUMID_COASTAL_CROPS:
                coastal_bonus = {
                    "coconut": 0.16,
                    "banana": 0.14,
                    "rice": 0.10,
                    "tapioca": 0.08,
                }.get(item["crop"], 0.0)
                if item["crop"] == "rice" and item.get("local_rule_score", 0.0) >= 0.80:
                    coastal_bonus += 0.08
                item["warnings"].append("Humid coastal irrigation improves this crop's ranking.")
            elif item["crop"] == "maize" and item.get("local_rule_score", 0.0) <= 0.40:
                item["final_score"] *= 0.82
                item["warnings"].append("Maize has standard local rule support in this humid irrigated context.")
            item["final_score"] += coastal_bonus
            item["reason_details"]["humid_coastal_rank_bonus"] = round(coastal_bonus, 4)
        if _is_dryland_context(field_profile, weather):
            low_or_medium_borewell = (
                "borewell" in str(field_profile.get("primary_water_source") or "").strip().lower()
                and canonical_water_category(field_profile.get("water_availability_status")) in {"Low", "Medium"}
            )
            if low_or_medium_borewell and item["crop"] in DRYLAND_TOLERANT_CROPS:
                item["warnings"].append("Best available option, but risky due to low rainfall.")
            if low_or_medium_borewell and item["crop"] in HIGH_WATER_INTENSIVE_CROPS:
                item["final_score"] *= 0.70
                item["warnings"].append("High-water crop is risky without high irrigation availability.")

    _apply_hill_vegetable_preference(scored, field_profile)

    ranked = sorted(
        scored,
        key=lambda row: (
            row["profit"].get("total_profit", 0.0),
            row["final_score"],
            row.get("agronomic_confidence", 0.0),
        ),
        reverse=True,
    )
    safe_ranked = []
    for item in ranked:
        caution_reasons = []
        if item["agronomic_confidence"] < MIN_RECOMMENDATION_CONFIDENCE:
            caution_reasons.append("agronomic_confidence_below_0_45")
        if item.get("reason_details", {}).get("severe_rainfall_mismatch"):
            caution_reasons.append("severe_rainfall_mismatch")
        if item.get("reason_details", {}).get("severe_water_hard_block"):
            caution_reasons.append("severe_water_stress_ratio")
        if item.get("top3_blocked"):
            caution_reasons.append("high_water_caution")
        if item.get("final_score", 0.0) < STRICT_MIN_FINAL_SCORE:
            caution_reasons.append("final_score_below_standard")
        if item["profit"].get("total_profit", 0.0) < 0 or item["profit"].get("profit_per_acre", item["profit"].get("total_profit", 0.0)) < 0:
            caution_reasons.append("loss_making")
        item["caution_reasons"] = caution_reasons
        has_good_irrigation_support = (
            item.get("reason_details", {}).get("high_assurance_irrigation")
            or item.get("reason_details", {}).get("irrigated_delta_context")
            or item.get("reason_details", {}).get("humid_coastal_irrigated_context")
        )
        has_severe_hard_climate_failure = len(item.get("reason_details", {}).get("hard_climate_failures", [])) >= 2
        if (
            item["agronomic_confidence"] >= MIN_RECOMMENDATION_CONFIDENCE
            and not has_severe_hard_climate_failure
            and (has_good_irrigation_support or not item.get("reason_details", {}).get("severe_rainfall_mismatch"))
        ):
            safe_ranked.append(item)
    below_threshold_fallback_used = len(safe_ranked) == 0 and len(ranked) > 0
    if below_threshold_fallback_used:
        for item in ranked[:3]:
            item["warnings"].append("These are the best available options, but conditions are risky.")
            if item.get("recommendation_category") == "Recommended":
                item["recommendation_category"] = "Moderate Risk"
    # ── DB gating: remove "not_supported" crops from selection pool ─────────────
    # They will appear only in other_crops_checked with category "Avoid Currently".
    selection_base = [item for item in ranked if not item.get("db_blocked")]

    # Enforce "state_only" last-resort rule:
    # state_only crops can only fill a top-3 slot if fewer than 3 locally-supported crops exist.
    locally_supported = [
        item for item in selection_base
        if not item.get("db_state_only") and not item.get("db_nearby_only")
    ]
    if len(locally_supported) >= 3:
        selection_base_primary = locally_supported
    else:
        state_only_items = [item for item in selection_base if item.get("db_state_only")]
        for s in state_only_items:
            if s.get("recommendation_category") not in {"High Risk", "Avoid Currently"}:
                s["recommendation_category"] = "Moderate Risk"
        selection_base_primary = (
            locally_supported
            + [item for item in selection_base if item.get("db_nearby_only")]
            + state_only_items
        )

    if _is_hill_context(field_profile):
        top = _hill_vegetable_selection(selection_base_primary, field_profile, limit=3)
    elif is_tirunelveli_river_irrigated_context(field_profile, weather):
        top = _tirunelveli_irrigated_mix_selection(selection_base_primary, field_profile, weather, month, limit=3)
    elif _is_irrigated_balancing_context(field_profile, weather):
        top = _irrigated_context_selection(selection_base_primary, field_profile, weather, limit=3)
    elif _is_dryland_context(field_profile, weather):
        top = _diverse_recommendation_selection(selection_base_primary, limit=3)
    else:
        top = selection_base_primary[:3]

    # ── Skip negative or zero-profit crops from top 3 ─────────────────────────
    # If any of the selected top crops has total_profit <= 0, replace it with
    # the next-best crop (by final_score) that has a positive profit.
    advised_crop_keys = {item["crop"] for item in top}
    reserve_pool = [
        item for item in ranked
        if item["crop"] not in advised_crop_keys
        and item.get("profit") is not None
        and item["profit"].get("total_profit", 0) > 0
    ]
    filtered_top = []
    reserve_idx = 0
    for item in top:
        profit_val = item["profit"].get("total_profit", 0) if item.get("profit") else 0
        if profit_val <= 0:
            # Try to swap in the next reserve crop with positive profit
            while reserve_idx < len(reserve_pool):
                candidate = reserve_pool[reserve_idx]
                reserve_idx += 1
                if candidate["crop"] not in {i["crop"] for i in filtered_top}:
                    candidate["warnings"].append(
                        "Substituted because a higher-ranked crop had negative or zero estimated profit."
                    )
                    filtered_top.append(candidate)
                    break
            else:
                # No positive-profit reserve found — keep original to avoid empty slots
                filtered_top.append(item)
        else:
            filtered_top.append(item)
    top = filtered_top
    for rank, item in enumerate(top, start=1):
        final_confidence = round(item["agronomic_confidence"], 4)
        farmer_explanation, tamil_ready_explanation = _farmer_explanation(item, month)
        simple_fields = _simple_farmer_fields(item, month)
        trust_message = _mandatory_trust_message(item)
        if trust_message:
            item["warnings"].append(trust_message)
        item["warnings"] = _clean_warnings(item["warnings"])
        db_ver = item.get("database_verification", {})
        recommendations.append(
            {
                "rank": rank,
                "crop": canonical_crop_name(item["crop"]),
                "final_score": round(item["final_score"], 4),
                "agronomic_confidence": final_confidence,
                "confidence": final_confidence,
                "confidence_percent": round(final_confidence * 100, 2),
                "confidence_band": confidence_band(final_confidence),
                "below_threshold": final_confidence < MIN_RECOMMENDATION_CONFIDENCE,
                "recommendation_category": item["recommendation_category"],
                "expected_profit": item["profit"]["total_profit"],
                "water_score": item["water_score"],
                "season_score": item["season_score"],
                "local_rule_score": item["local_rule_score"],
                "ml_probability": item["ml_probability"],
                "soil_match": item["soil_match"],
                "reasons": item["reasons"],
                "reason": item["reason"],
                "warnings": item["warnings"],
                "season_status": item["season_status"],
                "reason_details": item["reason_details"],
                "candidate_origin": item["candidate_origin"],
                "profit": item["profit"],
                "recommendation_strength": _recommendation_strength(final_confidence, item["final_score"], item["local_rule_score"]),
                "risk_level": _risk_level(item),
                "profit_risk": farmer_explanation.get("profit_risk"),
                "irrigation_dependency": _irrigation_dependency_label(item["crop"], item["water_score"], item["reason_details"].get("water_stress_ratio", 1.0)),
                "rainfall_dependency": _dependency_label(item["reason_details"].get("rainfall_score", 1.0), item["reason_details"].get("water_stress_ratio", 1.0)),
                "expected_water_requirement": item["reason_details"].get("required_water_mm"),
                "sowing_window": _sowing_window(month, item["season_score"]),
                "confidence_explanation": _confidence_explanation(item),
                **simple_fields,
                "farmer_explanation": farmer_explanation,
                "tamil_ready_explanation": tamil_ready_explanation,
                "database_verification": {
                    "verified":             db_ver.get("verified", True),
                    "verification_level":   db_ver.get("verification_level", "unknown"),
                    "rule_match_score":     db_ver.get("rule_match_score", 0.0),
                    "yield_data_available": db_ver.get("yield_data_available", False),
                    "cost_data_available":  db_ver.get("cost_data_available", False),
                    "price_data_available": db_ver.get("price_data_available", False),
                    "notes":                db_ver.get("warnings", []),
                },
            }
        )
        profit_row = dict(item["profit"])
        profit_row["rank"] = rank
        profit_analysis.append(profit_row)
        logger.debug(
            "top3_crop rank=%s crop_name=%s normalized_crop_name=%s soil_score=%s water_score=%s rainfall_score=%s season_score=%s climate_failures=%s ml_probability=%s final_confidence=%s adjusted_yield=%s market_price=%s price_source=%s cost_per_acre=%s total_cost=%s revenue=%s profit=%s warnings=%s",
            rank,
            canonical_crop_name(item["crop"]),
            item["crop"],
            item["soil_match"],
            item["water_score"],
            item["reason_details"].get("rainfall_score"),
            item["season_score"],
            ",".join(item["reason_details"].get("hard_climate_failures", [])),
            item["ml_probability"],
            final_confidence,
            item["profit"].get("adjusted_yield_qtl_per_acre"),
            item["profit"].get("market_price"),
            item["profit"].get("price_source"),
            item["profit"].get("cost_per_acre"),
            item["profit"].get("total_cost"),
            item["profit"].get("total_revenue"),
            item["profit"].get("total_profit"),
            " | ".join(item["warnings"]),
        )

    advised_crops = {item["crop"] for item in top}
    other_candidates = [
        item for item in ranked
        if item["crop"] not in advised_crops
    ]
    for item in other_candidates:
        final_confidence = round(item["agronomic_confidence"], 4)
        farmer_explanation, tamil_ready_explanation = _farmer_explanation(item, month)
        simple_fields = _simple_farmer_fields(item, month)
        trust_message = _mandatory_trust_message(item)
        if trust_message:
            item["warnings"].append(trust_message)
        item["warnings"] = _clean_warnings(item["warnings"])
        other_crops_checked.append(
            {
                "rank": len(other_crops_checked) + 1,
                "crop": canonical_crop_name(item["crop"]),
                "final_score": round(item["final_score"], 4),
                "agronomic_confidence": final_confidence,
                "confidence": final_confidence,
                "confidence_percent": round(final_confidence * 100, 2),
                "confidence_band": confidence_band(final_confidence),
                "below_threshold": final_confidence < MIN_RECOMMENDATION_CONFIDENCE,
                "recommendation_category": item["recommendation_category"],
                "expected_profit": item["profit"]["total_profit"],
                "water_score": item["water_score"],
                "season_score": item["season_score"],
                "local_rule_score": item["local_rule_score"],
                "ml_probability": item["ml_probability"],
                "soil_match": item["soil_match"],
                "reasons": item["reasons"],
                "reason": item["reason"],
                "warnings": item["warnings"],
                "season_status": item["season_status"],
                "reason_details": item["reason_details"],
                "candidate_origin": item["candidate_origin"],
                "profit": item["profit"],
                "recommendation_strength": _recommendation_strength(final_confidence, item["final_score"], item["local_rule_score"]),
                "risk_level": _risk_level(item),
                "profit_risk": farmer_explanation.get("profit_risk"),
                "irrigation_dependency": _irrigation_dependency_label(item["crop"], item["water_score"], item["reason_details"].get("water_stress_ratio", 1.0)),
                "rainfall_dependency": _dependency_label(item["reason_details"].get("rainfall_score", 1.0), item["reason_details"].get("water_stress_ratio", 1.0)),
                "expected_water_requirement": item["reason_details"].get("required_water_mm"),
                "sowing_window": _sowing_window(month, item["season_score"]),
                "confidence_explanation": _confidence_explanation(item),
                **simple_fields,
                "farmer_explanation": farmer_explanation,
                "tamil_ready_explanation": tamil_ready_explanation,
            }
        )

    input_quality = {
        "score": round(weather["source_confidence"], 2),
        "used_soil_defaults": not using_manual_profile,
        "weather_source": weather["source"],
        "rainfall_source": weather["rainfall_source"],
        "rainfall_confidence": round(weather["source_confidence"], 2),
        "irrigation_source": weather["irrigation_source"],
        "irrigation_source_confidence": round(weather["irrigation_source_confidence"], 2),
        "district_source": "geo_lookup",
        "location_supported": detected_location.get("location_supported", True),
        "location_warning": detected_location.get("location_warning"),
        "district_hint_used": detected_location.get("district_hint_used", False),
        "district_hint_matched": detected_location.get("district_hint_matched", False),
        "recommendation_confidence_threshold": round(MIN_RECOMMENDATION_CONFIDENCE, 2),
        "below_threshold_fallback_used": below_threshold_fallback_used,
    }
    record_id = None
    if os.getenv("PERSIST_RECOMMENDATIONS_SYNC", "false").lower() == "true":
        with timed_step("database_persistence", logger):
            record_id = save_prediction_record(
                payload=payload,
                month=month,
                land=land,
                field_profile=field_profile,
                weather=weather,
                recommendations=recommendations,
                profit_analysis=profit_analysis,
                input_quality=input_quality,
            )
            for item in top:
                log_profit_calculation(
                    recommendation_id=record_id,
                    district=field_profile["district"],
                    taluk=field_profile["taluk"],
                    internal_tract=field_profile["internal_tract"],
                    land_acres=land,
                    profit_payload=item["profit"],
                )
    else:
        if os.getenv("ENABLE_TIMING_LOGS", "false").lower() == "true":
            logger.info(
                "timing step=database_persistence request_id=%s duration_ms=0 elapsed_ms=%s skipped=true",
                current_request_id(),
                round(request_elapsed_seconds() * 1000, 2),
            )

    trust_advisory = None
    if not recommendations:
        trust_advisory = "Currently not ideal for safe cultivation. Consider short-duration dryland crops or wait for improved rainfall."
    else:
        advisory_messages = [
            message
            for recommendation in recommendations
            for message in recommendation.get("warnings", [])
            if message.startswith("Currently not ideal")
        ]
        trust_advisory = advisory_messages[0] if advisory_messages else None

    return {
        "detected_location": {
            "district": field_profile["district"],
            "taluk": field_profile["taluk"],
            "internal_tract": field_profile["internal_tract"],
            "distance_km": field_profile["distance_km"],
            "location_supported": detected_location.get("location_supported", True),
            "location_warning": detected_location.get("location_warning"),
            "district_hint_used": detected_location.get("district_hint_used", False),
            "district_hint_matched": detected_location.get("district_hint_matched", False),
        },
        "detected_soil": {
            "soil_type": field_profile["soil_type"],
            "n": round(field_profile["n"], 2),
            "p": round(field_profile["p"], 2),
            "k": round(field_profile["k"], 2),
            "ph": round(field_profile["ph"], 2),
        },
        "detected_water": {
            "primary_water_source": field_profile["primary_water_source"],
            "water_availability_status": field_profile["water_availability_status"],
        },
        "weather": {
            "temperature": weather["temperature"],
            "humidity": weather["humidity"],
            "live_rainfall": weather["live_rainfall_mm"],
            "rainfall_baseline": weather["rainfall_baseline_mm"],
            "recent_rainfall": weather["recent_rainfall_mm"],
            "irrigation_bonus_mm": weather["irrigation_bonus_mm"],
            "adjusted_irrigation_bonus_mm": weather["adjusted_irrigation_bonus_mm"],
            "effective_rainfall": weather["effective_rainfall_mm"],
            "rainfall_source": weather["rainfall_source"],
            "irrigation_source": weather["irrigation_source"],
            "irrigation_source_confidence": weather["irrigation_source_confidence"],
            "monsoon_phase": weather.get("monsoon_phase"),
            "monsoon_sensitivity": weather.get("monsoon_sensitivity"),
            "rainfall_weighting": weather.get("rainfall_weighting"),
            "source": weather["source"],
        },
        "context": {
            "district": field_profile["district"],
            "taluk": field_profile["taluk"],
            "internal_tract": field_profile["internal_tract"],
            "month": month_label(month),
            "temperature": weather["temperature"],
            "humidity": weather["humidity"],
            "live_rainfall": weather["live_rainfall_mm"],
            "rainfall_baseline": weather["rainfall_baseline_mm"],
            "recent_rainfall": weather["recent_rainfall_mm"],
            "irrigation_bonus_mm": weather["irrigation_bonus_mm"],
            "adjusted_irrigation_bonus_mm": weather["adjusted_irrigation_bonus_mm"],
            "effective_rainfall": weather["effective_rainfall_mm"],
            "rainfall": weather["effective_rainfall_mm"],
            "rainfall_source": weather["rainfall_source"],
            "irrigation_source": weather["irrigation_source"],
            "irrigation_source_confidence": weather["irrigation_source_confidence"],
            "monsoon_phase": weather.get("monsoon_phase"),
            "monsoon_sensitivity": weather.get("monsoon_sensitivity"),
            "rainfall_weighting": weather.get("rainfall_weighting"),
            "weather_source": weather["source"],
            "distance_km": field_profile["distance_km"],
            "location_supported": detected_location.get("location_supported", True),
            "location_warning": detected_location.get("location_warning"),
            "primary_water_source": field_profile["primary_water_source"],
            "water_availability_status": field_profile["water_availability_status"],
        },
        "effective_inputs": {
            "soil_type": field_profile["soil_type"],
            "district_soil_type": detected_location["soil_type"],
            "N": round(field_profile["n"], 2),
            "P": round(field_profile["p"], 2),
            "K": round(field_profile["k"], 2),
            "ph": round(field_profile["ph"], 2),
            "temperature": weather["temperature"],
            "humidity": weather["humidity"],
            "live_rainfall": weather["live_rainfall_mm"],
            "rainfall_baseline": weather["rainfall_baseline_mm"],
            "recent_rainfall": weather["recent_rainfall_mm"],
            "irrigation_bonus_mm": weather["irrigation_bonus_mm"],
            "adjusted_irrigation_bonus_mm": weather["adjusted_irrigation_bonus_mm"],
            "monsoon_phase": weather.get("monsoon_phase"),
            "monsoon_sensitivity": weather.get("monsoon_sensitivity"),
            "effective_rainfall": weather["effective_rainfall_mm"],
            "rainfall": weather["effective_rainfall_mm"],
            "land_size": round(land, 4),
            "water_needed_mm_per_season": round(estimated_water_needed, 2),
            "primary_water_source": field_profile["primary_water_source"],
            "water_availability_status": field_profile["water_availability_status"],
        },
        "input_quality": input_quality,
        "candidate_sources": candidate_sources,
        "recommendations": recommendations,
        "other_crops_checked": other_crops_checked,
        "profit_analysis": profit_analysis,
        "record_id": record_id,
        "trust_advisory": trust_advisory,
        "model_metadata": load_artifact_metadata(),
    }
