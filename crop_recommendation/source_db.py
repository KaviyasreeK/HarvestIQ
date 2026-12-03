from __future__ import annotations

from contextlib import contextmanager
from math import asin, cos, radians, sin, sqrt
from typing import Iterator, Optional

from sqlalchemy import and_, case, desc, or_, select

from .crop_aliases import agmarknet_commodity_name, normalize_crop_key
from .database import MainSessionLocal, SourceSessionLocal
from .models import CropCostBaseline, CropMarketPriceFallback, CropYieldBaseline, LiveMarketPriceCache


DISTRICT_CENTROIDS = {
    "coimbatore": (11.0168, 76.9558),
    "cuddalore": (11.7447, 79.7680),
    "dindigul": (10.3673, 77.9803),
    "erode": (11.3410, 77.7172),
    "karur": (10.9601, 78.0766),
    "kallakurichi": (11.7380, 78.9600),
    "namakkal": (11.2194, 78.1678),
    "salem": (11.6643, 78.1460),
    "tiruchirappalli": (10.7905, 78.7047),
    "tiruppur": (11.1085, 77.3411),
    "thanjavur": (10.7870, 79.1378),
    "tiruvarur": (10.7661, 79.6344),
    "nagapattinam": (10.7656, 79.8424),
    "ramanathapuram": (9.3639, 78.8395),
    "kanyakumari": (8.0883, 77.5385),
}

NEARBY_DISTRICTS = {
    "erode": ["tiruppur", "coimbatore", "namakkal", "salem", "karur"],
    "coimbatore": ["tiruppur", "erode", "nilgiris", "dindigul"],
    "karur": ["erode", "namakkal", "tiruchirappalli", "dindigul"],
    "salem": ["namakkal", "erode", "kallakurichi", "dharmapuri"],
    "thanjavur": ["tiruvarur", "nagapattinam", "tiruchirappalli", "pudukkottai"],
    "tiruvarur": ["thanjavur", "nagapattinam", "mayiladuthurai"],
    "nagapattinam": ["tiruvarur", "thanjavur", "mayiladuthurai", "cuddalore"],
    "kanyakumari": ["tirunelveli", "thoothukudi", "tenkasi"],
    "cuddalore": ["viluppuram", "mayiladuthurai", "nagapattinam"],
}

ERODE_MARKET_PRIORITY = (
    "erode market",
    "erode",
    "gobichettipalayam",
    "gobi",
    "bhavani",
)


@contextmanager
def source_session() -> Iterator:
    session = SourceSessionLocal()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def main_session() -> Iterator:
    session = MainSessionLocal()
    try:
        yield session
    finally:
        session.close()


def _location_order(model, district: str, taluk: Optional[str], internal_tract: Optional[str]):
    district_key = (district or "").strip().lower()
    taluk_key = (taluk or "").strip().lower()
    tract_key = (internal_tract or "").strip().lower()
    return (
        case((and_(model.district.ilike(district), model.taluk.ilike(taluk), model.internal_tract.ilike(internal_tract)), 0), else_=1),
        case((and_(model.district.ilike(district), model.taluk.ilike(taluk)), 0), else_=1),
        case((model.district.ilike(district), 0), else_=1),
        case((model.source_level.ilike("exact_tract"), 0), else_=1),
        case((model.source_level.ilike("taluk_average"), 0), else_=1),
        case((model.source_level.ilike("district_average"), 0), else_=1),
        case((model.source_level.ilike("state_average"), 0), else_=1),
    )


def _base_location_filters(model, crop_key: str, district: str):
    crop_filters = [model.crop_key == crop_key]
    district_filters = [
        model.district.ilike(district),
        model.district.ilike("Tamil Nadu"),
        model.district.ilike("Statewide"),
        model.district.ilike("Statewide Average"),
        model.district.ilike("Global"),
        model.district.ilike("Default"),
        model.district == "",
    ]
    return crop_filters, district_filters


def _norm(value: Optional[str]) -> str:
    return str(value or "").strip().lower()


def _distance_km(district_a: str, district_b: str) -> float:
    a = DISTRICT_CENTROIDS.get(_norm(district_a))
    b = DISTRICT_CENTROIDS.get(_norm(district_b))
    if not a or not b:
        return 9999.0
    lat1, lon1, lat2, lon2 = map(radians, [a[0], a[1], b[0], b[1]])
    d_lat = lat2 - lat1
    d_lon = lon2 - lon1
    value = sin(d_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(d_lon / 2) ** 2
    return 6371.0 * 2 * asin(sqrt(value))


def _nearby_district_names(district: str) -> list[str]:
    return NEARBY_DISTRICTS.get(_norm(district), [])


def _market_name_priority(district: str, market_name: Optional[str]) -> int:
    market = _norm(market_name)
    district_key = _norm(district)
    if not market:
        return 50
    if district_key == "erode":
        for index, name in enumerate(ERODE_MARKET_PRIORITY):
            if name in market:
                return index
    if district_key and district_key in market:
        return 0
    if any(nearby in market for nearby in _nearby_district_names(district)):
        return 8
    if any(name in market for name in DISTRICT_CENTROIDS if name and name != district_key):
        return 35
    if "proxy fallback" in market:
        return 40
    if "fallback market" in market:
        return 18
    return 20


def _market_location_rank(district: str, market_name: Optional[str]) -> int:
    priority = _market_name_priority(district, market_name)
    if priority <= 5:
        return 0
    if priority <= 12:
        return 1
    if priority >= 40:
        return 5
    if priority >= 35:
        return 4
    return 2


def _market_row_rank(row: CropMarketPriceFallback, district: str, taluk: str, internal_tract: str, month: Optional[int]):
    district_key = _norm(district)
    row_district = _norm(row.district)
    nearby = set(_nearby_district_names(district))
    if row_district == district_key:
        district_rank = 0
    elif row_district in nearby:
        district_rank = 1
    elif row_district in {"tamil nadu", "statewide", "statewide average", "global", "default", ""}:
        district_rank = 3
    else:
        district_rank = 2

    exact_location_rank = 0 if (
        row_district == district_key
        and _norm(row.taluk) == _norm(taluk)
        and _norm(row.internal_tract) == _norm(internal_tract)
    ) else 1
    month_rank = 0 if month is not None and row.month == month else 1
    distance = _distance_km(district, row.district)
    return (
        _market_location_rank(district, row.nearest_market),
        district_rank,
        _market_name_priority(district, row.nearest_market),
        exact_location_rank,
        distance,
        month_rank,
        int(row.fallback_priority or 999),
        -float(row.confidence_score or 0.0),
    )


def lookup_yield_row(crop_name: str, district: str, taluk: str, internal_tract: str, month: int):
    crop_key = normalize_crop_key(crop_name)
    with source_session() as session:
        crop_filters, district_filters = _base_location_filters(CropYieldBaseline, crop_key, district)
        stmt = (
            select(CropYieldBaseline)
            .where(and_(*crop_filters, or_(*district_filters)))
            .order_by(
                case((and_(CropYieldBaseline.district.ilike(district), CropYieldBaseline.taluk.ilike(taluk), CropYieldBaseline.internal_tract.ilike(internal_tract), CropYieldBaseline.month == month), 0), else_=1),
                case((and_(CropYieldBaseline.district.ilike(district), CropYieldBaseline.taluk.ilike(taluk), CropYieldBaseline.month == month), 0), else_=1),
                case((and_(CropYieldBaseline.district.ilike(district), CropYieldBaseline.month == month), 0), else_=1),
                case((CropYieldBaseline.district.ilike(district), 0), else_=1),
                *_location_order(CropYieldBaseline, district, taluk, internal_tract),
                case((CropYieldBaseline.month == month, 0), else_=1),
                desc(CropYieldBaseline.confidence_score),
            )
            .limit(1)
        )
        return session.execute(stmt).scalar_one_or_none()


def lookup_cost_row(crop_name: str, district: str, taluk: str, internal_tract: str, month: int):
    crop_key = normalize_crop_key(crop_name)
    with source_session() as session:
        crop_filters, district_filters = _base_location_filters(CropCostBaseline, crop_key, district)
        stmt = (
            select(CropCostBaseline)
            .where(and_(*crop_filters, or_(*district_filters)))
            .order_by(
                case((and_(CropCostBaseline.district.ilike(district), CropCostBaseline.taluk.ilike(taluk), CropCostBaseline.internal_tract.ilike(internal_tract), CropCostBaseline.month == month), 0), else_=1),
                case((and_(CropCostBaseline.district.ilike(district), CropCostBaseline.taluk.ilike(taluk), CropCostBaseline.month == month), 0), else_=1),
                case((and_(CropCostBaseline.district.ilike(district), CropCostBaseline.month == month), 0), else_=1),
                case((CropCostBaseline.district.ilike(district), 0), else_=1),
                *_location_order(CropCostBaseline, district, taluk, internal_tract),
                case((CropCostBaseline.month == month, 0), else_=1),
                desc(CropCostBaseline.confidence_score),
            )
            .limit(1)
        )
        return session.execute(stmt).scalar_one_or_none()


def lookup_fallback_price_row(crop_name: str, district: str, taluk: str, internal_tract: str, month: Optional[int] = None):
    crop_key = normalize_crop_key(crop_name)
    with source_session() as session:
        crop_filters, district_filters = _base_location_filters(CropMarketPriceFallback, crop_key, district)
        for nearby_district in _nearby_district_names(district):
            district_filters.append(CropMarketPriceFallback.district.ilike(nearby_district))
        stmt = (
            select(CropMarketPriceFallback)
            .where(and_(*crop_filters, or_(*district_filters)))
            .order_by(
                case((and_(CropMarketPriceFallback.district.ilike(district), CropMarketPriceFallback.taluk.ilike(taluk), CropMarketPriceFallback.internal_tract.ilike(internal_tract)), 0), else_=1),
                case((and_(CropMarketPriceFallback.district.ilike(district), CropMarketPriceFallback.taluk.ilike(taluk)), 0), else_=1),
                case((CropMarketPriceFallback.district.ilike(district), 0), else_=1),
                *_location_order(CropMarketPriceFallback, district, taluk, internal_tract),
                case((CropMarketPriceFallback.month == month, 0), else_=1) if month is not None else CropMarketPriceFallback.fallback_priority,
                CropMarketPriceFallback.fallback_priority.asc(),
                desc(CropMarketPriceFallback.confidence_score),
            )
            .limit(50)
        )
        rows = list(session.execute(stmt).scalars().all())
        if not rows:
            return None
        return sorted(rows, key=lambda row: _market_row_rank(row, district, taluk, internal_tract, month))[0]


def commodity_name_for_crop(crop_name: str, district: str, taluk: str, internal_tract: str) -> str:
    row = lookup_fallback_price_row(crop_name, district, taluk, internal_tract, None)
    if row and row.api_commodity_name:
        return row.api_commodity_name
    return agmarknet_commodity_name(crop_name)


def get_cached_live_price(crop_key: str, district: str):
    with main_session() as session:
        stmt = (
            select(LiveMarketPriceCache)
            .where(LiveMarketPriceCache.crop_key == crop_key, LiveMarketPriceCache.district == district)
            .order_by(desc(LiveMarketPriceCache.expires_at))
            .limit(1)
        )
        return session.execute(stmt).scalar_one_or_none()
