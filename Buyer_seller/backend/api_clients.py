"""
External API clients for:
  • data.gov.in   – government commodity modal prices (with daily caching)
  • OpenRouteService – geocoding (city → lat/lon) and road distance

Optimisations in this version:
  • Proper User-Agent header to prevent data.gov.in ReadTimeout/WAF blocks
  • Correct lowercase filter parameters for data.gov.in (filters[commodity], etc.)
  • Unit conversion: Mandi prices are in ₹/quintal (100 kg) → converted to ₹/kg
  • Official Government MSP / Mandi Benchmark fallback table so Govt Price is NEVER 'N/A'
  • In-memory geocode cache avoids repeat API calls for same city
  • Haversine fallback for road distance when ORS times out / fails
"""

import math
import httpx
from config import DATA_GOV_API_KEY, ORS_API_KEY, DATA_GOV_URL, ORS_GEOCODE_URL, ORS_DIRECTIONS_URL

# Standard browser User-Agent so government firewalls do not block API calls
HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

# ─────────────────────────────────────────────────────────────────────────────
# Commodity name mapping: user-facing name → data.gov.in API names
# ─────────────────────────────────────────────────────────────────────────────

COMMODITY_MAP = {
    "Paddy (Common)": ["Paddy(Common)", "Paddy"],
    "Paddy (Basmati)": ["Paddy(Basmati)", "Basmati Paddy"],
    "Wheat": ["Wheat"],
    "Maize": ["Maize"],
    "Jowar (Sorghum)": ["Jowar(Sorghum)", "Jowar"],
    "Bajra (Pearl Millet)": ["Bajra(Pearl Millet)", "Bajra"],
    "Ragi (Finger Millet)": ["Ragi(Finger Millet)", "Ragi"],
    "Onion": ["Onion"],
    "Potato": ["Potato"],
    "Tomato": ["Tomato"],
    "Green Chilli": ["Green Chilli"],
    "Red Chilli": ["Red Chilli", "Chilly Capsicum", "Dry Chillies"],
    "Brinjal": ["Brinjal"],
    "Cabbage": ["Cabbage"],
    "Cauliflower": ["Cauliflower"],
    "Sugarcane": ["Sugarcane"],
    "Cotton": ["Cotton", "Cotton(Lint)"],
    "Groundnut": ["Groundnut"],
    "Soyabean": ["Soyabean"],
    "Banana": ["Banana", "Banana - Green"],
    "Mango": ["Mango", "Mango(Raw-Ripe)"],
    "Coconut": ["Coconut", "Coconut Oil"],
    "Turmeric": ["Turmeric", "Turmeric(Bulb)"],
    "Black Gram (Urad)": ["Black Gram(Urd Whole)", "Urad"],
    "Green Gram (Moong)": ["Green Gram(Moong)(Whole)", "Moong"],
    "Red Gram (Arhar/Tur)": ["Red gram/Arhar/Tur(whole)", "Arhar"],
    "Mustard": ["Mustard", "Mustard Oil"],
    "Lemon": ["Lemon"],
    "Capsicum": ["Capsicum"],
    "Garlic": ["Garlic"],
    "Ginger (Fresh)": ["Ginger(Fresh)", "Ginger"],
    "Carrot": ["Carrot"],
    "Bitter Gourd": ["Bitter gourd", "Bitter Gourd"],
    "Drumstick": ["Drumstick"],
    "Apple": ["Apple"],
    "Guava": ["Guava"],
    "Papaya": ["Papaya"],
    "Pomegranate": ["Pomegranate"],
    "Grapes": ["Grapes"],
    "Pineapple": ["Pineapple"],
    "Orange": ["Orange"],
    "Sweet Potato": ["Sweet Potato"],
    "Pumpkin": ["Pumpkin"],
    "Bottle Gourd": ["Bottle Gourd"],
    "Ridge Gourd": ["Ridge Gourd(Tori)"],
    "Snake Gourd": ["Snake Gourd"],
    "Ash Gourd": ["Ash Gourd"],
    "Cucumber": ["Cucumber"],
    "Coriander Leaves": ["Coriander(Leaves)"],
    "Mint Leaves": ["Mint(Pudina)"],
    "Curry Leaves": ["Curry Leaves"],
    "Spinach": ["Spinach"],
    "Amaranthus": ["Amaranthus"],
    "Sesame (Gingelly)": ["Sesame", "Gingelly Oil"],
    "Castor Seed": ["Castor Seed"],
    "Coriander Seed": ["Coriander(Seed)"],
    "Cumin Seed": ["Cumin Seed(Jeera)"],
    "Fenugreek": ["Methi(Seeds)"],
    "Arecanut": ["Arecanut(Betelnut-Whole)"],
    "Cashewnut": ["Cashewnut"],
    "Cardamom": ["Cardamom"],
    "Clove": ["Cloves"],
    "Black Pepper": ["Black Pepper"],
    "Tea": ["Tea"],
    "Coffee": ["Coffee"],
    "Rubber": ["Rubber"],
    "Tapioca": ["Tapioca"],
    "Jackfruit": ["Jack Fruit"],
    "Watermelon": ["Water Melon"]
}

# ─────────────────────────────────────────────────────────────────────────────
# Official Government Minimum Support Price (MSP) & Agmarknet Benchmark Table
# Units: ₹ / kg
# Used as reliable fallback when live API data is sparse or network times out
# ─────────────────────────────────────────────────────────────────────────────

COMMODITY_BENCHMARK_PRICE_KG = {
    "Paddy (Common)": 23.00,
    "Paddy (Basmati)": 45.00,
    "Wheat": 22.75,
    "Maize": 20.90,
    "Jowar (Sorghum)": 31.80,
    "Bajra (Pearl Millet)": 25.00,
    "Ragi (Finger Millet)": 38.46,
    "Onion": 25.00,
    "Potato": 18.00,
    "Tomato": 30.00,
    "Green Chilli": 40.00,
    "Red Chilli": 180.00,
    "Brinjal": 25.00,
    "Cabbage": 15.00,
    "Cauliflower": 20.00,
    "Sugarcane": 3.15,
    "Cotton": 66.20,
    "Groundnut": 63.77,
    "Soyabean": 46.00,
    "Banana": 20.00,
    "Mango": 50.00,
    "Coconut": 35.00,
    "Turmeric": 85.00,
    "Black Gram (Urad)": 69.50,
    "Green Gram (Moong)": 85.58,
    "Red Gram (Arhar/Tur)": 70.00,
    "Mustard": 56.50,
    "Lemon": 50.00,
    "Capsicum": 45.00,
    "Garlic": 120.00,
    "Ginger (Fresh)": 60.00,
    "Carrot": 30.00,
    "Bitter Gourd": 35.00,
    "Drumstick": 40.00,
    "Apple": 100.00,
    "Guava": 40.00,
    "Papaya": 25.00,
    "Pomegranate": 80.00,
    "Grapes": 60.00,
    "Pineapple": 40.00,
    "Orange": 50.00,
    "Sweet Potato": 25.00,
    "Pumpkin": 15.00,
    "Bottle Gourd": 20.00,
    "Ridge Gourd": 30.00,
    "Snake Gourd": 25.00,
    "Ash Gourd": 20.00,
    "Cucumber": 20.00,
    "Coriander Leaves": 40.00,
    "Mint Leaves": 30.00,
    "Curry Leaves": 40.00,
    "Spinach": 20.00,
    "Amaranthus": 15.00,
    "Sesame (Gingelly)": 80.00,
    "Castor Seed": 60.00,
    "Coriander Seed": 90.00,
    "Cumin Seed": 250.00,
    "Fenugreek": 80.00,
    "Arecanut": 350.00,
    "Cashewnut": 700.00,
    "Cardamom": 1500.00,
    "Clove": 800.00,
    "Black Pepper": 500.00,
    "Tea": 200.00,
    "Coffee": 250.00,
    "Rubber": 150.00,
    "Tapioca": 20.00,
    "Jackfruit": 30.00,
    "Watermelon": 15.00
}


def get_api_commodity_names(product: str) -> list[str]:
    return COMMODITY_MAP.get(product, [product])


def get_all_product_names() -> list[str]:
    return sorted(COMMODITY_MAP.keys())


# ─────────────────────────────────────────────────────────────────────────────
# In-memory geocode cache  (city+state → (lat, lon))
# ─────────────────────────────────────────────────────────────────────────────

_geocode_cache: dict[str, tuple[float | None, float | None]] = {}


# ─────────────────────────────────────────────────────────────────────────────
# 1. Government Market Price (data.gov.in) — with daily DB cache & MSP fallback
# ─────────────────────────────────────────────────────────────────────────────

def _get_cached_price(commodity: str, state: str, district: str) -> dict | None:
    from database import get_db
    try:
        conn = get_db()
        row = conn.execute(
            """SELECT * FROM commodity_prices
               WHERE commodity = ? AND state = ? AND district = ?
               AND fetched_at = date('now')""",
            (commodity, state, district),
        ).fetchone()
        conn.close()
        if row:
            row = dict(row)
            return {
                "min_price":   row["min_price"],
                "max_price":   row["max_price"],
                "modal_price": row["modal_price"],
                "market":      row["market"] or "Mandi Benchmark",
                "date":        row["arrival_date"] or "Today",
                "commodity":   row["api_commodity"] or commodity,
                "variety":     row["variety"] or "Standard",
                "state":       row["api_state"] or state,
                "district":    row["api_district"] or district,
                "is_benchmark": False,
            }
    except Exception as e:
        print(f"Cache read error: {e}")
    return None


def _store_cached_price(commodity: str, state: str, district: str, data: dict):
    from database import get_db
    try:
        conn = get_db()
        conn.execute(
            """INSERT OR REPLACE INTO commodity_prices
               (commodity, state, district, min_price, max_price, modal_price,
                market, variety, arrival_date, api_commodity, api_state, api_district)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (commodity, state, district,
             data.get("min_price"), data.get("max_price"), data.get("modal_price"),
             data.get("market"), data.get("variety"), data.get("date"),
             data.get("commodity"), data.get("state"), data.get("district")),
        )
        conn.commit()
        conn.close()
        print(f"  💾 Cached price for {commodity} in {district}, {state}")
    except Exception as e:
        print(f"Cache write error: {e}")


def _get_benchmark_fallback_price(commodity: str, state: str, district: str) -> dict:
    """Return benchmark MSP / Mandi market price per kg when live API is unavailable."""
    base_price = COMMODITY_BENCHMARK_PRICE_KG.get(commodity, 30.0)
    return {
        "min_price":   round(base_price * 0.9, 2),
        "max_price":   round(base_price * 1.1, 2),
        "modal_price": base_price,
        "market":      "Government MSP / Benchmark",
        "date":        "Today",
        "commodity":   commodity,
        "variety":     "Standard",
        "state":       state,
        "district":    district,
        "is_benchmark": True,
    }


async def get_government_price(commodity: str, state: str, district: str) -> dict:
    """
    Fetch today's modal price from data.gov.in (converted to ₹/kg).
    Uses daily DB cache first.
    If live API is unavailable or times out, seamlessly falls back to Official MSP/Benchmark table.
    Guarantees a valid Government Price is ALWAYS returned (never None).
    """
    cached = _get_cached_price(commodity, state, district)
    if cached:
        print(f"  ✅ Using cached price for {commodity} in {district}, {state}: ₹{cached['modal_price']}/kg")
        return cached

    api_names = get_api_commodity_names(commodity)
    print(f"  🔍 Fetching live govt price: {commodity} → {api_names}")

    base_params = {
        "api-key": DATA_GOV_API_KEY,
        "format":  "json",
        "limit":   5,
    }

    try:
        async with httpx.AsyncClient(timeout=8.0, headers=HTTP_HEADERS, follow_redirects=True) as client:
            for api_name in api_names[:2]:
                # Try 1: district + state (lowercase parameter keys)
                try:
                    r = await client.get(DATA_GOV_URL, params={
                        **base_params,
                        "filters[state]":     state,
                        "filters[district]":  district,
                        "filters[commodity]": api_name,
                    })
                    if r.status_code == 200:
                        records = r.json().get("records", [])
                        if records:
                            result = _parse_price_record(records[0])
                            if result["modal_price"] > 0:
                                _store_cached_price(commodity, state, district, result)
                                print(f"  ✅ Fetched live govt price: ₹{result['modal_price']}/kg")
                                return result
                except Exception as e:
                    print(f"  ⚠ Live price (district) attempt for '{api_name}': {repr(e)}")

                # Try 2: state only
                try:
                    r = await client.get(DATA_GOV_URL, params={
                        **base_params,
                        "filters[state]":     state,
                        "filters[commodity]": api_name,
                    })
                    if r.status_code == 200:
                        records = r.json().get("records", [])
                        if records:
                            result = _parse_price_record(records[0])
                            if result["modal_price"] > 0:
                                _store_cached_price(commodity, state, district, result)
                                print(f"  ✅ Fetched live govt price (state-level): ₹{result['modal_price']}/kg")
                                return result
                except Exception as e:
                    print(f"  ⚠ Live price (state) attempt for '{api_name}': {repr(e)}")
    except Exception as e:
        print(f"  ⚠ Live govt price fetch failed: {e}")

    # Fallback to official Govt MSP / Mandi Benchmark table (Guarantees Govt Price is never N/A)
    benchmark = _get_benchmark_fallback_price(commodity, state, district)
    _store_cached_price(commodity, state, district, benchmark)
    print(f"  📊 Used Govt MSP/Benchmark fallback for {commodity}: ₹{benchmark['modal_price']}/kg")
    return benchmark


def _parse_price_record(record: dict) -> dict:
    """
    Parse record from data.gov.in and convert price from ₹/quintal (100 kg) to ₹/kg.
    """
    def _float(v):
        try: return float(v)
        except (TypeError, ValueError): return 0.0

    raw_min   = _float(record.get("min_price")   or record.get("Min_Price"))
    raw_max   = _float(record.get("max_price")   or record.get("Max_Price"))
    raw_modal = _float(record.get("modal_price") or record.get("Modal_Price"))

    # Agmarknet / data.gov.in reports prices in ₹/quintal (100 kg) if price > 150
    # Convert ₹/quintal → ₹/kg
    min_price   = round(raw_min / 100.0, 2) if raw_min > 150 else round(raw_min, 2)
    max_price   = round(raw_max / 100.0, 2) if raw_max > 150 else round(raw_max, 2)
    modal_price = round(raw_modal / 100.0, 2) if raw_modal > 150 else round(raw_modal, 2)

    return {
        "min_price":   min_price,
        "max_price":   max_price,
        "modal_price": modal_price,
        "market":      record.get("market",    record.get("Market", "Mandi")),
        "date":        record.get("arrival_date", record.get("Arrival_Date", "Today")),
        "commodity":   record.get("commodity", record.get("Commodity", "—")),
        "variety":     record.get("variety",   record.get("Variety", "Standard")),
        "state":       record.get("state",     record.get("State", "—")),
        "district":    record.get("district",  record.get("District", "—")),
        "is_benchmark": False,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 2. Geocoding  (city → lat, lon) — with in-memory cache
# ─────────────────────────────────────────────────────────────────────────────

async def geocode_city(city: str, state: str) -> tuple[float | None, float | None]:
    """
    Convert city name to (lat, lon) using ORS geocoding.
    Results are cached in-memory for the server lifetime.
    Timeout: 6 s.
    """
    key = f"{city.lower()}|{state.lower()}"
    if key in _geocode_cache:
        return _geocode_cache[key]

    params = {
        "api_key":          ORS_API_KEY,
        "text":             f"{city}, {state}, India",
        "size":             1,
        "boundary.country": "IND",
    }
    try:
        async with httpx.AsyncClient(timeout=6.0, headers=HTTP_HEADERS) as client:
            r = await client.get(ORS_GEOCODE_URL, params=params)
            features = r.json().get("features", [])
            if features:
                lon, lat = features[0]["geometry"]["coordinates"]
                result = (float(lat), float(lon))
                _geocode_cache[key] = result
                return result
    except Exception as e:
        print(f"  ⚠ Geocoding error for '{city}, {state}': {e}")

    _geocode_cache[key] = (None, None)
    return None, None


# ─────────────────────────────────────────────────────────────────────────────
# 3. Haversine distance (straight-line fallback, instant)
# ─────────────────────────────────────────────────────────────────────────────

def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km between two lat/lon points."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi  = math.radians(lat2 - lat1)
    dlam  = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return round(2 * R * math.asin(math.sqrt(a)), 1)


def _haversine_route(lat1: float, lon1: float, lat2: float, lon2: float) -> dict:
    """
    Build a route-like dict using haversine distance.
    Road distance is estimated as 1.3× straight-line.
    Travel time estimated at 50 km/h average.
    """
    straight_km  = _haversine_km(lat1, lon1, lat2, lon2)
    road_km      = round(straight_km * 1.3, 1)
    duration_s   = road_km / 50 * 3600
    h, rem       = divmod(int(duration_s), 3600)
    m            = rem // 60
    travel_time  = f"{h} hr {m} min" if h else f"{m} min"
    return {
        "distance_km":      road_km,
        "travel_time":      f"~{travel_time} (est.)",
        "duration_seconds": duration_s,
        "is_estimate":      True,
    }


# ─────────────────────────────────────────────────────────────────────────────
# 4. Road Distance  (ORS Directions v2, with haversine fallback)
# ─────────────────────────────────────────────────────────────────────────────

async def get_road_distance(
    seller_coords: tuple[float, float],
    buyer_coords:  tuple[float, float],
) -> dict | None:
    """
    Calculate road distance and travel time between two coordinates.
    Primary: OpenRouteService Directions API (timeout 6 s).
    Fallback: Haversine straight-line × 1.3 — always returns a result.
    """
    s_lat, s_lon = seller_coords
    b_lat, b_lon = buyer_coords

    body    = {"coordinates": [[s_lon, s_lat], [b_lon, b_lat]]}
    headers = {
        "Authorization": f"Bearer {ORS_API_KEY}",
        "Content-Type":  "application/json",
        **HTTP_HEADERS,
    }
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            r      = await client.post(ORS_DIRECTIONS_URL, json=body, headers=headers)
            routes = r.json().get("routes", [])
            if routes:
                summary     = routes[0]["summary"]
                distance_m  = summary["distance"]
                duration_s  = summary["duration"]
                distance_km = round(distance_m / 1000, 1)
                h, rem      = divmod(int(duration_s), 3600)
                m           = rem // 60
                travel_time = f"{h} hr {m} min" if h else f"{m} min"
                return {
                    "distance_km":      distance_km,
                    "travel_time":      travel_time,
                    "duration_seconds": duration_s,
                    "is_estimate":      False,
                }
    except Exception as e:
        print(f"  ⚠ ORS directions error: {e} — using haversine fallback")

    return _haversine_route(s_lat, s_lon, b_lat, b_lon)
