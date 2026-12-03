import calendar
import re
from functools import lru_cache
from typing import Optional, Set, Tuple

import pandas as pd

from .crop_aliases import canonical_crop_name, normalize_crop_key
from .database import dataset_engine


MONTH_MAP = {name.lower(): index for index, name in enumerate(calendar.month_name) if name}
MONTH_SHORT_MAP = {name.lower(): index for index, name in enumerate(calendar.month_abbr) if name}

SOIL_ALIASES = {
    "clay": "Clay",
    "clay soil": "Clay",
    "black cotton soil": "Black Cotton",
    "coastal sandy": "Sandy",
    "sandy": "Sandy",
    "red sandy loam": "Red Loam",
    "red loam": "Red Loam",
    "red loam soil": "Red Loam",
    "red loamy": "Red Loam",
    "red loamy soil": "Red Loam",
    "deep red loam": "Red Loam",
    "red calcareous": "Calcareous",
    "peaty forest soil": "Peaty",
    "laterite soil": "Laterite",
    "alluvial soil": "Alluvial",
}


def canonical_water_category(value: Optional[str]) -> str:
    text = str(value or "").strip().lower()
    if text.startswith("h"):
        return "High"
    if text.startswith("m"):
        return "Medium"
    return "Low"


def normalize_crop_name(value: Optional[str]) -> str:
    return normalize_crop_key(value)


def normalize_soil_type(value: Optional[str]) -> str:
    key = str(value or "").strip().lower()
    return SOIL_ALIASES.get(key, " ".join(part.capitalize() for part in key.split()) if key else "Unknown")


def month_to_int(value) -> int:
    if isinstance(value, int):
        return 1 if value < 1 else 12 if value > 12 else value
    text = str(value or "").strip().lower()
    if not text:
        return 1
    if text.isdigit():
        return month_to_int(int(text))
    if text in MONTH_MAP:
        return MONTH_MAP[text]
    if text in MONTH_SHORT_MAP:
        return MONTH_SHORT_MAP[text]
    return MONTH_MAP.get(text[:3], 1)


def month_label(month: int) -> str:
    return calendar.month_name[month]


def parse_sowing_months(value: Optional[str]) -> Set[int]:
    text = str(value or "").strip().lower()
    if not text:
        return set()
    tokens = re.findall(r"[a-zA-Z]+", text)
    months = [MONTH_MAP.get(token) or MONTH_SHORT_MAP.get(token[:3]) for token in tokens]
    months = [month for month in months if month]
    if not months:
        return set()
    if len(months) == 1:
        return {months[0]}
    start, end = months[0], months[1]
    if start <= end:
        return set(range(start, end + 1))
    return set(range(start, 13)) | set(range(1, end + 1))


@lru_cache(maxsize=1)
def load_rules_frame() -> pd.DataFrame:
    frame = pd.read_sql_table("crop_rules", dataset_engine)
    frame["normalized_crop"] = frame["crop_name"].map(normalize_crop_name)
    frame["normalized_soil"] = frame["soil_type"].map(normalize_soil_type)
    frame["district_key"] = frame["district"].astype(str).str.strip().str.lower()
    frame["taluk_key"] = frame["taluk"].astype(str).str.strip().str.lower()
    frame["tract_key"] = frame["internal_tract"].astype(str).str.strip().str.lower()
    frame["sowing_months"] = frame["sowing_season"].map(parse_sowing_months)
    return frame


def clear_rule_cache():
    load_rules_frame.cache_clear()


def _rule_rows_for_crop(crop: str) -> pd.DataFrame:
    frame = load_rules_frame()
    return frame[frame["normalized_crop"] == normalize_crop_name(crop)]


def evaluate_local_rule_score(crop: str, district: str, taluk: str, internal_tract: str) -> Tuple[float, str]:
    rows = _rule_rows_for_crop(crop)
    if rows.empty:
        return 0.15, "unsupported"

    district_key = district.strip().lower()
    taluk_key = taluk.strip().lower()
    tract_key = internal_tract.strip().lower()

    exact = rows[
        (rows["district_key"] == district_key)
        & (rows["taluk_key"] == taluk_key)
        & (rows["tract_key"] == tract_key)
    ]
    if not exact.empty:
        return 1.0, "district_taluk_tract"

    taluk_rows = rows[(rows["district_key"] == district_key) & (rows["taluk_key"] == taluk_key)]
    if not taluk_rows.empty:
        return 0.85, "district_taluk"

    district_rows = rows[rows["district_key"] == district_key]
    if not district_rows.empty:
        return 0.65, "district"

    return 0.40, "state"


def evaluate_season_score(crop: str, district: str, taluk: str, internal_tract: str, month: int) -> Tuple[float, str]:
    rows = _rule_rows_for_crop(crop)
    if rows.empty:
        return 0.15, "unsupported"

    district_key = district.strip().lower()
    taluk_key = taluk.strip().lower()
    tract_key = internal_tract.strip().lower()

    def match(rows_subset: pd.DataFrame) -> bool:
        for months in rows_subset["sowing_months"]:
            if month in months:
                return True
        return False

    exact = rows[
        (rows["district_key"] == district_key)
        & (rows["taluk_key"] == taluk_key)
        & (rows["tract_key"] == tract_key)
    ]
    if not exact.empty and match(exact):
        return 1.0, "exact_month_match"

    taluk_rows = rows[(rows["district_key"] == district_key) & (rows["taluk_key"] == taluk_key)]
    if not taluk_rows.empty and match(taluk_rows):
        return 0.85, "taluk_month_match"

    district_rows = rows[rows["district_key"] == district_key]
    if not district_rows.empty and match(district_rows):
        return 0.65, "district_month_match"

    if match(rows):
        return 0.58, "generic_month_match"

    if not rows.empty:
        return 0.40, "crop_exists_but_month_weak"

    return 0.15, "unsupported"


def evaluate_soil_score(crop: str, district: str, taluk: str, internal_tract: str, soil_type: str) -> float:
    rows = _rule_rows_for_crop(crop)
    if rows.empty:
        return 0.35

    normalized_soil = normalize_soil_type(soil_type)
    district_key = district.strip().lower()
    taluk_key = taluk.strip().lower()
    tract_key = internal_tract.strip().lower()

    exact = rows[
        (rows["district_key"] == district_key)
        & (rows["taluk_key"] == taluk_key)
        & (rows["tract_key"] == tract_key)
    ]
    if not exact.empty:
        return 1.0 if normalized_soil in set(exact["normalized_soil"]) else 0.15

    taluk_rows = rows[(rows["district_key"] == district_key) & (rows["taluk_key"] == taluk_key)]
    if not taluk_rows.empty:
        return 0.85 if normalized_soil in set(taluk_rows["normalized_soil"]) else 0.25

    district_rows = rows[rows["district_key"] == district_key]
    if not district_rows.empty:
        return 0.65 if normalized_soil in set(district_rows["normalized_soil"]) else 0.35

    return 0.40 if normalized_soil in set(rows["normalized_soil"]) else 0.25


def best_duration_category(crop: str, district: str, taluk: str, internal_tract: str) -> Optional[str]:
    rows = _rule_rows_for_crop(crop)
    if rows.empty:
        return None
    district_key = district.strip().lower()
    taluk_key = taluk.strip().lower()
    tract_key = internal_tract.strip().lower()
    for subset in (
        rows[
            (rows["district_key"] == district_key)
            & (rows["taluk_key"] == taluk_key)
            & (rows["tract_key"] == tract_key)
        ],
        rows[(rows["district_key"] == district_key) & (rows["taluk_key"] == taluk_key)],
        rows[rows["district_key"] == district_key],
        rows,
    ):
        if not subset.empty:
            return str(subset["duration_category"].mode().iloc[0])
    return None
