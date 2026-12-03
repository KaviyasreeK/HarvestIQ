from __future__ import annotations

from typing import Dict, Optional, Tuple
import re


STATE_MONTHLY_RAINFALL_MM: Dict[int, float] = {
    1: 25.0,
    2: 18.0,
    3: 20.0,
    4: 42.0,
    5: 63.0,
    6: 48.0,
    7: 52.0,
    8: 58.0,
    9: 78.0,
    10: 182.0,
    11: 168.0,
    12: 74.0,
}

WESTERN_DRY = {1: 0.32, 2: 0.45, 3: 0.78, 4: 1.05, 5: 1.12, 6: 0.72, 7: 0.84, 8: 0.86, 9: 0.96, 10: 0.88, 11: 0.72, 12: 0.55}
WESTERN_WET = {1: 0.45, 2: 0.55, 3: 0.78, 4: 1.00, 5: 1.15, 6: 1.25, 7: 1.35, 8: 1.30, 9: 1.10, 10: 0.90, 11: 0.78, 12: 0.62}
DELTA_NE = {1: 0.82, 2: 0.65, 3: 0.65, 4: 0.78, 5: 0.85, 6: 0.62, 7: 0.72, 8: 0.86, 9: 0.98, 10: 1.35, 11: 1.42, 12: 1.22}
COASTAL_NE = {1: 0.95, 2: 0.75, 3: 0.70, 4: 0.78, 5: 0.86, 6: 0.58, 7: 0.65, 8: 0.75, 9: 0.92, 10: 1.55, 11: 1.65, 12: 1.35}
SOUTH_DRY = {1: 0.45, 2: 0.55, 3: 0.75, 4: 0.95, 5: 1.05, 6: 0.70, 7: 0.78, 8: 0.85, 9: 1.05, 10: 1.18, 11: 1.10, 12: 0.78}
NORTH_INTERIOR = {1: 0.50, 2: 0.60, 3: 0.70, 4: 0.85, 5: 0.95, 6: 0.82, 7: 0.92, 8: 1.00, 9: 1.10, 10: 1.22, 11: 1.10, 12: 0.78}


def _scaled_profile(multipliers: Dict[int, float]) -> Dict[int, float]:
    return {month: round(STATE_MONTHLY_RAINFALL_MM[month] * multipliers[month], 2) for month in STATE_MONTHLY_RAINFALL_MM}


DISTRICT_MONTHLY_RAINFALL_MM: Dict[str, Dict[int, float]] = {
    "ariyalur": _scaled_profile(DELTA_NE),
    "chengalpattu": _scaled_profile(COASTAL_NE),
    "chennai": _scaled_profile(COASTAL_NE),
    "coimbatore": {1: 8.0, 2: 10.0, 3: 18.0, 4: 45.0, 5: 70.0, 6: 35.0, 7: 45.0, 8: 50.0, 9: 75.0, 10: 160.0, 11: 120.0, 12: 35.0},
    "cuddalore": _scaled_profile(COASTAL_NE),
    "dharmapuri": _scaled_profile(NORTH_INTERIOR),
    "dindigul": _scaled_profile(SOUTH_DRY),
    "erode": _scaled_profile(WESTERN_DRY),
    "kallakurichi": _scaled_profile(NORTH_INTERIOR),
    "kancheepuram": _scaled_profile(COASTAL_NE),
    "kanyakumari": _scaled_profile(WESTERN_WET),
    "karur": _scaled_profile(WESTERN_DRY),
    "krishnagiri": _scaled_profile(NORTH_INTERIOR),
    "madurai": _scaled_profile(SOUTH_DRY),
    "mayiladuthurai": _scaled_profile(COASTAL_NE),
    "nagapattinam": _scaled_profile(COASTAL_NE),
    "namakkal": _scaled_profile(WESTERN_DRY),
    "nilgiris": _scaled_profile(WESTERN_WET),
    "perambalur": _scaled_profile(NORTH_INTERIOR),
    "pudukkottai": _scaled_profile(DELTA_NE),
    "ramanathapuram": _scaled_profile(SOUTH_DRY),
    "ranipet": _scaled_profile(NORTH_INTERIOR),
    "salem": _scaled_profile(WESTERN_DRY),
    "sivagangai": _scaled_profile(SOUTH_DRY),
    "tenkasi": _scaled_profile(WESTERN_WET),
    "thanjavur": _scaled_profile(DELTA_NE),
    "theni": _scaled_profile(WESTERN_WET),
    "thoothukudi": _scaled_profile(SOUTH_DRY),
    "tiruchirappalli": _scaled_profile(DELTA_NE),
    "tirunelveli": _scaled_profile(SOUTH_DRY),
    "tirupathur": _scaled_profile(NORTH_INTERIOR),
    "tiruppur": _scaled_profile(WESTERN_DRY),
    "tiruvallur": _scaled_profile(COASTAL_NE),
    "tiruvannamalai": _scaled_profile(NORTH_INTERIOR),
    "tiruvarur": _scaled_profile(DELTA_NE),
    "vellore": _scaled_profile(NORTH_INTERIOR),
    "viluppuram": _scaled_profile(COASTAL_NE),
    "virudhunagar": _scaled_profile(SOUTH_DRY),
}

TALUK_MONTHLY_RAINFALL_MM: Dict[str, Dict[str, Dict[int, float]]] = {
    "coimbatore": {
        "pollachi": _scaled_profile(WESTERN_WET),
        "mettupalayam": _scaled_profile(WESTERN_WET),
    },
    "thanjavur": {
        "kumbakonam": _scaled_profile(DELTA_NE),
    },
}


def normalize_district_name(value: Optional[str]) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"\s+district$", "", text)
    return re.sub(r"\s+", " ", text).strip()


def monsoon_phase(month: int) -> str:
    if month in {6, 7, 8, 9}:
        return "southwest_monsoon"
    if month in {10, 11, 12}:
        return "northeast_monsoon"
    if month in {3, 4, 5}:
        return "summer_convective"
    return "dry_season"


def monsoon_sensitivity(district: Optional[str], month: int) -> float:
    district_key = normalize_district_name(district)
    phase = monsoon_phase(month)
    if phase == "southwest_monsoon" and district_key in {"coimbatore", "nilgiris", "theni", "tenkasi", "kanyakumari"}:
        return 1.12
    if phase == "northeast_monsoon" and district_key in {
        "chennai", "chengalpattu", "cuddalore", "mayiladuthurai", "nagapattinam",
        "thanjavur", "tiruvarur", "tiruvallur", "viluppuram",
    }:
        return 1.14
    if phase == "dry_season":
        return 0.96
    return 1.0


def get_rainfall_baseline(district: Optional[str], month: int, taluk: Optional[str] = None) -> Tuple[Optional[float], str]:
    district_key = normalize_district_name(district)
    taluk_key = normalize_district_name(taluk)
    if district_key and taluk_key:
        taluk_profile = TALUK_MONTHLY_RAINFALL_MM.get(district_key, {}).get(taluk_key)
        if taluk_profile:
            baseline = taluk_profile.get(month)
            if baseline is not None:
                return float(baseline * monsoon_sensitivity(district, month)), "taluk"

    if district_key and district_key in DISTRICT_MONTHLY_RAINFALL_MM:
        baseline = DISTRICT_MONTHLY_RAINFALL_MM[district_key].get(month)
        if baseline is not None:
            return float(baseline * monsoon_sensitivity(district, month)), "district"

    baseline = STATE_MONTHLY_RAINFALL_MM.get(month)
    if baseline is not None:
        return float(baseline * monsoon_sensitivity(district, month)), "state"

    return None, "none"
