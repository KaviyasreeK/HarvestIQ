from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.sql import func

from .database import Base


class MLTrainingData(Base):
    __tablename__ = "ml_training_data"

    id = Column(Integer, primary_key=True, index=True)
    crop_label = Column(String(255), nullable=False, index=True)
    n_kg_ha = Column(Float, nullable=False)
    p_kg_ha = Column(Float, nullable=False)
    k_kg_ha = Column(Float, nullable=False)
    ph = Column(Float, nullable=False)
    temperature_c = Column(Float, nullable=False)
    humidity_percent = Column(Float, nullable=False)
    rainfall_mm = Column(Float, nullable=False)
    water_needed_mm_per_season = Column(Float, nullable=False)
    water_category = Column(String(50), nullable=False, index=True)


class GeoLookup(Base):
    __tablename__ = "geo_lookup"

    id = Column(Integer, primary_key=True, index=True)
    district = Column(String(255), nullable=False, index=True)
    taluk = Column(String(255), nullable=False, index=True)
    internal_tract = Column(String(255), nullable=False, index=True)
    approx_latitude = Column(Float, nullable=False, index=True)
    approx_longitude = Column(Float, nullable=False, index=True)
    dominant_soil_type = Column(String(255), nullable=False)
    baseline_n_kg_ha = Column(Float, nullable=False)
    baseline_p_kg_ha = Column(Float, nullable=False)
    baseline_k_kg_ha = Column(Float, nullable=False)
    baseline_ph = Column(Float, nullable=False)
    primary_water_source = Column(String(255), nullable=True)
    water_availability_status = Column(String(50), nullable=False, index=True)


class CropRule(Base):
    __tablename__ = "crop_rules"

    id = Column(Integer, primary_key=True, index=True)
    district = Column(String(255), nullable=False, index=True)
    taluk = Column(String(255), nullable=False, index=True)
    internal_tract = Column(String(255), nullable=False, index=True)
    soil_type = Column(String(255), nullable=True)
    crop_name = Column(String(255), nullable=False, index=True)
    sowing_season = Column(String(255), nullable=True)
    duration_category = Column(String(255), nullable=True)
    ph = Column(Float, nullable=True)
    n_value = Column(Float, nullable=True)
    p_value = Column(Float, nullable=True)
    k_value = Column(Float, nullable=True)
    agro_climatic_zone = Column(String(255), nullable=True)
    n_status = Column(String(50), nullable=True)
    p_status = Column(String(50), nullable=True)
    k_status = Column(String(50), nullable=True)

    __table_args__ = (
        Index("ix_crop_rules_district_taluk_tract", "district", "taluk", "internal_tract"),
    )


class PredictionRecord(Base):
    __tablename__ = "prediction_records"

    id = Column(Integer, primary_key=True, index=True)
    location = Column(String(255), nullable=False, index=True)
    month = Column(String(50), nullable=False, index=True)
    soil_type = Column(String(255), nullable=False)
    ph = Column(Float, nullable=False)
    nitrogen = Column(Float, nullable=False)
    phosphorus = Column(Float, nullable=False)
    potassium = Column(Float, nullable=False)
    land_size = Column(Float, nullable=False)
    water_level = Column(String(50), nullable=False)
    temperature = Column(Float, nullable=False)
    humidity = Column(Float, nullable=False)
    rainfall = Column(Float, nullable=False)
    top_crop_1 = Column(String(255), nullable=True, index=True)
    top_crop_1_confidence = Column(Float, nullable=True)
    top_crop_1_revenue = Column(Float, nullable=True)
    top_crop_1_cost = Column(Float, nullable=True)
    top_crop_1_profit = Column(Float, nullable=True)
    top_crop_2 = Column(String(255), nullable=True, index=True)
    top_crop_2_confidence = Column(Float, nullable=True)
    top_crop_2_revenue = Column(Float, nullable=True)
    top_crop_2_cost = Column(Float, nullable=True)
    top_crop_2_profit = Column(Float, nullable=True)
    top_crop_3 = Column(String(255), nullable=True, index=True)
    top_crop_3_confidence = Column(Float, nullable=True)
    top_crop_3_revenue = Column(Float, nullable=True)
    top_crop_3_cost = Column(Float, nullable=True)
    top_crop_3_profit = Column(Float, nullable=True)
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)


class CropYieldBaseline(Base):
    __tablename__ = "crop_yield_baselines"

    id = Column(Integer, primary_key=True, index=True)
    district = Column(String(255), nullable=False, index=True)
    taluk = Column(String(255), nullable=False, index=True)
    internal_tract = Column(String(255), nullable=False, index=True)
    crop_name = Column(String(255), nullable=False, index=True)
    crop_key = Column(String(120), nullable=False, index=True)
    season = Column(String(120), nullable=True)
    month = Column(Integer, nullable=True, index=True)
    year = Column(Integer, nullable=True)
    yield_per_acre_qtl = Column(Float, nullable=False)
    yield_min_qtl = Column(Float, nullable=True)
    yield_max_qtl = Column(Float, nullable=True)
    yield_per_hectare_ton = Column(Float, nullable=True)
    irrigation_type = Column(String(120), nullable=True)
    rainfall_dependency = Column(String(120), nullable=True)
    crop_duration_days = Column(Integer, nullable=True)
    source_level = Column(String(120), nullable=False, index=True)
    confidence_score = Column(Float, nullable=False, default=0.5)
    last_updated = Column(String(50), nullable=True)
    source_url = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_yield_crop_location_month", "crop_key", "district", "taluk", "internal_tract", "month"),
    )


class CropCostBaseline(Base):
    __tablename__ = "crop_cost_baselines"

    id = Column(Integer, primary_key=True, index=True)
    district = Column(String(255), nullable=False, index=True)
    taluk = Column(String(255), nullable=False, index=True)
    internal_tract = Column(String(255), nullable=False, index=True)
    crop_name = Column(String(255), nullable=False, index=True)
    crop_key = Column(String(120), nullable=False, index=True)
    season = Column(String(120), nullable=True)
    month = Column(Integer, nullable=True, index=True)
    year = Column(Integer, nullable=True)
    seed_cost = Column(Float, nullable=True)
    fertilizer_cost = Column(Float, nullable=True)
    pesticide_cost = Column(Float, nullable=True)
    labour_cost = Column(Float, nullable=True)
    irrigation_cost = Column(Float, nullable=True)
    harvest_cost = Column(Float, nullable=True)
    transport_cost = Column(Float, nullable=True)
    other_cost = Column(Float, nullable=True)
    cost_per_acre = Column(Float, nullable=False)
    cost_unit = Column(String(120), nullable=True)
    editable_cost_flag = Column(Boolean, nullable=False, default=True)
    source_level = Column(String(120), nullable=False, index=True)
    confidence_score = Column(Float, nullable=False, default=0.5)
    last_updated = Column(String(50), nullable=True)
    source_url = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_cost_crop_location_month", "crop_key", "district", "taluk", "internal_tract", "month"),
    )


class CropMarketPriceFallback(Base):
    __tablename__ = "crop_market_price_fallbacks"

    id = Column(Integer, primary_key=True, index=True)
    district = Column(String(255), nullable=False, index=True)
    taluk = Column(String(255), nullable=False, index=True)
    internal_tract = Column(String(255), nullable=False, index=True)
    nearest_market = Column(String(255), nullable=True, index=True)
    crop_name = Column(String(255), nullable=False, index=True)
    crop_key = Column(String(120), nullable=False, index=True)
    api_commodity_name = Column(String(255), nullable=True, index=True)
    season = Column(String(120), nullable=True)
    month = Column(Integer, nullable=True, index=True)
    year = Column(Integer, nullable=True)
    min_price_per_quintal = Column(Float, nullable=True)
    max_price_per_quintal = Column(Float, nullable=True)
    modal_price_per_quintal = Column(Float, nullable=False)
    price_per_kg = Column(Float, nullable=True)
    price_unit = Column(String(120), nullable=True)
    fallback_priority = Column(Integer, nullable=False, default=999)
    volatility_level = Column(String(120), nullable=True)
    source_level = Column(String(120), nullable=False, index=True)
    confidence_score = Column(Float, nullable=False, default=0.5)
    last_updated = Column(String(50), nullable=True)
    source_url = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_market_fallback_crop_location", "crop_key", "district", "taluk", "internal_tract"),
    )


class LiveMarketPriceCache(Base):
    __tablename__ = "live_market_price_cache"

    id = Column(Integer, primary_key=True, index=True)
    crop_key = Column(String(120), nullable=False, index=True)
    api_commodity_name = Column(String(255), nullable=True, index=True)
    state = Column(String(120), nullable=False, index=True, default="Tamil Nadu")
    district = Column(String(255), nullable=True, index=True)
    market = Column(String(255), nullable=True, index=True)
    arrival_date = Column(String(50), nullable=True)
    min_price_per_quintal = Column(Float, nullable=True)
    max_price_per_quintal = Column(Float, nullable=True)
    modal_price_per_quintal = Column(Float, nullable=False)
    price_per_kg = Column(Float, nullable=False)
    api_response_json = Column(JSON, nullable=True)
    fetched_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)

    __table_args__ = (
        Index("ix_live_market_crop_district_expires", "crop_key", "district", "expires_at"),
    )


class ProfitCalculationLog(Base):
    __tablename__ = "profit_calculation_logs"

    id = Column(Integer, primary_key=True, index=True)
    recommendation_id = Column(Integer, nullable=True, index=True)
    crop_name = Column(String(255), nullable=False, index=True)
    crop_key = Column(String(120), nullable=False, index=True)
    district = Column(String(255), nullable=False, index=True)
    taluk = Column(String(255), nullable=True, index=True)
    internal_tract = Column(String(255), nullable=True, index=True)
    land_acres = Column(Float, nullable=False)
    baseline_yield_qtl_per_acre = Column(Float, nullable=False)
    adjusted_yield_qtl_per_acre = Column(Float, nullable=False)
    yield_adjustment_factor = Column(Float, nullable=False)
    modal_price_per_quintal = Column(Float, nullable=False)
    price_per_kg = Column(Float, nullable=False)
    price_source = Column(String(120), nullable=False)
    cost_per_acre = Column(Float, nullable=False)
    cost_source = Column(String(120), nullable=False)
    revenue_per_acre = Column(Float, nullable=False)
    profit_per_acre = Column(Float, nullable=False)
    total_revenue = Column(Float, nullable=False)
    total_cost = Column(Float, nullable=False)
    total_profit = Column(Float, nullable=False)
    worst_case_profit = Column(Float, nullable=False)
    best_case_profit = Column(Float, nullable=False)
    profit_status = Column(String(50), nullable=False)
    explanation_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)

    __table_args__ = (
        Index("ix_profit_logs_created_crop", "created_at", "crop_key"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(String(80), nullable=True, index=True)
    event_type = Column(String(120), nullable=False, index=True)
    actor = Column(String(255), nullable=True, index=True)
    path = Column(String(255), nullable=True, index=True)
    status_code = Column(Integer, nullable=True, index=True)
    payload_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), index=True)
    deleted_at = Column(DateTime(timezone=True), nullable=True, index=True)
