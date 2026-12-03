"""
FastAPI application – AgriMarket AI Marketplace

Match Caching System:
  • Every registration triggers a background match computation → cached in DB
  • Whenever a new seller/buyer registers, all cached matches for that product
    (of the opposite type) are marked stale
  • GET /api/sellers/{id}/match  → returns cached result INSTANTLY if fresh;
    returns stale result immediately + triggers background refresh if stale;
    only computes synchronously if no cache exists (first-ever check)
  • GET /api/sellers / /api/buyers → includes match_status per row for the UI

Routes:
  POST /api/sellers              – register seller (fast, geocode only)
  GET  /api/sellers              – list sellers with match_status
  GET  /api/sellers/{id}/match   – cached-first match for a seller
  POST /api/buyers               – register buyer (fast, geocode only)
  GET  /api/buyers               – list buyers with match_status
  GET  /api/buyers/{id}/match    – cached-first match for a buyer
  GET  /api/match-history        – past matches log
  GET  /api/products             – product dropdown list
  GET  /api/health               – health check
  Static files at "/"            – serves ../frontend/
"""

import asyncio
import json
import os
import subprocess
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from database import (
    init_db, get_db,
    get_cached_match, save_cached_match,
    mark_product_caches_stale, get_match_status_map,
)
from ai_engine import find_best_match, find_best_buyers
from api_clients import geocode_city, get_all_product_names

# ─────────────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="AgriMarket AI",
    description="AI-Powered Fair Price Agricultural Marketplace",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/debug-js")
def debug_js():
    try:
        import subprocess, os
        result = subprocess.run(['node', '-c', '../frontend/app.js'], capture_output=True, text=True, cwd=os.path.dirname(__file__))
        return {"returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
    except Exception as e:
        return {"error": str(e)}


@app.on_event("startup")
async def startup():
    init_db()


# ─────────────────────────────────────────────────────────────────────────────
# Pydantic request models
# ─────────────────────────────────────────────────────────────────────────────

class SellerIn(BaseModel):
    name:            str
    phone:           str
    product:         str
    quantity:        float
    price:           float
    city:            str
    district:        str
    state:           str
    village:         Optional[str] = None
    seller_language: str = "en"


class BuyerIn(BaseModel):
    name:              str
    phone:             str
    product:           str
    required_quantity: float
    budget:            float
    city:              str
    district:          str
    state:             str


class MatchRequest(BaseModel):
    buyer_id: int


class SellerMatchRequest(BaseModel):
    seller_id: int


# ─────────────────────────────────────────────────────────────────────────────
# Background match helpers
# ─────────────────────────────────────────────────────────────────────────────

async def _bg_compute_seller_match(seller_id: int):
    """Background task: compute and cache match for a seller."""
    print(f"  🔄 [BG] Computing seller match for id={seller_id}…")
    try:
        conn = get_db()
        seller = conn.execute("SELECT * FROM sellers WHERE id=?", (seller_id,)).fetchone()
        buyers = conn.execute("SELECT * FROM buyers").fetchall()
        conn.close()
        if not seller:
            return
        result = await find_best_buyers(dict(seller), [dict(b) for b in buyers])
        save_cached_match("seller", seller_id, dict(seller)["product"], result)
        print(f"  ✅ [BG] Seller {seller_id} match cached (success={result.get('success')})")
    except Exception as e:
        print(f"  ⚠ [BG] Seller {seller_id} match failed: {e}")


async def _bg_compute_buyer_match(buyer_id: int):
    """Background task: compute and cache match for a buyer."""
    print(f"  🔄 [BG] Computing buyer match for id={buyer_id}…")
    try:
        conn = get_db()
        buyer   = conn.execute("SELECT * FROM buyers WHERE id=?", (buyer_id,)).fetchone()
        sellers = conn.execute("SELECT * FROM sellers").fetchall()
        conn.close()
        if not buyer:
            return
        result = await find_best_match(dict(buyer), [dict(s) for s in sellers])
        save_cached_match("buyer", buyer_id, dict(buyer)["product"], result)
        if result.get("success"):
            _save_match(buyer_id, dict(buyer), result)
        print(f"  ✅ [BG] Buyer {buyer_id} match cached (success={result.get('success')})")
    except Exception as e:
        print(f"  ⚠ [BG] Buyer {buyer_id} match failed: {e}")


async def _bg_refresh_stale_sellers(product: str):
    """Refresh all stale seller caches for a product (after new buyer registers)."""
    try:
        conn = get_db()
        rows = conn.execute(
            "SELECT entity_id FROM cached_matches WHERE entity_type='seller' AND product=? AND is_stale=1",
            (product,)
        ).fetchall()
        conn.close()
        for r in rows:
            asyncio.create_task(_bg_compute_seller_match(r["entity_id"]))
    except Exception as e:
        print(f"  ⚠ Stale seller refresh error: {e}")


async def _bg_refresh_stale_buyers(product: str):
    """Refresh all stale buyer caches for a product (after new seller registers)."""
    try:
        conn = get_db()
        rows = conn.execute(
            "SELECT entity_id FROM cached_matches WHERE entity_type='buyer' AND product=? AND is_stale=1",
            (product,)
        ).fetchall()
        conn.close()
        for r in rows:
            asyncio.create_task(_bg_compute_buyer_match(r["entity_id"]))
    except Exception as e:
        print(f"  ⚠ Stale buyer refresh error: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# Product list endpoint
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/products", summary="List all available product names")
async def list_products():
    return get_all_product_names()


# ─────────────────────────────────────────────────────────────────────────────
# Price hint endpoint (live govt price for registration forms)
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/price-hint", summary="Get today's govt reference price for a product")
async def price_hint(product: str, state: str = "Tamil Nadu", district: str = ""):
    """
    Returns today's government modal price (₹/kg) for a product.
    Used on registration form to help farmers set a fair price.
    """
    from api_clients import get_government_price, _get_benchmark_fallback_price, COMMODITY_BENCHMARK_PRICE_KG
    try:
        if district:
            data = await get_government_price(product, state, district)
        else:
            data = _get_benchmark_fallback_price(product, state, district)
    except Exception:
        data = _get_benchmark_fallback_price(product, state, district)

    modal = data.get("modal_price", 0) if data else 0
    benchmark = COMMODITY_BENCHMARK_PRICE_KG.get(product, 30.0)

    return {
        "product":      product,
        "modal_price":  modal,
        "min_price":    data.get("min_price", round(benchmark * 0.9, 2)) if data else round(benchmark * 0.9, 2),
        "max_price":    data.get("max_price", round(benchmark * 1.1, 2)) if data else round(benchmark * 1.1, 2),
        "market":       data.get("market", "Benchmark") if data else "Benchmark",
        "date":         data.get("date", "Today") if data else "Today",
        "is_benchmark": data.get("is_benchmark", True) if data else True,
        "suggested_min": round(modal * 0.9, 2) if modal else round(benchmark * 0.85, 2),
        "suggested_max": round(modal * 1.15, 2) if modal else round(benchmark * 1.1, 2),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Reverse geocode endpoint (GPS → city/district/state)
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/reverse-geocode", summary="Convert lat/lon to city, district, state")
async def reverse_geocode(lat: float, lon: float):
    """
    Reverse-geocode GPS coordinates to find city, district, state.
    Uses OpenRouteService reverse geocoding.
    """
    import httpx
    from config import ORS_API_KEY
    from api_clients import HTTP_HEADERS

    try:
        params = {
            "api_key": ORS_API_KEY,
            "point.lat": lat,
            "point.lon": lon,
            "size": 1,
            "boundary.country": "IND",
        }
        async with httpx.AsyncClient(timeout=6.0, headers=HTTP_HEADERS) as client:
            r = await client.get("https://api.openrouteservice.org/geocode/reverse", params=params)
            features = r.json().get("features", [])
            if features:
                props = features[0].get("properties", {})
                city = props.get("locality", "") or props.get("name", "") or props.get("county", "")
                district = props.get("county", "") or props.get("macrocounty", "") or city
                state = props.get("region", "") or "Tamil Nadu"
                neighbourhood = props.get("neighbourhood", "") or props.get("suburb", "") or props.get("localadmin", "")
                return {
                    "success": True,
                    "city": city,
                    "district": district,
                    "state": state,
                    "neighbourhood": neighbourhood,
                    "label": props.get("label", ""),
                }
    except Exception as e:
        print(f"  ⚠ Reverse geocode error: {e}")

    return {"success": False, "city": "", "district": "", "state": ""}


# ─────────────────────────────────────────────────────────────────────────────
# SELLER endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/api/sellers", summary="Register a new seller (fast)")
async def register_seller(data: SellerIn):
    """
    1. Geocodes city (8 s timeout) → saves to DB.
    2. Marks all existing buyer caches for this product stale.
    3. Starts background computation of this seller's match.
    Returns immediately — user never waits for AI.
    """
    try:
        lat, lon = await asyncio.wait_for(geocode_city(data.city, data.state), timeout=8.0)
    except asyncio.TimeoutError:
        lat, lon = None, None

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO sellers
           (name,phone,product,quantity,price,city,district,state,village,latitude,longitude,seller_language)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (data.name, data.phone, data.product, data.quantity, data.price,
         data.city, data.district, data.state, data.village, lat, lon,
         data.seller_language),
    )
    sid = cur.lastrowid
    conn.commit()
    conn.close()

    # ── Cache invalidation + background refresh ──────────────────────────
    # Mark all buyer caches stale (their seller pool just changed)
    mark_product_caches_stale("buyer", data.product)
    # Kick off background match for this new seller
    asyncio.create_task(_bg_compute_seller_match(sid))
    # Also refresh stale buyer caches in background
    asyncio.create_task(_bg_refresh_stale_buyers(data.product))

    return {
        "success":   True,
        "seller_id": sid,
        "message":   f"Seller '{data.name}' registered! Match is being computed in the background.",
        "geocoded":  lat is not None,
    }


@app.get("/api/sellers", summary="List all sellers with match_status")
async def list_sellers(lang: Optional[str] = None):
    conn = get_db()
    if lang in ("en", "ta"):
        rows = conn.execute(
            "SELECT * FROM sellers WHERE seller_language=? ORDER BY created_at DESC",
            (lang,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM sellers ORDER BY created_at DESC").fetchall()
    conn.close()

    status_map = get_match_status_map("seller")
    result = []
    for r in rows:
        d = dict(r)
        s = status_map.get(r["id"])
        d["match_status"]  = s["status"] if s else "none"         # 'fresh'|'stale'|'none'
        d["match_cached_at"] = s["calculated_at"] if s else None
        result.append(d)
    return result


@app.get("/api/sellers/{seller_id}/match", summary="Cached-first match for a seller")
async def match_seller_by_id(seller_id: int):
    """
    Cache-first logic:
      • fresh cache  → return instantly (from DB, no API calls)
      • stale cache  → return stale result immediately + trigger background refresh
      • no cache     → compute synchronously (first ever click only)
    """
    conn = get_db()
    seller = conn.execute("SELECT * FROM sellers WHERE id=?", (seller_id,)).fetchone()
    if not seller:
        conn.close()
        raise HTTPException(status_code=404, detail="Seller not found")
    conn.close()

    cached = get_cached_match("seller", seller_id)

    if cached and not cached["is_stale"]:
        # ✅ Fresh cache — instant return
        result = cached["match_data"]
        result["_cache"] = "fresh"
        result["_cached_at"] = cached["calculated_at"]
        return result

    if cached and cached["is_stale"]:
        # 🟡 Stale cache — return old result now, refresh in background
        asyncio.create_task(_bg_compute_seller_match(seller_id))
        result = cached["match_data"]
        result["_cache"] = "stale"
        result["_cached_at"] = cached["calculated_at"]
        return result

    # 🔵 No cache — compute synchronously (only on first-ever click)
    conn = get_db()
    buyers = conn.execute("SELECT * FROM buyers").fetchall()
    conn.close()
    result = await find_best_buyers(dict(seller), [dict(b) for b in buyers])
    save_cached_match("seller", seller_id, dict(seller)["product"], result)
    result["_cache"] = "computed"
    return result


# ─────────────────────────────────────────────────────────────────────────────
# BUYER endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/api/buyers", summary="Register a new buyer (fast)")
async def register_buyer(data: BuyerIn):
    """
    1. Geocodes city (8 s timeout) → saves to DB.
    2. Marks all existing seller caches for this product stale.
    3. Starts background computation of this buyer's match.
    Returns immediately — user never waits for AI.
    """
    try:
        lat, lon = await asyncio.wait_for(geocode_city(data.city, data.state), timeout=8.0)
    except asyncio.TimeoutError:
        lat, lon = None, None

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO buyers
           (name,phone,product,required_quantity,budget,city,district,state,latitude,longitude)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (data.name, data.phone, data.product, data.required_quantity, data.budget,
         data.city, data.district, data.state, lat, lon),
    )
    bid = cur.lastrowid
    conn.commit()
    conn.close()

    # ── Cache invalidation + background refresh ──────────────────────────
    mark_product_caches_stale("seller", data.product)
    asyncio.create_task(_bg_compute_buyer_match(bid))
    asyncio.create_task(_bg_refresh_stale_sellers(data.product))

    return {
        "success":  True,
        "buyer_id": bid,
        "message":  f"Buyer '{data.name}' registered! Match is being computed in the background.",
        "geocoded": lat is not None,
    }


@app.get("/api/buyers", summary="List all buyers with match_status")
async def list_buyers():
    conn = get_db()
    rows = conn.execute("SELECT * FROM buyers ORDER BY created_at DESC").fetchall()
    conn.close()

    status_map = get_match_status_map("buyer")
    result = []
    for r in rows:
        d = dict(r)
        s = status_map.get(r["id"])
        d["match_status"]    = s["status"] if s else "none"
        d["match_cached_at"] = s["calculated_at"] if s else None
        result.append(d)
    return result


@app.get("/api/buyers/{buyer_id}/match", summary="Cached-first match for a buyer")
async def match_buyer_by_id(buyer_id: int):
    """
    Cache-first logic — same pattern as seller match.
    """
    conn = get_db()
    buyer = conn.execute("SELECT * FROM buyers WHERE id=?", (buyer_id,)).fetchone()
    if not buyer:
        conn.close()
        raise HTTPException(status_code=404, detail="Buyer not found")
    conn.close()

    cached = get_cached_match("buyer", buyer_id)

    if cached and not cached["is_stale"]:
        result = cached["match_data"]
        result["_cache"] = "fresh"
        result["_cached_at"] = cached["calculated_at"]
        return result

    if cached and cached["is_stale"]:
        asyncio.create_task(_bg_compute_buyer_match(buyer_id))
        result = cached["match_data"]
        result["_cache"] = "stale"
        result["_cached_at"] = cached["calculated_at"]
        return result

    # No cache — compute synchronously
    conn = get_db()
    sellers = conn.execute("SELECT * FROM sellers").fetchall()
    conn.close()
    result = await find_best_match(dict(buyer), [dict(s) for s in sellers])
    save_cached_match("buyer", buyer_id, dict(buyer)["product"], result)
    if result.get("success"):
        _save_match(buyer_id, dict(buyer), result)
    result["_cache"] = "computed"
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Legacy AI Match endpoints (kept for backward compatibility)
# ─────────────────────────────────────────────────────────────────────────────

@app.post("/api/match", summary="[Legacy] Run AI matching for a buyer")
async def match(req: MatchRequest):
    conn = get_db()
    buyer = conn.execute("SELECT * FROM buyers WHERE id=?", (req.buyer_id,)).fetchone()
    if not buyer:
        conn.close()
        raise HTTPException(status_code=404, detail="Buyer not found")
    sellers = conn.execute("SELECT * FROM sellers").fetchall()
    conn.close()
    result = await find_best_match(dict(buyer), [dict(s) for s in sellers])
    if result["success"]:
        _save_match(req.buyer_id, dict(buyer), result)
    return result


@app.post("/api/match-seller", summary="[Legacy] Run reverse AI matching for a seller")
async def match_seller(req: SellerMatchRequest):
    conn = get_db()
    seller = conn.execute("SELECT * FROM sellers WHERE id=?", (req.seller_id,)).fetchone()
    if not seller:
        conn.close()
        raise HTTPException(status_code=404, detail="Seller not found")
    buyers = conn.execute("SELECT * FROM buyers").fetchall()
    conn.close()
    return await find_best_buyers(dict(seller), [dict(b) for b in buyers])


def _save_match(buyer_id: int, buyer: dict, result: dict):
    """Persist match result to history table."""
    try:
        mtype = result["match_type"]
        if mtype == "single":
            best         = result["best_match"]
            seller_ids   = json.dumps([best["seller"]["id"]])
            seller_names = best["seller"]["name"]
            dist         = best["distance_km"]
            travel       = best["travel_time"]
            t_cost       = best["transport_per_kg"]
            eff_price    = best["effective_price"]
            score        = best["fairness_score"]
            is_multi     = 0
        else:
            combo        = result["combination"]
            seller_ids   = json.dumps([c["seller"]["id"] for c in combo])
            seller_names = ", ".join(c["seller"]["name"] for c in combo)
            dist         = round(sum(c["distance_km"] for c in combo) / len(combo), 1)
            travel       = "Multiple routes"
            t_cost       = round(sum(c["transport_per_kg"] * c["allocated_qty"] for c in combo)
                                  / sum(c["allocated_qty"] for c in combo), 2)
            eff_price    = result["weighted_effective_price"]
            score        = result["avg_fairness_score"]
            is_multi     = 1

        conn = get_db()
        conn.execute(
            """INSERT INTO match_history
               (buyer_id,buyer_name,seller_ids,seller_names,product,government_price,
                is_multi_seller,distance_km,travel_time,transport_cost,effective_price,
                fairness_score,recommendation,match_data)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (buyer_id, buyer["name"], seller_ids, seller_names, buyer["product"],
             result.get("govt_price"), is_multi, dist, travel, t_cost, eff_price,
             score, result["recommendation"], json.dumps(result, default=str)),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Warning: Could not save match history – {e}")


# ─────────────────────────────────────────────────────────────────────────────
# Match History
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/match-history", summary="List all past matches")
async def match_history():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM match_history ORDER BY created_at DESC LIMIT 100"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ─────────────────────────────────────────────────────────────────────────────
# Health check
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


# ─────────────────────────────────────────────────────────────────────────────
# Serve frontend static files  (must be LAST so /api/* routes take priority)
# ─────────────────────────────────────────────────────────────────────────────

_frontend_dir = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.isdir(_frontend_dir):
    app.mount("/", StaticFiles(directory=_frontend_dir, html=True), name="frontend")
else:
    print(f"⚠ Frontend directory not found at {_frontend_dir}")
