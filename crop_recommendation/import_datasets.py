from pathlib import Path
import logging
import os
import re

import pandas as pd
from sqlalchemy import inspect

from .crop_aliases import normalize_crop_key
from .data_quality import reject_duplicate_rows, reject_extreme_outliers, reject_missing_required
from .database import dataset_engine, main_engine, source_engine
from .logging_utils import DEBUG_MODE
from .models import (
    CropCostBaseline,
    CropMarketPriceFallback,
    CropRule,
    CropYieldBaseline,
    AuditLog,
    GeoLookup,
    LiveMarketPriceCache,
    MLTrainingData,
    PredictionRecord,
    ProfitCalculationLog,
)
from .crop_rules_service import month_to_int

logger = logging.getLogger(__name__)

BASELINE_METADATA_COLUMNS = {
    "source_level",
    "source_confidence",
    "fallback_level",
    "updated_date",
    "last_updated",
}


PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
CROP_DATA_DIR = DATA_DIR / "CROP_RECOMMENDATION"
PROFIT_DATA_DIR = DATA_DIR / "PROFIT"
ML_DATASET_PATH = CROP_DATA_DIR / "TN_Crop_ML_Training_Dataset.xlsx"
GEO_DATASET_PATH = CROP_DATA_DIR / "TN_Geographic_Lookup_Dataset.xlsx"
RULE_DATASET_PATH = CROP_DATA_DIR / "TN_Hyper_Accurate_Crop_Dataset_Final.xlsx"
YIELD_DATASET_PATH = PROFIT_DATA_DIR / "TN_Crop_Yield_Production_Baseline_FIXED.xlsx"
COST_DATASET_PATH = PROFIT_DATA_DIR / "TN_Crop_Cost_Production_Baseline_FIXED.xlsx"
PRICE_DATASET_PATH = PROFIT_DATA_DIR / "TN_Market_Price_Production_Fallback_FIXED.xlsx"

# ── Large TNAU CSV paths (preferred over Excel when present) ──────────────────
# These live in the backup data folder and contain ~21 000 rows each with
# exact_tract granularity across all TN districts.
_BACKUP_DATA_DIR = PROJECT_ROOT / "backeup 2 with cloud api -1" / "data" / "PROFIT"
YIELD_CSV_PATH = _BACKUP_DATA_DIR / "crop_yield_baselines_load.csv"
COST_CSV_PATH  = _BACKUP_DATA_DIR / "crop_cost_baselines_load.csv"
PRICE_CSV_PATH = _BACKUP_DATA_DIR / "crop_market_price_fallbacks_load.csv"

# Minimum row count that signals the large CSV has already been loaded.
# If the existing table has fewer rows, it will be replaced.
_LARGE_CSV_MIN_ROWS = 15_000


def _use_source_table_for_baselines() -> bool:
    return os.getenv("USE_SOURCE_TABLES_FOR_BASELINES", "").strip().lower() in {"1", "true", "yes"}


def _existing_table_row_count(table_name: str) -> int:
    """Return current row count in the dataset table, or 0 if table missing."""
    try:
        frame = pd.read_sql_table(table_name, dataset_engine)
        return len(frame)
    except Exception:
        return 0


def _load_large_csv_baseline(
    csv_path: Path,
    table_name: str,
    transform_fn,
    chunk_size: int = 5_000,
) -> None:
    """Load a large CSV in chunks into a dataset table (replaces existing data)."""
    logger.info("[%s] Loading large CSV baseline from %s", table_name, csv_path.name)
    first = True
    total = 0
    for chunk in pd.read_csv(csv_path, chunksize=chunk_size, low_memory=False):
        chunk = transform_fn(chunk)
        if_exists = "replace" if first else "append"
        chunk.to_sql(table_name, dataset_engine, if_exists=if_exists, index=False)
        first = False
        total += len(chunk)
    logger.info("[%s] Loaded %d rows from large CSV.", table_name, total)


def _clean_float_series(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def _clean_int_series(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("Int64")


def _clean_bool_series(series: pd.Series) -> pd.Series:
    return series.map(
        lambda v: str(v).strip().lower() in {"true", "1", "yes", "t"}
        if pd.notna(v) else False
    )


def _clean_text(value):
    if pd.isna(value):
        return ""
    return str(value).strip()


def _clean_float(value, default=None):
    if pd.isna(value) or value == "":
        return default
    return float(value)


def _clean_int(value, default=None):
    if pd.isna(value) or value == "":
        return default
    return int(float(value))


def _load_from_source_table(table_name: str):
    if source_engine is None:
        return None
    if not inspect(source_engine).has_table(table_name):
        return None
    frame = pd.read_sql_table(table_name, source_engine)
    if frame.empty:
        return None
    return frame


def _load_existing_dataset_table(table_name: str):
    if not inspect(dataset_engine).has_table(table_name):
        return None
    frame = pd.read_sql_table(table_name, dataset_engine)
    if frame.empty:
        return None
    return frame


def _write_table(frame: pd.DataFrame, table_name: str) -> None:
    validation_rules = {
        MLTrainingData.__tablename__: {
            "keys": ["crop_label", "n_kg_ha", "p_kg_ha", "k_kg_ha", "ph", "temperature_c", "humidity_percent", "rainfall_mm"],
            "required": ["crop_label", "n_kg_ha", "p_kg_ha", "k_kg_ha", "ph", "temperature_c", "humidity_percent", "rainfall_mm"],
            "ranges": {"ph": (0, 14), "temperature_c": (-10, 55), "humidity_percent": (0, 100), "rainfall_mm": (0, 2500), "water_needed_mm_per_season": (0, 3000)},
        },
        GeoLookup.__tablename__: {
            "keys": ["district", "taluk", "internal_tract"],
            "required": ["district", "taluk", "internal_tract", "approx_latitude", "approx_longitude"],
            "ranges": {"approx_latitude": (6, 15), "approx_longitude": (75, 82), "baseline_ph": (0, 14)},
        },
        CropRule.__tablename__: {
            "keys": ["district", "taluk", "internal_tract", "crop_name", "sowing_season"],
            "required": ["district", "taluk", "internal_tract", "crop_name"],
            "ranges": {"ph": (0, 14)},
        },
        CropYieldBaseline.__tablename__: {
            "keys": ["district", "taluk", "internal_tract", "crop_key", "month", "year"],
            "required": ["district", "taluk", "internal_tract", "crop_name", "crop_key", "yield_per_acre_qtl"],
            "ranges": {"yield_per_acre_qtl": (0, 1000), "confidence_score": (0, 1)},
        },
        CropCostBaseline.__tablename__: {
            "keys": ["district", "taluk", "internal_tract", "crop_key", "month", "year"],
            "required": ["district", "taluk", "internal_tract", "crop_name", "crop_key", "cost_per_acre"],
            "ranges": {"cost_per_acre": (0, 1000000), "confidence_score": (0, 1)},
        },
        CropMarketPriceFallback.__tablename__: {
            "keys": ["district", "taluk", "internal_tract", "crop_key", "nearest_market", "month", "year"],
            "required": ["district", "taluk", "internal_tract", "crop_name", "crop_key", "modal_price_per_quintal"],
            "ranges": {"modal_price_per_quintal": (0, 1000000), "confidence_score": (0, 1)},
        },
    }
    rules = validation_rules.get(table_name)
    if rules:
        frame = reject_missing_required(frame, rules["required"], table_name)
        frame = reject_extreme_outliers(frame, rules["ranges"], table_name)
        frame = reject_duplicate_rows(frame, rules["keys"], table_name)
        frame = frame.reset_index(drop=True)
        if "id" in frame.columns:
            frame["id"] = range(1, len(frame) + 1)
    frame.to_sql(table_name, dataset_engine, if_exists="replace", index=False)


def ensure_columns(frame: pd.DataFrame, defaults: dict) -> pd.DataFrame:
    for col, default in defaults.items():
        if col not in frame.columns:
            frame[col] = default
    return frame


def _normalize_header_value(value) -> str:
    if value is None or pd.isna(value):
        return ""
    return re.sub(r"\s+", "_", str(value).strip().lower())


def _audit_and_normalize_headers(frame: pd.DataFrame, dataset_label: str) -> pd.DataFrame:
    original_columns = list(frame.columns)
    normalized_columns = pd.Index([_normalize_header_value(column) for column in original_columns])
    duplicate_columns = normalized_columns[normalized_columns.duplicated()].tolist()
    unnamed_columns = [str(column) for column in original_columns if str(column).strip().lower().startswith("unnamed:")]
    empty_headers = [str(column) for column in original_columns if _normalize_header_value(column) == ""]
    repeated_metadata_columns = [column for column in duplicate_columns if column in BASELINE_METADATA_COLUMNS]

    logger.debug("[%s] Raw columns: %s", dataset_label, original_columns)
    logger.debug("[%s] Duplicate columns: %s", dataset_label, duplicate_columns)
    logger.debug("[%s] Unnamed columns: %s", dataset_label, unnamed_columns)
    logger.debug("[%s] Empty headers: %s", dataset_label, empty_headers)
    logger.debug("[%s] Repeated metadata columns: %s", dataset_label, repeated_metadata_columns)

    frame = frame.copy()
    frame.columns = normalized_columns

    drop_columns = [column for column in frame.columns if column == "" or column.startswith("unnamed:")]
    if drop_columns:
        logger.warning("[%s] Dropping unnamed/empty columns: %s", dataset_label, drop_columns)
        frame = frame.loc[:, ~frame.columns.isin(drop_columns)]

    duplicate_columns = frame.columns[frame.columns.duplicated()].tolist()
    if duplicate_columns:
        logger.warning("[%s] Removing duplicate normalized columns: %s", dataset_label, duplicate_columns)
        frame = frame.loc[:, ~frame.columns.duplicated()]

    return frame


def _coalesce_duplicate_columns(frame: pd.DataFrame, dataset_label: str) -> pd.DataFrame:
    duplicate_columns = frame.columns[frame.columns.duplicated()].tolist()
    if not duplicate_columns:
        return frame

    logger.warning("[%s] Coalescing duplicate mapped columns: %s", dataset_label, duplicate_columns)

    merged_columns = {}
    ordered_columns = []
    for column in frame.columns:
        if column in merged_columns:
            continue
        matching = frame.loc[:, frame.columns == column]
        if matching.shape[1] == 1:
            merged_columns[column] = matching.iloc[:, 0]
        else:
            merged_columns[column] = matching.replace(r"^\s*$", pd.NA, regex=True).bfill(axis=1).iloc[:, 0]
        ordered_columns.append(column)

    return pd.DataFrame({column: merged_columns[column] for column in ordered_columns})


def _validate_no_duplicate_columns(frame: pd.DataFrame, dataset_label: str) -> None:
    duplicate_columns = frame.columns[frame.columns.duplicated()].tolist()
    if duplicate_columns:
        raise RuntimeError(f"{dataset_label} still has duplicate columns after preprocessing: {duplicate_columns}")


def _load_and_prepare_baseline_dataset(dataset_path: Path, dataset_label: str, rename_map: dict[str, str]) -> pd.DataFrame:
    frame = pd.read_excel(dataset_path)
    frame = _audit_and_normalize_headers(frame, dataset_label)
    frame = frame.rename(columns=rename_map)
    frame = _coalesce_duplicate_columns(frame, dataset_label)
    _validate_no_duplicate_columns(frame, dataset_label)
    return frame


def _print_table_summary(table_name: str) -> None:
    if not DEBUG_MODE:
        return
    frame = pd.read_sql_table(table_name, dataset_engine)
    logger.debug("[%s] Row count: %s", table_name, len(frame))
    logger.debug("[%s] Final columns: %s", table_name, frame.columns.tolist())
    if "crop_name" in frame.columns:
        sample = frame.loc[
            frame["crop_name"].fillna("").str.strip().str.lower().isin({"coconut", "groundnut"})
        ].head(10)
        logger.debug("[%s] Coconut/Groundnut sample rows:\n%s", table_name, sample.to_string(index=False) if not sample.empty else "No Coconut or Groundnut rows found.")


def import_ml_training_data() -> None:
    existing_frame = _load_existing_dataset_table(MLTrainingData.__tablename__)
    if existing_frame is not None:
        return
    source_frame = _load_from_source_table(MLTrainingData.__tablename__)
    if source_frame is not None:
        _write_table(source_frame, MLTrainingData.__tablename__)
        return

    frame = pd.read_excel(ML_DATASET_PATH).rename(
        columns={
            "Crop_Label": "crop_label",
            "N_kg_ha": "n_kg_ha",
            "P_kg_ha": "p_kg_ha",
            "K_kg_ha": "k_kg_ha",
            "pH": "ph",
            "Temperature_C": "temperature_c",
            "Humidity_percent": "humidity_percent",
            "Rainfall_mm": "rainfall_mm",
            "Water_Needed_mm_per_season": "water_needed_mm_per_season",
            "Water_Requirement_Category": "water_category",
            "Water_Category": "water_category",
        }
    )
    frame["crop_label"] = frame["crop_label"].map(_clean_text)
    frame["water_category"] = frame["water_category"].map(_clean_text)
    frame = frame.dropna(
        subset=[
            "crop_label",
            "n_kg_ha",
            "p_kg_ha",
            "k_kg_ha",
            "ph",
            "temperature_c",
            "humidity_percent",
            "rainfall_mm",
            "water_needed_mm_per_season",
        ]
    )
    frame = frame.reset_index(drop=True)
    frame.insert(0, "id", range(1, len(frame) + 1))
    _write_table(frame, MLTrainingData.__tablename__)


def import_geo_lookup_data() -> None:
    existing_frame = _load_existing_dataset_table(GeoLookup.__tablename__)
    if existing_frame is not None:
        return
    source_frame = _load_from_source_table(GeoLookup.__tablename__)
    if source_frame is not None:
        _write_table(source_frame, GeoLookup.__tablename__)
        return

    frame = pd.read_excel(GEO_DATASET_PATH).rename(
        columns={
            "District": "district",
            "Taluk": "taluk",
            "Internal Tract": "internal_tract",
            "Approx_Latitude": "approx_latitude",
            "Approx_Longitude": "approx_longitude",
            "Dominant_Soil_Type": "dominant_soil_type",
            "Baseline_N_kg_ha": "baseline_n_kg_ha",
            "Baseline_P_kg_ha": "baseline_p_kg_ha",
            "Baseline_K_kg_ha": "baseline_k_kg_ha",
            "Baseline_pH": "baseline_ph",
            "Primary_Water_Source": "primary_water_source",
            "Water_Availability_Status": "water_availability_status",
        }
    )
    for column in [
        "district",
        "taluk",
        "internal_tract",
        "dominant_soil_type",
        "primary_water_source",
        "water_availability_status",
    ]:
        frame[column] = frame[column].map(_clean_text)
    frame = frame.dropna(
        subset=[
            "district",
            "taluk",
            "internal_tract",
            "approx_latitude",
            "approx_longitude",
            "baseline_n_kg_ha",
            "baseline_p_kg_ha",
            "baseline_k_kg_ha",
            "baseline_ph",
            "water_availability_status",
        ]
    )
    frame = frame.reset_index(drop=True)
    frame.insert(0, "id", range(1, len(frame) + 1))
    _write_table(frame, GeoLookup.__tablename__)


def import_crop_rules() -> None:
    existing_frame = _load_existing_dataset_table(CropRule.__tablename__)
    if existing_frame is not None:
        return
    source_frame = _load_from_source_table(CropRule.__tablename__)
    if source_frame is not None:
        _write_table(source_frame, CropRule.__tablename__)
        return

    frame = pd.read_excel(RULE_DATASET_PATH).rename(
        columns={
            "Agro-Climatic Zone": "agro_climatic_zone",
            "District": "district",
            "Taluk": "taluk",
            "Internal Region / Tract": "internal_tract",
            "Soil Type": "soil_type",
            "Crop Recommended": "crop_name",
            "Sowing Season": "sowing_season",
            "Crop Duration Category": "duration_category",
            "pH Level": "ph",
            "N (Nitrogen) kg/ha": "n_value",
            "P (Phosphorus) kg/ha": "p_value",
            "K (Potassium) kg/ha": "k_value",
            "N Status": "n_status",
            "P Status": "p_status",
            "K Status": "k_status",
        }
    )
    for column in [
        "agro_climatic_zone",
        "district",
        "taluk",
        "internal_tract",
        "soil_type",
        "crop_name",
        "sowing_season",
        "duration_category",
        "n_status",
        "p_status",
        "k_status",
    ]:
        frame[column] = frame[column].map(_clean_text)
    frame = frame.dropna(subset=["district", "taluk", "internal_tract", "crop_name"])
    frame = frame.reset_index(drop=True)
    frame.insert(0, "id", range(1, len(frame) + 1))
    _write_table(frame, CropRule.__tablename__)


def _transform_yield_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare a yield CSV chunk for database insertion."""
    str_cols = ["district", "taluk", "internal_tract", "crop_name", "crop_key",
                "season", "irrigation_type", "rainfall_dependency",
                "source_level", "source_url", "last_updated"]
    for c in str_cols:
        if c in df.columns:
            df[c] = df[c].fillna("").astype(str).str.strip()
    float_cols = ["yield_per_acre_qtl", "yield_min_qtl", "yield_max_qtl",
                  "yield_per_hectare_ton", "confidence_score"]
    for c in float_cols:
        if c in df.columns:
            df[c] = _clean_float_series(df[c])
    for c in ["month", "year", "crop_duration_days"]:
        if c in df.columns:
            df[c] = _clean_int_series(df[c])
    df = df.reset_index(drop=True)
    if "id" not in df.columns:
        df.insert(0, "id", range(1, len(df) + 1))
    keep = [
        "id", "district", "taluk", "internal_tract", "crop_name", "crop_key",
        "season", "month", "year", "yield_per_acre_qtl", "yield_min_qtl",
        "yield_max_qtl", "yield_per_hectare_ton", "irrigation_type",
        "rainfall_dependency", "crop_duration_days", "source_level",
        "confidence_score", "last_updated", "source_url",
    ]
    return df[[c for c in keep if c in df.columns]]


def import_crop_yield_baselines() -> None:
    # ── Prefer large TNAU CSV over Excel (much richer dataset) ───────────────
    if YIELD_CSV_PATH.exists():
        current_rows = _existing_table_row_count(CropYieldBaseline.__tablename__)
        if current_rows < _LARGE_CSV_MIN_ROWS:
            logger.info("[yield] Replacing %d existing rows with large CSV.", current_rows)
            CropYieldBaseline.__table__.create(bind=dataset_engine, checkfirst=True)
            _load_large_csv_baseline(YIELD_CSV_PATH, CropYieldBaseline.__tablename__, _transform_yield_csv)
            return
        else:
            logger.info("[yield] Table already has %d rows – skipping CSV reload.", current_rows)
            return

    existing_frame = _load_existing_dataset_table(CropYieldBaseline.__tablename__)
    if existing_frame is not None:
        return
    if _use_source_table_for_baselines():
        source_frame = _load_from_source_table(CropYieldBaseline.__tablename__)
        if source_frame is not None:
            _write_table(source_frame, CropYieldBaseline.__tablename__)
            return

    frame = _load_and_prepare_baseline_dataset(
        YIELD_DATASET_PATH,
        "crop_yield_baselines",
        {
            "district": "district",
            "taluk": "taluk",
            "internal_tract": "internal_tract",
            "crop_name": "crop_name",
            "crop_key": "crop_key",
            "season": "season",
            "sowing_month": "month",
            "year": "year",
            "baseline_yield_per_acre_qtl": "yield_per_acre_qtl",
            "yield_min_qtl_per_acre": "yield_min_qtl",
            "yield_max_qtl_per_acre": "yield_max_qtl",
            "yield_per_hectare_ton": "yield_per_hectare_ton",
            "irrigation_type": "irrigation_type",
            "rainfall_dependency": "rainfall_dependency",
            "crop_duration_days": "crop_duration_days",
            "source_level": "source_level",
            "yield_confidence_score": "confidence_score",
            "source_confidence": "confidence_score",
            "fallback_level": "source_level",
            "source_type": "data_source_type",
            "updated_date": "updated_date",
            "last_updated": "last_updated",
            "source_url": "source_url",
        },
    )
    optional_columns = [
        "season",
        "month",
        "year",
        "yield_min_qtl",
        "yield_max_qtl",
        "yield_per_hectare_ton",
        "irrigation_type",
        "rainfall_dependency",
        "crop_duration_days",
        "source_level",
        "confidence_score",
        "last_updated",
        "source_url",
    ]
    missing_optional = [c for c in optional_columns if c not in frame.columns]
    frame = ensure_columns(
        frame,
        {
            "season": "",
            "month": None,
            "year": None,
            "yield_min_qtl": None,
            "yield_max_qtl": None,
            "yield_per_hectare_ton": None,
            "irrigation_type": "",
            "rainfall_dependency": "",
            "crop_duration_days": None,
            "source_level": "fallback",
            "confidence_score": 0.75,
            "last_updated": None,
            "source_url": "",
        },
    )
    logger.debug("Loaded columns: %s", frame.columns.tolist())
    if missing_optional:
        logger.debug("Dataset missing optional columns: %s", missing_optional)
    for col in ["district", "taluk", "internal_tract", "crop_name", "season", "irrigation_type", "rainfall_dependency", "source_level", "source_url", "last_updated"]:
        if col not in frame.columns:
            frame[col] = ""
        frame[col] = frame[col].map(_clean_text)
    required_columns = ["district", "taluk", "internal_tract", "crop_name", "yield_per_acre_qtl"]
    missing_required = [c for c in required_columns if c not in frame.columns]
    if missing_required:
        raise RuntimeError(f"Yield baseline dataset missing required columns: {missing_required}")
    frame["crop_key"] = frame["crop_name"].map(normalize_crop_key)
    frame["month"] = frame["month"].map(month_to_int)
    frame["year"] = frame["year"].map(_clean_int)
    frame["crop_duration_days"] = frame["crop_duration_days"].map(_clean_int)
    for col in ["yield_per_acre_qtl", "yield_min_qtl", "yield_max_qtl", "yield_per_hectare_ton", "confidence_score"]:
        frame[col] = frame[col].map(_clean_float)
    frame = frame[[
        "district", "taluk", "internal_tract", "crop_name", "crop_key", "season", "month", "year",
        "yield_per_acre_qtl", "yield_min_qtl", "yield_max_qtl", "yield_per_hectare_ton",
        "irrigation_type", "rainfall_dependency", "crop_duration_days", "source_level",
        "confidence_score", "last_updated", "source_url",
    ]]
    frame = frame.dropna(subset=["district", "taluk", "internal_tract", "crop_name", "crop_key", "yield_per_acre_qtl"])
    frame = frame.reset_index(drop=True)
    frame.insert(0, "id", range(1, len(frame) + 1))
    _write_table(frame, CropYieldBaseline.__tablename__)


def _transform_cost_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare a cost CSV chunk for database insertion."""
    str_cols = ["district", "taluk", "internal_tract", "crop_name", "crop_key",
                "season", "cost_unit", "source_level", "source_url", "last_updated"]
    for c in str_cols:
        if c in df.columns:
            df[c] = df[c].fillna("").astype(str).str.strip()
    float_cols = ["seed_cost", "fertilizer_cost", "pesticide_cost", "labour_cost",
                  "irrigation_cost", "harvest_cost", "transport_cost", "other_cost",
                  "cost_per_acre", "confidence_score"]
    for c in float_cols:
        if c in df.columns:
            df[c] = _clean_float_series(df[c])
    for c in ["month", "year"]:
        if c in df.columns:
            df[c] = _clean_int_series(df[c])
    if "editable_cost_flag" in df.columns:
        df["editable_cost_flag"] = _clean_bool_series(df["editable_cost_flag"])
    df = df.reset_index(drop=True)
    if "id" not in df.columns:
        df.insert(0, "id", range(1, len(df) + 1))
    keep = [
        "id", "district", "taluk", "internal_tract", "crop_name", "crop_key",
        "season", "month", "year", "seed_cost", "fertilizer_cost",
        "pesticide_cost", "labour_cost", "irrigation_cost", "harvest_cost",
        "transport_cost", "other_cost", "cost_per_acre", "cost_unit",
        "editable_cost_flag", "source_level", "confidence_score",
        "last_updated", "source_url",
    ]
    return df[[c for c in keep if c in df.columns]]


def import_crop_cost_baselines() -> None:
    # ── Prefer large TNAU CSV ─────────────────────────────────────────────────
    if COST_CSV_PATH.exists():
        current_rows = _existing_table_row_count(CropCostBaseline.__tablename__)
        if current_rows < _LARGE_CSV_MIN_ROWS:
            logger.info("[cost] Replacing %d existing rows with large CSV.", current_rows)
            CropCostBaseline.__table__.create(bind=dataset_engine, checkfirst=True)
            _load_large_csv_baseline(COST_CSV_PATH, CropCostBaseline.__tablename__, _transform_cost_csv)
            return
        else:
            logger.info("[cost] Table already has %d rows – skipping CSV reload.", current_rows)
            return

    existing_frame = _load_existing_dataset_table(CropCostBaseline.__tablename__)
    if existing_frame is not None:
        return
    if _use_source_table_for_baselines():
        source_frame = _load_from_source_table(CropCostBaseline.__tablename__)
        if source_frame is not None:
            _write_table(source_frame, CropCostBaseline.__tablename__)
            return

    frame = _load_and_prepare_baseline_dataset(
        COST_DATASET_PATH,
        "crop_cost_baselines",
        {
            "district": "district",
            "taluk": "taluk",
            "internal_tract": "internal_tract",
            "crop_name": "crop_name",
            "crop_key": "crop_key",
            "season": "season",
            "sowing_month": "month",
            "year": "year",
            "seed_cost": "seed_cost",
            "fertilizer_cost": "fertilizer_cost",
            "pesticide_cost": "pesticide_cost",
            "labour_cost": "labour_cost",
            "irrigation_cost": "irrigation_cost",
            "harvest_cost": "harvest_cost",
            "machinery_cost": "transport_cost",
            "other_cost": "other_cost",
            "cost_per_acre": "cost_per_acre",
            "cost_unit": "cost_unit",
            "editable_by_user": "editable_cost_flag",
            "source_level": "source_level",
            "cost_confidence_score": "confidence_score",
            "source_confidence": "confidence_score",
            "fallback_level": "source_level",
            "source_type": "data_source_type",
            "updated_date": "updated_date",
            "last_updated": "last_updated",
            "source_url": "source_url",
        },
    )
    optional_columns = [
        "season",
        "month",
        "year",
        "seed_cost",
        "fertilizer_cost",
        "pesticide_cost",
        "labour_cost",
        "irrigation_cost",
        "harvest_cost",
        "transport_cost",
        "other_cost",
        "cost_unit",
        "editable_cost_flag",
        "source_level",
        "confidence_score",
        "last_updated",
        "source_url",
    ]
    missing_optional = [c for c in optional_columns if c not in frame.columns]
    frame = ensure_columns(
        frame,
        {
            "season": "",
            "month": None,
            "year": None,
            "seed_cost": 0.0,
            "fertilizer_cost": 0.0,
            "pesticide_cost": 0.0,
            "labour_cost": 0.0,
            "irrigation_cost": 0.0,
            "harvest_cost": 0.0,
            "transport_cost": 0.0,
            "other_cost": 0.0,
            "cost_unit": "INR_per_acre",
            "editable_cost_flag": True,
            "source_level": "fallback",
            "confidence_score": 0.75,
            "last_updated": None,
            "source_url": "",
        },
    )
    logger.debug("Loaded columns: %s", frame.columns.tolist())
    if missing_optional:
        logger.debug("Dataset missing optional columns: %s", missing_optional)
    for col in ["district", "taluk", "internal_tract", "crop_name", "season", "cost_unit", "source_level", "source_url", "last_updated"]:
        if col not in frame.columns:
            frame[col] = ""
        frame[col] = frame[col].map(_clean_text)
    required_columns = ["district", "taluk", "internal_tract", "crop_name", "cost_per_acre"]
    missing_required = [c for c in required_columns if c not in frame.columns]
    if missing_required:
        raise RuntimeError(f"Cost baseline dataset missing required columns: {missing_required}")
    frame["crop_key"] = frame["crop_name"].map(normalize_crop_key)
    frame["month"] = frame["month"].map(month_to_int)
    frame["year"] = frame["year"].map(_clean_int)
    frame["editable_cost_flag"] = frame["editable_cost_flag"].map(lambda value: str(value).strip().lower() in {"yes", "true", "1"})
    for col in [
        "seed_cost", "fertilizer_cost", "pesticide_cost", "labour_cost", "irrigation_cost",
        "harvest_cost", "transport_cost", "other_cost", "cost_per_acre", "confidence_score",
    ]:
        frame[col] = frame[col].map(_clean_float)
    frame = frame[[
        "district", "taluk", "internal_tract", "crop_name", "crop_key", "season", "month", "year",
        "seed_cost", "fertilizer_cost", "pesticide_cost", "labour_cost", "irrigation_cost",
        "harvest_cost", "transport_cost", "other_cost", "cost_per_acre", "cost_unit",
        "editable_cost_flag", "source_level", "confidence_score", "last_updated", "source_url",
    ]]
    frame = frame.dropna(subset=["district", "taluk", "internal_tract", "crop_name", "crop_key", "cost_per_acre"])
    frame = frame.reset_index(drop=True)
    frame.insert(0, "id", range(1, len(frame) + 1))
    _write_table(frame, CropCostBaseline.__tablename__)


def _transform_price_csv(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare a market price CSV chunk for database insertion."""
    str_cols = ["district", "taluk", "internal_tract", "nearest_market",
                "crop_name", "crop_key", "api_commodity_name", "season",
                "price_unit", "volatility_level", "source_level",
                "source_url", "last_updated"]
    for c in str_cols:
        if c in df.columns:
            df[c] = df[c].fillna("").astype(str).str.strip()
    float_cols = ["min_price_per_quintal", "max_price_per_quintal",
                  "modal_price_per_quintal", "price_per_kg", "confidence_score"]
    for c in float_cols:
        if c in df.columns:
            df[c] = _clean_float_series(df[c])
    for c in ["month", "year", "fallback_priority"]:
        if c in df.columns:
            df[c] = _clean_int_series(df[c])
    df = df.reset_index(drop=True)
    if "id" not in df.columns:
        df.insert(0, "id", range(1, len(df) + 1))
    keep = [
        "id", "district", "taluk", "internal_tract", "nearest_market",
        "crop_name", "crop_key", "api_commodity_name", "season", "month", "year",
        "min_price_per_quintal", "max_price_per_quintal", "modal_price_per_quintal",
        "price_per_kg", "price_unit", "fallback_priority", "volatility_level",
        "source_level", "confidence_score", "last_updated", "source_url",
    ]
    return df[[c for c in keep if c in df.columns]]


def import_crop_market_price_fallbacks() -> None:
    # ── Prefer large TNAU CSV ─────────────────────────────────────────────────
    if PRICE_CSV_PATH.exists():
        current_rows = _existing_table_row_count(CropMarketPriceFallback.__tablename__)
        if current_rows < _LARGE_CSV_MIN_ROWS:
            logger.info("[price] Replacing %d existing rows with large CSV.", current_rows)
            CropMarketPriceFallback.__table__.create(bind=dataset_engine, checkfirst=True)
            _load_large_csv_baseline(PRICE_CSV_PATH, CropMarketPriceFallback.__tablename__, _transform_price_csv)
            return
        else:
            logger.info("[price] Table already has %d rows – skipping CSV reload.", current_rows)
            return

    existing_frame = _load_existing_dataset_table(CropMarketPriceFallback.__tablename__)
    if existing_frame is not None:
        return
    if _use_source_table_for_baselines():
        source_frame = _load_from_source_table(CropMarketPriceFallback.__tablename__)
        if source_frame is not None:
            _write_table(source_frame, CropMarketPriceFallback.__tablename__)
            return

    frame = _load_and_prepare_baseline_dataset(
        PRICE_DATASET_PATH,
        "crop_market_price_fallbacks",
        {
            "district": "district",
            "taluk": "taluk",
            "internal_tract": "internal_tract",
            "market_name": "nearest_market",
            "crop_name": "crop_name",
            "crop_key": "crop_key",
            "api_commodity_name": "api_commodity_name",
            "season": "season",
            "min_price_per_qtl": "min_price_per_quintal",
            "max_price_per_qtl": "max_price_per_quintal",
            "modal_price_per_qtl": "modal_price_per_quintal",
            "price_per_kg": "price_per_kg",
            "price_unit_normalized": "price_unit",
            "fallback_priority": "fallback_priority",
            "volatility_level": "volatility_level",
            "source_level": "source_level",
            "price_confidence_score": "confidence_score",
            "source_confidence": "confidence_score",
            "fallback_level": "source_level",
            "source_type": "data_source_type",
            "updated_date": "updated_date",
            "last_updated": "last_updated",
            "source_url": "source_url",
            "arrival_date": "arrival_date",
            "year": "year",
        },
    )
    optional_columns = [
        "season",
        "month",
        "year",
        "nearest_market",
        "api_commodity_name",
        "min_price_per_quintal",
        "max_price_per_quintal",
        "price_per_kg",
        "price_unit",
        "fallback_priority",
        "volatility_level",
        "source_level",
        "confidence_score",
        "last_updated",
        "source_url",
        "arrival_date",
    ]
    missing_optional = [c for c in optional_columns if c not in frame.columns]
    frame = ensure_columns(
        frame,
        {
            "season": "",
            "month": None,
            "year": None,
            "nearest_market": "",
            "api_commodity_name": "",
            "min_price_per_quintal": 0.0,
            "max_price_per_quintal": 0.0,
            "price_per_kg": 0.0,
            "price_unit": "INR_per_kg",
            "fallback_priority": 999,
            "volatility_level": "medium",
            "source_level": "fallback",
            "confidence_score": 0.75,
            "last_updated": None,
            "source_url": "",
            "arrival_date": None,
        },
    )
    logger.debug("Loaded columns: %s", frame.columns.tolist())
    if missing_optional:
        logger.debug("Dataset missing optional columns: %s", missing_optional)
    for col in [
        "district", "taluk", "internal_tract", "nearest_market", "crop_name", "api_commodity_name",
        "season", "price_unit", "volatility_level", "source_level", "source_url", "last_updated",
    ]:
        if col not in frame.columns:
            frame[col] = ""
        frame[col] = frame[col].map(_clean_text)
    required_columns = ["district", "taluk", "internal_tract", "crop_name", "modal_price_per_quintal"]
    missing_required = [c for c in required_columns if c not in frame.columns]
    if missing_required:
        raise RuntimeError(f"Market price fallback dataset missing required columns: {missing_required}")
    frame["crop_key"] = frame["crop_name"].map(normalize_crop_key)
    frame["month"] = pd.to_datetime(frame["arrival_date"], errors="coerce").dt.month.fillna(0).astype(int).replace({0: None})
    frame["year"] = frame["year"].map(_clean_int)
    for col in [
        "min_price_per_quintal", "max_price_per_quintal", "modal_price_per_quintal",
        "price_per_kg", "confidence_score",
    ]:
        frame[col] = frame[col].map(_clean_float)
    frame["fallback_priority"] = frame["fallback_priority"].map(_clean_int)
    frame = frame[[
        "district", "taluk", "internal_tract", "nearest_market", "crop_name", "crop_key",
        "api_commodity_name", "season", "month", "year", "min_price_per_quintal",
        "max_price_per_quintal", "modal_price_per_quintal", "price_per_kg", "price_unit",
        "fallback_priority", "volatility_level", "source_level", "confidence_score",
        "last_updated", "source_url",
    ]]
    frame = frame.dropna(subset=["district", "taluk", "internal_tract", "crop_name", "crop_key", "modal_price_per_quintal"])
    frame = frame.reset_index(drop=True)
    frame.insert(0, "id", range(1, len(frame) + 1))
    _write_table(frame, CropMarketPriceFallback.__tablename__)


def import_all_datasets() -> None:
    for table in (PredictionRecord.__table__, LiveMarketPriceCache.__table__, ProfitCalculationLog.__table__, AuditLog.__table__):
        table.create(bind=main_engine, checkfirst=True)
    for table in (
        MLTrainingData.__table__,
        GeoLookup.__table__,
        CropRule.__table__,
        CropYieldBaseline.__table__,
        CropCostBaseline.__table__,
        CropMarketPriceFallback.__table__,
    ):
        table.create(bind=dataset_engine, checkfirst=True)

    import_ml_training_data()
    import_geo_lookup_data()
    import_crop_rules()
    import_crop_yield_baselines()
    import_crop_cost_baselines()
    import_crop_market_price_fallbacks()
    _print_table_summary(CropYieldBaseline.__tablename__)
    _print_table_summary(CropCostBaseline.__tablename__)
    _print_table_summary(CropMarketPriceFallback.__tablename__)
