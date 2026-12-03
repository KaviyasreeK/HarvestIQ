import calendar
from math import isfinite
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field, field_validator, model_validator


SOIL_TYPES = {
    "Alluvial Soil",
    "Black Soil",
    "Black Cotton Soil",
    "Coastal Sandy",
    "Deep Red Loam",
    "Laterite Soil",
    "Peaty Forest Soil",
    "Red Calcareous",
    "Red Loam",
    "Red Sandy Loam",
    "Red Soil",
    "Sandy Soil",
    "Clay Soil",
    "Loamy Soil",
    "Silty Soil",
    "Peaty Soil",
    "Saline Soil",
}

SOIL_ALIASES = {
    "loamy": "Loamy Soil",
    "loamy soil": "Loamy Soil",
    "loamy_soil": "Loamy Soil",
    "alluvial": "Alluvial Soil",
    "alluvial soil": "Alluvial Soil",
    "alluvial_soil": "Alluvial Soil",
    "coastal sandy": "Coastal Sandy",
    "coastal_sandy": "Coastal Sandy",
    "deep red loam": "Deep Red Loam",
    "deep_red_loam": "Deep Red Loam",
    "laterite": "Laterite Soil",
    "laterite soil": "Laterite Soil",
    "laterite_soil": "Laterite Soil",
    "peaty forest soil": "Peaty Forest Soil",
    "peaty_forest_soil": "Peaty Forest Soil",
    "red calcareous": "Red Calcareous",
    "red_calcareous": "Red Calcareous",
    "red loam": "Red Loam",
    "red loam soil": "Red Loam",
    "red_loam": "Red Loam",
    "red_loam_soil": "Red Loam",
    "red loamy": "Red Loam",
    "red loamy soil": "Red Loam",
    "red_loamy": "Red Loam",
    "red_loamy_soil": "Red Loam",
    "red sandy loam": "Red Sandy Loam",
    "red_sandy_loam": "Red Sandy Loam",
    "black": "Black Cotton Soil",
    "black soil": "Black Cotton Soil",
    "black_soil": "Black Cotton Soil",
    "black cotton soil": "Black Cotton Soil",
    "black_cotton_soil": "Black Cotton Soil",
    "clay": "Clay Soil",
    "clay soil": "Clay Soil",
    "clay_soil": "Clay Soil",
    "sandy": "Sandy Soil",
    "sandy soil": "Sandy Soil",
    "sandy_soil": "Sandy Soil",
    "saline": "Saline Soil",
    "saline soil": "Saline Soil",
    "saline_soil": "Saline Soil",
    "peaty": "Peaty Soil",
    "peaty soil": "Peaty Soil",
    "peaty_soil": "Peaty Soil",
    "red": "Red Soil",
    "red soil": "Red Soil",
    "red_soil": "Red Soil",
    "silty": "Silty Soil",
    "silty soil": "Silty Soil",
    "silty_soil": "Silty Soil",
}

WATER_SOURCES = {
    "Canal",
    "Borewell",
    "Open Well",
    "River",
    "Tank",
    "Rainfed",
    "Mixed",
}

WATER_SOURCE_ALIASES = {
    "borewell": "Borewell",
    "borewell_well": "Borewell",
    "well": "Borewell",
    "open well": "Open Well",
    "open_well": "Open Well",
    "canal": "Canal",
    "river": "River",
    "tank": "Tank",
    "rainfed": "Rainfed",
    "mixed": "Mixed",
}

WATER_STATUSES = {"Low", "Medium", "High"}

WATER_AVAILABILITY_ALIASES = {
    "high": "High",
    "medium": "Medium",
    "low": "Low",
}


def _normalize_choice(value: Optional[str], aliases: Dict[str, str]) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return text
    normalized = text.lower()
    return aliases.get(normalized, text.title() if normalized.isalpha() else text)

MONTH_MAP = {name.lower(): index for index, name in enumerate(calendar.month_name) if name}
MONTH_ABBR_MAP = {name.lower(): index for index, name in enumerate(calendar.month_abbr) if name}


def _ensure_finite_number(value: Optional[float], field_name: str) -> Optional[float]:
    if value is None:
        return None
    number = float(value)
    if not isfinite(number):
        raise ValueError(f"{field_name} must be a finite number")
    return number


def _parse_month_value(value: Optional[Union[int, str]]) -> Optional[Union[int, str]]:
    if value is None:
        return None
    if isinstance(value, int):
        if 1 <= value <= 12:
            return value
        raise ValueError("month must be between 1 and 12")
    text = str(value).strip()
    if not text:
        raise ValueError("month is required")
    if text.isdigit():
        month = int(text)
        if 1 <= month <= 12:
            return month
        raise ValueError("month must be between 1 and 12")
    key = text.lower()
    if key in MONTH_MAP:
        return MONTH_MAP[key]
    if key in MONTH_ABBR_MAP:
        return MONTH_ABBR_MAP[key]
    raise ValueError("month must be a valid month name or number")


class RecommendationRequest(BaseModel):
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    month: Optional[Union[int, str]] = None

    # Backward-compatible aliases from the current frontend.
    lat: Optional[float] = None
    lon: Optional[float] = None
    district: Optional[str] = None
    acres: Optional[float] = None
    cents: Optional[float] = None
    hectares: Optional[float] = None
    soil_type: Optional[str] = None
    n: Optional[float] = None
    p: Optional[float] = None
    k: Optional[float] = None
    N: Optional[float] = Field(default=None, alias="N")
    P: Optional[float] = Field(default=None, alias="P")
    K: Optional[float] = Field(default=None, alias="K")
    ph: Optional[float] = None
    primary_water_source: Optional[str] = None
    water_availability_status: Optional[str] = None
    user_cost_overrides: Optional[Dict[str, float]] = None

    @field_validator("latitude", "longitude", "lat", "lon", mode="before")
    @classmethod
    def validate_coordinates(cls, value, info):
        number = _ensure_finite_number(value, info.field_name)
        if number is None:
            return None
        if info.field_name in {"latitude", "lat"} and not (-90.0 <= number <= 90.0):
            raise ValueError("latitude must be between -90 and 90")
        if info.field_name in {"longitude", "lon"} and not (-180.0 <= number <= 180.0):
            raise ValueError("longitude must be between -180 and 180")
        return number

    @field_validator("acres", "cents", "hectares", mode="before")
    @classmethod
    def validate_land_inputs(cls, value, info):
        number = _ensure_finite_number(value, info.field_name)
        if number is None:
            return None
        if number <= 0:
            raise ValueError(f"{info.field_name} must be greater than 0")
        return number

    @field_validator("n", "p", "k", "N", "P", "K", mode="before")
    @classmethod
    def validate_npk(cls, value, info):
        number = _ensure_finite_number(value, info.field_name)
        if number is None:
            return None
        if not (0.0 <= number <= 500.0):
            raise ValueError(f"{info.field_name} must be between 0 and 500")
        return number

    @field_validator("ph", mode="before")
    @classmethod
    def validate_ph(cls, value):
        number = _ensure_finite_number(value, "ph")
        if number is None:
            return None
        if not (0.0 <= number <= 14.0):
            raise ValueError("ph must be between 0 and 14")
        return number

    @field_validator("soil_type")
    @classmethod
    def validate_soil_type(cls, value: Optional[str]):
        if value is None:
            return None
        text = _normalize_choice(value, SOIL_ALIASES)
        if text not in SOIL_TYPES:
            raise ValueError("soil_type is invalid")
        return text

    @field_validator("primary_water_source")
    @classmethod
    def validate_water_source(cls, value: Optional[str]):
        if value is None:
            return None
        text = _normalize_choice(value, WATER_SOURCE_ALIASES)
        if text not in WATER_SOURCES:
            raise ValueError("primary_water_source is invalid")
        return text

    @field_validator("water_availability_status")
    @classmethod
    def validate_water_status(cls, value: Optional[str]):
        if value is None:
            return None
        text = _normalize_choice(value, WATER_AVAILABILITY_ALIASES)
        if text not in WATER_STATUSES:
            raise ValueError("water_availability_status is invalid")
        return text

    @field_validator("month", mode="before")
    @classmethod
    def validate_month(cls, value):
        return _parse_month_value(value)

    @field_validator("user_cost_overrides")
    @classmethod
    def validate_user_cost_overrides(cls, value: Optional[Dict[str, float]]):
        if value is None:
            return None
        normalized: Dict[str, float] = {}
        for key, raw in value.items():
            number = _ensure_finite_number(raw, f"user_cost_overrides.{key}")
            if number is None:
                continue
            if number < 0:
                raise ValueError(f"user_cost_overrides.{key} must be non-negative")
            normalized[key] = number
        return normalized

    @model_validator(mode="after")
    def normalize_request(self):
        if self.latitude is None:
            self.latitude = self.lat
        if self.longitude is None:
            self.longitude = self.lon
        if self.n is None and self.N is not None:
            self.n = self.N
        if self.p is None and self.P is not None:
            self.p = self.P
        if self.k is None and self.K is not None:
            self.k = self.K
        if self.acres is None and self.cents is None and self.hectares is None:
            raise ValueError("one of acres, cents, or hectares is required")
        return self


class ProfitResponse(BaseModel):
    crop: str
    crop_key: str
    revenue_per_acre: float
    cost_per_acre: float
    profit_per_acre: float
    total_revenue: float
    total_cost: float
    total_profit: float
    worst_case_profit: float
    best_case_profit: float
    adjusted_yield_qtl_per_acre: float
    baseline_yield_qtl_per_acre: float
    yield_adjustment_factor: float
    modal_price_per_quintal: float
    market_price: float
    fallback_price_per_quintal: float
    price_per_kg: float
    price_source: str
    price_warning: Optional[str] = None
    live_price_success: bool
    live_price_error: Optional[str] = None
    yield_source: str
    cost_source: str
    market_name: Optional[str] = None
    price_date: Optional[str] = None
    price_age_days: Optional[int] = None
    price_freshness_score: Optional[float] = None
    price_stale: Optional[bool] = None
    price_volatility_score: Optional[float] = None
    profit_status: str
    profit_interpretation: Optional[str] = None
    crop_establishment_type: Optional[str] = None
    bearing_stage_assumption: Optional[str] = None
    first_year_profit_applicable: Optional[bool] = None
    explanation: Dict[str, Any]
    warning_messages: List[str]
    price_confidence: float
    yield_confidence: float
    cost_confidence: float
    source_confidence: float
    cost_breakdown: Dict[str, float]
    user_override_used: bool
    overridden_cost_components: Dict[str, Any] = Field(default_factory=dict)
    ignored_cost_override_keys: List[str] = Field(default_factory=list)
    price_uncertainty: Optional[float] = None
    yield_uncertainty: Optional[float] = None
    cost_uncertainty: Optional[float] = None
    financial_risk_level: Optional[str] = None
    raw_total_profit: Optional[float] = None
    raw_profit_per_acre: Optional[float] = None
    risk_adjusted_total_profit: Optional[float] = None
    risk_adjusted_profit_per_acre: Optional[float] = None
    profit_governance_multiplier: Optional[float] = None


class RecommendationItem(BaseModel):
    rank: int
    crop: str
    final_score: float
    confidence: float
    confidence_percent: float
    confidence_band: str
    below_threshold: bool = False
    recommendation_category: str
    agronomic_confidence: float
    expected_profit: float
    water_score: float
    season_score: float
    local_rule_score: float
    ml_probability: float
    soil_match: float
    reasons: List[str]
    reason: str
    warnings: List[str]
    season_status: str
    reason_details: Dict[str, Any]
    candidate_origin: Dict[str, bool]
    profit: ProfitResponse
    recommendation_strength: Optional[str] = None
    risk_level: Optional[str] = None
    profit_risk: Optional[str] = None
    irrigation_dependency: Optional[str] = None
    rainfall_dependency: Optional[str] = None
    expected_water_requirement: Optional[float] = None
    sowing_window: Optional[str] = None
    confidence_explanation: Optional[str] = None
    why_this_crop: Optional[str] = None
    main_risk: Optional[str] = None
    water_advice: Optional[str] = None
    profit_note: Optional[str] = None
    sowing_note: Optional[str] = None
    farmer_explanation: Dict[str, Any] = Field(default_factory=dict)
    tamil_ready_explanation: Dict[str, Any] = Field(default_factory=dict)


class RecommendationResponse(BaseModel):
    detected_location: Dict[str, Any]
    detected_soil: Dict[str, Any]
    detected_water: Dict[str, Any]
    weather: Dict[str, Any]
    context: Dict[str, Any]
    effective_inputs: Dict[str, Any]
    input_quality: Dict[str, Any]
    candidate_sources: Dict[str, Any]
    recommendations: List[RecommendationItem]
    other_crops_checked: List[RecommendationItem] = Field(default_factory=list)
    profit_analysis: List[Dict[str, Any]]
    record_id: Optional[int] = Field(default=None)
    trust_advisory: Optional[str] = None
    model_metadata: Dict[str, Any] = Field(default_factory=dict)


class ProfitRecalculateRequest(BaseModel):
    crop: str
    district: str
    taluk: str
    internal_tract: str
    month: Union[int, str]
    land_acres: float
    effective_rainfall_mm: float
    rainfall_score: float
    temp_score: float
    humidity_score: float
    water_score: float
    season_score: float
    preferred_market: Optional[str] = None
    user_cost_overrides: Optional[Dict[str, float]] = None
    
    # Risk fields for governance
    agronomic_viability: float = 1.0
    rainfall_failure: bool = False
    hard_climate_failures: List[str] = Field(default_factory=list)
    severe_water_stress: bool = False


    @field_validator("month", mode="before")
    @classmethod
    def validate_profit_month(cls, value):
        return _parse_month_value(value)

    @field_validator("land_acres", "effective_rainfall_mm", mode="before")
    @classmethod
    def validate_positive_numbers(cls, value, info):
        number = _ensure_finite_number(value, info.field_name)
        if number is None:
            raise ValueError(f"{info.field_name} is required")
        if number < 0:
            raise ValueError(f"{info.field_name} must be non-negative")
        if info.field_name == "land_acres" and number <= 0:
            raise ValueError("land_acres must be greater than 0")
        return number

    @field_validator("rainfall_score", "temp_score", "humidity_score", "water_score", "season_score", mode="before")
    @classmethod
    def validate_scores(cls, value, info):
        number = _ensure_finite_number(value, info.field_name)
        if number is None:
            raise ValueError(f"{info.field_name} is required")
        if not (0.0 <= number <= 1.5):
            raise ValueError(f"{info.field_name} must be between 0 and 1.5")
        return number

    @field_validator("user_cost_overrides")
    @classmethod
    def validate_profit_cost_overrides(cls, value: Optional[Dict[str, float]]):
        if value is None:
            return None
        normalized: Dict[str, float] = {}
        for key, raw in value.items():
            number = _ensure_finite_number(raw, f"user_cost_overrides.{key}")
            if number is None:
                continue
            if number < 0:
                raise ValueError(f"user_cost_overrides.{key} must be non-negative")
            normalized[key] = number
        return normalized
