from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, Optional
from urllib.parse import urlencode
from urllib.request import urlopen

from sqlalchemy import select

from .cache_backend import cache_get_json, cache_set_json
from .crop_aliases import agmarknet_commodity_name, normalize_crop_key
from .database import MainSessionLocal
from .metrics import increment, observe_latency
from .models import LiveMarketPriceCache
from .performance import should_skip_live_io, timed_step
from .source_db import commodity_name_for_crop, lookup_fallback_price_row


DATA_GOV_API_KEY = os.getenv("DATA_GOV_API_KEY")
AGMARKNET_RESOURCE_URL = "https://api.data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi"
LIVE_PRICE_TIMEOUT_SECONDS = 3
MARKET_CACHE_TTL_SECONDS = 60 * 60 * 6
STALE_PRICE_DAYS = 14

logger = logging.getLogger(__name__)


def _serialize_cache_row(row: LiveMarketPriceCache) -> Dict:
    freshness = _price_freshness(row.arrival_date, row.fetched_at)
    return {
        "price_per_quintal": float(row.modal_price_per_quintal),
        "price_per_kg": float(row.price_per_kg),
        "market": row.market,
        "arrival_date": row.arrival_date,
        "source": "agmarknet_live",
        "confidence": freshness["price_freshness_score"],
        "min_price_per_quintal": float(row.min_price_per_quintal or 0.0),
        "max_price_per_quintal": float(row.max_price_per_quintal or 0.0),
        "api_commodity_name": row.api_commodity_name,
        **freshness,
    }


def _pick_best_record(records, preferred_market: Optional[str]):
    preferred_market_key = str(preferred_market or "").strip().lower()

    def key(record):
        market = str(record.get("market") or "").strip().lower()
        arrival_date = str(record.get("arrival_date") or "")
        modal = float(record.get("modal_price") or 0.0)
        return (
            1 if preferred_market_key and preferred_market_key in market else 0,
            arrival_date,
            modal,
        )

    return sorted(records, key=key, reverse=True)[0] if records else None


def _parse_price_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d %b %Y"):
        try:
            return datetime.strptime(str(value).strip(), fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(str(value).strip())
    except Exception:
        return None


def _price_freshness(arrival_date: Optional[str], fetched_at: Optional[datetime] = None) -> Dict:
    parsed = _parse_price_date(arrival_date)
    reference = datetime.utcnow()
    if parsed is None and fetched_at is not None:
        parsed = fetched_at.replace(tzinfo=None)
    age_days = (reference - parsed).days if parsed else None
    if age_days is None:
        return {"price_age_days": None, "price_freshness_score": 0.45, "price_stale": True}
    score = max(0.35, 1.0 - (max(age_days, 0) / 45.0))
    return {
        "price_age_days": max(age_days, 0),
        "price_freshness_score": round(score, 3),
        "price_stale": age_days > STALE_PRICE_DAYS,
    }


def _volatility_score(min_price: float, max_price: float, modal_price: float) -> float:
    if modal_price <= 0 or max_price <= 0 or min_price <= 0:
        return 0.5
    spread_ratio = max(max_price - min_price, 0.0) / modal_price
    return round(max(0.25, min(1.0, 1.0 - spread_ratio)), 3)


def _save_cache(crop_key: str, commodity_name: str, district: str, payload: Dict, raw_json: Dict):
    now = datetime.utcnow()
    cache = LiveMarketPriceCache(
        crop_key=crop_key,
        api_commodity_name=commodity_name,
        state="Tamil Nadu",
        district=district,
        market=payload.get("market"),
        arrival_date=payload.get("arrival_date"),
        min_price_per_quintal=payload.get("min_price_per_quintal"),
        max_price_per_quintal=payload.get("max_price_per_quintal"),
        modal_price_per_quintal=payload["price_per_quintal"],
        price_per_kg=payload["price_per_kg"],
        api_response_json=raw_json,
        fetched_at=now,
        expires_at=now + timedelta(hours=12),
    )
    session = MainSessionLocal()
    try:
        session.add(cache)
        session.commit()
    finally:
        session.close()


def get_live_market_price_result(
    crop_name: str,
    district: str,
    preferred_market: Optional[str] = None,
    taluk: Optional[str] = None,
    internal_tract: Optional[str] = None,
    allow_external: bool = True,
) -> Dict:
    crop_key = normalize_crop_key(crop_name)
    commodity_name = commodity_name_for_crop(crop_name, district, taluk or district, internal_tract or district) or agmarknet_commodity_name(crop_name)
    app_cache_key = f"market:{crop_key}:{district}:{preferred_market or ''}:{taluk or ''}:{internal_tract or ''}"
    cached_payload = cache_get_json(app_cache_key)
    if cached_payload:
        increment("market_cache_hit")
        return cached_payload
    increment("market_cache_miss")

    session = MainSessionLocal()
    try:
        cached = session.execute(
            select(LiveMarketPriceCache)
            .where(LiveMarketPriceCache.crop_key == crop_key, LiveMarketPriceCache.district == district)
            .order_by(LiveMarketPriceCache.expires_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if cached and cached.expires_at and cached.expires_at >= datetime.utcnow():
            result = {
                "success": True,
                "price": _serialize_cache_row(cached),
                "error": None,
                "from_cache": True,
                "commodity_name": commodity_name,
            }
            cache_set_json(app_cache_key, result, MARKET_CACHE_TTL_SECONDS)
            return result
    finally:
        session.close()

    if not allow_external:
        return {
            "success": False,
            "price": None,
            "error": "Live market fetch skipped; using fallback price for recommendation latency.",
            "from_cache": False,
            "commodity_name": commodity_name,
        }

    if not DATA_GOV_API_KEY:
        return {
            "success": False,
            "price": None,
            "error": "DATA_GOV_API_KEY is not configured.",
            "from_cache": False,
            "commodity_name": commodity_name,
        }
    if should_skip_live_io(float(os.getenv("SKIP_LIVE_MARKET_AFTER_SECONDS", "6"))):
        return {
            "success": False,
            "price": None,
            "error": "Skipped live market fetch because request time budget is nearly exhausted.",
            "from_cache": False,
            "commodity_name": commodity_name,
        }

    params = {
        "api-key": DATA_GOV_API_KEY,
        "format": "json",
        "limit": 20,
        "filters[state]": "Tamil Nadu",
        "filters[commodity]": commodity_name,
        "filters[district]": district,
    }
    url = f"{AGMARKNET_RESOURCE_URL}?{urlencode(params)}"
    try:
        import time

        start = time.perf_counter()
        with timed_step("market_price_fetch", logger, crop=crop_key, district=district):
            with urlopen(url, timeout=LIVE_PRICE_TIMEOUT_SECONDS) as response:
                payload = json.loads(response.read().decode("utf-8"))
        observe_latency("market_api", time.perf_counter() - start)
    except Exception as exc:
        logger.warning("Live market price request failed for crop=%s district=%s commodity=%s error=%s", crop_name, district, commodity_name, exc)
        return {
            "success": False,
            "price": None,
            "error": f"Live market API request failed: {exc}",
            "from_cache": False,
            "commodity_name": commodity_name,
        }

    records = payload.get("records") or []
    if not records:
        return {
            "success": False,
            "price": None,
            "error": "Live market API returned no matching records.",
            "from_cache": False,
            "commodity_name": commodity_name,
        }
    record = _pick_best_record(records, preferred_market)
    if not record:
        return {
            "success": False,
            "price": None,
            "error": "Live market API returned records, but no usable market row was selected.",
            "from_cache": False,
            "commodity_name": commodity_name,
        }

    price_per_quintal = float(record.get("modal_price") or 0.0)
    if price_per_quintal <= 0:
        return {
            "success": False,
            "price": None,
            "error": "Live market API returned an invalid modal_price.",
            "from_cache": False,
            "commodity_name": commodity_name,
        }

    result = {
        "price_per_quintal": price_per_quintal,
        "price_per_kg": round(price_per_quintal / 100.0, 2),
        "market": record.get("market"),
        "arrival_date": record.get("arrival_date"),
        "source": "agmarknet_live",
        "confidence": _price_freshness(record.get("arrival_date"))["price_freshness_score"],
        "min_price_per_quintal": float(record.get("min_price") or 0.0),
        "max_price_per_quintal": float(record.get("max_price") or 0.0),
        "api_commodity_name": commodity_name,
        **_price_freshness(record.get("arrival_date")),
        "price_volatility_score": _volatility_score(
            float(record.get("min_price") or 0.0),
            float(record.get("max_price") or 0.0),
            price_per_quintal,
        ),
    }
    _save_cache(crop_key, commodity_name, district, result, payload)
    response_payload = {
        "success": True,
        "price": result,
        "error": None,
        "from_cache": False,
        "commodity_name": commodity_name,
    }
    cache_set_json(app_cache_key, response_payload, MARKET_CACHE_TTL_SECONDS)
    return response_payload


def get_live_market_price(crop_name: str, district: str, preferred_market: Optional[str] = None, taluk: Optional[str] = None, internal_tract: Optional[str] = None):
    result = get_live_market_price_result(
        crop_name,
        district,
        preferred_market=preferred_market,
        taluk=taluk,
        internal_tract=internal_tract,
    )
    return result["price"] if result["success"] else None


def get_fallback_market_price(crop_name: str, district: str, taluk: str, internal_tract: str, month: int):
    row = lookup_fallback_price_row(crop_name, district, taluk, internal_tract, month)
    if row is None:
        return None
    freshness = _price_freshness(row.last_updated)
    volatility_score = _volatility_score(
        float(row.min_price_per_quintal or 0.0),
        float(row.max_price_per_quintal or 0.0),
        float(row.modal_price_per_quintal or 0.0),
    )
    return {
        "price_per_quintal": float(row.modal_price_per_quintal or 0.0),
        "price_per_kg": float(row.price_per_kg or (row.modal_price_per_quintal or 0.0) / 100.0),
        "market": row.nearest_market,
        "arrival_date": row.last_updated,
        "source": "fallback_dataset",
        "confidence": round(float(row.confidence_score or 0.0) * freshness["price_freshness_score"] * volatility_score, 3),
        "min_price_per_quintal": float(row.min_price_per_quintal or 0.0),
        "max_price_per_quintal": float(row.max_price_per_quintal or 0.0),
        "api_commodity_name": row.api_commodity_name,
        "source_level": row.source_level,
        "volatility_level": row.volatility_level,
        "price_volatility_score": volatility_score,
        **freshness,
    }
