from functools import lru_cache
import hashlib
import logging
from typing import Dict, Optional, Tuple

import pandas as pd
import requests

from .cache_backend import cache_get_json, cache_set_json
from .database import dataset_engine
from .metrics import increment, observe_latency
from .performance import timed_step
from .rainfall_baselines import get_rainfall_baseline, monsoon_phase, monsoon_sensitivity


logger = logging.getLogger(__name__)
WEATHER_CACHE_TTL_SECONDS = 60 * 30
WEATHER_REQUEST_TIMEOUT_SECONDS = 3
WEATHER_RETRY_COUNT = 1

DRYLAND_GROUNDWATER_RELIABILITY = {
    "coimbatore": 1.0,
    "erode": 0.95,
    "dindigul": 0.90,
    "tiruppur": 0.82,
    "karur": 0.78,
    "salem": 0.76,
}


@lru_cache(maxsize=1)
def load_training_defaults() -> Dict[str, float]:
    frame = pd.read_sql_table("ml_training_data", dataset_engine)
    return {
        "temperature": float(frame["temperature_c"].median()),
        "humidity": float(frame["humidity_percent"].median()),
        "rainfall": float(frame["rainfall_mm"].median()),
    }


def clear_weather_cache():
    load_training_defaults.cache_clear()


def _sum_recent_rainfall(daily: dict) -> Optional[float]:
    values = daily.get("precipitation_sum") or []
    if not values:
        return None
    try:
        # Use up to the trailing 7 daily totals when the API provides past days.
        return round(float(sum(float(value) for value in values[-7:])), 2)
    except Exception:
        return None


def _district_groundwater_reliability(district: Optional[str]) -> float:
    district_key = str(district or "").strip().lower()
    return float(DRYLAND_GROUNDWATER_RELIABILITY.get(district_key, 0.70))


def _irrigation_source_details(
    primary_water_source: Optional[str],
    water_availability_status: Optional[str] = None,
    district: Optional[str] = None,
) -> Tuple[float, float, str]:
    source_text = str(primary_water_source or "").strip().lower()
    if any(token in source_text for token in ("canal", "river", "delta")):
        return 120.0, 1.0, "canal_river_delta"
    if "borewell" in source_text:
        water_status = str(water_availability_status or "").strip().lower()
        reliability = _district_groundwater_reliability(district)
        if water_status.startswith("h"):
            if reliability >= 0.95:
                return 130.0, 0.95, "borewell_high_capacity"
            if reliability >= 0.80:
                return 105.0, 0.88, "borewell_reliable"
            return 90.0, 0.82, "borewell_moderate"
        if water_status.startswith("m"):
            if reliability >= 0.85:
                return 82.0, 0.80, "borewell_moderate"
            return 65.0, 0.74, "borewell_limited"
        if reliability >= 0.85:
            return 58.0, 0.68, "borewell_limited"
        return 45.0, 0.62, "borewell_low_reliability"
    if any(token in source_text for token in ("tank", "reservoir")):
        return 55.0, 0.75, "tank_reservoir"
    if "rainfed" in source_text:
        return 0.0, 0.50, "rainfed"
    return 0.0, 0.60, "unknown"


def _water_availability_multiplier(water_availability_status: Optional[str]) -> float:
    status_text = str(water_availability_status or "").strip().lower()
    if status_text.startswith("h"):
        return 1.0
    if status_text.startswith("m"):
        return 0.7
    return 0.3


def _build_effective_rainfall(
    baseline_mm: Optional[float],
    baseline_scope: str,
    recent_rainfall_mm: Optional[float],
    live_rainfall_mm: float,
    primary_water_source: Optional[str],
    water_availability_status: Optional[str],
    district: Optional[str] = None,
    month: Optional[int] = None,
) -> dict:
    irrigation_bonus_mm, irrigation_source_confidence, irrigation_source = _irrigation_source_details(
        primary_water_source,
        water_availability_status=water_availability_status,
        district=district,
    )
    availability_multiplier = _water_availability_multiplier(water_availability_status)
    adjusted_irrigation_bonus_mm = irrigation_bonus_mm * availability_multiplier

    resolved_month = int(month or 1)
    phase = monsoon_phase(resolved_month)
    monsoon_factor = monsoon_sensitivity(district, resolved_month)
    baseline_weight = 0.72 if phase in {"southwest_monsoon", "northeast_monsoon"} else 0.82
    recent_weight = 0.22 if phase in {"southwest_monsoon", "northeast_monsoon"} else 0.12
    live_weight = 1.0 - baseline_weight - recent_weight

    if baseline_mm is not None and recent_rainfall_mm is not None:
        return {
            "rainfall_baseline_mm": round(float(baseline_mm), 2),
            "recent_rainfall_mm": round(float(recent_rainfall_mm), 2),
            "irrigation_bonus_mm": round(irrigation_bonus_mm, 2),
            "adjusted_irrigation_bonus_mm": round(adjusted_irrigation_bonus_mm, 2),
            "effective_rainfall_mm": round(
                (baseline_weight * baseline_mm) + (recent_weight * recent_rainfall_mm) + (live_weight * live_rainfall_mm) + adjusted_irrigation_bonus_mm,
                2,
            ),
            "rainfall_source": f"{baseline_scope}_baseline_recent_live_weighted",
            "source_confidence": 1.0 if baseline_scope in {"district", "taluk"} else 0.75,
            "irrigation_source": irrigation_source,
            "irrigation_source_confidence": irrigation_source_confidence,
            "water_availability_multiplier": availability_multiplier,
            "monsoon_phase": phase,
            "monsoon_sensitivity": round(monsoon_factor, 3),
            "rainfall_weighting": {"baseline": baseline_weight, "recent": recent_weight, "live": live_weight},
        }
    if baseline_mm is not None:
        return {
            "rainfall_baseline_mm": round(float(baseline_mm), 2),
            "recent_rainfall_mm": None,
            "irrigation_bonus_mm": round(irrigation_bonus_mm, 2),
            "adjusted_irrigation_bonus_mm": round(adjusted_irrigation_bonus_mm, 2),
            "effective_rainfall_mm": round((0.85 * baseline_mm) + (0.15 * live_rainfall_mm) + adjusted_irrigation_bonus_mm, 2),
            "rainfall_source": f"{baseline_scope}_baseline_weighted",
            "source_confidence": 0.92 if baseline_scope in {"district", "taluk"} else 0.75,
            "irrigation_source": irrigation_source,
            "irrigation_source_confidence": irrigation_source_confidence,
            "water_availability_multiplier": availability_multiplier,
            "monsoon_phase": phase,
            "monsoon_sensitivity": round(monsoon_factor, 3),
            "rainfall_weighting": {"baseline": 0.85, "recent": 0.0, "live": 0.15},
        }
    return {
        "rainfall_baseline_mm": None,
        "recent_rainfall_mm": None,
        "irrigation_bonus_mm": round(irrigation_bonus_mm, 2),
        "adjusted_irrigation_bonus_mm": round(adjusted_irrigation_bonus_mm, 2),
        "effective_rainfall_mm": round(float(live_rainfall_mm) + (adjusted_irrigation_bonus_mm * 0.5), 2),
        "rainfall_source": "live_only",
        "source_confidence": 0.55,
        "irrigation_source": irrigation_source,
        "irrigation_source_confidence": irrigation_source_confidence,
        "water_availability_multiplier": availability_multiplier,
        "monsoon_phase": phase,
        "monsoon_sensitivity": round(monsoon_factor, 3),
        "rainfall_weighting": {"baseline": 0.0, "recent": 0.0, "live": 1.0},
    }


def get_weather(
    latitude: float,
    longitude: float,
    district: Optional[str] = None,
    month: Optional[int] = None,
    primary_water_source: Optional[str] = None,
    water_availability_status: Optional[str] = None,
    taluk: Optional[str] = None,
) -> dict:
    defaults = load_training_defaults()
    resolved_month = int(month or 1)
    baseline_mm, baseline_scope = get_rainfall_baseline(district, resolved_month, taluk=taluk)
    cache_key = "weather:" + hashlib.sha256(
        "|".join(
            [
                str(round(latitude, 3)),
                str(round(longitude, 3)),
                str(district or ""),
                str(taluk or ""),
                str(resolved_month),
                str(primary_water_source or ""),
                str(water_availability_status or ""),
            ]
        ).encode("utf-8")
    ).hexdigest()
    cached = cache_get_json(cache_key)
    if cached:
        increment("weather_cache_hit")
        return cached
    increment("weather_cache_miss")
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={latitude}&longitude={longitude}"
        "&current=temperature_2m,relative_humidity_2m,precipitation"
        "&daily=precipitation_sum&past_days=7&forecast_days=1&timezone=auto"
    )
    try:
        data = None
        last_error = None
        for attempt in range(WEATHER_RETRY_COUNT):
            try:
                import time

                start = time.perf_counter()
                with timed_step("weather_fetch", logger, district=district, month=resolved_month):
                    response = requests.get(url, timeout=WEATHER_REQUEST_TIMEOUT_SECONDS)
                observe_latency("weather_api", time.perf_counter() - start)
                response.raise_for_status()
                data = response.json()
                break
            except Exception as exc:
                last_error = exc
                increment("weather_api_retry")
        if data is None:
            raise RuntimeError(last_error or "weather API failed")
        current = data.get("current", {})
        daily = data.get("daily", {})
        live_rainfall_mm = float(current.get("precipitation", defaults["rainfall"]))
        recent_rainfall_mm = _sum_recent_rainfall(daily)
        rainfall_context = _build_effective_rainfall(
            baseline_mm=baseline_mm,
            baseline_scope=baseline_scope,
            recent_rainfall_mm=recent_rainfall_mm,
            live_rainfall_mm=live_rainfall_mm,
            primary_water_source=primary_water_source,
            water_availability_status=water_availability_status,
            district=district,
            month=resolved_month,
        )
        result = {
            "temperature": round(float(current.get("temperature_2m", defaults["temperature"])), 2),
            "humidity": round(float(current.get("relative_humidity_2m", defaults["humidity"])), 2),
            "live_rainfall_mm": round(live_rainfall_mm, 2),
            **rainfall_context,
            "source": "live",
        }
        cache_set_json(cache_key, result, WEATHER_CACHE_TTL_SECONDS)
        return result
    except Exception:
        logger.warning("Weather lookup degraded to fallback for district=%s month=%s", district, resolved_month)
        increment("weather_fallback")
        live_rainfall_mm = round(defaults["rainfall"], 2)
        rainfall_context = _build_effective_rainfall(
            baseline_mm=baseline_mm,
            baseline_scope=baseline_scope,
            recent_rainfall_mm=None,
            live_rainfall_mm=live_rainfall_mm,
            primary_water_source=primary_water_source,
            water_availability_status=water_availability_status,
            district=district,
            month=resolved_month,
        )
        result = {
            "temperature": round(defaults["temperature"], 2),
            "humidity": round(defaults["humidity"], 2),
            "live_rainfall_mm": live_rainfall_mm,
            **rainfall_context,
            "source": "fallback",
        }
        cache_set_json(cache_key, result, WEATHER_CACHE_TTL_SECONDS // 2)
        return result
