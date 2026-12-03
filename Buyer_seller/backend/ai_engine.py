"""
Rule-based AI matching engine.

Steps performed for every match request:
  1. Filter sellers by product
  2. Fetch government modal price (data.gov.in) — 12 s timeout
  3. Geocode buyer city — 8 s timeout, in-memory cached
  4. For each seller concurrently: geocode → road distance (ORS or haversine fallback)
     → transport cost → effective price  — 15 s per task timeout
  5. Compute Fairness Score (4-component weighted formula)
  6. If ANY single seller covers required quantity → rank & recommend best
  7. Otherwise → combine multiple sellers greedily (highest-scored first)
  8. Generate human-readable recommendation text

Performance guarantees:
  • geocode_city uses an in-memory cache — zero API cost on repeat calls
  • get_road_distance falls back to haversine if ORS times out
  • all external calls have hard timeouts so the UI never hangs indefinitely
"""

import asyncio
from api_clients import get_government_price, geocode_city, get_road_distance
from config import TRANSPORT_RATE_PER_KM, TRUCK_CAPACITY_KG

# Maximum seconds to wait for a single seller/buyer evaluation task
_TASK_TIMEOUT = 15.0


# ─────────────────────────────────────────────────────────────────────────────
# Scoring helpers
# ─────────────────────────────────────────────────────────────────────────────

def _market_score(effective_price: float, govt_price: float | None) -> float | None:
    """
    How close is the effective price to the government modal price?
    Returns None when no govt price is available (score skipped).
    """
    if not govt_price or govt_price <= 0:
        return None
    diff_pct = abs(effective_price - govt_price) / govt_price
    return max(0.0, 100.0 - diff_pct * 200.0)


def _distance_score(distance_km: float) -> float:
    """100 at 0 km → 0 at 500 km."""
    return max(0.0, 100.0 - distance_km / 5.0)


def _seller_price_score(
    seller_price: float,
    govt_price: float | None,
    all_prices: list[float],
) -> float:
    """
    Score how good the seller's asking price is.
    • With govt price: compared against market price band.
    • Without govt price (fallback): relative rank among all sellers
      (cheapest = 100, most expensive = 50).
    """
    if govt_price and govt_price > 0:
        lower = govt_price * 0.70          # floor – suspiciously cheap
        if seller_price <= lower:
            return 100.0
        elif seller_price <= govt_price:
            frac = (seller_price - lower) / max(govt_price - lower, 0.001)
            return max(0.0, 100.0 - frac * 30.0)
        else:
            over = (seller_price - govt_price) / govt_price
            return max(0.0, 70.0 - over * 200.0)
    else:
        # Relative pricing when no government data
        if len(all_prices) < 2:
            return 75.0
        lo, hi = min(all_prices), max(all_prices)
        if hi == lo:
            return 75.0
        # Cheapest seller gets 100, most expensive gets 50
        return 100.0 - (seller_price - lo) / (hi - lo) * 50.0


def _transport_score(transport_per_kg: float, ref_price: float) -> float:
    """Lower transport relative to product price → higher score."""
    ref = ref_price if ref_price and ref_price > 0 else 40.0
    return max(0.0, 100.0 - (transport_per_kg / ref) * 300.0)


def _fairness_score(
    market_s: float | None,
    dist_s:   float,
    seller_s: float,
    trans_s:  float,
) -> float:
    """
    Weighted fairness score (0–100).
    With govt price  : 40% Market + 25% Distance + 20% Seller + 15% Transport
    Without govt price: 35% Distance + 40% Seller + 25% Transport
    """
    if market_s is not None:
        return round(
            0.40 * market_s + 0.25 * dist_s + 0.20 * seller_s + 0.15 * trans_s, 2
        )
    return round(0.35 * dist_s + 0.40 * seller_s + 0.25 * trans_s, 2)


# ─────────────────────────────────────────────────────────────────────────────
# Transport cost (per-kg)
#   transport_per_kg = (distance × rate_per_km) / TRUCK_CAPACITY_KG
# This gives the buyer's share assuming a full-truck load.
# ─────────────────────────────────────────────────────────────────────────────

def _transport_per_kg(distance_km: float) -> float:
    return round(distance_km * TRANSPORT_RATE_PER_KM / TRUCK_CAPACITY_KG, 4)


# ─────────────────────────────────────────────────────────────────────────────
# Process one seller asynchronously
# ─────────────────────────────────────────────────────────────────────────────

async def _evaluate_seller(
    seller:      dict,
    buyer:       dict,
    buyer_coords: tuple[float, float],
    govt_price:  float | None,
    all_prices:  list[float],
) -> dict | None:
    """
    Geocode seller → road distance → compute all metrics & scores.
    Returns None if geocoding or distance calculation fails.
    """
    # Geocode seller (use cached coords if already stored)
    if seller.get("latitude") and seller.get("longitude"):
        s_lat, s_lon = seller["latitude"], seller["longitude"]
    else:
        s_lat, s_lon = await geocode_city(seller["city"], seller["state"])
        if s_lat is None:
            print(f"  ⚠ Geocoding failed for seller '{seller['name']}' in {seller['city']}")
            return None

    route = await get_road_distance((s_lat, s_lon), buyer_coords)
    if route is None:
        print(f"  ⚠ Road distance failed for seller '{seller['name']}'")
        return None

    dist_km      = route["distance_km"]
    travel_time  = route["travel_time"]
    t_per_kg     = _transport_per_kg(dist_km)
    eff_price    = round(seller["price"] + t_per_kg, 2)
    ref_price    = govt_price or seller["price"]

    ms = _market_score(eff_price, govt_price)
    ds = _distance_score(dist_km)
    ss = _seller_price_score(seller["price"], govt_price, all_prices)
    ts = _transport_score(t_per_kg, ref_price)
    fs = _fairness_score(ms, ds, ss, ts)

    return {
        "seller":          seller,
        "seller_lat":      s_lat,
        "seller_lon":      s_lon,
        "distance_km":     dist_km,
        "travel_time":     travel_time,
        "transport_per_kg": t_per_kg,
        "effective_price": eff_price,
        "market_score":    round(ms, 2) if ms is not None else None,
        "distance_score":  round(ds, 2),
        "seller_score":    round(ss, 2),
        "transport_score": round(ts, 2),
        "fairness_score":  fs,
        "govt_price":      govt_price,
        "buyer_budget":    buyer["budget"],
        "has_govt_price":  govt_price is not None,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Human-readable recommendation text
# ─────────────────────────────────────────────────────────────────────────────

def _build_single_text(best: dict, buyer: dict, govt_price: float | None) -> str:
    s        = best["seller"]
    eff      = best["effective_price"]
    dist     = best["distance_km"]
    savings  = round(buyer["budget"] - eff, 2)

    reason = f"We matched you with {s['name']} because their final price of ₹{eff}/kg (including transport for {dist} km) is the fairest available."
    
    if savings > 0:
        reason += f" This saves you ₹{savings} per kg against your budget!"
    elif savings < 0:
        reason += f" Note: This exceeds your budget by ₹{abs(savings)} per kg, but is the best option currently available."
        
    return reason


def _build_multi_text(combo: list[dict], buyer: dict, govt_price: float | None) -> str:
    total_qty   = sum(c["allocated_qty"] for c in combo)
    weighted_ep = round(sum(c["effective_price"] * c["allocated_qty"] for c in combo) / total_qty, 2)
    savings     = round(buyer["budget"] - weighted_ep, 2)
    
    reason = f"Since no single seller had enough stock, we combined {len(combo)} sellers to meet your {buyer['required_quantity']} kg requirement. The combined average price is ₹{weighted_ep}/kg."

    if savings > 0:
        reason += f" This combination saves you ₹{savings} per kg against your budget!"
    elif savings < 0:
        reason += f" Note: The combined price exceeds your budget by ₹{abs(savings)} per kg, but these are the fairest options available."

    return reason


# ─────────────────────────────────────────────────────────────────────────────
# Main entry point
# ─────────────────────────────────────────────────────────────────────────────

async def find_best_match(buyer: dict, sellers: list[dict]) -> dict:
    """
    Full AI matching pipeline.
    Returns a result dict with success flag, match details, and recommendation text.
    """
    product = buyer["product"].strip().lower()

    # ── Step 1: Filter by product ─────────────────────────────────────────
    matching = [s for s in sellers if s["product"].strip().lower() == product]
    if not matching:
        return {"success": False, "error": f"No sellers registered for '{buyer['product']}'. Please add a seller first."}

    # ── Step 2: Government price (live Agmarknet or MSP benchmark fallback) ─
    try:
        govt_data = await get_government_price(buyer["product"], buyer["state"], buyer["district"])
    except Exception as e:
        print(f"  ⚠ Govt price fetch exception: {e}")
        from api_clients import _get_benchmark_fallback_price
        govt_data = _get_benchmark_fallback_price(buyer["product"], buyer["state"], buyer["district"])

    govt_price = round(govt_data["modal_price"], 2) if govt_data and govt_data.get("modal_price") else 30.0

    # ── Step 3: Geocode buyer (8 s timeout) ───────────────────────────────
    if buyer.get("latitude") and buyer.get("longitude"):
        b_lat, b_lon = buyer["latitude"], buyer["longitude"]
    else:
        try:
            b_lat, b_lon = await asyncio.wait_for(
                geocode_city(buyer["city"], buyer["state"]),
                timeout=8.0,
            )
        except asyncio.TimeoutError:
            print(f"  ⏱ Geocode timeout for buyer '{buyer['city']}'")
            b_lat, b_lon = None, None

    if b_lat is None:
        return {"success": False, "error": f"Could not locate buyer city '{buyer['city']}'. Try a larger nearby city."}

    buyer_coords = (b_lat, b_lon)
    all_prices   = [s["price"] for s in matching]

    # ── Steps 4–5: Evaluate every matching seller concurrently ────────────
    async def _safe_eval_seller(s):
        try:
            return await asyncio.wait_for(
                _evaluate_seller(s, buyer, buyer_coords, govt_price, all_prices),
                timeout=_TASK_TIMEOUT,
            )
        except asyncio.TimeoutError:
            print(f"  ⏱ Timeout evaluating seller '{s['name']}' — skipped")
            return None
        except Exception as e:
            print(f"  ⚠ Error evaluating seller '{s['name']}': {e}")
            return None

    tasks   = [_safe_eval_seller(s) for s in matching]
    results = await asyncio.gather(*tasks)
    scored  = [r for r in results if r is not None]

    if not scored:
        return {"success": False, "error": "Could not compute distances for any seller. Check city names and try again."}

    required_qty = buyer["required_quantity"]

    # ── Step 6: Single-seller path ────────────────────────────────────────
    sufficient = [r for r in scored if r["seller"]["quantity"] >= required_qty]
    if sufficient:
        sufficient.sort(key=lambda x: x["fairness_score"], reverse=True)
        best = sufficient[0]
        rec  = _build_single_text(best, buyer, govt_price)

        return {
            "success":       True,
            "match_type":    "single",
            "govt_price":    govt_price,
            "govt_price_data": govt_data,
            "buyer":         buyer,
            "best_match":    best,
            "all_matches":   sufficient,  # ranked list (best first)
            "recommendation": rec,
            # Score info for frontend transparency
            "score_info": {
                "market_score":    best.get("market_score"),
                "distance_score":  best.get("distance_score"),
                "seller_score":    best.get("seller_score"),
                "transport_score": best.get("transport_score"),
                "fairness_score":  best.get("fairness_score"),
                "has_govt_price":  best.get("has_govt_price"),
            },
        }

    # ── Step 7: Multi-seller path ─────────────────────────────────────────
    total_available = sum(r["seller"]["quantity"] for r in scored)
    if total_available < required_qty:
        return {
            "success": False,
            "error": (
                f"Total available supply ({total_available} kg) is less than "
                f"required ({required_qty} kg). Not enough inventory across all sellers."
            ),
        }

    # Greedy combination: best-scored sellers first
    scored.sort(key=lambda x: x["fairness_score"], reverse=True)
    combo     = []
    remaining = required_qty

    for entry in scored:
        if remaining <= 0:
            break
        take = min(entry["seller"]["quantity"], remaining)
        # Recalculate transport for this specific allocated quantity
        # (transport_per_kg stays distance-dependent; only total changes)
        combo.append({
            **entry,
            "allocated_qty": take,
        })
        remaining -= take

    rec = _build_multi_text(combo, buyer, govt_price)

    total_qty   = sum(c["allocated_qty"] for c in combo)
    weighted_ep = round(sum(c["effective_price"] * c["allocated_qty"] for c in combo) / total_qty, 2)
    avg_fs      = round(sum(c["fairness_score"] for c in combo) / len(combo), 2)

    return {
        "success":                True,
        "match_type":             "multi",
        "govt_price":             govt_price,
        "govt_price_data":        govt_data,
        "buyer":                  buyer,
        "combination":            combo,
        "total_quantity":         total_qty,
        "weighted_effective_price": weighted_ep,
        "avg_fairness_score":     avg_fs,
        "recommendation":         rec,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Reverse matching: Seller → find best buyers
# ─────────────────────────────────────────────────────────────────────────────

async def _evaluate_buyer(
    buyer:         dict,
    seller:        dict,
    seller_coords: tuple[float, float],
    govt_price:    float | None,
) -> dict | None:
    """
    Evaluate a buyer from the seller's perspective.
    Returns None if geocoding or distance calculation fails.
    """
    # Geocode buyer
    if buyer.get("latitude") and buyer.get("longitude"):
        b_lat, b_lon = buyer["latitude"], buyer["longitude"]
    else:
        b_lat, b_lon = await geocode_city(buyer["city"], buyer["state"])
        if b_lat is None:
            print(f"  ⚠ Geocoding failed for buyer '{buyer['name']}' in {buyer['city']}")
            return None

    route = await get_road_distance(seller_coords, (b_lat, b_lon))
    if route is None:
        print(f"  ⚠ Road distance failed for buyer '{buyer['name']}'")
        return None

    dist_km     = route["distance_km"]
    travel_time = route["travel_time"]
    t_per_kg    = _transport_per_kg(dist_km)
    eff_price   = round(seller["price"] + t_per_kg, 2)

    # Budget compatibility: can the buyer afford seller's price + transport?
    budget_ok   = buyer["budget"] >= eff_price
    budget_diff = round(buyer["budget"] - eff_price, 2)

    # Proximity score (0-100)
    prox_score = max(0.0, 100.0 - dist_km / 5.0)

    # Budget fit score (0-100)
    if budget_ok:
        budget_score = min(100.0, 70.0 + (budget_diff / max(eff_price, 1)) * 100)
    else:
        budget_score = max(0.0, 50.0 + budget_diff / max(eff_price, 1) * 100)

    # Combined score for ranking
    combined_score = round(0.50 * prox_score + 0.50 * budget_score, 2)

    return {
        "buyer":          buyer,
        "buyer_lat":      b_lat,
        "buyer_lon":      b_lon,
        "distance_km":    dist_km,
        "travel_time":    travel_time,
        "transport_per_kg": t_per_kg,
        "effective_price": eff_price,
        "budget_ok":      budget_ok,
        "budget_diff":    budget_diff,
        "prox_score":     round(prox_score, 2),
        "budget_score":   round(budget_score, 2),
        "match_score":    combined_score,
        "govt_price":     govt_price,
    }


async def find_best_buyers(seller: dict, buyers: list[dict]) -> dict:
    """
    Reverse AI matching: find best buyers for a seller.
    Returns ranked list of matching buyers with recommendation text.
    """
    product = seller["product"].strip().lower()

    # ── Step 1: Filter buyers by product ──────────────────────────────────
    matching = [b for b in buyers if b["product"].strip().lower() == product]
    if not matching:
        return {
            "success": False,
            "error": f"No buyers registered looking for '{seller['product']}'. Buyers will be notified when they register."
        }

    # ── Step 2: Government price (live Agmarknet or MSP benchmark fallback) ─
    try:
        govt_data = await get_government_price(seller["product"], seller["state"], seller["district"])
    except Exception as e:
        print(f"  ⚠ Govt price fetch exception: {e}")
        from api_clients import _get_benchmark_fallback_price
        govt_data = _get_benchmark_fallback_price(seller["product"], seller["state"], seller["district"])

    govt_price = round(govt_data["modal_price"], 2) if govt_data and govt_data.get("modal_price") else 30.0

    # ── Step 3: Geocode seller (8 s timeout) ──────────────────────────────
    if seller.get("latitude") and seller.get("longitude"):
        s_lat, s_lon = seller["latitude"], seller["longitude"]
    else:
        try:
            s_lat, s_lon = await asyncio.wait_for(
                geocode_city(seller["city"], seller["state"]),
                timeout=8.0,
            )
        except asyncio.TimeoutError:
            print(f"  ⏱ Geocode timeout for seller '{seller['city']}'")
            s_lat, s_lon = None, None

    if s_lat is None:
        return {
            "success": False,
            "error": f"Could not locate seller city '{seller['city']}'. Try a larger nearby city."
        }

    seller_coords = (s_lat, s_lon)

    # ── Step 4: Evaluate every matching buyer concurrently ────────────────
    async def _safe_eval_buyer(b):
        try:
            return await asyncio.wait_for(
                _evaluate_buyer(b, seller, seller_coords, govt_price),
                timeout=_TASK_TIMEOUT,
            )
        except asyncio.TimeoutError:
            print(f"  ⏱ Timeout evaluating buyer '{b['name']}' — skipped")
            return None
        except Exception as e:
            print(f"  ⚠ Error evaluating buyer '{b['name']}': {e}")
            return None

    tasks   = [_safe_eval_buyer(b) for b in matching]
    results = await asyncio.gather(*tasks)
    scored  = [r for r in results if r is not None]

    if not scored:
        return {
            "success": False,
            "error": "Could not compute distances for any buyer. Check city names and try again."
        }

    # ── Step 5: Rank by match score ───────────────────────────────────────
    scored.sort(key=lambda x: x["match_score"], reverse=True)

    # ── Step 6: Build recommendation ──────────────────────────────────────
    seller_qty = seller["quantity"]
    total_demand = sum(r["buyer"]["required_quantity"] for r in scored)

    # Build recommendation text
    allocated = 0
    buyer_allocations = []
    for entry in scored:
        b = entry["buyer"]
        can_supply = min(b["required_quantity"], seller_qty - allocated)
        if can_supply <= 0:
            continue
        allocated += can_supply
        entry["allocated_qty"] = can_supply
        buyer_allocations.append(entry)

    rec_lines = [f"Based on proximity and budget, we found {len(buyer_allocations)} recommended buyer(s) who can take a total of {allocated} kg of your {seller_qty} kg stock."]

    return {
        "success":          True,
        "govt_price":       govt_price,
        "govt_price_data":  govt_data,
        "seller":           seller,
        "matched_buyers":   scored,
        "buyer_allocations": buyer_allocations,
        "total_demand":     total_demand,
        "total_allocated":  allocated,
        "recommendation":   "\n".join(rec_lines),
    }

