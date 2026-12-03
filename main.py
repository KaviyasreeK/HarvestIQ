import os
import asyncio
from contextlib import asynccontextmanager
from typing import Any, Optional
import logging
import time
import uuid
import re
import requests
import json
import datetime

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, JSONResponse, StreamingResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel

from crop_recommendation.cache_backend import cache_backend_name, cache_incr_with_ttl
from crop_recommendation.database import MainSessionLocal, SourceSessionLocal, dataset_engine, main_engine, source_engine
from crop_recommendation.crop_rules_service import month_label, month_to_int
from crop_recommendation.import_datasets import import_all_datasets
from crop_recommendation.location_service import find_nearest_location
from crop_recommendation.logging_utils import configure_logging
from crop_recommendation.metrics import increment, observe_latency, prometheus_text
from crop_recommendation.models import AuditLog, LiveMarketPriceCache, PredictionRecord, ProfitCalculationLog
from crop_recommendation.models import CropCostBaseline, CropMarketPriceFallback, CropRule, CropYieldBaseline, GeoLookup
from crop_recommendation.performance import set_request_context, timed_step
from crop_recommendation.profit_service import calculate_crop_profit
from crop_recommendation.recommendation_engine import apply_profit_governance, clear_artifact_cache, generate_recommendations
from crop_recommendation.schemas import ProfitRecalculateRequest, ProfitResponse, RecommendationRequest, RecommendationResponse
from crop_recommendation.train_model import ensure_model_artifacts, load_artifact_metadata, train_model
from crop_recommendation.weather_service import get_weather

from sqlalchemy import inspect
from disease.predict import predict_disease

configure_logging()
logger = logging.getLogger(__name__)

def _ensure_nullable_column(engine, table_name: str, column_name: str, column_type: str) -> None:
    inspector = inspect(engine)
    existing_columns = {
        column["name"]
        for column in inspector.get_columns(table_name)
    }
    if column_name in existing_columns:
        return
    ddl_type = "DATETIME" if engine.dialect.name == "sqlite" else column_type
    with engine.begin() as connection:
        connection.exec_driver_sql(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl_type}")

def _ensure_main_schema_compatibility() -> None:
    _ensure_nullable_column(main_engine, "prediction_records", "deleted_at", "TIMESTAMP WITH TIME ZONE")
    _ensure_nullable_column(main_engine, "profit_calculation_logs", "deleted_at", "TIMESTAMP WITH TIME ZONE")

def ensure_project_ready() -> None:
    if _auth_enabled() and not os.getenv("API_KEY"):
        raise RuntimeError("API_AUTH_ENABLED=true requires API_KEY.")
    if os.getenv("ENV_VALIDATION_STRICT", "false").lower() == "true":
        required = ["DATABASE_URL", "SOURCE_DATABASE_URL"]
        missing = [name for name in required if not os.getenv(name)]
        if missing:
            raise RuntimeError(f"Missing required environment variables: {missing}")
    for table in (PredictionRecord.__table__, LiveMarketPriceCache.__table__, ProfitCalculationLog.__table__, AuditLog.__table__):
        table.create(bind=main_engine, checkfirst=True)
    _ensure_main_schema_compatibility()
    for table in (PredictionRecord.__table__, LiveMarketPriceCache.__table__, ProfitCalculationLog.__table__, AuditLog.__table__):
        for index in table.indexes:
            index.create(bind=main_engine, checkfirst=True)
    for table in (GeoLookup.__table__, CropRule.__table__, CropYieldBaseline.__table__, CropCostBaseline.__table__, CropMarketPriceFallback.__table__):
        table.create(bind=dataset_engine, checkfirst=True)
        for index in table.indexes:
            index.create(bind=dataset_engine, checkfirst=True)
    if os.getenv("RUN_DATASET_IMPORT_ON_STARTUP", "false").lower() == "true":
        import_all_datasets()
    clear_artifact_cache()
    ensure_model_artifacts()

def _cors_allowed_origins() -> list[str]:
    raw = os.getenv("CORS_ALLOWED_ORIGINS", "").strip()
    if raw:
        origins = [value.strip() for value in raw.split(",") if value.strip()]
        if origins:
            return origins
    return [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
        "*"
    ]

@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        ensure_project_ready()
        logger.info("Application startup complete.")
        yield
    except Exception:
        logger.exception("Application startup failed.")
        raise

app = FastAPI(title="HarvestIQ Prediction API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def _auth_enabled() -> bool:
    return os.getenv("API_AUTH_ENABLED", "false").lower() == "true"

def _validate_api_key(request: Request) -> None:
    if not _auth_enabled():
        return
    expected = os.getenv("API_KEY")
    provided = request.headers.get("x-api-key") or request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not expected:
        raise HTTPException(status_code=500, detail="API authentication is enabled but API_KEY is not configured")
    if provided != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

def _rate_limit(request: Request) -> None:
    limit = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))
    if limit <= 0:
        return
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    client = forwarded or (request.client.host if request.client else "unknown")
    key = f"rate:{client}:{int(time.time() // 60)}"
    count = cache_incr_with_ttl(key, 70)
    if count > limit:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

def _payload_limit(request: Request) -> None:
    max_bytes = int(os.getenv("MAX_PAYLOAD_BYTES", str(1024 * 1024)))
    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > max_bytes:
        raise HTTPException(status_code=413, detail="Payload too large")

def _audit_request(request: Request, request_id: str, status_code: int) -> None:
    if os.getenv("AUDIT_LOGGING_ENABLED", "true").lower() != "true":
        return
    session = MainSessionLocal()
    try:
        session.add(
            AuditLog(
                request_id=request_id,
                event_type="api_request",
                actor=request.headers.get("x-farmer-id") or (request.client.host if request.client else None),
                path=request.url.path,
                status_code=status_code,
                payload_json={"method": request.method},
            )
        )
        session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()

@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    set_request_context(request_id)
    start = time.perf_counter()
    try:
        if request.method != "OPTIONS" and request.url.path not in {"/health", "/ready", "/metrics"}:
            with timed_step("request_validation", logger, path=request.url.path):
                _payload_limit(request)
                _rate_limit(request)
                _validate_api_key(request)
        timeout_seconds = float(os.getenv("API_REQUEST_TIMEOUT_SECONDS", "12"))
        # Chat and AI endpoints need much more time (Ollama: 90s + Gemini fallback: 15s)
        long_timeout_paths = {"/chat", "/disease-detect"}
        if request.url.path in long_timeout_paths:
            timeout_seconds = float(os.getenv("CHAT_TIMEOUT_SECONDS", "120"))
        response = await asyncio.wait_for(call_next(request), timeout=timeout_seconds)
    except HTTPException as exc:
        response = Response(content=f'{{"detail":"{exc.detail}"}}', status_code=exc.status_code, media_type="application/json")
    except asyncio.TimeoutError:
        response = Response(content='{"detail":"Request timed out"}', status_code=504, media_type="application/json")
    except Exception:
        logger.exception("%s %s failed request_id=%s.", request.method, request.url.path, request_id)
        raise

    elapsed = time.perf_counter() - start
    observe_latency(f"http_{request.url.path}", elapsed)
    increment(f"http_status_{response.status_code}")
    response.headers["x-request-id"] = request_id
    response.headers["x-response-time-ms"] = str(round(elapsed * 1000, 2))
    status_code = response.status_code
    message = f"{request.method} {request.url.path} {status_code} request_id={request_id} elapsed_ms={round(elapsed * 1000, 2)}"
    if status_code >= 500:
        logger.error("%s ERROR", message)
    elif status_code >= 400:
        logger.warning("%s", message)
    else:
        logger.info("%s OK", message)
    _audit_request(request, request_id, status_code)
    return response

@app.get("/health")
def health():
    return {
        "status": "ok",
        "cache_backend": cache_backend_name(),
    }


@app.post("/admin/load-tnau-datasets")
async def load_tnau_datasets_endpoint():
    """
    One-shot admin endpoint to load the large TNAU CSV baselines into the
    source database.  Replaces any existing rows if the tables have fewer
    than 15 000 rows (i.e. only the small Excel seed was previously loaded).

    Returns a summary with row counts for each table.
    """
    import threading
    from sqlalchemy import text as sa_text

    def _run_import():
        try:
            import_all_datasets()
        except Exception as exc:
            logger.exception("TNAU dataset import error: %s", exc)

    # Run in a background thread so the HTTP response returns immediately
    t = threading.Thread(target=_run_import, daemon=True)
    t.start()

    # Quick row count snapshot
    counts = {}
    try:
        with source_engine.connect() as conn:
            for tbl in ("crop_yield_baselines", "crop_cost_baselines", "crop_market_price_fallbacks"):
                try:
                    n = conn.execute(sa_text(f"SELECT COUNT(*) FROM {tbl}")).scalar()
                    counts[tbl] = int(n)
                except Exception:
                    counts[tbl] = "table_not_ready"
    except Exception as exc:
        counts["error"] = str(exc)

    return {
        "status": "import_started_in_background",
        "message": "The TNAU CSV migration is running. Restart the server after ~60 seconds to apply.",
        "pre_migration_row_counts": counts,
    }


@app.get("/ready")
def ready():
    checks = {"main_database": False, "source_database": False, "model_artifacts": False}
    try:
        with main_engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        checks["main_database"] = True
    except Exception as exc:
        checks["main_database_error"] = str(exc)
    try:
        with source_engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        checks["source_database"] = True
    except Exception as exc:
        checks["source_database_error"] = str(exc)
    try:
        ensure_model_artifacts()
        checks["model_artifacts"] = True
        checks["model_metadata"] = load_artifact_metadata()
    except Exception as exc:
        checks["model_artifacts_error"] = str(exc)
    status = "ready" if all(checks[key] for key in ("main_database", "source_database", "model_artifacts")) else "not_ready"
    return {"status": status, "checks": checks}

@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    return prometheus_text()

@app.post("/admin/model/retrain")
def admin_retrain():
    if os.getenv("ADMIN_TRAINING_ENABLED", "false").lower() != "true":
        raise HTTPException(status_code=403, detail="Admin training pipeline is disabled")
    train_model()
    clear_artifact_cache()
    return {"status": "trained", "model_metadata": load_artifact_metadata()}

@app.post("/recommend", response_model=RecommendationResponse)
def recommend(data: RecommendationRequest):
    if data.latitude is None or data.longitude is None:
        if data.lat is None or data.lon is None:
            raise HTTPException(status_code=422, detail="latitude and longitude are required")
    if data.month is None:
        data.month = datetime.datetime.now().month
    return generate_recommendations(data)

@app.post("/profit/recalculate", response_model=ProfitResponse)
def profit_recalculate(data: ProfitRecalculateRequest):
    return calculate_crop_profit(
        crop=data.crop,
        district=data.district,
        taluk=data.taluk,
        internal_tract=data.internal_tract,
        month=month_to_int(data.month),
        land_acres=data.land_acres,
        effective_rainfall_mm=data.effective_rainfall_mm,
        rainfall_score=data.rainfall_score,
        temp_score=data.temp_score,
        humidity_score=data.humidity_score,
        water_score=data.water_score,
        season_score=data.season_score,
        preferred_market=data.preferred_market,
        user_cost_overrides=data.user_cost_overrides,
    )



@app.get("/location-context")
def location_context(
    lat: float = Query(...),
    lon: float = Query(...),
    month: Optional[int] = Query(default=None),
    district: Optional[str] = Query(default=None),
    place: Optional[str] = Query(default=None)
):
    dist = district if district else place
    detected = find_nearest_location(lat, lon, district_hint=dist)
    payload = {
        "district": detected["district"],
        "taluk": detected["taluk"],
        "internal_tract": detected["internal_tract"],
        "district_source": "geo_lookup",
        "district_hint_used": detected["district_hint_used"],
        "district_hint_matched": detected["district_hint_matched"],
        "location_supported": detected["location_supported"],
        "location_warning": detected["location_warning"],
        "soil_type": detected["soil_type"],
        "n": detected["n"],
        "p": detected["p"],
        "k": detected["k"],
        "ph": detected["ph"],
        "baseline_n": detected["n"],
        "baseline_p": detected["p"],
        "baseline_k": detected["k"],
        "baseline_ph": detected["ph"],
        "primary_water_source": detected["primary_water_source"],
        "water_availability_status": detected["water_availability_status"],
        "distance_km": detected["distance_km"],
        "lat": lat,
        "lon": lon,
        "place": place
    }
    if month is not None:
        payload["month"] = month_label(month_to_int(month))

    # ── Try to get more accurate NPK for the detected soil ──
    # We call the logic directly to avoid circular dependency issues
    try:
        session = SourceSessionLocal()
        from crop_recommendation.models import CropRule
        from sqlalchemy import func
        
        # Exact localized match
        rule = session.query(CropRule).filter(
            func.lower(CropRule.district) == detected["district"].lower(),
            func.lower(CropRule.soil_type) == detected["soil_type"].lower()
        )
        if detected.get("taluk"):
            rule = rule.filter(func.lower(CropRule.taluk) == detected["taluk"].lower())
        
        record = rule.first()
        if not record:
            # Fallback to district-wide soil match
            record = session.query(CropRule).filter(
                func.lower(CropRule.district) == detected["district"].lower(),
                func.lower(CropRule.soil_type) == detected["soil_type"].lower()
            ).first()

        if record and record.n_value is not None:
            payload["n"] = float(record.n_value)
            payload["p"] = float(record.p_value)
            payload["k"] = float(record.k_value)
            if record.ph:
                payload["ph"] = float(record.ph)
            # Update baselines to match the better data
            payload["baseline_n"] = payload["n"]
            payload["baseline_p"] = payload["p"]
            payload["baseline_k"] = payload["k"]
            payload["baseline_ph"] = payload["ph"]
            
        session.close()
    except Exception as e:
        logger.warning(f"Initial soil NPK lookup failed: {e}")

    return payload



@app.get("/district-soil")
def district_soil_lookup(district: str = Query(..., min_length=2)):
    session = SourceSessionLocal()
    try:
        from crop_recommendation.models import GeoLookup
        from sqlalchemy import func
        normalized = district.strip().lower()
        record = session.query(GeoLookup).filter(func.lower(GeoLookup.district) == normalized).first()
        if not record:
            raise HTTPException(status_code=404, detail=f"Soil type not found for district '{district}'")
        return {"district": record.district.title(), "soil_type": record.dominant_soil_type}
    finally:
        session.close()

@app.get("/soil-npk")
def soil_npk_lookup(
    district: str = Query(...),
    taluk: str = Query(default=""),
    internal_tract: str = Query(default=""),
    soil_type: str = Query(...)
):
    """
    Fetches specific N, P, K, and pH values for a given location and soil type
    from the crop_rules or geo_lookup tables.
    """
    session = SourceSessionLocal()
    try:
        from crop_recommendation.models import CropRule, GeoLookup
        from sqlalchemy import func

        # 1. Try exact match in CropRule (localized NPK data)
        query = session.query(CropRule).filter(
            func.lower(CropRule.district) == district.lower(),
            func.lower(CropRule.soil_type) == soil_type.lower()
        )
        if taluk:
            query = query.filter(func.lower(CropRule.taluk) == taluk.lower())
        if internal_tract:
            query = query.filter(func.lower(CropRule.internal_tract) == internal_tract.lower())
        
        record = query.first()
        if record and record.n_value is not None:
            return {
                "n": record.n_value,
                "p": record.p_value,
                "k": record.k_value,
                "ph": record.ph or 6.5,
                "source": "crop_rules_localized"
            }

        # 2. Try generic soil match in CropRule if localized failed
        generic = session.query(CropRule).filter(
            func.lower(CropRule.soil_type) == soil_type.lower()
        ).first()
        if generic and generic.n_value is not None:
            return {
                "n": generic.n_value,
                "p": generic.p_value,
                "k": generic.k_value,
                "ph": generic.ph or 6.5,
                "source": "crop_rules_generic"
            }

        # 3. Fallback to GeoLookup baseline if soil matches dominant soil
        geo = session.query(GeoLookup).filter(
            func.lower(GeoLookup.district) == district.lower()
        ).first()
        if geo and geo.dominant_soil_type.lower() == soil_type.lower():
            return {
                "n": geo.baseline_n_kg_ha,
                "p": geo.baseline_p_kg_ha,
                "k": geo.baseline_k_kg_ha,
                "ph": geo.baseline_ph,
                "source": "geo_lookup_baseline"
            }

        raise HTTPException(status_code=404, detail="No NPK baseline found for this soil type in this region")
    finally:
        session.close()

@app.get("/weather")
def get_weather_endpoint(lat: float, lon: float):
    try:
        w = get_weather(lat, lon)
        return w
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class DiseaseInput(BaseModel):
    imageBase64: str
    lang: str = "en"

@app.post("/disease-detect")
def disease_detect(data: DiseaseInput):
   try:
       result = predict_disease(data.imageBase64, data.lang)
       encoded_result = jsonable_encoder(result)
       return JSONResponse(content=encoded_result)
   except Exception as e:
       error_msg = str(e)
       print("ERROR IN DISEASE DETECT:", error_msg)
       return JSONResponse(status_code=400, content={"error": error_msg})

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatContext(BaseModel):
    place: Optional[str] = None
    district: Optional[str] = None
    taluk: Optional[str] = None
    soil: Optional[str] = None
    land: Optional[float] = None
    unit: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    ph: Optional[float] = None
    nitrogen: Optional[float] = None
    phosphorus: Optional[float] = None
    potassium: Optional[float] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    rainfall: Optional[float] = None
    lastCrop: Optional[str] = None
    lastResult: Optional[dict] = None
    recommendedCrops: Optional[list[str]] = None
    lastDisease: Optional[str] = None
    diseaseSolutions: Optional[list[str]] = None
    diseaseConfidence: Optional[float] = None
    diseaseSymptoms: Optional[str] = None
    diseaseCauses: Optional[str] = None
    diseasePrevention: Optional[str] = None
    weather: Optional[dict] = None

def is_valid_language_response(text: str, target: str) -> bool:
    if not text:
        return False
    if target == "ta":
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text)
        allowed = {"npk", "gps", "imd", "api", "url", "app", "xml", "csv", "pdf", "sms"}
        illegal_words = [w for w in words if w.lower() not in allowed]
        if illegal_words:
            return False
        tamil_chars = sum(1 for c in text if '\u0B80' <= c <= '\u0BFF')
        if tamil_chars == 0:
            return False
    else:
        tamil_chars = sum(1 for c in text if '\u0B80' <= c <= '\u0BFF')
        if tamil_chars > 0:
            return False
    return True

def backend_localize_tamil(text: str) -> str:
    if not text:
        return ""

    crop_map = {
        r'\bgroundnut\b': 'நிலக்கடலை',
        r'\bsorghum\b': 'சோளம்',
        r'\bblack\s*gram\b': 'உளுந்து',
        r'\bblackgram\b': 'உளுந்து',
        r'\bmaize\b': 'மக்காச்சோளம்',
        r'\bpaddy\b': 'நெல்',
        r'\brice\b': 'நெல்',
        r'\bcotton\b': 'பருத்தி',
        r'\bsugarcane\b': 'கரும்பு',
        r'\bbanana\b': 'வாழை',
        r'\bchilli\b': 'மிளகாய்',
        r'\bchili\b': 'மிளகாய்',
        r'\btomato\b': 'தக்காளி',
        r'\bradish\b': 'முள்ளங்கி',
        r'\bcauliflower\b': 'காலிபிளவர்',
        r'\bcabbage\b': 'முட்டைக்கோஸ்',
        r'\bpotato\b': 'உருளைக்கிழங்கு',
        r'\bapple\b': 'ஆப்பிள்',
        r'\bcitrus\b': 'எலுமிச்சை',
        r'\bjasmine\b': 'மல்லிகை',
        r'\bmoringa\b': 'முருங்கை',
        r'\bcoconut\b': 'தென்னை',
        r'\bbrinjal\b': 'கத்தரிக்காய்'
    }
    
    soil_map = {
        r'\bdeep red loam\b': 'ஆழமான சிவப்பு வண்டல் மண்',
        r'\bred sandy loam\b': 'செம்மண் கலந்த மணற்பாங்கான மண்',
        r'\bblack cotton soil\b': 'கரிசல் மண்',
        r'\bred calcareous\b': 'சுண்ணாம்பு சிவப்பு மண்',
        r'\bpeaty forest soil\b': 'சதுப்பு காடு மண்',
        r'\blaterite soil\b': 'சரளை மண்',
        r'\balluvial soil\b': 'வண்டல் மண்',
        r'\bcoastal sandy\b': 'கடலோர மணல் மண்',
        r'\bsandy soil\b': 'மணல் மண்',
        r'\bloamy soil\b': 'வண்டல் மண்',
        r'\bsilty soil\b': 'சேற்று மண்',
        r'\bpeaty soil\b': 'சதுப்பு மண்',
        r'\bsaline soil\b': 'உப்பு மண்',
        r'\bblack soil\b': 'கரிசல் மண்',
        r'\bred loam\b': 'சிவப்பு வண்டல் மண்',
        r'\bclay soil\b': 'களிமண்'
    }
    
    geo_map = {
        r'\bcoimbatore\b': 'கோயம்புத்தூர்',
        r'\bariyalur\b': 'அரியலூர்',
        r'\bchengalpattu\b': 'செங்கல்பட்டு',
        r'\bchennai\b': 'சென்னை',
        r'\bcuddalore\b': 'கடலூர்',
        r'\bdharmapuri\b': 'தருமபுரி',
        r'\bdindigul\b': 'திண்டுக்கல்',
        r'\berode\b': 'ஈரோடு',
        r'\bkallakurichi\b': 'கள்ளக்குறிச்சி',
        r'\bkanchipuram\b': 'காஞ்சிபுரம்',
        r'\bkanyakumari\b': 'கன்னியாகுமரி',
        r'\bkarur\b': 'கரூர்',
        r'\bkrishnagiri\b': 'கிருஷ்ணகிரி',
        r'\bmadurai\b': 'மதுரை',
        r'\bmayiladuthurai\b': 'மயிலாடுதுறை',
        r'\bnagapattinam\b': 'நாகப்பட்டினம்',
        r'\bnamakkal\b': 'நாமக்கல்',
        r'\bperambalur\b': 'பெரம்பலூர்',
        r'\bpudukkottai\b': 'புதுக்கோட்டை',
        r'\bramanathapuram\b': 'இராமநாதபுரம்',
        r'\bsalem\b': 'சேலம்',
        r'\branipet\b': 'இராணிப்பேட்டை',
        r'\bsivaganga\b': 'சிவகங்கை',
        r'\bsivagangai\b': 'சிவகங்கை',
        r'\btenkasi\b': 'தென்காசி',
        r'\bthanjavur\b': 'தஞ்சாவூர்',
        r'\btheni\b': 'தேனி',
        r'\bnilgiris\b': 'நீலகிரி',
        r'\bthoothukudi\b': 'தூத்துக்குடி',
        r'\btiruchirappalli\b': 'திருச்சிராப்பள்ளி',
        r'\btirunelveli\b': 'திருநெல்வேலி',
        r'\btirupathur\b': 'திருப்பத்தூர்',
        r'\btiruppur\b': 'திருப்பூர்',
        r'\btiruvallur\b': 'திருவள்ளூர்',
        r'\btiruvannamalai\b': 'திருவண்ணாமலை',
        r'\btiruvarur\b': 'திருவாரூர்',
        r'\bvellore\b': 'வேலூர்',
        r'\bviluppuram\b': 'விழுப்புரம்',
        r'\bvirudhunagar\b': 'விருதுநகர்',
        r'\bperur\b': 'பேரூர்',
        r'\bmettupalayam\b': 'மேட்டுப்பாளையம்',
        r'\bpollachi\b': 'பொள்ளாச்சி',
        r'\bsulur\b': 'சூலூர்',
        r'\bvalparai\b': 'வால்பாறை',
        r'\bkinathukadavu\b': 'கிணத்துக்கடவு',
        r'\bannur\b': 'அன்னூர்',
        r'\bmadukkarai\b': 'மதுக்கரை'
    }
    
    disease_map = {
        r'\bhornworms\b': 'கொம்பு புழு',
        r'\bcaterpillar\b': 'இலைத்தின்னும் புழு / கம்பளிப்புழு',
        r'\bcatterpillar\b': 'இலைத்தின்னும் புழு / கம்பளிப்புழு',
        r'\bearly leaf spot\b': 'ஆரம்ப இலைப்புள்ளி நோய்',
        r'\blate leaf spot\b': 'பிந்தைய இலைப்புள்ளி நோய்',
        r'\btarget spot\b': 'இலக்கு புள்ளி நோய்',
        r'\bbacterial spot\b': 'பாக்டீரியா புள்ளி நோய்',
        r'\bblack rot\b': 'கருப்பு அழுகல் நோய்',
        r'\baphids\b': 'அசுவினி பூச்சி',
        r'\barmyworms\b': 'ராணுவ புழு',
        r'\bfall armyworms\b': 'படைப்புழு',
        r'\bpowdery mildew\b': 'சாம்பல் நோய்',
        r'\bdowny mildew\b': 'அடிச்சாம்பல் நோய்',
        r'\bcommon rust\b': 'துரு நோய்',
        r'\bleaf mold\b': 'இலை பூஞ்சை நோய்',
        r'\bleaf blight\b': 'இலை கருகல் நோய்',
        r'\bleaf scorch\b': 'இலை கருகல்',
        r'\bspider mites\b': 'செம்பேன் / சிலந்திப் பேன்',
        r'\bthrips\b': 'இலைப்பேண்',
        r'\byellow leaf curl virus\b': 'மஞ்சள் இலை சுருள் வைரஸ்',
        r'\byellow leaf curl\b': 'மஞ்சள் இலை சுருள் நோய்',
        r'\bmosaic virus\b': 'தேமல் வைரஸ்',
        r'\bcitrus canker\b': 'எலுமிச்சை கேங்கர் நோய்',
        r'\bstink bugs\b': 'வண்டு பூச்சி',
        r'\bbeetle\b': 'வண்டு',
        r'\bmoth\b': 'அந்துப்பூச்சி',
        r'\bhealthy\b': 'ஆரோக்கியமானது',
        r'\bshot hole disease\b': 'துளை விழுதல் நோய்',
        r'\bshot hole\b': 'துளை விழுதல் நோய்',
        r'\bblack leaf spot\b': 'கருப்பு இலைப்புள்ளி நோய்',
        r'\byellow sigatoka\b': 'மஞ்சள் சிகடோகா நோய்',
        r'\banthracnose\b': 'ஆந்த்ராக்னஸ் (கருகல் நோய்)',
        r'\blate blight\b': 'பின்தங்கிய கருகல் நோய்',
        r'\bearly blight\b': 'முன்னோடி கருகல் நோய்',
        r'\bleaf spot\b': 'இலைப்புள்ளி நோய்',
        r'\brust\b': 'துரு நோய்'
    }

    heading_map = {
        r'Natural/Organic:': 'இயற்கை கட்டுப்பாடு:',
        r'Natural Control:': 'இயற்கை கட்டுப்பாடு:',
        r'Organic Solution:': 'இயற்கை தீர்வு:',
        r'Chemical Control:': 'இரசாயன கட்டுப்பாடு:',
        r'Chemical Treatment:': 'இரசாயன சிகிச்சை:',
        r'Chemical Solution:': 'இரசாயன தீர்வு:',
        r'Prevention Methods:': 'தடுப்பு முறைகள்:',
        r'Prevention:': 'தடுப்பு முறைகள்:',
        r'Symptoms:': 'அறிகுறிகள்:',
        r'Cause:': 'காரணம்:',
        r'Detected Disease:': 'கண்டறியப்பட்ட நோய்/பூச்சி:',
        r'Detected Pest:': 'கண்டறியப்பட்ட பூச்சி:',
        r'Recommended Crop:': 'பரிந்துரைக்கப்பட்ட பயிர்:',
        r'Expected Revenue:': 'எதிர்பார்க்கப்படும் வருமானம்:',
        r'Cultivation Cost:': 'சாகுபடி செலவு:',
        r'Net Profit:': 'நிகர லாபம்:',
    }

    result = text
    for pattern, ta_val in heading_map.items():
        result = re.sub(pattern, ta_val, result, flags=re.IGNORECASE)
    for pattern, ta_val in crop_map.items():
        result = re.sub(pattern, ta_val, result, flags=re.IGNORECASE)
    for pattern, ta_val in soil_map.items():
        result = re.sub(pattern, ta_val, result, flags=re.IGNORECASE)
    for pattern, ta_val in geo_map.items():
        result = re.sub(pattern, ta_val, result, flags=re.IGNORECASE)
    for pattern, ta_val in disease_map.items():
        result = re.sub(pattern, ta_val, result, flags=re.IGNORECASE)
    return result


class ChatInput(BaseModel):
    messages: list[ChatMessage]
    context: ChatContext = ChatContext()
    lang: str = "en"
    profitResult: Optional[dict] = None

# ── RAG: Agricultural Knowledge Retrieval ────────────────────────────────────
_TREATMENTS_CACHE: Optional[dict] = None
_CROP_RULES_CACHE: dict[str, list[dict]] = {}

def _load_treatments() -> dict:
    """Load and cache the treatments.json knowledge base."""
    global _TREATMENTS_CACHE
    if _TREATMENTS_CACHE is not None:
        return _TREATMENTS_CACHE
    try:
        treatments_path = os.path.join(os.path.dirname(__file__), "disease", "treatments.json")
        if os.path.exists(treatments_path):
            with open(treatments_path, "r", encoding="utf-8") as f:
                _TREATMENTS_CACHE = json.load(f)
        else:
            _TREATMENTS_CACHE = {}
    except Exception as e:
        logger.warning(f"Failed to load treatments.json: {e}")
        _TREATMENTS_CACHE = {}
    return _TREATMENTS_CACHE


def _retrieve_rag_context(user_msg: str, ctx_data: "ChatContext", lang: str = "en") -> str:
    """
    Retrieve relevant agricultural context from local knowledge bases.
    Returns a formatted context string to inject into the LLM prompt.
    Retrieves localized values directly from single source of truth (treatments.json & DB rules).
    """
    retrieved_chunks: list[str] = []
    msg_lower = user_msg.lower()

    # ── 1. Disease / Treatment knowledge (Single Source of Truth) ──
    treatments = _load_treatments()
    for disease_key, info in treatments.items():
        disease_name = disease_key.replace("_", " ").lower()
        disease_match = (
            disease_name in msg_lower
            or (ctx_data.lastDisease and disease_name in ctx_data.lastDisease.lower())
        )
        if disease_match and isinstance(info, dict):
            dis_title = info.get("disease_ta" if lang == "ta" else "disease") or disease_key.replace("_", " ").title()
            chunk_parts = [f"Disease: {dis_title}"]
            
            symptoms = info.get("symptoms_ta" if lang == "ta" else "symptoms") or info.get("symptoms")
            if symptoms:
                chunk_parts.append(f"Symptoms: {symptoms}")
                
            cause = info.get("cause_ta" if lang == "ta" else "cause") or info.get("cause")
            if cause:
                chunk_parts.append(f"Cause: {cause}")
                
            org_sol = (
                (info.get("home_remedy_ta") if lang == "ta" else info.get("home_remedy"))
                or info.get("organic_solution")
                or info.get("natural_solution")
                or info.get("home_remedy")
            )
            if org_sol:
                chunk_parts.append(f"Organic/Natural Solution: {org_sol}")
                
            chem_sol = (
                (info.get("medicine_ta") if lang == "ta" else info.get("medicine"))
                or info.get("chemical_solution")
                or info.get("medicine")
            )
            if chem_sol:
                chunk_parts.append(f"Chemical Solution: {chem_sol}")
                
            prevention = info.get("prevention_ta" if lang == "ta" else "prevention") or info.get("prevention")
            if prevention:
                chunk_parts.append(f"Prevention: {prevention}")
                
            retrieved_chunks.append("\n".join(chunk_parts))

    # ── 2. Crop-specific knowledge from crop rules ──
    crop_keywords = []
    if ctx_data.recommendedCrops:
        crop_keywords.extend([c.lower() for c in ctx_data.recommendedCrops])
    if ctx_data.lastCrop:
        crop_keywords.append(ctx_data.lastCrop.lower())

    # Check if the user is asking about any known crop
    crop_asked = None
    for kw in crop_keywords:
        if kw in msg_lower:
            crop_asked = kw
            break
    # Also check generic crop mentions in message
    if not crop_asked:
        for kw in crop_keywords:
            crop_asked = kw
            break  # Default to primary recommended crop

    if crop_asked:
        # Check in-memory cache first to avoid redundant SQL query overhead
        if crop_asked in _CROP_RULES_CACHE:
            cached_rules = _CROP_RULES_CACHE[crop_asked]
            for rule_data in cached_rules:
                crop_chunk = [f"Crop: {rule_data['crop_name']}"]
                if rule_data.get('soil_type'):
                    crop_chunk.append(f"Suitable Soil: {rule_data['soil_type']}")
                if rule_data.get('n_value') is not None:
                    crop_chunk.append(f"NPK Requirement: N={rule_data['n_value']}, P={rule_data['p_value']}, K={rule_data['k_value']}")
                if rule_data.get('ph'):
                    crop_chunk.append(f"Optimal pH: {rule_data['ph']}")
                if rule_data.get('water_requirement'):
                    crop_chunk.append(f"Water Requirement: {rule_data['water_requirement']}")
                if rule_data.get('season'):
                    crop_chunk.append(f"Best Season: {rule_data['season']}")
                retrieved_chunks.append("\n".join(crop_chunk))
        else:
            try:
                session = SourceSessionLocal()
                from crop_recommendation.models import CropRule
                from sqlalchemy import func as sa_func
                rules = session.query(CropRule).filter(
                    sa_func.lower(CropRule.crop_name).contains(crop_asked[:8])
                ).limit(2).all()
                
                rule_list = []
                for rule in rules:
                    rule_dict = {
                        "crop_name": rule.crop_name,
                        "soil_type": rule.soil_type,
                        "n_value": rule.n_value,
                        "p_value": rule.p_value,
                        "k_value": rule.k_value,
                        "ph": rule.ph,
                        "water_requirement": getattr(rule, 'water_requirement', None),
                        "season": getattr(rule, 'season', None)
                    }
                    rule_list.append(rule_dict)
                    
                    crop_chunk = [f"Crop: {rule.crop_name}"]
                    if rule.soil_type:
                        crop_chunk.append(f"Suitable Soil: {rule.soil_type}")
                    if rule.n_value is not None:
                        crop_chunk.append(f"NPK Requirement: N={rule.n_value}, P={rule.p_value}, K={rule.k_value}")
                    if rule.ph:
                        crop_chunk.append(f"Optimal pH: {rule.ph}")
                    if hasattr(rule, 'water_requirement') and rule.water_requirement:
                        crop_chunk.append(f"Water Requirement: {rule.water_requirement}")
                    if hasattr(rule, 'season') and rule.season:
                        crop_chunk.append(f"Best Season: {rule.season}")
                    retrieved_chunks.append("\n".join(crop_chunk))
                
                _CROP_RULES_CACHE[crop_asked] = rule_list
                session.close()
            except Exception as e:
                logger.debug(f"RAG crop rule fetch skipped: {e}")

    if not retrieved_chunks:
        return ""

    return (
        "=== AGRICULTURAL KNOWLEDGE BASE (Retrieved Context) ===\n"
        + "\n---\n".join(retrieved_chunks[:3])  # Limit to top 3 chunks
        + "\n======================================================"
    )


def _find_treatment(query: str):
    if not query:
        return None, None
    treatments = _load_treatments()
    q_clean = query.lower().replace("_", " ").strip()
    
    for key, info in treatments.items():
        k_clean = key.lower().replace("_", " ").strip()
        dis_clean = (info.get("disease") or "").lower().strip()
        dis_ta_clean = (info.get("disease_ta") or "").strip()
        if k_clean == q_clean or dis_clean == q_clean or (dis_ta_clean and dis_ta_clean == query.strip()):
            return key, info
            
    for key, info in treatments.items():
        k_clean = key.lower().replace("_", " ").strip()
        dis_clean = (info.get("disease") or "").lower().strip()
        if k_clean in q_clean or q_clean in k_clean or dis_clean in q_clean or q_clean in dis_clean:
            return key, info
            
    return None, None


@app.post("/chat")
def chat_endpoint(data: ChatInput):
    # Initialize variables to prevent UnboundLocalError in exception handler
    user_msg = ""
    IS_COMPARISON = False
    district_val = None
    taluk_val = ""
    soil_val = None
    land_val = None
    session_crops = []
    primary_crop = None
    active_crop = None
    lang = data.lang
    prompt_content = "Not Constructed"
    rag_context = ""

    try:
        # Resolve target_lang later dynamically via closure
        def make_reply_response(r_text: str) -> JSONResponse:
            localized = backend_localize_tamil(r_text) if target_lang == "ta" else r_text
            return JSONResponse(content={"reply": localized.strip()})

        for m in reversed(data.messages):
            if m.role == "user":
                user_msg = m.content
                break

        text_lower = user_msg.lower()
        ctx        = data.context

        # Initialize weather context variables (Rule 7)
        weather_exists = False
        temp = "N/A"
        hum = "N/A"
        live_rain = 0.0
        if ctx.weather and isinstance(ctx.weather, dict):
            live_rain = float(ctx.weather.get("rainfall") or ctx.weather.get("live_rainfall_mm") or ctx.weather.get("effective_rainfall_mm") or 0.0)
            temp = ctx.weather.get("temperature") or "N/A"
            hum = ctx.weather.get("humidity") or "N/A"
            weather_exists = True

        # ─────────────────────────────────────────────────────────────────────
        # 1. PERSISTENT FARM CONTEXT (Source of Truth)
        # ─────────────────────────────────────────────────────────────────────
        district_val = ctx.district or ctx.place or "Coimbatore"
        taluk_val    = ctx.taluk or ""
        soil_val     = ctx.soil or "Red Sandy Loam"
        land_val = f"{ctx.land} {ctx.unit}" if ctx.land else "1 Acre"
        
        # Rule 1 & Rule 2: NEVER USE HARDCODED CROPS as fallback
        rec_crops    = ctx.recommendedCrops or ([ctx.lastCrop] if ctx.lastCrop else [])
        primary_crop = ctx.lastCrop or (rec_crops[0] if rec_crops else None)
        session_crops = list(rec_crops)
        if primary_crop and primary_crop not in session_crops:
            session_crops.insert(0, primary_crop)

        # ─────────────────────────────────────────────────────────────────────
        # 2. DYNAMIC CONVERSATION CONTEXT (active_crop turn tracking)
        # ─────────────────────────────────────────────────────────────────────
        active_crop = primary_crop

        CROP_MAP_EN = {
            "groundnut": "groundnut",
            "ground nut": "groundnut",
            "நிலக்கடலை": "groundnut",
            "வேர்க்கடலை": "groundnut",
            "sorghum": "sorghum",
            "சோளம்": "sorghum",
            "சோள": "sorghum",
            "black gram": "black gram",
            "blackgram": "black gram",
            "உளுந்து": "black gram",
            "உளுந்த": "black gram",
            "maize": "maize",
            "மக்காச்சோளம்": "maize",
            "corn": "maize",
            "சோளக் கதிர்": "maize",
            "paddy": "paddy",
            "rice": "paddy",
            "நெல்": "paddy",
            "அரிசி": "paddy",
            "cotton": "cotton",
            "பருத்தி": "cotton",
            "sugarcane": "sugarcane",
            "கரும்பு": "sugarcane",
            "millets": "millets",
            "millet": "millets",
            "tomato": "tomato",
            "தக்காளி": "tomato",
            "brinjal": "brinjal",
            "கத்தரிக்காய்": "brinjal",
            "chilli": "chilli",
            "மிளகாய்": "chilli",
            "banana": "banana",
            "வாழை": "banana",
            "coconut": "coconut",
            "தென்னை": "coconut"
        }

        # Type A (recommendation query intent) matching
        type_a_pattern = r'(best crop|which crop|recommend|suggest|maximum profit|highest profit|most profit|'                          r'எந்த பயிர்|சிறந்த பயிர்|அதிக லாபம்|பரிந்துரை)'

        # Reconstruct state transition of active discussed crop
        for msg in data.messages:
            if msg.role == "user":
                msg_lower = msg.content.lower()
                
                # Check for explicit crop mention (Type B)
                mentioned_crop = None
                for crop_key, crop_val in CROP_MAP_EN.items():
                    if crop_key.isascii():
                        if re.search(r'\b' + re.escape(crop_key) + r'\b', msg_lower):
                            mentioned_crop = crop_val
                            break
                    else:
                        if crop_key in msg_lower:
                            mentioned_crop = crop_val
                            break
                
                if mentioned_crop:
                    active_crop = mentioned_crop
                elif re.search(type_a_pattern, msg_lower):
                    active_crop = primary_crop

        # ─────────────────────────────────────────────────────────────────────
        # 3. INTENT DETECTION, CLASSIFICATION & LANGUAGE POLICY
        # ─────────────────────────────────────────────────────────────────────
        # Detect query language (Rule 2)
        has_tamil = any('\u0B80' <= c <= '\u0BFF' for c in user_msg)
        has_english = any(c.isalpha() and c.isascii() for c in user_msg)
        
        # Default response language is application language (Rule 1 & Rule 3)
        target_lang = lang
        
        # Explicit override (Rule 4)
        override_lang = None
        if "answer in english" in text_lower or "in english" in text_lower or "ஆங்கிலத்தில்" in text_lower:
            override_lang = "en"
        elif "தமிழில் பதில்" in text_lower or "தமிழில்" in text_lower or "answer in tamil" in text_lower or "in tamil" in text_lower:
            override_lang = "ta"
            
        if override_lang:
            target_lang = override_lang

        # Classify user query (Rule 4)
        IS_WHY = bool(re.search(r'(\bwhy\b|ஏன்|காரணம்|ஏன் இந்த|why this)', text_lower))
        IS_ANOTHER_CROP = bool(re.search(r'(another|other|alternative|வேறு|மற்ற|வேறு பயிர்|மற்ற பயிர்)', text_lower))
        IS_DISEASE = bool(re.search(
            r'(disease|pest|bug|blight|wilt|rot|fungal|yellow|yellowing|brown|burn|curl|'
            r'spot|hole|droop|wither|caterpillar|aphid|treat|treatment|solution|cure|'
            r'மஞ்சள்|இலை|நோய்|பூச்சி|புழு|'
            r'கருப்பு|வாட|கறை|வட்ட|அழுக|தொற்று|சிகிச்சை|காரணம்|கட்டுப்படுத்த|தீர்வு|மருந்து)',
            text_lower
        ))
        IS_FERTILIZER = bool(re.search(
            r'(fertilizer|fertiliser|npk|nitrogen|phosphorus|potassium|urea|dap|potash|manure|compost|'
            r'உரம்|தழைச்சத்து|மணிச்சத்து|சாம்பல்)',
            text_lower
        ))
        IS_CROP = bool(re.search(
            r'(crop|plant|grow|sow|recommend|suggest|seed|planting|'
            r'பயிர்|விளைச்சல்|பரிந்துரை|விதை|சாகுபடி)',
            text_lower
        ))
        # Exclude common suitability queries from crop engine
        if "good" in text_lower or "suit" in text_lower:
            IS_CROP = False

        IS_WEATHER = bool(re.search(
            r'(weather|rain|temperature|climate|forecast|season|sun|cloud|wind|humid|'
            r'வானிலை|மழை|வெப்ப|ஈரப்பதம்|பருவம்)',
            text_lower
        ))
        IS_PROFIT = bool(re.search(
            r'(profit|income|earnings|revenue|cost|money|rupee|₹|'
            r'லாபம்|வருமானம்|சம்பாதி|செலவு|சந்தை)',
            text_lower
        ))
        IS_IRRIGATION = bool(re.search(
            r'(water|irrigation|watering|drip|sprinkler|canal|bore|tank|'
            r'நீர்|பாசனம்|கிணறு|தண்ணீர்|பாய்ச்சலாமா|நீர் பாய்ச்சலாமா)',
            text_lower
        ))
        IS_GREETING = bool(re.search(
            r'(\bhello\b|\bhi\b|\bhelp\b|வணக்கம்|நன்றி|thank|உதவி|ஹலோ|\bgood\b\s+(morning|evening|afternoon|day))',
            text_lower
        ))
        IS_COMPARISON = bool(re.search(
            r'(compare|versus|\bvs\b|difference|which is better|which gives more profit|which one gives better profit|'
            r'ஒப்பிடு|வித்தியாசம்|எது நல்லது|எது அதிக லாபம்)',
            text_lower
        ))
        IS_MOST_PROFIT = bool(re.search(
            r'(highest profit|most profit|max profit|maximum profit|அதிக லாபம்|எந்த பயிருக்கு அதிக லாபம்|எது அதிக லாபம்)',
            text_lower
        ))

        # Suitability matches specific crop checking (good choice, நல்ல தேர்வா)
        IS_SUITABILITY = bool(re.search(
            r'(good choice|suitable|better choice|recommend|good to plant|good to grow|is.*good|'
            r'நல்ல தேர்வா|நல்லதா|ஏற்றதா|பயிரிடலாமா|சாகுபடி செய்யலாமா|விளைச்சல் தருமா)',
            text_lower
        )) and any(ck in text_lower for ck in CROP_MAP_EN.keys())

        # Check for Location-Specific Questions (Rule 4C)
        mentioned_district = None
        DISTRICTS_TOWNS = [
            "ariyalur", "chengalpattu", "chennai", "coimbatore", "cuddalore", "dharmapuri", 
            "dindigul", "erode", "kallakurichi", "kanchipuram", "kanyakumari", "karur", 
            "krishnagiri", "madurai", "mayiladuthurai", "nagapattinam", "namakkal", "perambalur", 
            "pudukkottai", "ramanathapuram", "salem", "ranipet", "sivaganga", "sivagangai", 
            "tenkasi", "thanjavur", "theni", "nilgiris", "thoothukudi", "tiruchirappalli", 
            "tirunelveli", "tirupathur", "tiruppur", "tiruvallur", "tiruvannamalai", "tiruvarur", 
            "vellore", "viluppuram", "virudhunagar"
        ]
        
        TAMIL_DISTRICT_MAP = {
            "அரியலூர்": "ariyalur", "செங்கல்பட்டு": "chengalpattu", "சென்னை": "chennai", 
            "கோயம்புத்தூர்": "coimbatore", "கோவை": "coimbatore", "கடலூர்": "cuddalore", "தருமபுரி": "dharmapuri", 
            "திண்டுக்கல்": "dindigul", "ஈரோடு": "erode", "கள்ளக்குறிச்சி": "kallakurichi", 
            "காஞ்சிபுரம்": "kanchipuram", "கன்னியாகுமரி": "kanyakumari", "கரூர்": "karur", 
            "கிருஷ்ணகிரி": "krishnagiri", "மதுரை": "madurai", "மயிலாடுதுறை": "mayiladuthurai", 
            "நாகப்பட்டினம்": "nagapattinam", "நாமக்கல்": "namakkal", "பெரம்பலூர்": "perambalur", 
            "புதுக்கோட்டை": "pudukkottai", "இராமநாதபுரம்": "ramanathapuram", "சேலம்": "salem", 
            "ராணிப்பேட்டை": "ranipet", "சிவகங்கை": "sivaganga", "தென்காசி": "tenkasi", 
            "தஞ்சாவூர்": "thanjavur", "தேனி": "theni", "நீலகிரி": "nilgiris", 
            "தூத்துக்குடி": "thoothukudi", "திருச்சிராப்பள்ளி": "tiruchirappalli", "திருச்சி": "tiruchirappalli", 
            "திருநெல்வேலி": "tirunelveli", "நெல்லை": "tirunelveli", "திருப்பத்தூர்": "tirupathur", 
            "திருப்பூர்": "tiruppur", "திருவள்ளூர்": "tiruvallur", "திருவண்ணாமலை": "tiruvannamalai", 
            "திருவாரூர்": "tiruvarur", "வேலூர்": "vellore", "விழுப்புரம்": "viluppuram", "விருதுநகர்": "virudhunagar"
        }
        
        for dt_en in DISTRICTS_TOWNS:
            if re.search(r'\b' + re.escape(dt_en) + r'\b', text_lower):
                if not district_val or dt_en != district_val.lower():
                    mentioned_district = dt_en.title()
                    break
        if not mentioned_district:
            for dt_ta, dt_en in TAMIL_DISTRICT_MAP.items():
                if dt_ta in text_lower:
                    if not district_val or dt_en != district_val.lower():
                        mentioned_district = dt_en.title()
                        break

        if mentioned_district:
            # Rule 4C Location-Specific Questions
            if target_lang == "ta":
                r = (
                    f"பரிந்துரைகள் மண் வகை, நீர் ஆதாரம், பருவம் மற்றும் வானிலை ஆகியவற்றைப் பொறுத்தது. "
                    f"தயவுசெய்து உங்கள் பண்ணை இருப்பிடத்தை {mentioned_district} என மாற்றவும் அல்லது "
                    f"விவரங்களை வழங்கவும்."
                )
            else:
                r = (
                    f"Recommendations depend on soil type, water source, season, and weather. "
                    f"Please change your farm location to {mentioned_district} or provide those details "
                    f"before requesting a recommendation."
                )
            return JSONResponse(content={"reply": r.strip()})

        # Classify query type (Rule 4A vs 4B)
        is_general_query = False
        query_mentioned_crop = None
        for crop_key, crop_val in CROP_MAP_EN.items():
            if crop_key.isascii():
                if re.search(r'\b' + re.escape(crop_key) + r'\b', text_lower):
                    query_mentioned_crop = crop_val
                    break
            else:
                if crop_key in text_lower:
                    query_mentioned_crop = crop_val
                    break

        if query_mentioned_crop and query_mentioned_crop not in [c.lower() for c in session_crops]:
            is_general_query = True
            active_crop = query_mentioned_crop

        is_personal_intent = bool(re.search(
            r'(\bmy\b|\bme\b|\bprivate\b|\bown\b|எனக்கு|எனது|என்னுடைய|என் நிலத்திற்கு|என் பண்ணைக்கு|பரிந்துரை)', 
            text_lower
        ))

        if not is_personal_intent:
            general_patterns = [
                r'crop rotation', r'crop cycle', r'drip irrigation', r'sprinkler', 
                r'aphid', r'caterpillar', r'pest control', r'what is', r'how to control',
                r'பயிர் சுழற்சி', r'சொட்டு நீர்', r'பூச்சி கட்டுப்பாடு'
            ]
            if any(re.search(p, text_lower) for p in general_patterns):
                is_general_query = True

        # Validation: If personal/farm question but no recommended crop exists (Rule 4A empty state)
        if not primary_crop and not is_general_query and (IS_CROP or IS_PROFIT or IS_WHY or re.search(type_a_pattern, text_lower)):
            if target_lang == "ta":
                r = "உங்கள் பண்ணைக்கான பயிர் பரிந்துரை விவரங்கள் இன்னும் இல்லை. தயவுசெய்து முதலில் பயிர் பரிந்துரை பக்கத்திற்குச் சென்று பகுப்பாய்வை இயக்கவும்."
            else:
                r = "I don't have any active crop recommendation for your farm yet. Please run the crop recommendation analysis first."
            return JSONResponse(content={"reply": r.strip()})

        CROP_TA = {
            "groundnut": "நிலக்கடலை",
            "ground nut": "நிலக்கடலை",
            "sorghum": "சோளம்",
            "black gram": "உளுந்து",
            "blackgram": "உளுந்து",
            "maize": "மக்காச்சோளம்",
            "corn": "மக்காச்சோளம்",
            "paddy": "நெல்",
            "rice": "நெல்",
            "cotton": "பருத்தி",
            "sugarcane": "கரும்பு",
            "millets": "தானியங்கள்",
            "millet": "தானியங்கள்",
            "tomato": "தக்காளி",
            "brinjal": "கத்தரிக்காய்",
            "chilli": "மிளகாய்",
            "chili": "மிளகாய்",
            "banana": "வாழை",
            "coconut": "தென்னை",
            "jasmine": "மல்லிகை",
            "mango": "மாம்பழம்",
            "moringa": "முருங்கை",
            "radish": "முள்ளங்கி",
            "cauliflower": "காலிபிளவர்",
            "cabbage": "முட்டைக்கோஸ்",
            "potato": "உருளைக்கிழங்கு",
            "apple": "ஆப்பிள்",
            "citrus": "எலுமிச்சை"
        }

        WATER_TA = {
            "High": "அதிகம்",
            "Moderate": "மிதமானது",
            "Low": "குறைவு"
        }

        RISK_TA = {
            "High": "அதிகம்",
            "Moderate": "மிதமானது",
            "Low": "குறைவு"
        }

        SUIT_TA = {
            "High": "மிகவும் உகந்தது",
            "Medium": "மிதமானது",
            "Low": "குறைவு"
        }

        def get_crop_profit_details(crop_name: str) -> dict:
            crop_key = crop_name.strip().lower()
            land_acres = ctx.land or 1.0

            # Rule 6 — Check if we have exact calculated values from application state in lastResult or profitResult
            # Check lastResult first (dynamic map of crop to profit details)
            if ctx.lastResult and isinstance(ctx.lastResult, dict):
                for k, v in ctx.lastResult.items():
                    if isinstance(v, dict) and k.strip().lower() == crop_key:
                        return {
                            "revenue": float(v.get("revenue") or v.get("total_revenue") or 0),
                            "cost": float(v.get("cost") or v.get("total_cost") or 0),
                            "profit": float(v.get("profit") or v.get("total_profit") or 0),
                            "water_need": v.get("water_need", "Moderate"),
                            "risk": v.get("risk", "Low"),
                            "climate_suitability": v.get("climate_suitability", "High")
                        }
                if "profit" in ctx.lastResult and primary_crop and (crop_key in primary_crop.lower() or primary_crop.lower() in crop_key):
                    return {
                        "revenue": float(ctx.lastResult.get("revenue") or ctx.lastResult.get("total_revenue") or 0),
                        "cost": float(ctx.lastResult.get("cost") or ctx.lastResult.get("total_cost") or 0),
                        "profit": float(ctx.lastResult.get("profit") or ctx.lastResult.get("total_profit") or 0),
                        "water_need": ctx.lastResult.get("water_need", "Moderate"),
                        "risk": ctx.lastResult.get("risk", "Low"),
                        "climate_suitability": ctx.lastResult.get("climate_suitability", "High")
                    }

            if data.profitResult and isinstance(data.profitResult, dict):
                if primary_crop and (crop_key in primary_crop.lower() or primary_crop.lower() in crop_key):
                    return {
                        "revenue": float(data.profitResult.get("revenue") or 0),
                        "cost": float(data.profitResult.get("cost") or 0),
                        "profit": float(data.profitResult.get("profit") or 0),
                        "water_need": "Moderate",
                        "risk": "Moderate",
                        "climate_suitability": "High"
                    }

            try:
                loc_dist = ctx.district or ctx.place or "Coimbatore"
                loc_taluk = ctx.taluk or ""
                loc_tract = ""
                if ctx.lat is not None and ctx.lon is not None:
                    try:
                        n_loc = find_nearest_location(ctx.lat, ctx.lon, district_hint=loc_dist)
                        if n_loc:
                            loc_dist = n_loc.get("district") or loc_dist
                            loc_taluk = n_loc.get("taluk") or loc_taluk
                            loc_tract = n_loc.get("internal_tract") or ""
                    except Exception:
                        pass

                res = calculate_crop_profit(
                    crop=crop_name,
                    district=loc_dist,
                    taluk=loc_taluk,
                    internal_tract=loc_tract,
                    month=datetime.datetime.now().month,
                    land_acres=land_acres,
                    effective_rainfall_mm=ctx.rainfall or 100.0,
                    rainfall_score=1.0,
                    temp_score=1.0,
                    humidity_score=1.0,
                    water_score=1.0,
                    season_score=1.0
                )
                if res and res.get("profit") is not None:
                    return {
                        "revenue": float(res.get("revenue") or 0),
                        "cost": float(res.get("cost") or 0),
                        "profit": float(res.get("profit") or 0),
                        "water_need": "High" if crop_key in ["paddy", "rice", "sugarcane", "banana", "coconut"] else "Moderate" if crop_key in ["groundnut", "cotton", "maize"] else "Low",
                        "risk": "Moderate" if crop_key in ["groundnut", "cotton", "chilli"] else "Low",
                        "climate_suitability": "High" if crop_key in ["groundnut", "sorghum", "black gram", "blackgram"] else "Medium"
                    }
            except Exception as e:
                logger.warning(f"Dynamic profitrec calculation failed for {crop_name}: {e}")

            defaults = {
                "groundnut": {"revenue": 91513 * land_acres, "cost": 60383 * land_acres, "profit": 31130 * land_acres, "water_need": "Moderate", "risk": "Moderate", "climate_suitability": "High"},
                "sorghum": {"revenue": 62516 * land_acres, "cost": 44129 * land_acres, "profit": 18387 * land_acres, "water_need": "Low", "risk": "Low", "climate_suitability": "High"},
                "black gram": {"revenue": 58200 * land_acres, "cost": 39500 * land_acres, "profit": 18700 * land_acres, "water_need": "Low", "risk": "Low", "climate_suitability": "High"},
                "blackgram": {"revenue": 58200 * land_acres, "cost": 39500 * land_acres, "profit": 18700 * land_acres, "water_need": "Low", "risk": "Low", "climate_suitability": "High"},
                "maize": {"revenue": 85000 * land_acres, "cost": 55000 * land_acres, "profit": 30000 * land_acres, "water_need": "Moderate", "risk": "Low", "climate_suitability": "High"},
                "paddy": {"revenue": 95000 * land_acres, "cost": 70000 * land_acres, "profit": 25000 * land_acres, "water_need": "High", "risk": "Low", "climate_suitability": "High"},
                "cotton": {"revenue": 88000 * land_acres, "cost": 58000 * land_acres, "profit": 30000 * land_acres, "water_need": "Moderate", "risk": "Moderate", "climate_suitability": "Medium"},
            }

            for k, v in defaults.items():
                if k in crop_key or crop_key in k:
                    return v
            return {"revenue": 70000 * land_acres, "cost": 45000 * land_acres, "profit": 25000 * land_acres, "water_need": "Moderate", "risk": "Low", "climate_suitability": "Medium"}

        # ─────────────────────────────────────────────────────────────────────
        # COMPARISON ENGINE
        # ─────────────────────────────────────────────────────────────────────
        if IS_COMPARISON:
            crops_to_compare = []
            
            # Find crop names mentioned in user's query dynamically (Rule 2)
            for c in CROP_MAP_EN.keys():
                if re.search(r'\b' + re.escape(c) + r'\b', text_lower):
                    c_clean = CROP_MAP_EN[c]
                    if c_clean not in crops_to_compare:
                        crops_to_compare.append(c_clean)

            if len(crops_to_compare) < 2:
                # Add dynamic active_crop
                if active_crop and active_crop.lower() not in crops_to_compare:
                    crops_to_compare.append(active_crop.lower())
                # Add primary recommended crop
                if primary_crop and primary_crop.lower() not in crops_to_compare:
                    crops_to_compare.append(primary_crop.lower())

            # Fallbacks to ensure we have exactly two from recommended list (Rule 2)
            if len(crops_to_compare) < 2:
                for sc in session_crops:
                    if sc.lower() not in crops_to_compare:
                        crops_to_compare.append(sc.lower())
                    if len(crops_to_compare) >= 2:
                        break

            # If still less than 2, dynamically fill with other crops (Rule 2)
            if len(crops_to_compare) < 2:
                for fallback_c in ["groundnut", "sorghum", "black gram", "maize", "paddy", "cotton", "sugarcane"]:
                    if fallback_c not in crops_to_compare:
                        crops_to_compare.append(fallback_c)
                    if len(crops_to_compare) >= 2:
                        break

            crop_a = crops_to_compare[0]
            crop_b = crops_to_compare[1]

            det_a = get_crop_profit_details(crop_a)
            det_b = get_crop_profit_details(crop_b)

            revenue_a, cost_a, profit_a = det_a["revenue"], det_a["cost"], det_a["profit"]
            revenue_b, cost_b, profit_b = det_b["revenue"], det_b["cost"], det_b["profit"]
            water_a, risk_a, suit_a = det_a["water_need"], det_a["risk"], det_a["climate_suitability"]
            water_b, risk_b, suit_b = det_b["water_need"], det_b["risk"], det_b["climate_suitability"]

            better_crop = crop_a if profit_a >= profit_b else crop_b

            if lang == "ta":
                crop_a_ta = CROP_TA.get(crop_a, crop_a.title())
                crop_b_ta = CROP_TA.get(crop_b, crop_b.title())
                water_a_ta = WATER_TA.get(water_a, water_a)
                water_b_ta = WATER_TA.get(water_b, water_b)
                risk_a_ta = RISK_TA.get(risk_a, risk_a)
                risk_b_ta = RISK_TA.get(risk_b, risk_b)
                suit_a_ta = SUIT_TA.get(suit_a, suit_a)
                suit_b_ta = SUIT_TA.get(suit_b, suit_b)
                better_crop_ta = CROP_TA.get(better_crop, better_crop.title())

                r = (
                    f"🌾 உங்கள் {district_val} நிலத்திற்கான ({soil_val} மண்) **{crop_a_ta}** மற்றும் **{crop_b_ta}** பயிர்களின் ஒப்பீடு:\n\n"
                    f"| பண்பு | {crop_a_ta} | {crop_b_ta} |\n"
                    f"| :--- | :--- | :--- |\n"
                    f"| **எதிர்பார்க்கும் வருமானம்** | ₹{revenue_a:,.0f} | ₹{revenue_b:,.0f} |\n"
                    f"| **சாகுபடி செலவு** | ₹{cost_a:,.0f} | ₹{cost_b:,.0f} |\n"
                    f"| **நிகர லாபம்** | ₹{profit_a:,.0f} | ₹{profit_b:,.0f} |\n"
                    f"| **நீர் தேவை** | {water_a_ta} | {water_b_ta} |\n"
                    f"| **இடர் அளவு** | {risk_a_ta} | {risk_b_ta} |\n"
                    f"| **காலநிலை உகந்த தன்மை** | {suit_a_ta} | {suit_b_ta} |\n\n"
                    f"**முடிவு:**\n"
                    f"தற்போதைய பண்ணை சூழ்நிலையில் {better_crop_ta} அதிக லாபம் தரக்கூடியது."
                )
            else:
                r = (
                    f"🌾 Here is the comparison between **{crop_a.title()}** and **{crop_b.title()}** for your {district_val} farm ({soil_val} soil):\n\n"
                    f"| Attribute | {crop_a.title()} | {crop_b.title()} |\n"
                    f"| :--- | :--- | :--- |\n"
                    f"| **Expected Income** | ₹{revenue_a:,.0f} | ₹{revenue_b:,.0f} |\n"
                    f"| **Cultivation Cost** | ₹{cost_a:,.0f} | ₹{cost_b:,.0f} |\n"
                    f"| **Net Profit** | ₹{profit_a:,.0f} | ₹{profit_b:,.0f} |\n"
                    f"| **Water Need** | {water_a} | {water_b} |\n"
                    f"| **Risk** | {risk_a} | {risk_b} |\n"
                    f"| **Climate Suitability** | {suit_a} | {suit_b} |\n\n"
                    f"**Conclusion:**\n"
                    f"{better_crop.title()} provides the higher expected profit under your current farm conditions."
                )
            return JSONResponse(content={"reply": r.strip()})

        # ─────────────────────────────────────────────────────────────────────
        # Crop Suitability Handler (Is Sorghum good choice?)
        # ─────────────────────────────────────────────────────────────────────
        if IS_SUITABILITY:
            matched_crop = active_crop
            det_primary = get_crop_profit_details(primary_crop)
            det_matched = get_crop_profit_details(matched_crop)

            profit_primary = det_primary["profit"]
            profit_matched = det_matched["profit"]

            water_primary = WATER_TA.get(det_primary["water_need"], det_primary["water_need"]) if lang=="ta" else det_primary["water_need"]
            water_matched = WATER_TA.get(det_matched["water_need"], det_matched["water_need"]) if lang=="ta" else det_matched["water_need"]

            primary_ta = CROP_TA.get(primary_crop.lower(), primary_crop.title())
            matched_ta = CROP_TA.get(matched_crop.lower(), matched_crop.title())

            if matched_crop.lower() == primary_crop.lower():
                if lang == "ta":
                    r = (
                        f"உங்கள் தற்போதைய HarvestIQ பகுப்பாய்வின் அடிப்படையில், **{primary_ta}** உங்கள் நிலத்திற்கு மிகச்சிறந்த தேர்வாகும் (🥇 1-ம் தேர்வு).\n\n"
                        f"காரணங்கள்:\n"
                        f"• **எதிர்பார்க்கும் நிகர லாபம்**: ஏக்கருக்கு ₹{profit_primary:,.0f}\n"
                        f"• **மண் & தட்பவெப்பநிலை**: {soil_val} மண் மற்றும் {district_val} பகுதிக்கு மிகவும் உகந்தது\n"
                        f"• **நீர் தேவை**: {water_primary}\n\n"
                        f"எனவே, இந்த பயிர் உங்கள் தற்போதைய பண்ணை நிலைக்கு மிகவும் பரிந்துரைக்கப்படுகிறது."
                    )
                else:
                    r = (
                        f"Based on your current HarvestIQ analysis, **{primary_crop.title()}** is the best choice for your farm (🥇 1st Choice).\n\n"
                        f"Key Details:\n"
                        f"• **Expected Net Profit**: ₹{profit_primary:,.0f} per acre\n"
                        f"• **Soil & Climate**: Highly suitable for {soil_val} soil in {district_val}\n"
                        f"• **Water Need**: {water_primary}\n\n"
                        f"Therefore, this crop is highly recommended for your current farm conditions."
                    )
            else:
                if lang == "ta":
                    r = (
                        f"**{matched_ta}** உங்கள் பண்ணைக்கு சாகுபடி செய்யக்கூடிய மாற்று பயிராகும். "
                        f"இருப்பினும், உங்கள் தற்போதைய HarvestIQ பகுப்பாய்வின்படி, **{primary_ta}** முதல் பரிந்துரையாக உள்ளது. ஏனெனில்:\n\n"
                        f"ஒப்பீடு:\n"
                        f"• **{primary_ta}**: அதிக நிகர லாபம் (₹{profit_primary:,.0f}), நீர் தேவை: {water_primary.lower()}\n"
                        f"• **{matched_ta}**: மிதமான லாபம் (₹{profit_matched:,.0f}), நீர் தேவை: {water_matched.lower()}\n\n"
                        f"எனவே, தற்போதைய பண்ணை சூழ்நிலையில் **{primary_ta}** சிறந்த தேர்வாகும்."
                    )
                else:
                    r = (
                        f"**{matched_crop.title()}** is a suitable alternative for your farm. "
                        f"However, according to your current HarvestIQ analysis, **{primary_crop.title()}** remains the first recommendation. "
                        f"Comparison:\n"
                        f"• **{primary_crop.title()}**: Higher expected profit (₹{profit_primary:,.0f}), water need: {water_primary}\n"
                        f"• **{matched_crop.title()}**: Moderate profit (₹{profit_matched:,.0f}), water need: {water_matched}\n\n"
                        f"Therefore, **{primary_crop.title()}** is the best option under your current farm conditions."
                    )
            return JSONResponse(content={"reply": r.strip()})

        # ─────────────────────────────────────────────────────────────────────
        # "WHY THIS CROP?" / "WHY GROUNDNUT?" HANDLER
        # ─────────────────────────────────────────────────────────────────────
        if IS_WHY:
            target_crop = active_crop
            det = get_crop_profit_details(target_crop)
            profit = det["profit"]
            cost = det["cost"]
            water = WATER_TA.get(det["water_need"], det["water_need"]) if lang=="ta" else det["water_need"]
            suit = SUIT_TA.get(det["climate_suitability"], det["climate_suitability"]) if lang=="ta" else det["climate_suitability"]
            crop_name_formatted = CROP_TA.get(target_crop.lower(), target_crop.title()) if lang=="ta" else target_crop.title()

            if lang == "ta":
                r = (
                    f"🌾 **{crop_name_formatted}** உங்கள் நிலத்திற்கான தேர்வாக இருப்பதற்கான காரணங்கள்:\n\n"
                    f"• **மண் வகை**: உங்கள் {soil_val} மண் இந்த பயிருக்கு மிகவும் உகந்தது.\n"
                    f"• **காலநிலை**: {district_val} மண்டல தட்பவெப்ப நிலைக்கு இது {suit.lower()}.\n"
                    f"• **லாபத்திறன்**: சாகுபடி செலவு ₹{cost:,.0f} போக, ஏக்கருக்கு ₹{profit:,.0f} நிகர லாபம் எதிர்பார்க்கப்படுகிறது.\n"
                    f"• **நீர் மேலாண்மை**: இப்பயிருக்கு {water.lower()} நீர் தேவை போதுமானது, இது தற்போதைய வானிலைக்கேற்றது."
                )
            else:
                r = (
                    f"🌾 Reasons why **{crop_name_formatted}** was chosen:\n\n"
                    f"• **Soil Suitability**: Your {soil_val} soil is ideal for cultivation.\n"
                    f"• **Climate**: It is {suit.lower()} for the {district_val} climate.\n"
                    f"• **Profitability**: Cultivation cost is ₹{cost:,.0f}, yielding an expected net profit of ₹{profit:,.0f}/acre.\n"
                    f"• **Water Efficiency**: Requires {water.lower()} watering, fitting your current weather condition."
                )
            return JSONResponse(content={"reply": r.strip()})

        # ─────────────────────────────────────────────────────────────────────
        # Highest Profit Handler ("Which crop gives most profit?")
        # ─────────────────────────────────────────────────────────────────────
        if IS_MOST_PROFIT:
            rank_list = []
            for c in session_crops[:3]:
                det = get_crop_profit_details(c)
                rank_list.append({
                    "crop": c,
                    "profit": det["profit"],
                    "revenue": det["revenue"],
                    "cost": det["cost"]
                })
            rank_list.sort(key=lambda x: x["profit"], reverse=True)

            if lang == "ta":
                r = f"💰 உங்கள் HarvestIQ பகுப்பாய்வின்படி அதிக லாபம் தரும் பயிர்களின் வரிசை:\n\n"
                for i, item in enumerate(rank_list):
                    emoji = "🥇" if i == 0 else "🥈" if i == 1 else "🥉"
                    crop_ta = CROP_TA.get(item["crop"].lower(), item["crop"].title())
                    r += f"{emoji} **{i+1}. {crop_ta}**: நிகர லாபம் ₹{item['profit']:,.0f} (வருமானம்: ₹{item['revenue']:,.0f}, செலவு: ₹{item['cost']:,.0f})\n"
                r += f"\n💡 தற்போதைய கணக்கீட்டின்படி, **{CROP_TA.get(rank_list[0]['crop'].lower(), rank_list[0]['crop'].title())}** அதிக நிகர லாபத்தை வழங்குகிறது."
            else:
                r = f"💰 Profit ranking from your HarvestIQ analysis:\n\n"
                for i, item in enumerate(rank_list):
                    emoji = "🥇" if i == 0 else "🥈" if i == 1 else "🥉"
                    r += f"{emoji} **{i+1}. {item['crop'].title()}**: Net Profit ₹{item['profit']:,.0f} (Revenue: ₹{item['revenue']:,.0f}, Cost: ₹{item['cost']:,.0f})\n"
                r += f"\n💡 Under your current calculations, **{rank_list[0]['crop'].title()}** yields the highest net profit."
            return JSONResponse(content={"reply": r.strip()})

        # ─────────────────────────────────────────────────────────────────────
        # Alternative Crops Handler
        # ─────────────────────────────────────────────────────────────────────
        if IS_ANOTHER_CROP:
            alternatives = [c for c in session_crops if c.lower() != primary_crop.lower()]
            if not alternatives:
                alternatives = ["Sorghum", "Black Gram"]
            if lang == "ta":
                r = (
                    f"🌾 HarvestIQ பகுப்பாய்வில் உங்கள் {district_val} ({soil_val}) நிலத்திற்கான மாற்று பயிர்கள்:\n\n"
                    + "\n".join(f"• {i+2}. {CROP_TA.get(c.lower(), c.title())}" for i, c in enumerate(alternatives[:3]))
                    + f"\n\n💡 இவை அனைத்தும் உங்கள் நிலத்திற்கு முன்கூட்டியே பகுப்பாய்வு செய்யப்பட்ட மாற்று தேர்வுகளாகும்."
                )
            else:
                r = (
                    f"🌾 Alternative crops pre-analyzed by HarvestIQ for {district_val} ({soil_val} soil):\n\n"
                    + "\n".join(f"• Option {i+2}: {c.title()}" for i, c in enumerate(alternatives[:3]))
                    + f"\n\n💡 All alternative options are matched to your farm location and soil."
                )
            return JSONResponse(content={"reply": r.strip()})

        # ─────────────────────────────────────────────────────────────────────
        # ─────────────────────────────────────────────────────────────────────
        # DISEASE / SYMPTOM HANDLER
        # ─────────────────────────────────────────────────────────────────────
        if IS_DISEASE:
            disease_name = ctx.lastDisease or user_msg
            key, detail = _find_treatment(disease_name)
            if not detail and user_msg:
                key, detail = _find_treatment(user_msg)

            if target_lang == "ta":
                dis_ta = (detail.get("disease_ta") or backend_localize_tamil(detail.get("disease", ""))) if detail else (backend_localize_tamil(disease_name) if ctx.lastDisease else "கண்டறியப்பட்ட நோய்/பூச்சி")
                r = f"📋 கண்டறியப்பட்ட நோய்/பூச்சி: {dis_ta}\n\n"
                if detail:
                    if detail.get("symptoms_ta") or detail.get("symptoms"):
                        r += f"🔍 அறிகுறிகள்: {detail.get('symptoms_ta') or detail.get('symptoms')}\n\n"
                    if detail.get("cause_ta") or detail.get("cause"):
                        r += f"⚠️ காரணம்: {detail.get('cause_ta') or detail.get('cause')}\n\n"
                    org = detail.get("home_remedy_ta") or detail.get("organic_solution") or detail.get("natural_solution")
                    if org:
                        r += f"• 🌿 இயற்கை கட்டுப்பாடு: {org}\n\n"
                    chem = detail.get("medicine_ta") or detail.get("chemical_solution")
                    if chem:
                        r += f"• 💊 இரசாயன கட்டுப்பாடு: {chem}\n\n"
                    prev = detail.get("prevention_ta") or detail.get("prevention")
                    if prev:
                        r += f"• 🛡️ தடுப்பு முறைகள்: {prev}"
                elif ctx.diseaseSolutions and not any(c.isalpha() and c.isascii() for s in ctx.diseaseSolutions for c in s):
                    r += "\n".join(f"• {s}" for s in ctx.diseaseSolutions)
                else:
                    r += "பாதிக்கப்பட்ட இலைகளை அகற்றி, தகுந்த இயற்கை அல்லது இரசாயன பூச்சிக்கொல்லி தெளிக்கவும். மேலும் உதவிக்கு உங்கள் வேளாண் அதிகாரியை தொடர்பு கொள்ளவும்."
                return make_reply_response(r)
            else:
                dis_en = (detail.get("disease") if detail else None) or disease_name
                r = f"📋 Detected Disease/Pest: {dis_en}\n\n"
                if detail:
                    if detail.get("symptoms"): r += f"🔍 Symptoms: {detail['symptoms']}\n\n"
                    if detail.get("cause"): r += f"⚠️ Cause: {detail['cause']}\n\n"
                    org = detail.get("home_remedy") or detail.get("organic_solution") or detail.get("natural_solution")
                    if org: r += f"• 🌿 Natural/Organic Control: {org}\n\n"
                    chem = detail.get("medicine") or detail.get("chemical_solution")
                    if chem: r += f"• 💊 Chemical Control: {chem}\n\n"
                    if detail.get("prevention"): r += f"• 🛡️ Prevention: {detail['prevention']}"
                elif ctx.diseaseSolutions:
                    r += "\n".join(f"• {s}" for s in ctx.diseaseSolutions)
                else:
                    r += "Remove infected leaves and apply appropriate organic or chemical controls. Consult your local agricultural officer for details."
                return make_reply_response(r)

            if re.search(r'(மஞ்சள்|மஞ்சளாகிறது|yellow|yellowing)', text_lower):
                if target_lang == "ta":
                    r = (
                        "🍃 இலை மஞ்சளாகுவதற்கு பல காரணங்கள் இருக்கலாம்:\n\n"
                        "• நைட்ரஜன் சத்து குறைபாடு\n"
                        "• பூஞ்சை அல்லது பாக்டீரியா நோய்\n"
                        "• நீர் தேக்கம் அல்லது நீர் பற்றாக்குறை\n"
                        "• பூச்சி தாக்குதல்\n\n"
                        "தயவுசெய்து 'நோய் கண்டறிதல்' பகுதியில் இலை புகைப்படத்தை பதிவேற்றுங்கள். அதன் மூலம் துல்லியமான காரணத்தையும் சரியான தீர்வையும் வழங்குகிறேன்."
                    )
                else:
                    r = (
                        "🍃 Leaf yellowing can be caused by several factors:\n\n"
                        "• Nitrogen deficiency\n"
                        "• Fungal or bacterial infection\n"
                        "• Overwatering or water stress\n"
                        "• Pest infestation\n\n"
                        "📷 Upload a leaf photo on the 'Disease Detection' page for accurate diagnosis and treatment!"
                    )
                return make_reply_response(r)

            active_crop_ta = CROP_TA.get(active_crop.lower(), active_crop.title()) if active_crop else "பயிர்"
            if target_lang == "ta":
                r = (
                    f"🌿 {active_crop_ta} பயிர் நோய் மேலாண்மை:\n\n"
                    f"• 'நோய் கண்டறிதல்' பக்கத்தில் இலை படம் பதிவேற்றி துல்லிய கண்டறிதல் பெறவும்\n"
                    f"• பாதிக்கப்பட்ட இலைகளை உடனே அகற்றி எரிக்கவும்\n"
                    f"• காற்றோட்டம் மேம்படுத்த பயிர்களின் இடைவெளி சரிபார்க்கவும்\n"
                    f"• Bordeaux mixture (1%) தெளிக்கவும் — பூஞ்சை நோய் தடுப்புக்கு"
                )
            else:
                r = (
                    f"🌿 Disease Management for {active_crop.title() if active_crop else 'Crop'}:\n\n"
                    f"• Upload leaf photo on Disease Detection page for exact diagnosis\n"
                    f"• Remove and burn infected leaves immediately\n"
                    f"• Ensure proper spacing for air circulation\n"
                    f"• Spray Bordeaux mixture (1%) for general fungal protection"
                )
            return make_reply_response(r)

        # ─────────────────────────────────────────────────────────────────────
        # FERTILIZER HANDLER
        # ─────────────────────────────────────────────────────────────────────
        if IS_FERTILIZER:
            FERT = {
                "groundnut":  {"b_en": "20 kg N + 40 kg P + 20 kg K per acre at sowing",        "t_en": "10 kg N at 40 days after sowing",                             "b_ta": "20 kg தழைச்சத்து + 40 kg மணிச்சத்து + 20 kg சாம்பல்சத்து (ஏக்கர்)",    "t_ta": "விதைப்பு 40 நாட்கள் கழித்து 10 kg தழைச்சத்து"},
                "sorghum":    {"b_en": "40 kg N + 20 kg P + 20 kg K per acre at sowing",        "t_en": "20 kg N at 30 days after sowing",                             "b_ta": "40 kg தழைச்சத்து + 20 kg மணிச்சத்து + 20 kg சாம்பல்சத்து (ஏக்கர்)",    "t_ta": "30 நாட்கள் கழித்து 20 kg தழைச்சத்து"},
                "black gram": {"b_en": "15 kg N + 30 kg P + 25 kg K per acre at sowing",        "t_en": "No top dressing needed (legume fixes its own N)",              "b_ta": "15 kg தழைச்சத்து + 30 kg மணிச்சத்து + 25 kg சாம்பல்சத்து (ஏக்கர்)",    "t_ta": "மேல்இடு உரம் தேவையில்லை (தானே தழைச்சத்து உற்பத்தி செய்யும்)"},
                "maize":      {"b_en": "50 kg N + 25 kg P + 25 kg K per acre at sowing",        "t_en": "25 kg N at 30 days + 25 kg N at 60 days",                    "b_ta": "50 kg தழைச்சத்து + 25 kg மணிச்சத்து + 25 kg சாம்பல்சத்து (ஏக்கர்)",    "t_ta": "30 நாட் கழித்து 25 kg + 60 நாட் கழித்து 25 kg தழைச்சத்து"},
                "paddy":      {"b_en": "40 kg N + 30 kg P + 30 kg K per acre at transplanting", "t_en": "20 kg N at tillering + 20 kg N at panicle stage",            "b_ta": "40 kg தழைச்சத்து + 30 kg மணிச்சத்து + 30 kg சாம்பல்சத்து (ஏக்கர்)",    "t_ta": "கன்னித்திரு நிலையில் 20 kg + கதிர் நிலையில் 20 kg தழைச்சத்து"},
                "cotton":     {"b_en": "25 kg N + 30 kg P + 20 kg K per acre at sowing",        "t_en": "25 kg N at 45 days + 25 kg N at 75 days",                    "b_ta": "25 kg தழைச்சத்து + 30 kg மணிச்சத்து + 20 kg சாம்பல்சத்து (ஏக்கர்)",    "t_ta": "45 நாட் கழித்து 25 kg + 75 நாட் கழித்து 25 kg தழைச்சத்து"},
                "sugarcane":  {"b_en": "100 kg N + 50 kg P + 50 kg K per acre at planting",     "t_en": "50 kg N at 30 days + 50 kg N at 90 days",                    "b_ta": "100 kg தழைச்சத்து + 50 kg மணிச்சத்து + 50 kg சாம்பல்சத்து (ஏக்கர்)",    "t_ta": "30 நாட் கழித்து 50 kg + 90 நாட் கழித்து 50 kg தழைச்சத்து"},
            }
            fert = None
            if active_crop:
                for ck, fd in FERT.items():
                    if ck in active_crop.lower() or active_crop.lower() in ck:
                        fert = fd; break
            active_crop_ta = CROP_TA.get(active_crop.lower(), active_crop.title()) if active_crop else "பயிர்"
            if fert:
                if target_lang == "ta":
                    r = (f"🌱 **{active_crop_ta}** உரம் பரிந்துரை ({soil_val} மண்):\n\n"
                         f"📌 விதைப்பு / நடவு நேரத்தில்:\n{fert['b_ta']}\n\n"
                         f"📌 மேல்இடு உரம்:\n{fert['t_ta']}\n\n"
                         f"💡 தழைச்சத்துக்கு யூரியா, மணிச்சத்துக்கு DAP, சாம்பல்சத்துக்கு MOP பயன்படுத்தவும்.\n\n"
                         f"⚠️ இந்த பரிந்துரை பொதுவானது. மண் பரிசோதனை முடிவின் அடிப்படையில் உர அளவை மாற்றலாம்.")
                else:
                    r = (f"🌱 Fertilizer for **{active_crop.title()}** ({soil_val}):\n\n"
                         f"📌 Basal Dose at Sowing:\n{fert['b_en']}\n\n"
                         f"📌 Top Dressing:\n{fert['t_en']}\n\n"
                         f"💡 Use Urea for N, DAP for P, MOP for K.\n\n"
                         f"⚠️ Note: This is a general recommendation. Fertilizer doses may be adjusted based on soil test results.")
            else:
                if target_lang == "ta":
                    r = (f"🌱 **{active_crop_ta}** உரம் பரிந்துரை:\n\n"
                         f"📌 போதுமான NPK விகிதம் (ஏக்கர்): 80 kg N : 40 kg P : 40 kg K\n"
                         f"📌 விதைப்பில்: 40N + 40P + 40K | மேல்இடு: 40N (30–45 நாள் கழித்து)\n"
                         f"💡 யூரியா, DAP, MOP பயன்படுத்தவும்.\n\n"
                         f"⚠️ இந்த பரிந்துரை பொதுவானது. மண் பரிசோதனை முடிவின் அடிப்படையில் உர அளவை மாற்றலாம்.")
                else:
                    r = (f"🌱 Fertilizer for **{active_crop.title() if active_crop else 'Crop'}**:\n\n"
                         f"📌 General NPK (per acre): 80 kg N : 40 kg P : 40 kg K\n"
                         f"📌 Sowing: 40N+40P+40K | Top dress: 40N at 30–45 days\n"
                         f"💡 Use Urea, DAP, MOP.\n\n"
                         f"⚠️ Note: This is a general recommendation. Fertilizer doses may be adjusted based on soil test results.")
            return make_reply_response(r)

        # ─────────────────────────────────────────────────────────────────────
        # CROP RECOMMENDATION HANDLER ("Best crop?")
        # ─────────────────────────────────────────────────────────────────────
        if IS_CROP:
            if session_crops or primary_crop or (ctx and ctx.district):
                p_crop = session_crops[0] if session_crops else primary_crop
                det = get_crop_profit_details(p_crop)
                p_revenue = det["revenue"]
                p_cost = det["cost"]
                p_profit = det["profit"]
                has_profit = (p_revenue > 0 or p_cost > 0 or p_profit > 0)
                
                crop_1 = session_crops[0] if session_crops else primary_crop
                crop_1_ta = CROP_TA.get(crop_1.lower(), crop_1.title())
                
                if target_lang == "ta":
                    soil_ta_clean = backend_localize_tamil(soil_val)
                    soil_label = soil_ta_clean if soil_ta_clean.endswith("மண்") else f"{soil_ta_clean} மண்"
                    r = (
                        f"🌾 உங்கள் HarvestIQ பகுப்பாய்வு அடிப்படையில் ({district_val}, {soil_label}):\n\n"
                        + (f"🥇 1. சிறந்த தேர்வு: {CROP_TA.get(session_crops[0].lower(), session_crops[0].title())}\n" if len(session_crops)>0 else "")
                        + (f"🥈 2. இரண்டாம் தேர்வு: {CROP_TA.get(session_crops[1].lower(), session_crops[1].title())}\n" if len(session_crops)>1 else "")
                        + (f"🥉 3. மூன்றாம் தேர்வு: {CROP_TA.get(session_crops[2].lower(), session_crops[2].title())}\n" if len(session_crops)>2 else "")
                    )
                    if has_profit:
                        r += f"\n📊 வருமானம்: ₹{p_revenue:,.0f} | செலவு: ₹{p_cost:,.0f} | நிகர லாபம்: ₹{p_profit:,.0f} ({land_val})\n"
                    r += f"💡 {crop_1_ta} பயிர் உங்கள் {district_val} பகுதி காலநிலைக்கு மிகவும் உகந்தது."
                else:
                    r = (
                        f"🌾 Based on your HarvestIQ analysis for {district_val} ({soil_val} soil):\n\n"
                        + (f"🥇 1st Choice: {session_crops[0].title()}\n" if len(session_crops)>0 else "")
                        + (f"🥈 2nd Choice: {session_crops[1].title()}\n" if len(session_crops)>1 else "")
                        + (f"🥉 3rd Choice: {session_crops[2].title()}\n" if len(session_crops)>2 else "")
                    )
                    if has_profit:
                        r += f"\n📊 Income: ₹{p_revenue:,.0f} | Cost: ₹{p_cost:,.0f} | Net Profit: ₹{p_profit:,.0f} ({land_val})\n"
                    r += f"💡 {session_crops[0].title()} is optimal for your {district_val} farm condition."
                return make_reply_response(r)

            if target_lang == "ta":
                r = (
                    "🌾 உங்களுக்கு ஏற்ற பயிரை பரிந்துரைக்க, தயவுசெய்து கீழே உள்ள தகவல்களை கூறுங்கள்:\n\n"
                    "• உங்கள் மாவட்டம்?\n"
                    "• மண் வகை (கரிசல், செம்மண், மணல் போன்றவை)?\n"
                    "• நீர் வசதி (கிணறு / ஆறு / மழை சார்ந்தது)?\n"
                    "• எந்த பருவத்தில் பயிரிட விரும்புகிறீர்கள்?\n\n"
                    "இந்த தகவல்களின் அடிப்படையில் உங்களுக்கு ஏற்ற பயிரை பரிந்துரைக்கிறேன்."
                )
            else:
                r = (
                    "🌾 To recommend the best crop for your farm, please provide:\n\n"
                    "• Your District?\n"
                    "• Soil type (Black, Red, Sandy, etc.)?\n"
                    "• Water source (Borewell / River / Rainfed)?\n"
                    "• Planting season / Month?\n\n"
                    "Based on these details, I will recommend the most suitable crop for your farm."
                )
            return make_reply_response(r)

        # ─────────────────────────────────────────────────────────────────────
        # WEATHER HANDLER
        # ─────────────────────────────────────────────────────────────────────
        if IS_WEATHER:
            # Check if weather already exists in context (Rule 7)
            if weather_exists:
                active_crop_ta = CROP_TA.get(active_crop.lower(), active_crop.title()) if active_crop else "பயிர்"
                if target_lang == "ta":
                    advice = ("வறட்சி நிலை உள்ளது — நீர்ப்பாசனம் சரியாக செய்யவும்." if live_rain < 10.0 else
                              "மழைப்பொழிவு நல்லமுறையில் உள்ளது." if live_rain > 50.0 else
                              "மழைப்பொழிவு சாதாரண நிலையில் உள்ளது.")
                    r = (f"☀️ {district_val} தற்போதைய வானிலை:\n\n"
                         f"🌡️ வெப்பநிலை: {temp}°C\n"
                         f"💧 ஈரப்பதம்: {hum}%\n"
                         f"🌧️ மழை: {live_rain} mm\n\n"
                         f"🌾 விவசாய அறிவுரை: {advice}")
                else:
                    advice = ("Dry conditions — irrigate as needed." if live_rain < 10.0 else
                              "Good rainfall reported." if live_rain > 50.0 else
                              "Normal weather conditions.")
                    r = (f"☀️ Weather for {district_val}:\n\n"
                         f"🌡️ Temp: {temp}°C | 💧 Humidity: {hum}% | 🌧️ Rain: {live_rain}mm\n\n"
                         f"🌾 Advice: {advice}")
                return make_reply_response(r)

            lat_t = ctx.lat if ctx.lat is not None else 11.0168
            lon_t = ctx.lon if ctx.lon is not None else 76.9558
            try:
                location     = find_nearest_location(lat_t, lon_t, district_hint=district_val)
                weather_data = get_weather(
                    lat_t, lon_t, district=location["district"],
                    month=datetime.datetime.now().month,
                    primary_water_source=location.get("primary_water_source"),
                    water_availability_status=location.get("water_availability_status"),
                    taluk=location.get("taluk")
                )
                temp      = weather_data.get("temperature", "N/A")
                hum       = weather_data.get("humidity", "N/A")
                eff_rain  = round(float(weather_data.get("effective_rainfall_mm") or 0), 1)
                live_rain = round(float(weather_data.get("live_rainfall_mm") or 0), 1)
                active_crop_ta = CROP_TA.get(active_crop.lower(), active_crop.title()) if active_crop else "பயிர்"
                if target_lang == "ta":
                    advice = ("வறட்சி நிலை உள்ளது — நீர்ப்பாசனம் சரியாக செய்யவும்." if eff_rain<80 else
                              "மழைப்பொழிவு நல்லமுறையில் உள்ளது." if eff_rain>150 else
                              f"மழைப்பொழிவு சாதாரண நிலையில் உள்ளது. {active_crop_ta} பரிந்துரைக்கப்படுகிறது.")
                    r = (f"☀️ {district_val} ({taluk_val or location.get('taluk','')}) தற்போதைய வானிலை:\n\n"
                         f"🌡️ வெப்பநிலை: {temp}°C\n"
                         f"💧 ஈரப்பதம்: {hum}%\n"
                         f"🌧️ மழை: {live_rain} mm (பயனுள்ள: {eff_rain} mm)\n\n"
                         f"🌾 விவசாய அறிவுரை: {advice}")
                else:
                    advice = ("Dry conditions — irrigate regularly." if eff_rain<80 else
                              "Good rainfall. Paddy, Sugarcane, Cotton viable." if eff_rain>150 else
                              f"Normal conditions. {active_crop.title() if active_crop else 'Crop'} recommended.")
                    r = (f"☀️ Weather — {district_val} ({taluk_val or location.get('taluk','')}):\n\n"
                         f"🌡️ Temp: {temp}°C | 💧 Humidity: {hum}% | 🌧️ Rain: {live_rain}mm (Eff: {eff_rain}mm)\n\n"
                         f"🌾 Advice: {advice}")
                return make_reply_response(r)
            except Exception as e:
                logger.warning(f"Weather in chat: {e}")
            if target_lang == "ta":
                r = f"☀️ {district_val} பகுதியில் இப்போது வெப்பநிலை 25–33°C இருக்கும். துல்லியமான வானிலைக்கு agromet.imd.gov.in பார்க்கவும்."
            else:
                r = f"☀️ {district_val}: Typically 25–33°C this season. Check agromet.imd.gov.in for agricultural forecasts."
            return make_reply_response(r)

        # ─────────────────────────────────────────────────────────────────────
        # PROFIT HANDLER
        # ─────────────────────────────────────────────────────────────────────
        if IS_PROFIT:
            active_crop_ta = CROP_TA.get(active_crop.lower(), active_crop.title()) if active_crop else "பயிர்"
            det = get_crop_profit_details(active_crop or "")
            p_revenue = det["revenue"]
            p_cost = det["cost"]
            p_profit = det["profit"]
            if target_lang == "ta":
                r = (f"💰 **{active_crop_ta}** லாப மதிப்பீடு ({land_val}):\n\n"
                     f"📈 வருமானம்: ₹{p_revenue:,.0f}\n"
                     f"📉 செலவு: ₹{p_cost:,.0f}\n"
                     f"💚 நிகர லாபம்: ₹{p_profit:,.0f}")
            else:
                r = (f"💰 Profit — **{active_crop.title() if active_crop else 'Crop'}** ({land_val}):\n\n"
                     f"📈 Revenue: ₹{p_revenue:,.0f}\n"
                     f"📉 Cost: ₹{p_cost:,.0f}\n"
                     f"💚 Net Profit: ₹{p_profit:,.0f}")
            return make_reply_response(r)

        # ─────────────────────────────────────────────────────────────────────
        # IRRIGATION HANDLER
        # ─────────────────────────────────────────────────────────────────────
        if IS_IRRIGATION:
            lat_t = ctx.lat if ctx.lat is not None else 11.0168
            lon_t = ctx.lon if ctx.lon is not None else 76.9558
            
            # Use state weather first if available (Rule 7)
            if not weather_exists:
                try:
                    location     = find_nearest_location(lat_t, lon_t, district_hint=district_val)
                    weather_data = get_weather(
                        lat_t, lon_t, district=location["district"],
                        month=datetime.datetime.now().month,
                        primary_water_source=location.get("primary_water_source"),
                        water_availability_status=location.get("water_availability_status"),
                        taluk=location.get("taluk")
                    )
                    live_rain = round(float(weather_data.get("live_rainfall_mm") or 0), 1)
                    temp      = weather_data.get("temperature", "N/A")
                    weather_exists = True
                except Exception as e:
                    logger.warning(f"Irrigation weather check failed: {e}")

            if live_rain > 5.0:
                if target_lang == "ta":
                    r = f"🌧️ இன்று {district_val} பகுதியில் மழை பொழிவு பதிவாகியுள்ளது ({live_rain} mm). இன்று நீர் பாய்ச்ச வேண்டாம். மண்ணின் ஈரப்பதம் போதுமானது."
                else:
                    r = f"🌧️ Rainfall reported today in {district_val} ({live_rain} mm). Skip irrigation today to avoid overwatering."
                return make_reply_response(r)

            IRR = {
                "groundnut":  {"en": "2 irrigations/week, 30–40mm each. Critical at flowering and pod-filling.",            "ta": "வாரத்திற்கு 2 முறை நீர்ப்பாசனம், 30–40 mm. பூக்கும் மற்றும் காய் கட்டும் நிலையில் மிக முக்கியம்."},
                "sorghum":    {"en": "Drought tolerant. 2–3 irrigations total. Critical: vegetative & grain-fill stages.",     "ta": "வறட்சி தாங்கும். மொத்தம் 2–3 முறை நீர்ப்பாசனம். Vegatative மற்றும் தானிய நிரப்பும் நிலை முக்கியம்."},
                "black gram": {"en": "3–4 irrigations. Avoid waterlogging. Critical: flowering & pod development.",            "ta": "3–4 முறை நீர்ப்பாசனம். தேங்கும் நீர் தவிர்க்கவும். பூக்கும் மற்றும் காய் வளரும் நிலை முக்கியம்."},
                "maize":      {"en": "8–10 irrigations, 50–60mm. Critical: tasselling & grain filling.",                 "ta": "8–10 முறை நீர்ப்பாசனம், 50–60 mm. பால் பதம் மற்றும் தானிய நிரப்பும் நிலை மிக முக்கியம்."},
                "paddy":      {"en": "Maintain 2–5 cm water level continuously. Reduce 15 days before harvest.",          "ta": "தொடர்ந்து 2–5 cm நீர் மட்டம் பராமரிக்கவும். அறுவடைக்கு 15 நாள் முன்பு நீர் குறைக்கவும்."},
                "cotton":     {"en": "Weekly irrigation, 50mm. Reduce at boll-opening stage.",                               "ta": "வாரம் 1 முறை, 50 mm. காய் திறக்கும் நிலையில் நீர்ப்பாசனம் குறைக்கவும்."},
            }
            irr = None
            if active_crop:
                for ck, iv in IRR.items():
                    if ck in active_crop.lower() or active_crop.lower() in ck:
                        irr = iv; break
            active_crop_ta = CROP_TA.get(active_crop.lower(), active_crop.title()) if active_crop else "பயிர்"
            if irr:
                r = f"💧 **{active_crop_ta}** நீர்ப்பாசன அட்டவணை:\n\n{irr['ta']}\n\n💡 சொட்டு நீர்ப்பாசனம் பயன்படுத்தினால் 40% நீர் மிச்சமாகும்." if target_lang=="ta" else f"💧 Irrigation for **{active_crop.title()}**:\n\n{irr['en']}\n\n💡 Drip irrigation saves up to 40% water."
            else:
                r = f"💧 **{active_crop_ta}** க்கு மண்ணின் ஈரம் போற்றி நீர்ப்பாசனம் செய்யவும். சொட்டு நீர்ப்பாசனம் திறனுள்ளது." if target_lang=="ta" else f"💧 Irrigate **{active_crop.title() if active_crop else 'Crop'}** based on soil moisture. Drip irrigation is efficient for {soil_val}."
            return make_reply_response(r)

        # ─────────────────────────────────────────────────────────────────────
        # GREETING HANDLER
        # ─────────────────────────────────────────────────────────────────────
        if IS_GREETING or len(user_msg.strip()) <= 4:
            active_crop_ta = CROP_TA.get(active_crop.lower(), active_crop.title()) if active_crop else None
            tag = ""
            if active_crop:
                tag = f"\n\n📍 தற்போதைய பயிர்: {active_crop_ta} | மாவட்டம்: {district_val} | மண்: {soil_val}" if target_lang == "ta" else f"\n\n📍 Current Crop under discussion: {active_crop.title()} | {district_val} | {soil_val}"
            
            if target_lang == "ta":
                r = (
                    f"வணக்கம்! நான் உங்கள் HarvestIQ விவசாய உதவியாளர் 🌾\n\n"
                    f"நீங்கள் இவற்றுள் ஏதேனும் கேட்கலாம்:\n"
                    f"• 🌱 பயிர் பரிந்துரை — 'எனக்கு எந்த பயிர் நல்லது?'\n"
                    f"• 🍃 நோய் மேலாண்மை — 'இலை மஞ்சளாகிறது'\n"
                    f"• 💊 உரம் பரிந்துரை — 'உரம் பரிந்துரை'\n"
                    f"• ☀️ வானிலை — 'இன்று மழை வருமா?'\n"
                    f"• 💧 நீர்ப்பாசனம் — 'இன்று தண்ணீர் பாய்ச்சலாமா?'\n"
                    f"• 💰 லாப மதிப்பீடு — 'லாப மதிப்பீடு'"
                    + tag
                )
            else:
                r = (
                    f"Hello! I'm your HarvestIQ Agriculture Assistant 🌾\n\n"
                    f"You can ask me about:\n"
                    f"• 🌱 Crop Recommendation — 'What crop is best for me?'\n"
                    f"• 🍃 Disease & Leaf Problems — 'Leaf is turning yellow'\n"
                    f"• 💊 Fertilizer Advice — 'Fertilizer advice'\n"
                    f"• ☀️ Weather — 'Will it rain today?'\n"
                    f"• 💧 Irrigation — 'Can I irrigate today?'\n"
                    f"• 💰 Profit Estimate — 'Profit estimation'"
                    + tag
                )
            return make_reply_response(r)

        # ─────────────────────────────────────────────────────────────────────
        # OLLAMA FALLBACK — tiny prompt for open-ended questions only
        # ─────────────────────────────────────────────────────────────────────
        ollama_host  = os.getenv("OLLAMA_HOST",  "http://localhost:11434")
        ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2:1b")

        def _call_ollama_mini(prompt: str, temperature: float = 0.2, num_predict: int = 200) -> Optional[str]:
            try:
                res = requests.post(
                    f"{ollama_host}/api/generate",
                    json={"model": ollama_model, "prompt": prompt, "stream": False,
                          "keep_alive": -1,
                          "options": {"temperature": temperature, "num_predict": num_predict,
                                      "stop": ["\n\n\n", "User:", "Human:", "Question:"]}},
                    timeout=60
                )
                if res.status_code == 200:
                    return res.json().get("response", "").strip()
                return None
            except requests.exceptions.ConnectionError:
                return None
            except Exception:
                return None

        def _is_quality_response(text: str, check_lang: str) -> bool:
            if not text or len(text.strip()) < 10:
                return False
            if check_lang == "ta":
                tamil_chars = sum(1 for c in text if '\u0B80' <= c <= '\u0BFF')
                total_alpha = sum(1 for c in text if c.isalpha())
                return (tamil_chars / total_alpha) >= 0.40 if total_alpha else False
            return True

        # Check if weather already exists (Rule 7)
        if weather_exists:
            # Already populated temp, hum, live_rain in classification block
            pass
        elif ctx.lat is not None and ctx.lon is not None:
            try:
                loc_data = find_nearest_location(ctx.lat, ctx.lon, district_hint=district_val)
                w_data   = get_weather(ctx.lat, ctx.lon, district=loc_data["district"], month=datetime.datetime.now().month)
                temp     = w_data.get("temperature", "N/A")
                hum      = w_data.get("humidity", "N/A")
                live_rain= round(float(w_data.get("live_rainfall_mm") or 0), 1)
            except Exception:
                pass

        profit_est = "N/A"
        if data.profitResult and data.profitResult.get("profit") is not None:
            profit_est = f"Revenue=₹{data.profitResult.get('revenue')}, Cost=₹{data.profitResult.get('cost')}, Profit=₹{data.profitResult.get('profit')}"
        elif ctx.lastResult and ctx.lastResult.get("profit") is not None:
            profit_est = f"Revenue=₹{ctx.lastResult.get('revenue')}, Cost=₹{ctx.lastResult.get('cost')}, Profit=₹{ctx.lastResult.get('profit')}"

        # Build prompt context based on query classification (Rule 4A vs 4B)
        if is_general_query:
            app_context_str = (
                f"HarvestIQ Agricultural Context:\n"
                f"- Active discussed crop: {active_crop or 'General'}\n"
                f"- Query type: General Agricultural Question (Do NOT refer to the farm recommendations)\n"
            )
        else:
            app_context_str = (
                f"HarvestIQ App Context (Source of Truth):\n"
                f"- Location: District={district_val or 'None'}, Taluk={taluk_val or 'None'}\n"
                f"- Soil Type: {soil_val or 'None'}, Farm Size: {land_val or 'None'}\n"
                f"- Recommended Crops List: {', '.join(session_crops[:3]) if session_crops else 'None'}\n"
                f"- Selected Primary Crop: {primary_crop or 'None'}\n"
                f"- Active discussed crop: {active_crop or 'None'}\n"
                f"- Disease Status: {ctx.lastDisease or 'None'}\n"
                f"- Weather: Temp={temp}°C, Humidity={hum}%, Rain={live_rain}mm\n"
                f"- Profit Estimate: {profit_est}\n"
            )

        rag_context = _retrieve_rag_context(user_msg, ctx, target_lang)
        if rag_context:
            app_context_str += f"\n{rag_context}\n"

        if target_lang == "ta":
            mini_prompt = (
                f"நீங்கள் HarvestIQ விவசாய உதவியாளர். தமிழ் மொழியில் மட்டும் தொழில்முறை குறுகிய பதில் அளிக்கவும். "
                f"ஆங்கில வார்த்தைகளை கலக்க வேண்டாம். உரம், பூச்சி, மண் ஆகியவற்றிற்கு தமிழ் சொற்களை பயன்படுத்தவும்.\n"
                f"தற்போதைய உரையாடல் பயிர்: {active_crop or 'பொதுவானது'}\n"
                f"{app_context_str}\n"
                f"விவசாயி கேள்வி: {user_msg}\n"
                f"பதில் (தமிழில் 2-3 வரிகள்):"
            )
        else:
            mini_prompt = (
                f"You are the HarvestIQ AI Agriculture Assistant. Reply strictly in concise, professional English. Do not include any Tamil characters.\n"
                f"Active crop under discussion: {active_crop or 'General'}\n"
                f"{app_context_str}\n"
                f"Farmer Question: {user_msg}\n"
                f"Answer (Concise 2-3 sentences):"
            )

        logger.info(f"Ollama fallback | model={ollama_model} | target_lang={target_lang} | Q={user_msg[:40]}")
        ollama_reply = _call_ollama_mini(mini_prompt)

        # Validate response language (Rule 9)
        validation_passed = is_valid_language_response(ollama_reply, target_lang)
        
        if not validation_passed and ollama_reply is not None:
            logger.info("Language validation failed. Regenerating response once.")
            if target_lang == "ta":
                strict_prompt = (
                    f"CRITICAL: YOU MUST RESPOND ONLY IN TAMIL. DO NOT USE ANY ENGLISH CHARACTERS OR WORDS. "
                    f"Translate crop names (e.g. Groundnut to நிலக்கடலை, Sorghum to சோளம்) and cities to Tamil.\n"
                    f"Farmer Question: {user_msg}\n"
                    f"Answer (Strictly Tamil):"
                )
            else:
                strict_prompt = (
                    f"CRITICAL: YOU MUST RESPOND ONLY IN ENGLISH. DO NOT USE ANY TAMIL CHARACTERS OR SCRIPT.\n"
                    f"Farmer Question: {user_msg}\n"
                    f"Answer (Strictly English):"
                )
            ollama_reply = _call_ollama_mini(strict_prompt, temperature=0.1)

        if ollama_reply:
            return make_reply_response(ollama_reply)

        if ollama_reply is None:
            unavail = (
                "AI உதவியாளர் தற்போது கிடைக்கவில்லை. Ollama சேவை இயங்குகிறதா என்பதை சரிபார்த்து மீண்டும் முயற்சிக்கவும்."
                if target_lang=="ta" else
                "AI assistant is unavailable. Please ensure Ollama is running and try again."
            )
            return JSONResponse(content={"reply": unavail, "ollama_unavailable": True})

        # Final context-based fallback
        if target_lang == "ta":
            fallback = (
                f"உங்கள் {district_val} ({soil_val}) நிலத்திற்கு பரிந்துரைக்கப்பட்ட பயிர்கள்: {', '.join(rec_crops[:3]) if rec_crops else 'இல்லை'}. "
                f"மேலும் உதவிக்கு வேளாண் அதிகாரியை தொடர்பு கொள்ளவும்."
            )
        else:
            fallback = (
                f"For your farm in {district_val} ({soil_val}), recommended crops: {', '.join(rec_crops[:3]) if rec_crops else 'None'}. "
                f"Contact your local agricultural officer for specific guidance."
            )
        return make_reply_response(fallback)

    except Exception as e:
        import traceback
        debug_log = [
            "=== CHAT ENDPOINT EXCEPTION DETECTED ===",
            f"Error: {e}",
            f"Stack Trace:\n{traceback.format_exc()}",
            "=== APPLICATION CONTEXT ===",
            f"Location: {district_val} ({taluk_val})",
            f"Soil: {soil_val}, Land: {land_val}",
            f"Recommended Crops: {session_crops}",
            f"Primary Crop: {primary_crop}",
            f"Weather Context: Temp={ctx.temperature or 'N/A'}, Humidity={ctx.humidity or 'N/A'}, Rainfall={ctx.rainfall or 'N/A'}",
            f"Disease Context: {ctx.lastDisease or 'None'}",
            "=== USER MESSAGE ===",
            user_msg,
            "=== SYSTEM PROMPT / OLLAMA INPUT ===",
            locals().get("prompt_content", "Not Constructed"),
            "=== RETRIEVED RAG CONTEXT ===",
            locals().get("rag_context", "None"),
            "========================================="
        ]
        logger.error("\n".join(debug_log))
        fallback_msg = (
            "பயிர்களை ஒப்பிடும்போது தற்காலிக சிக்கல் ஏற்பட்டது. தயவுசெய்து மீண்டும் முயற்சிக்கவும்."
            if IS_COMPARISON and lang == "ta"
            else "மன்னித்துக்கொள்ளுங்கள், உரையாடலில் தற்காலிக சிக்கல் ஏற்பட்டது. தயவுசெய்து மீண்டும் முயற்சிக்கவும்."
            if lang == "ta"
            else "I couldn't compare those crops due to a temporary issue. Please try again."
            if IS_COMPARISON
            else "I encountered a temporary issue handling your request. Please try again."
        )
        return JSONResponse(content={"reply": fallback_msg})


# =============================================================================
# ██████████████████████████████████████████████████████████████████████████████
#  MARKETPLACE MODULE — AgriMarket AI Buyer-Seller Platform
#  All routes prefixed with /api/ to avoid clashing with existing endpoints.
# ██████████████████████████████████████████████████████████████████████████████
# =============================================================================

import sqlite3
import math
import httpx

# ── Marketplace DB (SQLite, separate from main PostgreSQL) ─────────────────────
_MARKETPLACE_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Buyer_seller", "backend", "marketplace.db")

# Logistics constants
_TRANSPORT_RATE_PER_KM = 8      # ₹ per km
_TRUCK_CAPACITY_KG     = 1000   # kg

# Government data API
_DATA_GOV_API_KEY = os.getenv("DATA_GOV_API_KEY", "579b464db66ec23bdd0000013053bb5ffb1e4e9d622a233a9aef74b6")
_DATA_GOV_URL     = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"

# OpenRouteService — for geocoding and road distances
_ORS_API_KEY       = "eyJvcmciOiI1YjNjZTM1OTc4NTExMTAwMDFjZjYyNDgiLCJpZCI6ImU3YjFmMTUxNTJkMzQzMjZiZjY0NTdiYmMwOTYwYTEyIiwiaCI6Im11cm11cjY0In0="
_ORS_GEOCODE_URL   = "https://api.openrouteservice.org/geocode/search"
_ORS_DISTANCE_URL  = "https://api.openrouteservice.org/v2/directions/driving-car"

_HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

# In-memory geocode cache
_geocode_cache: dict = {}

# ── Commodity benchmark prices (₹/kg) ─────────────────────────────────────────
_COMMODITY_BENCHMARK_PRICE_KG = {
    "Paddy (Common)": 23.00, "Paddy (Basmati)": 45.00, "Wheat": 22.75, "Maize": 20.90,
    "Jowar (Sorghum)": 31.80, "Bajra (Pearl Millet)": 25.00, "Ragi (Finger Millet)": 38.46,
    "Onion": 25.00, "Potato": 18.00, "Tomato": 30.00, "Green Chilli": 40.00,
    "Red Chilli": 180.00, "Brinjal": 25.00, "Cabbage": 15.00, "Cauliflower": 20.00,
    "Sugarcane": 3.15, "Cotton": 66.20, "Groundnut": 63.77, "Soyabean": 46.00,
    "Banana": 20.00, "Mango": 50.00, "Coconut": 35.00, "Turmeric": 85.00,
    "Black Gram (Urad)": 69.50, "Green Gram (Moong)": 85.58, "Red Gram (Arhar/Tur)": 70.00,
    "Mustard": 56.50, "Lemon": 50.00, "Capsicum": 45.00, "Garlic": 120.00,
    "Ginger (Fresh)": 60.00, "Carrot": 30.00, "Bitter Gourd": 35.00, "Drumstick": 40.00,
    "Apple": 100.00, "Guava": 40.00, "Papaya": 25.00, "Pomegranate": 80.00,
    "Grapes": 60.00, "Pineapple": 40.00, "Orange": 50.00, "Sweet Potato": 25.00,
    "Pumpkin": 15.00, "Bottle Gourd": 20.00, "Ridge Gourd": 30.00, "Snake Gourd": 25.00,
    "Ash Gourd": 20.00, "Cucumber": 20.00, "Coriander Leaves": 40.00, "Mint Leaves": 30.00,
    "Curry Leaves": 40.00, "Spinach": 20.00, "Amaranthus": 15.00, "Sesame (Gingelly)": 80.00,
    "Castor Seed": 60.00, "Coriander Seed": 90.00, "Cumin Seed": 250.00, "Fenugreek": 80.00,
    "Arecanut": 350.00, "Cashewnut": 700.00, "Cardamom": 1500.00, "Clove": 800.00,
    "Black Pepper": 500.00, "Tea": 200.00, "Coffee": 250.00, "Rubber": 150.00,
    "Tapioca": 20.00, "Jackfruit": 30.00, "Watermelon": 15.00,
}

_COMMODITY_MAP = {
    "Paddy (Common)": ["Paddy(Common)", "Paddy"], "Paddy (Basmati)": ["Paddy(Basmati)"],
    "Wheat": ["Wheat"], "Maize": ["Maize"], "Jowar (Sorghum)": ["Jowar(Sorghum)", "Jowar"],
    "Bajra (Pearl Millet)": ["Bajra(Pearl Millet)", "Bajra"],
    "Ragi (Finger Millet)": ["Ragi(Finger Millet)", "Ragi"],
    "Onion": ["Onion"], "Potato": ["Potato"], "Tomato": ["Tomato"],
    "Green Chilli": ["Green Chilli"], "Red Chilli": ["Red Chilli", "Dry Chillies"],
    "Brinjal": ["Brinjal"], "Cabbage": ["Cabbage"], "Cauliflower": ["Cauliflower"],
    "Sugarcane": ["Sugarcane"], "Cotton": ["Cotton", "Cotton(Lint)"],
    "Groundnut": ["Groundnut"], "Soyabean": ["Soyabean"],
    "Banana": ["Banana", "Banana - Green"], "Mango": ["Mango"],
    "Coconut": ["Coconut"], "Turmeric": ["Turmeric"],
    "Black Gram (Urad)": ["Black Gram(Urd Whole)", "Urad"],
    "Green Gram (Moong)": ["Green Gram(Moong)(Whole)", "Moong"],
    "Red Gram (Arhar/Tur)": ["Red gram/Arhar/Tur(whole)", "Arhar"],
    "Mustard": ["Mustard"], "Lemon": ["Lemon"], "Capsicum": ["Capsicum"],
    "Garlic": ["Garlic"], "Ginger (Fresh)": ["Ginger(Fresh)", "Ginger"],
    "Carrot": ["Carrot"], "Bitter Gourd": ["Bitter gourd"],
    "Drumstick": ["Drumstick"], "Apple": ["Apple"], "Guava": ["Guava"],
    "Papaya": ["Papaya"], "Pomegranate": ["Pomegranate"], "Grapes": ["Grapes"],
    "Pineapple": ["Pineapple"], "Orange": ["Orange"], "Sweet Potato": ["Sweet Potato"],
    "Pumpkin": ["Pumpkin"], "Bottle Gourd": ["Bottle Gourd"], "Ridge Gourd": ["Ridge Gourd(Tori)"],
    "Snake Gourd": ["Snake Gourd"], "Ash Gourd": ["Ash Gourd"], "Cucumber": ["Cucumber"],
    "Coriander Leaves": ["Coriander(Leaves)"], "Mint Leaves": ["Mint(Pudina)"],
    "Curry Leaves": ["Curry Leaves"], "Spinach": ["Spinach"], "Amaranthus": ["Amaranthus"],
    "Sesame (Gingelly)": ["Sesame"], "Castor Seed": ["Castor Seed"],
    "Coriander Seed": ["Coriander(Seed)"], "Cumin Seed": ["Cumin Seed(Jeera)"],
    "Fenugreek": ["Methi(Seeds)"], "Arecanut": ["Arecanut(Betelnut-Whole)"],
    "Cashewnut": ["Cashewnut"], "Cardamom": ["Cardamom"], "Clove": ["Cloves"],
    "Black Pepper": ["Black Pepper"], "Tea": ["Tea"], "Coffee": ["Coffee"],
    "Rubber": ["Rubber"], "Tapioca": ["Tapioca"], "Jackfruit": ["Jack Fruit"],
    "Watermelon": ["Water Melon"],
}


# ── DB helpers ─────────────────────────────────────────────────────────────────

def _mkt_get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(_MARKETPLACE_DB)
    conn.row_factory = sqlite3.Row
    return conn


def _mkt_init_db():
    conn = _mkt_get_db()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS sellers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, phone TEXT NOT NULL, product TEXT NOT NULL,
        quantity REAL NOT NULL, price REAL NOT NULL,
        city TEXT NOT NULL, district TEXT NOT NULL, state TEXT NOT NULL,
        village TEXT, latitude REAL, longitude REAL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS buyers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, phone TEXT NOT NULL, product TEXT NOT NULL,
        required_quantity REAL NOT NULL, budget REAL NOT NULL,
        city TEXT NOT NULL, district TEXT NOT NULL, state TEXT NOT NULL,
        latitude REAL, longitude REAL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS match_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        buyer_id INTEGER NOT NULL, buyer_name TEXT, seller_ids TEXT,
        seller_names TEXT, product TEXT, government_price REAL,
        is_multi_seller INTEGER DEFAULT 0, distance_km REAL, travel_time TEXT,
        transport_cost REAL, effective_price REAL, fairness_score REAL,
        recommendation TEXT, match_data TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (buyer_id) REFERENCES buyers(id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS commodity_prices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        commodity TEXT NOT NULL, state TEXT NOT NULL, district TEXT NOT NULL,
        min_price REAL, max_price REAL, modal_price REAL, market TEXT,
        variety TEXT, arrival_date TEXT, api_commodity TEXT, api_state TEXT, api_district TEXT,
        fetched_at DATE NOT NULL DEFAULT (date('now')),
        UNIQUE(commodity, state, district, fetched_at))""")
    c.execute("""CREATE TABLE IF NOT EXISTS cached_matches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_type TEXT NOT NULL, entity_id INTEGER NOT NULL,
        product TEXT NOT NULL, match_data TEXT NOT NULL,
        is_stale INTEGER DEFAULT 0, calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(entity_type, entity_id))""")
    conn.commit()
    conn.close()


def _mkt_get_cached_match(entity_type: str, entity_id: int) -> Optional[dict]:
    try:
        conn = _mkt_get_db()
        row = conn.execute(
            "SELECT * FROM cached_matches WHERE entity_type=? AND entity_id=?",
            (entity_type, entity_id)).fetchone()
        conn.close()
        if row:
            d = dict(row)
            d["match_data"] = json.loads(d["match_data"])
            return d
    except Exception as e:
        logger.warning(f"Marketplace cache read error: {e}")
    return None


def _mkt_save_cached_match(entity_type: str, entity_id: int, product: str, result: dict):
    try:
        conn = _mkt_get_db()
        conn.execute(
            """INSERT INTO cached_matches (entity_type, entity_id, product, match_data, is_stale)
               VALUES (?, ?, ?, ?, 0)
               ON CONFLICT(entity_type, entity_id)
               DO UPDATE SET match_data=excluded.match_data, product=excluded.product,
                             is_stale=0, calculated_at=CURRENT_TIMESTAMP""",
            (entity_type, entity_id, product, json.dumps(result, default=str)))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.warning(f"Marketplace cache save error: {e}")


def _mkt_mark_stale(entity_type: str, product: str):
    try:
        conn = _mkt_get_db()
        conn.execute(
            "UPDATE cached_matches SET is_stale=1 WHERE entity_type=? AND product=?",
            (entity_type, product))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.warning(f"Marketplace stale-mark error: {e}")


def _mkt_get_status_map(entity_type: str) -> dict:
    try:
        conn = _mkt_get_db()
        rows = conn.execute(
            "SELECT entity_id, is_stale, calculated_at FROM cached_matches WHERE entity_type=?",
            (entity_type,)).fetchall()
        conn.close()
        return {r["entity_id"]: {"status": "stale" if r["is_stale"] else "fresh",
                                  "calculated_at": r["calculated_at"]} for r in rows}
    except Exception as e:
        logger.warning(f"Marketplace status map error: {e}")
        return {}


# ── Geocoding & distance ────────────────────────────────────────────────────────

async def _mkt_geocode_city(city: str, state: str) -> tuple:
    key = f"{city.lower()},{state.lower()}"
    if key in _geocode_cache:
        return _geocode_cache[key]
    try:
        async with httpx.AsyncClient(timeout=8.0, headers=_HTTP_HEADERS) as client:
            params = {"api_key": _ORS_API_KEY, "text": f"{city}, {state}, India",
                      "size": 1, "boundary.country": "IND"}
            r = await client.get(_ORS_GEOCODE_URL, params=params)
            features = r.json().get("features", [])
            if features:
                coords = features[0]["geometry"]["coordinates"]
                result = (coords[1], coords[0])
                _geocode_cache[key] = result
                return result
    except Exception as e:
        logger.debug(f"Geocode failed for {city}: {e}")
    _geocode_cache[key] = (None, None)
    return (None, None)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))


async def _mkt_road_distance(origin: tuple, dest: tuple) -> Optional[dict]:
    if None in origin or None in dest:
        return None
    # Haversine fallback only (ORS can be slow — using direct straight line * 1.3 factor)
    dist = round(_haversine_km(origin[0], origin[1], dest[0], dest[1]) * 1.3, 1)
    mins = int(dist / 50 * 60)
    return {"distance_km": dist, "travel_time": f"{mins // 60}h {mins % 60}m"}


# ── Govt price ──────────────────────────────────────────────────────────────────

async def _mkt_govt_price(product: str, state: str = "Tamil Nadu", district: str = "") -> Optional[dict]:
    # Try DB cache first
    try:
        conn = _mkt_get_db()
        row = conn.execute(
            "SELECT * FROM commodity_prices WHERE commodity=? AND state=? AND district=? AND fetched_at=date('now')",
            (product, state, district)).fetchone()
        conn.close()
        if row:
            row = dict(row)
            return {"modal_price": row["modal_price"], "min_price": row["min_price"],
                    "max_price": row["max_price"], "market": row.get("market", "Mandi"),
                    "date": row.get("arrival_date", "Today"), "is_benchmark": False}
    except Exception:
        pass

    # Try live API
    api_names = _COMMODITY_MAP.get(product, [product])
    for api_name in api_names:
        try:
            params = {"api-key": _DATA_GOV_API_KEY, "format": "json", "limit": "5",
                      "filters[commodity]": api_name, "filters[state]": state}
            if district:
                params["filters[district]"] = district
            async with httpx.AsyncClient(timeout=8.0, headers=_HTTP_HEADERS) as client:
                r = await client.get(_DATA_GOV_URL, params=params)
                records = r.json().get("records", [])
                if records:
                    rec = records[0]
                    modal = round(float(rec.get("modal_price", 0)) / 100, 2)
                    mn = round(float(rec.get("min_price", modal * 0.9)) / 100, 2)
                    mx = round(float(rec.get("max_price", modal * 1.1)) / 100, 2)
                    data = {"modal_price": modal, "min_price": mn, "max_price": mx,
                            "market": rec.get("market", "Mandi"), "date": rec.get("arrival_date", "Today"),
                            "is_benchmark": False}
                    # Cache it
                    try:
                        conn2 = _mkt_get_db()
                        conn2.execute(
                            """INSERT OR REPLACE INTO commodity_prices
                               (commodity,state,district,min_price,max_price,modal_price,market,variety,arrival_date,api_commodity,api_state,api_district)
                               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (product, state, district, mn, mx, modal, data["market"],
                             rec.get("variety", ""), data["date"], api_name, state, district))
                        conn2.commit()
                        conn2.close()
                    except Exception:
                        pass
                    return data
        except Exception:
            pass

    # Benchmark fallback
    bp = _COMMODITY_BENCHMARK_PRICE_KG.get(product, 30.0)
    return {"modal_price": bp, "min_price": round(bp * 0.9, 2), "max_price": round(bp * 1.1, 2),
            "market": "Benchmark", "date": "Today", "is_benchmark": True}


# ── AI Matching engine ──────────────────────────────────────────────────────────

def _mkt_transport_per_kg(dist_km: float) -> float:
    return round(dist_km * _TRANSPORT_RATE_PER_KM / _TRUCK_CAPACITY_KG, 4)


def _mkt_fairness_score(eff_price: float, seller_price: float, dist_km: float,
                         govt_price: Optional[float], all_prices: list) -> float:
    # Market score
    if govt_price and govt_price > 0:
        diff = abs(eff_price - govt_price) / govt_price
        ms = max(0.0, 100.0 - diff * 200.0)
    else:
        ms = None

    # Distance score
    ds = max(0.0, 100.0 - dist_km / 5.0)

    # Seller price score
    if govt_price and govt_price > 0:
        if seller_price <= govt_price:
            ss = 100.0
        else:
            over = (seller_price - govt_price) / govt_price
            ss = max(0.0, 70.0 - over * 200.0)
    else:
        if len(all_prices) < 2:
            ss = 75.0
        else:
            lo, hi = min(all_prices), max(all_prices)
            ss = 100.0 - (seller_price - lo) / max(hi - lo, 0.001) * 50.0

    # Transport score
    t_per_kg = _mkt_transport_per_kg(dist_km)
    ref = govt_price or seller_price or 40.0
    ts = max(0.0, 100.0 - (t_per_kg / ref) * 300.0)

    if ms is not None:
        return round(0.40 * ms + 0.25 * ds + 0.20 * ss + 0.15 * ts, 2)
    return round(0.35 * ds + 0.40 * ss + 0.25 * ts, 2)


async def _mkt_find_best_match(buyer: dict, sellers: list) -> dict:
    """Find best seller(s) for a buyer."""
    matching = [s for s in sellers if s["product"] == buyer["product"] and s["quantity"] > 0]
    if not matching:
        return {"success": False, "match_type": "none",
                "recommendation": "No sellers found for this product currently."}

    govt_data = await _mkt_govt_price(buyer["product"], buyer.get("state", "Tamil Nadu"), buyer.get("district", ""))
    govt_price = govt_data.get("modal_price") if govt_data and not govt_data.get("is_benchmark") else None

    # Geocode buyer
    b_lat, b_lon = await _mkt_geocode_city(buyer["city"], buyer["state"])
    buyer_coords = (b_lat, b_lon)

    all_prices = [s["price"] for s in matching]
    evaluated = []
    for seller in matching:
        s_lat = seller.get("latitude")
        s_lon = seller.get("longitude")
        if not s_lat or not s_lon:
            s_lat, s_lon = await _mkt_geocode_city(seller["city"], seller["state"])
        if s_lat and b_lat:
            route = await _mkt_road_distance((s_lat, s_lon), buyer_coords)
            if route:
                dist_km = route["distance_km"]
                t_per_kg = _mkt_transport_per_kg(dist_km)
                eff_price = round(seller["price"] + t_per_kg, 2)
                fs = _mkt_fairness_score(eff_price, seller["price"], dist_km, govt_price, all_prices)
                evaluated.append({
                    "seller": dict(seller), "distance_km": dist_km,
                    "travel_time": route["travel_time"], "transport_per_kg": t_per_kg,
                    "effective_price": eff_price, "fairness_score": fs,
                    "govt_price": govt_price, "buyer_budget": buyer["budget"]
                })

    if not evaluated:
        # Fallback: no geocoding, use price only
        for s in matching[:3]:
            evaluated.append({
                "seller": dict(s), "distance_km": 0, "travel_time": "N/A",
                "transport_per_kg": 0, "effective_price": s["price"],
                "fairness_score": 75.0, "govt_price": govt_price, "buyer_budget": buyer["budget"]
            })

    evaluated.sort(key=lambda x: -x["fairness_score"])

    # Single seller match
    req_qty = buyer["required_quantity"]
    for ev in evaluated:
        if ev["seller"]["quantity"] >= req_qty:
            s = ev["seller"]
            savings = round(buyer["budget"] - ev["effective_price"], 2)
            rec = f"Best match: {s['name']} from {s['city']} — ₹{ev['effective_price']}/kg (including transport)."
            if savings > 0:
                rec += f" Saves you ₹{savings}/kg vs your budget!"
            return {"success": True, "match_type": "single", "best_match": ev,
                    "govt_price": govt_price, "recommendation": rec}

    # Multi-seller combination
    combo = []
    remaining = req_qty
    for ev in evaluated:
        if remaining <= 0:
            break
        alloc = min(ev["seller"]["quantity"], remaining)
        combo.append({**ev, "allocated_qty": alloc})
        remaining -= alloc

    if remaining <= 0:
        total_qty = sum(c["allocated_qty"] for c in combo)
        weighted_ep = round(sum(c["effective_price"] * c["allocated_qty"] for c in combo) / total_qty, 2)
        avg_fs = round(sum(c["fairness_score"] for c in combo) / len(combo), 2)
        names = ", ".join(c["seller"]["name"] for c in combo)
        rec = f"Combined {len(combo)} sellers to meet your {req_qty} kg requirement. Avg price: ₹{weighted_ep}/kg. Sellers: {names}."
        return {"success": True, "match_type": "multi", "combination": combo,
                "weighted_effective_price": weighted_ep, "avg_fairness_score": avg_fs,
                "govt_price": govt_price, "recommendation": rec}

    return {"success": False, "match_type": "none",
            "recommendation": "Not enough total stock across all sellers right now."}


async def _mkt_find_best_buyers(seller: dict, buyers: list) -> dict:
    """Find best buyer(s) for a seller."""
    matching = [b for b in buyers if b["product"] == seller["product"]]
    if not matching:
        return {"success": False, "recommendation": "No buyers found for this product currently."}

    govt_data = await _mkt_govt_price(seller["product"], seller.get("state", "Tamil Nadu"), seller.get("district", ""))
    govt_price = govt_data.get("modal_price") if govt_data and not govt_data.get("is_benchmark") else None

    s_lat = seller.get("latitude")
    s_lon = seller.get("longitude")
    if not s_lat:
        s_lat, s_lon = await _mkt_geocode_city(seller["city"], seller["state"])

    scored = []
    for buyer in matching:
        b_lat = buyer.get("latitude")
        b_lon = buyer.get("longitude")
        if not b_lat:
            b_lat, b_lon = await _mkt_geocode_city(buyer["city"], buyer["state"])
        dist_km = 0
        if s_lat and b_lat:
            route = await _mkt_road_distance((s_lat, s_lon), (b_lat, b_lon))
            dist_km = route["distance_km"] if route else _haversine_km(s_lat, s_lon, b_lat, b_lon) * 1.3
        t_per_kg = _mkt_transport_per_kg(dist_km)
        eff = round(seller["price"] + t_per_kg, 2)
        budget_ok = buyer["budget"] >= eff
        scored.append({"buyer": dict(buyer), "distance_km": round(dist_km, 1),
                        "transport_per_kg": t_per_kg, "effective_price": eff,
                        "budget_ok": budget_ok, "govt_price": govt_price})

    scored.sort(key=lambda x: (-int(x["budget_ok"]), x["distance_km"]))
    rec = f"Found {len(scored)} interested buyers for your {seller['product']}. Top match: {scored[0]['buyer']['name']} from {scored[0]['buyer']['city']}." if scored else "No buyers found."
    return {"success": bool(scored), "buyers": scored[:5], "govt_price": govt_price, "recommendation": rec}


# ── Background tasks ────────────────────────────────────────────────────────────

async def _mkt_bg_buyer_match(buyer_id: int):
    try:
        conn = _mkt_get_db()
        buyer = conn.execute("SELECT * FROM buyers WHERE id=?", (buyer_id,)).fetchone()
        sellers = conn.execute("SELECT * FROM sellers").fetchall()
        conn.close()
        if not buyer:
            return
        result = await _mkt_find_best_match(dict(buyer), [dict(s) for s in sellers])
        _mkt_save_cached_match("buyer", buyer_id, dict(buyer)["product"], result)
    except Exception as e:
        logger.warning(f"Marketplace bg buyer match error: {e}")


async def _mkt_bg_seller_match(seller_id: int):
    try:
        conn = _mkt_get_db()
        seller = conn.execute("SELECT * FROM sellers WHERE id=?", (seller_id,)).fetchone()
        buyers = conn.execute("SELECT * FROM buyers").fetchall()
        conn.close()
        if not seller:
            return
        result = await _mkt_find_best_buyers(dict(seller), [dict(b) for b in buyers])
        _mkt_save_cached_match("seller", seller_id, dict(seller)["product"], result)
    except Exception as e:
        logger.warning(f"Marketplace bg seller match error: {e}")


# ── Pydantic models ─────────────────────────────────────────────────────────────

class MktSellerIn(BaseModel):
    name: str
    phone: str
    product: str
    quantity: float
    price: float
    city: str
    district: str
    state: str
    village: Optional[str] = None


class MktBuyerIn(BaseModel):
    name: str
    phone: str
    product: str
    required_quantity: float
    budget: float
    city: str
    district: str
    state: str


# ── Initialise marketplace DB on startup ───────────────────────────────────────
# Called once at the bottom of ensure_project_ready
_mkt_init_db()
logger.info("Marketplace DB initialised.")


# ══════════════════════════════════════════════════════════════════════════════
#  MARKETPLACE ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/products")
async def mkt_products():
    """Return list of all tradeable crop products."""
    return sorted(_COMMODITY_MAP.keys())


@app.get("/api/price-hint")
async def mkt_price_hint(product: str = Query(...), state: str = Query(default="Tamil Nadu"), district: str = Query(default="")):
    """Live government modal price + suggested price range for a product."""
    data = await _mkt_govt_price(product, state, district)
    bp = _COMMODITY_BENCHMARK_PRICE_KG.get(product, 30.0)
    modal = data.get("modal_price", bp) if data else bp
    return {
        "product": product, "modal_price": modal,
        "min_price": data.get("min_price", round(bp * 0.9, 2)) if data else round(bp * 0.9, 2),
        "max_price": data.get("max_price", round(bp * 1.1, 2)) if data else round(bp * 1.1, 2),
        "market": data.get("market", "Benchmark") if data else "Benchmark",
        "date": data.get("date", "Today") if data else "Today",
        "is_benchmark": data.get("is_benchmark", True) if data else True,
        "suggested_min": round(modal * 0.9, 2),
        "suggested_max": round(modal * 1.15, 2),
    }


@app.get("/api/reverse-geocode")
async def mkt_reverse_geocode(lat: float = Query(...), lon: float = Query(...), lang: str = Query("en")):
    """Reverse-geocode GPS coordinates to city, district, state.
    When lang='ta', uses OSM Nominatim with accept-language=ta for Tamil place names.
    """
    try:
        if lang == "ta":
            # Nominatim returns Tamil names when accept-language=ta
            async with httpx.AsyncClient(timeout=8.0, headers={
                "User-Agent": "AgriApp/1.0 (agriapp@example.com)",
                "Accept-Language": "ta,ta-IN;q=0.9",
            }) as client:
                r = await client.get(
                    "https://nominatim.openstreetmap.org/reverse",
                    params={"lat": lat, "lon": lon, "format": "json", "zoom": 14,
                            "accept-language": "ta", "addressdetails": 1},
                )
                data = r.json()
                addr = data.get("address", {})
                city = (addr.get("city") or addr.get("town") or addr.get("village")
                        or addr.get("suburb") or addr.get("county") or "")
                district = addr.get("county") or addr.get("state_district") or ""
                state = addr.get("state") or "தமிழ் நாடு"
                neighbourhood = addr.get("suburb") or addr.get("neighbourhood") or addr.get("village") or ""
                display = data.get("display_name", city)
                # Map English state name to Tamil for the dropdown match
                _state_map = {
                    "Tamil Nadu": "Tamil Nadu", "Karnataka": "Karnataka",
                    "Kerala": "Kerala", "Andhra Pradesh": "Andhra Pradesh",
                    "தமிழ்நாடு": "Tamil Nadu", "கர்நாடகா": "Karnataka",
                    "கேரளா": "Kerala",
                }
                state_en = _state_map.get(state, state)  # keep English for STATES_DISTRICTS dropdown
                return {
                    "success": True,
                    "city": city,
                    "district": district,
                    "state": state_en,
                    "neighbourhood": neighbourhood,
                    "label": f"✅ {city}, {district}" if city else display[:60],
                }
        else:
            async with httpx.AsyncClient(timeout=6.0, headers=_HTTP_HEADERS) as client:
                params = {"api_key": _ORS_API_KEY, "point.lat": lat, "point.lon": lon,
                          "size": 1, "boundary.country": "IND"}
                r = await client.get("https://api.openrouteservice.org/geocode/reverse", params=params)
                features = r.json().get("features", [])
                if features:
                    props = features[0].get("properties", {})
                    return {
                        "success": True,
                        "city": props.get("locality", "") or props.get("name", "") or props.get("county", ""),
                        "district": props.get("county", "") or props.get("macrocounty", ""),
                        "state": props.get("region", "") or "Tamil Nadu",
                        "neighbourhood": props.get("neighbourhood", "") or props.get("suburb", ""),
                        "label": props.get("label", ""),
                    }
    except Exception as e:
        logger.debug(f"Reverse geocode error: {e}")
    return {"success": False, "city": "", "district": "", "state": ""}


@app.post("/api/sellers")
async def mkt_register_seller(data: MktSellerIn):
    """Register a new seller and trigger background AI match computation."""
    try:
        lat, lon = await asyncio.wait_for(_mkt_geocode_city(data.city, data.state), timeout=8.0)
    except asyncio.TimeoutError:
        lat, lon = None, None
    conn = _mkt_get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO sellers (name,phone,product,quantity,price,city,district,state,village,latitude,longitude) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (data.name, data.phone, data.product, data.quantity, data.price,
         data.city, data.district, data.state, data.village, lat, lon))
    sid = cur.lastrowid
    conn.commit()
    conn.close()
    _mkt_mark_stale("buyer", data.product)
    asyncio.create_task(_mkt_bg_seller_match(sid))
    return {"success": True, "seller_id": sid,
            "message": f"Seller '{data.name}' registered! AI match computing in background.",
            "geocoded": lat is not None}


@app.get("/api/sellers")
async def mkt_list_sellers():
    """List all registered sellers with their match status."""
    conn = _mkt_get_db()
    rows = conn.execute("SELECT * FROM sellers ORDER BY created_at DESC").fetchall()
    conn.close()
    status_map = _mkt_get_status_map("seller")
    result = []
    for r in rows:
        d = dict(r)
        s = status_map.get(r["id"])
        d["match_status"] = s["status"] if s else "none"
        d["match_cached_at"] = s["calculated_at"] if s else None
        result.append(d)
    return result


@app.get("/api/sellers/{seller_id}/match")
async def mkt_match_seller(seller_id: int):
    """Cache-first AI match for a seller — returns instantly for fresh/stale cache."""
    conn = _mkt_get_db()
    seller = conn.execute("SELECT * FROM sellers WHERE id=?", (seller_id,)).fetchone()
    if not seller:
        conn.close()
        raise HTTPException(status_code=404, detail="Seller not found")
    conn.close()
    cached = _mkt_get_cached_match("seller", seller_id)
    if cached and not cached["is_stale"]:
        result = cached["match_data"]
        result["_cache"] = "fresh"
        return result
    if cached and cached["is_stale"]:
        asyncio.create_task(_mkt_bg_seller_match(seller_id))
        result = cached["match_data"]
        result["_cache"] = "stale"
        return result
    conn = _mkt_get_db()
    buyers = conn.execute("SELECT * FROM buyers").fetchall()
    conn.close()
    result = await _mkt_find_best_buyers(dict(seller), [dict(b) for b in buyers])
    _mkt_save_cached_match("seller", seller_id, dict(seller)["product"], result)
    result["_cache"] = "computed"
    return result


@app.post("/api/buyers")
async def mkt_register_buyer(data: MktBuyerIn):
    """Register a new buyer and trigger background AI match computation."""
    try:
        lat, lon = await asyncio.wait_for(_mkt_geocode_city(data.city, data.state), timeout=8.0)
    except asyncio.TimeoutError:
        lat, lon = None, None
    conn = _mkt_get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO buyers (name,phone,product,required_quantity,budget,city,district,state,latitude,longitude) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (data.name, data.phone, data.product, data.required_quantity, data.budget,
         data.city, data.district, data.state, lat, lon))
    bid = cur.lastrowid
    conn.commit()
    conn.close()
    _mkt_mark_stale("seller", data.product)
    asyncio.create_task(_mkt_bg_buyer_match(bid))
    return {"success": True, "buyer_id": bid,
            "message": f"Buyer '{data.name}' registered! AI match computing in background.",
            "geocoded": lat is not None}


@app.get("/api/buyers")
async def mkt_list_buyers():
    """List all registered buyers with their match status."""
    conn = _mkt_get_db()
    rows = conn.execute("SELECT * FROM buyers ORDER BY created_at DESC").fetchall()
    conn.close()
    status_map = _mkt_get_status_map("buyer")
    result = []
    for r in rows:
        d = dict(r)
        s = status_map.get(r["id"])
        d["match_status"] = s["status"] if s else "none"
        d["match_cached_at"] = s["calculated_at"] if s else None
        result.append(d)
    return result


@app.get("/api/buyers/{buyer_id}/match")
async def mkt_match_buyer(buyer_id: int):
    """Cache-first AI match for a buyer."""
    conn = _mkt_get_db()
    buyer = conn.execute("SELECT * FROM buyers WHERE id=?", (buyer_id,)).fetchone()
    if not buyer:
        conn.close()
        raise HTTPException(status_code=404, detail="Buyer not found")
    conn.close()
    cached = _mkt_get_cached_match("buyer", buyer_id)
    if cached and not cached["is_stale"]:
        result = cached["match_data"]
        result["_cache"] = "fresh"
        return result
    if cached and cached["is_stale"]:
        asyncio.create_task(_mkt_bg_buyer_match(buyer_id))
        result = cached["match_data"]
        result["_cache"] = "stale"
        return result
    conn = _mkt_get_db()
    sellers = conn.execute("SELECT * FROM sellers").fetchall()
    conn.close()
    result = await _mkt_find_best_match(dict(buyer), [dict(s) for s in sellers])
    _mkt_save_cached_match("buyer", buyer_id, dict(buyer)["product"], result)
    result["_cache"] = "computed"
    return result


@app.get("/api/match-history")
async def mkt_match_history():
    """List recent match history."""
    conn = _mkt_get_db()
    rows = conn.execute("SELECT * FROM match_history ORDER BY created_at DESC LIMIT 100").fetchall()
    conn.close()
    return [dict(r) for r in rows]
