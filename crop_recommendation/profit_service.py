from __future__ import annotations

import logging
from typing import Dict, Optional

from .cost_service import COST_COMPONENTS, apply_user_cost_overrides, get_baseline_cost
from .crop_aliases import canonical_crop_name, normalize_crop_key
from .database import MainSessionLocal
from .market_price_service import get_fallback_market_price, get_live_market_price_result
from .models import ProfitCalculationLog
from .performance import timed_step
from .yield_service import adjust_yield_by_conditions, get_baseline_yield

logger = logging.getLogger(__name__)


PRICE_UNCERTAINTY = {
    "agmarknet_live": 0.08,
    "district_tract_baseline": 0.15,
    "district": 0.15,
    "state": 0.22,
    "default": 0.30,
    "fallback_dataset": 0.22,
    "missing": 0.30,
}

YIELD_UNCERTAINTY = {
    "district_tract_baseline": 0.10,
    "district_taluk_baseline": 0.12,
    "district_baseline": 0.15,
    "state": 0.22,
    "default": 0.22,
    "missing": 0.22,
}

COST_UNCERTAINTY = {
    "user_override": 0.05,
    "district_tract_baseline": 0.08,
    "district_baseline": 0.12,
    "district_taluk_baseline": 0.12,
    "fallback": 0.18,
    "missing": 0.18,
}

PRICE_SOURCE_CONFIDENCE = {
    "agmarknet_live": 1.0,
    "district_tract_baseline": 0.82,
    "district_taluk_baseline": 0.82,
    "district_baseline": 0.82,
    "district": 0.82,
    "state": 0.70,
    "default": 0.55,
    "fallback_dataset": 0.70,
    "missing": 0.55,
}

PERENNIAL_PROFIT_CROPS = {"coconut", "mango", "cashew"}
MULTI_SEASON_PROFIT_CROPS = {"banana"}


def _uncertainty(mapping: Dict[str, float], source_level: Optional[str], default: float) -> float:
    if not source_level:
        return default
    return mapping.get(source_level, default)


def calculate_crop_profit(
    crop: str,
    district: str,
    taluk: str,
    internal_tract: str,
    month: int,
    land_acres: float,
    effective_rainfall_mm: float,
    rainfall_score: float,
    temp_score: float,
    humidity_score: float,
    water_score: float,
    season_score: float,
    preferred_market: Optional[str] = None,
    user_cost_overrides: Optional[Dict] = None,
    allow_live_market: bool = True,
) -> Dict:
    baseline_yield = get_baseline_yield(crop, district, taluk, internal_tract, month)
    yield_adjustment = adjust_yield_by_conditions(
        baseline_yield["baseline_yield_qtl_per_acre"],
        crop,
        effective_rainfall_mm,
        rainfall_score,
        temp_score,
        humidity_score,
        water_score,
        season_score,
    )

    live_price_result = {"success": False, "price": None, "error": "not_attempted"}
    with timed_step("market_price_fetch", logger, crop=crop, district=district):
        try:
            live_price_result = get_live_market_price_result(
                crop,
                district,
                preferred_market=preferred_market,
                taluk=taluk,
                internal_tract=internal_tract,
                allow_external=allow_live_market,
            )
        except Exception as exc:
            logger.warning("live_market_price_fetch failed crop=%s error=%s", crop, exc)
            live_price_result = {"success": False, "price": None, "error": str(exc)}
    live_price = live_price_result["price"] if live_price_result["success"] else None
    live_price_error = live_price_result.get("error")
    warnings = []
    price_warning = None
    fallback_price = None
    if live_price is not None:
        price = live_price
        price_source = "agmarknet_live"
        price_source_level = "agmarknet_live"
    else:
        with timed_step("market_price_fallback_lookup", logger, crop=crop, district=district):
            fallback_price = get_fallback_market_price(crop, district, taluk, internal_tract, month)
        price = fallback_price
        price_source = "fallback_dataset"
        price_source_level = str((price or {}).get("source_level") or "default")
        price_warning = "Live market price unavailable. Estimated fallback price used."
        warnings.append(price_warning)
        if live_price_error:
            warnings.append(f"Live market fetch issue: {live_price_error}")

    if price is None:
        price = {
            "price_per_quintal": 0.0,
            "price_per_kg": 0.0,
            "market": None,
            "arrival_date": None,
            "source": "missing",
            "confidence": 0.0,
            "min_price_per_quintal": 0.0,
            "max_price_per_quintal": 0.0,
        }
        price_source = "missing"
        price_source_level = "default"
        price_warning = "No live or fallback market price was available."
        warnings.append("No live or fallback market price was available.")

    baseline_cost = get_baseline_cost(crop, district, taluk, internal_tract, month)
    effective_cost = apply_user_cost_overrides(baseline_cost, user_cost_overrides)

    adjusted_yield = yield_adjustment["adjusted_yield_qtl_per_acre"]
    price_per_quintal = float(price["price_per_quintal"])
    cost_per_acre = float(effective_cost["cost_per_acre"])

    revenue_per_acre = adjusted_yield * price_per_quintal
    profit_per_acre = revenue_per_acre - cost_per_acre
    total_revenue = revenue_per_acre * land_acres
    total_cost = cost_per_acre * land_acres
    total_profit = profit_per_acre * land_acres

    price_uncertainty = _uncertainty(PRICE_UNCERTAINTY, price_source_level, 0.30)
    yield_uncertainty = _uncertainty(YIELD_UNCERTAINTY, baseline_yield["source_level"], 0.22)
    cost_source_level = effective_cost.get("source_level")
    cost_uncertainty = _uncertainty(COST_UNCERTAINTY, cost_source_level, 0.18)

    worst_revenue = revenue_per_acre * (1 - price_uncertainty) * (1 - yield_uncertainty)
    worst_cost = cost_per_acre * (1 + cost_uncertainty)
    best_revenue = revenue_per_acre * (1 + price_uncertainty * 0.6) * (1 + yield_uncertainty * 0.7)
    best_cost = cost_per_acre * (1 - cost_uncertainty * 0.3)

    worst_case_profit = (worst_revenue - worst_cost) * land_acres
    best_case_profit = (best_revenue - best_cost) * land_acres

    crop_key = normalize_crop_key(crop)
    is_perennial = crop_key in PERENNIAL_PROFIT_CROPS
    is_multi_season = crop_key in MULTI_SEASON_PROFIT_CROPS
    if is_perennial:
        crop_establishment_type = "perennial_plantation"
        bearing_stage_assumption = "established_bearing_stage"
        first_year_profit_applicable = False
    elif is_multi_season:
        crop_establishment_type = "multi_season_crop"
        bearing_stage_assumption = "established_or_carrying_crop_assumption"
        first_year_profit_applicable = False
    else:
        crop_establishment_type = "seasonal_crop"
        bearing_stage_assumption = "same_season_crop_assumption"
        first_year_profit_applicable = True

    if effective_cost.get("user_override_used"):
        warnings.append("Farmer-provided costs were used.")
    if price_source == "fallback_dataset":
        warnings.append("Estimated price used, live mandi unavailable.")
        warnings.append("Profit confidence is lower because live mandi price was not used.")
    elif price_source != "agmarknet_live":
        warnings.append("Profit confidence is lower because live mandi price was not used.")
    if price.get("price_stale"):
        warnings.append("Market price data appears stale; profit confidence was reduced.")
    if is_perennial or is_multi_season:
        warnings.append("Profit assumes established crop/plantation, not first-year planting.")
    if crop_key == "coconut":
        warnings.append("Coconut profit assumes bearing-stage yield; it is not a simple first-year one-season profit.")
    if total_profit > 0 and worst_case_profit < 0:
        warnings.append("Profit may turn negative if yield or price drops.")
    marginal_profit = total_profit > 0 and profit_per_acre < 2500 and worst_case_profit < -max(total_profit, 5000)
    profit_interpretation = "Marginal profit potential" if marginal_profit else ("Profit potential" if total_profit > 0 else "Loss risk")
    if marginal_profit:
        warnings.append("Marginal profit potential.")

    high_uncertainty_profit = (
        total_profit > 50000
        and (
            is_perennial
            or season_score < 0.45
            or str(baseline_yield["source_level"]).strip().lower() in {"state_average", "state", "default", "missing"}
            or price_source == "fallback_dataset"
        )
    )
    if high_uncertainty_profit:
        warnings.append("Profit estimate has high uncertainty.")

    price_confidence = _uncertainty(PRICE_SOURCE_CONFIDENCE, price_source_level if price_source != "agmarknet_live" else "agmarknet_live", 0.55)
    price_confidence = min(float(price_confidence), float(price.get("confidence", price_confidence) or 0.0))

    explanation = {
        "summary": f"{canonical_crop_name(crop)} profit is based on adjusted yield, mandi price, and localized cost.",
        "price": f"Price came from {'AGMARKNET live market data' if price_source == 'agmarknet_live' else 'the fallback market baseline dataset'}.",
        "yield": "Yield was adjusted using rainfall, temperature, humidity, water support, and season fit.",
        "cost": "Cost came from baseline production cost data." if not effective_cost.get("user_override_used") else "Farmer-provided costs were used.",
        "risk": "Profit may turn negative if yield or price drops." if total_profit > 0 and worst_case_profit < 0 else "Profit range depends on yield, price, and cost assumptions.",
        "establishment": "Profit assumes established crop/plantation, not first-year planting." if (is_perennial or is_multi_season) else "Profit is treated as a seasonal crop estimate.",
        "overridden_components": effective_cost.get("overridden_components", {}),
        "ignored_override_keys": effective_cost.get("ignored_override_keys", []),
        "warnings": warnings,
    }

    logger.debug(
        "profit_pipeline crop=%s crop_key=%s live_price_success=%s live_price_error=%s price_source=%s market_price=%s fallback_price=%s revenue=%s total_cost=%s profit=%s",
        canonical_crop_name(crop),
        normalize_crop_key(crop),
        live_price_result["success"],
        live_price_error,
        price_source,
        round(float(price["price_per_quintal"]), 2),
        round(float((fallback_price or {}).get("price_per_quintal") or 0.0), 2),
        round(total_revenue, 2),
        round(total_cost, 2),
        round(total_profit, 2),
    )

    result = {
        "crop": canonical_crop_name(crop),
        "crop_key": normalize_crop_key(crop),
        "revenue_per_acre": round(revenue_per_acre, 2),
        "cost_per_acre": round(cost_per_acre, 2),
        "profit_per_acre": round(profit_per_acre, 2),
        "total_revenue": round(total_revenue, 2),
        "total_cost": round(total_cost, 2),
        "total_profit": round(total_profit, 2),
        "worst_case_profit": round(worst_case_profit, 2),
        "best_case_profit": round(best_case_profit, 2),
        "adjusted_yield_qtl_per_acre": round(adjusted_yield, 3),
        "baseline_yield_qtl_per_acre": round(baseline_yield["baseline_yield_qtl_per_acre"], 3),
        "yield_adjustment_factor": round(yield_adjustment["yield_adjustment_factor"], 4),
        "modal_price_per_quintal": round(price_per_quintal, 2),
        "market_price": round(price_per_quintal, 2),
        "fallback_price_per_quintal": round(float((fallback_price or {}).get("price_per_quintal") or 0.0), 2),
        "price_per_kg": round(float(price["price_per_kg"]), 2),
        "price_source": price_source,
        "price_warning": price_warning,
        "live_price_success": bool(live_price_result["success"]),
        "live_price_error": live_price_error,
        "yield_source": baseline_yield["source_level"],
        "cost_source": cost_source_level,
        "market_name": price.get("market"),
        "price_date": price.get("arrival_date"),
        "price_age_days": price.get("price_age_days"),
        "price_freshness_score": float(price.get("price_freshness_score", price_confidence) or 0.0),
        "price_stale": bool(price.get("price_stale")),
        "price_volatility_score": float(price.get("price_volatility_score", 0.5) or 0.5),
        "profit_status": "Profit" if total_profit > 0 else "Loss",
        "profit_interpretation": profit_interpretation,
        "crop_establishment_type": crop_establishment_type,
        "bearing_stage_assumption": bearing_stage_assumption,
        "first_year_profit_applicable": first_year_profit_applicable,
        "explanation": explanation,
        "warning_messages": warnings,
        "price_confidence": float(price_confidence),
        "yield_confidence": float(baseline_yield["confidence_score"] or 0.0),
        "cost_confidence": float(effective_cost.get("confidence_score") or 0.0),
        "source_confidence": round(((float(price_confidence) + float(baseline_yield["confidence_score"] or 0.0) + float(effective_cost.get("confidence_score") or 0.0)) / 3.0), 3),
        "cost_breakdown": {component: round(float(effective_cost.get(component) or 0.0), 2) for component in COST_COMPONENTS},
        "user_override_used": bool(effective_cost.get("user_override_used")),
        "overridden_cost_components": effective_cost.get("overridden_components", {}),
        "ignored_cost_override_keys": effective_cost.get("ignored_override_keys", []),
        "price_uncertainty": price_uncertainty,
        "yield_uncertainty": yield_uncertainty,
        "cost_uncertainty": cost_uncertainty,
    }
    return result


def log_profit_calculation(recommendation_id: Optional[int], district: str, taluk: str, internal_tract: str, land_acres: float, profit_payload: Dict) -> None:
    session = MainSessionLocal()
    try:
        session.add(
            ProfitCalculationLog(
                recommendation_id=recommendation_id,
                crop_name=profit_payload["crop"],
                crop_key=profit_payload["crop_key"],
                district=district,
                taluk=taluk,
                internal_tract=internal_tract,
                land_acres=land_acres,
                baseline_yield_qtl_per_acre=profit_payload["baseline_yield_qtl_per_acre"],
                adjusted_yield_qtl_per_acre=profit_payload["adjusted_yield_qtl_per_acre"],
                yield_adjustment_factor=profit_payload["yield_adjustment_factor"],
                modal_price_per_quintal=profit_payload["modal_price_per_quintal"],
                price_per_kg=profit_payload["price_per_kg"],
                price_source=profit_payload["price_source"],
                cost_per_acre=profit_payload["cost_per_acre"],
                cost_source=profit_payload["cost_source"],
                revenue_per_acre=profit_payload["revenue_per_acre"],
                profit_per_acre=profit_payload["profit_per_acre"],
                total_revenue=profit_payload["total_revenue"],
                total_cost=profit_payload["total_cost"],
                total_profit=profit_payload["total_profit"],
                worst_case_profit=profit_payload["worst_case_profit"],
                best_case_profit=profit_payload["best_case_profit"],
                profit_status=profit_payload["profit_status"],
                explanation_json=profit_payload["explanation"],
            )
        )
        session.commit()
    finally:
        session.close()
