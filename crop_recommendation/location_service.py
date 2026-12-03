from math import asin, cos, radians, sin, sqrt
from functools import lru_cache
import re
from typing import Optional

import pandas as pd

from .cache_backend import cache_get_json, cache_set_json
from .database import dataset_engine
from .metrics import increment


EARTH_RADIUS_KM = 6371.0
MAX_SUPPORTED_DISTANCE_KM = 75.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1_rad, lon1_rad, lat2_rad, lon2_rad = map(radians, [lat1, lon1, lat2, lon2])
    d_lat = lat2_rad - lat1_rad
    d_lon = lon2_rad - lon1_rad
    a = sin(d_lat / 2) ** 2 + cos(lat1_rad) * cos(lat2_rad) * sin(d_lon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


@lru_cache(maxsize=1)
def load_geo_lookup_frame() -> pd.DataFrame:
    frame = pd.read_sql_table("geo_lookup", dataset_engine)
    return frame


def clear_geo_cache():
    load_geo_lookup_frame.cache_clear()


def normalize_district_hint(value: Optional[str]) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"\s+district$", "", text)
    return text.strip()


def is_district_match(row_district: str, hint: str) -> bool:
    norm_row = normalize_district_hint(row_district)
    norm_hint = normalize_district_hint(hint)
    if not norm_row or not norm_hint:
        return False
    if norm_row == norm_hint:
        return True
    hint_parts = [p.strip() for p in re.split(r'[,/;\s]+', norm_hint) if p.strip()]
    if norm_row in hint_parts:
        return True
    if norm_row in norm_hint or norm_hint in norm_row:
        return True
    return False


def find_nearest_location(latitude: float, longitude: float, district_hint: Optional[str] = None) -> dict:
    cache_key = f"location:{round(latitude, 4)}:{round(longitude, 4)}:{normalize_district_hint(district_hint)}"
    cached = cache_get_json(cache_key)
    if cached:
        increment("location_cache_hit")
        return cached
    increment("location_cache_miss")
    frame = load_geo_lookup_frame().copy()
    district_hint_matched = False
    if district_hint:
        hinted = frame[frame["district"].apply(lambda d: is_district_match(d, district_hint))]
        if not hinted.empty:
            frame = hinted.copy()
            district_hint_matched = True
    frame["distance_km"] = frame.apply(
        lambda row: haversine_km(latitude, longitude, float(row["approx_latitude"]), float(row["approx_longitude"])),
        axis=1,
    )
    row = frame.nsmallest(1, "distance_km").iloc[0]
    distance_km = round(float(row["distance_km"]), 3)
    location_supported = distance_km <= MAX_SUPPORTED_DISTANCE_KM
    location_warning = None
    if not location_supported:
        location_warning = (
            f"Nearest supported farm context is {distance_km} km away. "
            "Recommendation uses the closest available district profile."
        )
    elif district_hint and not district_hint_matched:
        location_warning = "District hint did not match lookup data. Recommendation uses the nearest available district profile."
    result = {
        "district": row["district"],
        "taluk": row["taluk"],
        "internal_tract": row["internal_tract"],
        "distance_km": distance_km,
        "location_supported": location_supported,
        "location_warning": location_warning,
        "district_hint_used": bool(district_hint),
        "district_hint_matched": district_hint_matched,
        "soil_type": row["dominant_soil_type"],
        "n": float(row["baseline_n_kg_ha"]),
        "p": float(row["baseline_p_kg_ha"]),
        "k": float(row["baseline_k_kg_ha"]),
        "ph": float(row["baseline_ph"]),
        "primary_water_source": row["primary_water_source"],
        "water_availability_status": row["water_availability_status"],
    }

    # ── Try to upgrade NPK to soil-specific from rules ──
    try:
        from .database import MainSessionLocal
        from .models import CropRule
        from sqlalchemy import func
        with MainSessionLocal() as session:
            rule = session.query(CropRule).filter(
                func.lower(CropRule.district) == row["district"].lower(),
                func.lower(CropRule.soil_type) == row["dominant_soil_type"].lower()
            ).first()
            if rule and rule.n_value is not None:
                result["n"] = float(rule.n_value)
                result["p"] = float(rule.p_value)
                result["k"] = float(rule.k_value)
                if rule.ph: result["ph"] = float(rule.ph)
    except Exception:
        pass

    cache_set_json(cache_key, result, 60 * 60 * 24)
    return result
