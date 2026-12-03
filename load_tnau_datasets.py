"""
load_tnau_datasets.py
─────────────────────
Force-loads the large TNAU CSV baseline files into the PostgreSQL harvest_iq
(source) database, replacing any existing rows in the three baseline tables.

Run from the project root:
    python load_tnau_datasets.py

The script reads .env automatically. It will:
  1. Drop & recreate the three baseline tables (crop_yield_baselines,
     crop_cost_baselines, crop_market_price_fallbacks) so stale data
     from the smaller Excel files is completely replaced.
  2. Load each CSV in chunks for memory efficiency (~21 000 rows each).
  3. Print a progress summary at the end.

It does NOT touch:
  - crop_rules  (loaded by import_crop_rules from the TNAU Excel)
  - ml_training_data / geo_lookup  (untouched)
  - harvestiq_v2 main DB
"""

from __future__ import annotations

import os
import sys
import pathlib

# ── path bootstrap (so we can import crop_recommendation package) ─────────────
ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import pandas as pd
from sqlalchemy import text

# ── import DB engine + models ─────────────────────────────────────────────────
from crop_recommendation.database import source_engine as engine
from crop_recommendation.models import (
    CropCostBaseline,
    CropMarketPriceFallback,
    CropYieldBaseline,
)

# ── file paths ────────────────────────────────────────────────────────────────
DATA_ROOT = ROOT / "backeup 2 with cloud api -1" / "data" / "PROFIT"
YIELD_CSV  = DATA_ROOT / "crop_yield_baselines_load.csv"
COST_CSV   = DATA_ROOT / "crop_cost_baselines_load.csv"
PRICE_CSV  = DATA_ROOT / "crop_market_price_fallbacks_load.csv"

CHUNK_SIZE = 5_000


# ── helpers ───────────────────────────────────────────────────────────────────

def _bool_col(series: pd.Series) -> pd.Series:
    return series.map(
        lambda v: str(v).strip().lower() in {"true", "1", "yes", "t"}
        if pd.notna(v) else False
    )


def _int_col(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype("Int64")


def _float_col(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def _str_col(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def _load_csv_chunked(path: pathlib.Path, table_name: str, transform_fn) -> int:
    """Load a CSV in chunks; returns total rows written."""
    total = 0
    first_chunk = True
    for chunk in pd.read_csv(path, chunksize=CHUNK_SIZE, low_memory=False):
        chunk = transform_fn(chunk)
        if_exists = "replace" if first_chunk else "append"
        chunk.to_sql(table_name, engine, if_exists=if_exists, index=False)
        total += len(chunk)
        first_chunk = False
        print(f"  [{table_name}] written {total:>6} rows …", end="\r")
    print()
    return total


# ── per-table transformers ────────────────────────────────────────────────────

def _transform_yield(df: pd.DataFrame) -> pd.DataFrame:
    str_cols = ["district", "taluk", "internal_tract", "crop_name", "crop_key",
                "season", "irrigation_type", "rainfall_dependency",
                "source_level", "source_url", "last_updated"]
    for c in str_cols:
        if c in df.columns:
            df[c] = _str_col(df[c])
    float_cols = ["yield_per_acre_qtl", "yield_min_qtl", "yield_max_qtl",
                  "yield_per_hectare_ton", "confidence_score"]
    for c in float_cols:
        if c in df.columns:
            df[c] = _float_col(df[c])
    int_cols = ["month", "year", "crop_duration_days"]
    for c in int_cols:
        if c in df.columns:
            df[c] = _int_col(df[c])
    # ensure id column
    df = df.reset_index(drop=True)
    if "id" not in df.columns:
        df.insert(0, "id", range(1, len(df) + 1))
    # keep only known model columns
    keep = [
        "id", "district", "taluk", "internal_tract", "crop_name", "crop_key",
        "season", "month", "year", "yield_per_acre_qtl", "yield_min_qtl",
        "yield_max_qtl", "yield_per_hectare_ton", "irrigation_type",
        "rainfall_dependency", "crop_duration_days", "source_level",
        "confidence_score", "last_updated", "source_url",
    ]
    return df[[c for c in keep if c in df.columns]]


def _transform_cost(df: pd.DataFrame) -> pd.DataFrame:
    str_cols = ["district", "taluk", "internal_tract", "crop_name", "crop_key",
                "season", "cost_unit", "source_level", "source_url", "last_updated"]
    for c in str_cols:
        if c in df.columns:
            df[c] = _str_col(df[c])
    float_cols = ["seed_cost", "fertilizer_cost", "pesticide_cost", "labour_cost",
                  "irrigation_cost", "harvest_cost", "transport_cost", "other_cost",
                  "cost_per_acre", "confidence_score"]
    for c in float_cols:
        if c in df.columns:
            df[c] = _float_col(df[c])
    int_cols = ["month", "year"]
    for c in int_cols:
        if c in df.columns:
            df[c] = _int_col(df[c])
    if "editable_cost_flag" in df.columns:
        df["editable_cost_flag"] = _bool_col(df["editable_cost_flag"])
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


def _transform_price(df: pd.DataFrame) -> pd.DataFrame:
    str_cols = ["district", "taluk", "internal_tract", "nearest_market",
                "crop_name", "crop_key", "api_commodity_name", "season",
                "price_unit", "volatility_level", "source_level",
                "source_url", "last_updated"]
    for c in str_cols:
        if c in df.columns:
            df[c] = _str_col(df[c])
    float_cols = ["min_price_per_quintal", "max_price_per_quintal",
                  "modal_price_per_quintal", "price_per_kg", "confidence_score"]
    for c in float_cols:
        if c in df.columns:
            df[c] = _float_col(df[c])
    int_cols = ["month", "year", "fallback_priority"]
    for c in int_cols:
        if c in df.columns:
            df[c] = _int_col(df[c])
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


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("=" * 60)
    print("HarvestIQ – TNAU CSV Dataset Loader")
    print("=" * 60)

    for csv_path, label in [
        (YIELD_CSV,  "crop_yield_baselines"),
        (COST_CSV,   "crop_cost_baselines"),
        (PRICE_CSV,  "crop_market_price_fallbacks"),
    ]:
        if not csv_path.exists():
            print(f"  [SKIP] {label}: file not found at {csv_path}")
            continue

    # Ensure the tables exist (create if missing, no-op if present)
    for model in (CropYieldBaseline, CropCostBaseline, CropMarketPriceFallback):
        model.__table__.create(bind=engine, checkfirst=True)

    # ── yield ──────────────────────────────────────────────────────────────
    if YIELD_CSV.exists():
        print(f"\nLoading yield baselines from:\n  {YIELD_CSV}")
        n = _load_csv_chunked(YIELD_CSV, CropYieldBaseline.__tablename__, _transform_yield)
        print(f"  ✓ {n} rows loaded into '{CropYieldBaseline.__tablename__}'")
    else:
        print(f"  [SKIP] YIELD CSV not found: {YIELD_CSV}")

    # ── cost ───────────────────────────────────────────────────────────────
    if COST_CSV.exists():
        print(f"\nLoading cost baselines from:\n  {COST_CSV}")
        n = _load_csv_chunked(COST_CSV, CropCostBaseline.__tablename__, _transform_cost)
        print(f"  ✓ {n} rows loaded into '{CropCostBaseline.__tablename__}'")
    else:
        print(f"  [SKIP] COST CSV not found: {COST_CSV}")

    # ── market price ───────────────────────────────────────────────────────
    if PRICE_CSV.exists():
        print(f"\nLoading market price fallbacks from:\n  {PRICE_CSV}")
        n = _load_csv_chunked(PRICE_CSV, CropMarketPriceFallback.__tablename__, _transform_price)
        print(f"  ✓ {n} rows loaded into '{CropMarketPriceFallback.__tablename__}'")
    else:
        print(f"  [SKIP] PRICE CSV not found: {PRICE_CSV}")

    # ── verify row counts ──────────────────────────────────────────────────
    print("\n─── Verification ──────────────────────────────────────")
    with engine.connect() as conn:
        for tbl in (
            CropYieldBaseline.__tablename__,
            CropCostBaseline.__tablename__,
            CropMarketPriceFallback.__tablename__,
        ):
            try:
                result = conn.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar()
                exact = conn.execute(
                    text(f"SELECT COUNT(*) FROM {tbl} WHERE source_level='exact_tract'")
                ).scalar()
                print(f"  {tbl:<40}  total={result:>7}  exact_tract={exact:>7}")
            except Exception as exc:
                print(f"  {tbl}: ERROR – {exc}")

    print("\n✓ Done. Restart the backend server to apply the new data.\n")


if __name__ == "__main__":
    main()
