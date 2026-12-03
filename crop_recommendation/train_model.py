from pathlib import Path
import hashlib
import json
import os
import pickle
from typing import Dict

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

from .crop_aliases import canonical_crop_name, normalize_crop_key
from .crop_rules_service import canonical_water_category
from .database import dataset_engine


BASE_DIR = Path(__file__).resolve().parent
ARTIFACT_DIR = BASE_DIR / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "crop_model.pkl"
ENCODER_PATH = ARTIFACT_DIR / "label_encoder.pkl"
FEATURE_COLUMNS_PATH = ARTIFACT_DIR / "feature_columns.pkl"
PROFILE_RANGES_PATH = ARTIFACT_DIR / "crop_profile_ranges.pkl"
ARTIFACT_METADATA_PATH = ARTIFACT_DIR / "model_metadata.json"

FEATURE_COLUMNS = [
    "n_kg_ha",
    "p_kg_ha",
    "k_kg_ha",
    "ph",
    "temperature_c",
    "humidity_percent",
    "rainfall_mm",
    "water_needed_mm_per_season",
]


def _load_training_frame() -> pd.DataFrame:
    frame = pd.read_sql_table("ml_training_data", dataset_engine)
    frame["normalized_crop"] = frame["crop_label"].map(normalize_crop_key)
    frame["water_category"] = frame["water_category"].map(canonical_water_category)
    return frame


def train_model() -> None:
    ARTIFACT_DIR.mkdir(exist_ok=True)

    frame = _load_training_frame()
    X = frame[FEATURE_COLUMNS].copy()
    y = frame["normalized_crop"].copy()

    label_encoder = LabelEncoder()
    encoded_y = label_encoder.fit_transform(y)

    model = RandomForestClassifier(
        n_estimators=400,
        min_samples_leaf=2,
        random_state=42,
        class_weight="balanced_subsample",
        n_jobs=-1,
    )
    model.fit(X.values, encoded_y)

    crop_profiles: Dict[str, dict] = {}
    for crop, group in frame.groupby("normalized_crop"):
        crop_profiles[crop] = {
            "display_name": canonical_crop_name(crop),
            "temperature_min": float(group["temperature_c"].quantile(0.10)),
            "temperature_max": float(group["temperature_c"].quantile(0.90)),
            "humidity_min": float(group["humidity_percent"].quantile(0.10)),
            "humidity_max": float(group["humidity_percent"].quantile(0.90)),
            "rainfall_min": float(group["rainfall_mm"].quantile(0.10)),
            "rainfall_max": float(group["rainfall_mm"].quantile(0.90)),
            "ph_min": float(group["ph"].quantile(0.10)),
            "ph_max": float(group["ph"].quantile(0.90)),
            "n_min": float(group["n_kg_ha"].quantile(0.10)),
            "n_max": float(group["n_kg_ha"].quantile(0.90)),
            "p_min": float(group["p_kg_ha"].quantile(0.10)),
            "p_max": float(group["p_kg_ha"].quantile(0.90)),
            "k_min": float(group["k_kg_ha"].quantile(0.10)),
            "k_max": float(group["k_kg_ha"].quantile(0.90)),
            "avg_water_needed": float(group["water_needed_mm_per_season"].mean()),
            "water_category": str(group["water_category"].mode().iloc[0]),
        }

    crop_profiles["__meta__"] = {
        "feature_columns": FEATURE_COLUMNS,
        "global_defaults": {
            "temperature": float(frame["temperature_c"].median()),
            "humidity": float(frame["humidity_percent"].median()),
            "rainfall": float(frame["rainfall_mm"].median()),
        },
        "water_needed_by_category": {
            category: float(values["water_needed_mm_per_season"].median())
            for category, values in frame.groupby("water_category")
        },
    }

    joblib.dump(model, MODEL_PATH)
    joblib.dump(label_encoder, ENCODER_PATH)
    with FEATURE_COLUMNS_PATH.open("wb") as handle:
        pickle.dump(FEATURE_COLUMNS, handle)
    with PROFILE_RANGES_PATH.open("wb") as handle:
        pickle.dump(crop_profiles, handle)
    metadata = {
        "model_version": os.getenv("MODEL_VERSION", "local-training"),
        "feature_columns": FEATURE_COLUMNS,
        "artifacts": artifact_checksums(),
    }
    ARTIFACT_METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")


def ensure_model_artifacts() -> None:
    required = [MODEL_PATH, ENCODER_PATH, FEATURE_COLUMNS_PATH, PROFILE_RANGES_PATH]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        if os.getenv("ALLOW_STARTUP_TRAINING", "false").lower() == "true":
            train_model()
            return
        raise RuntimeError(
            "Model artifacts are missing. Run the admin training pipeline before startup. "
            f"Missing: {missing}"
        )
    metadata = load_artifact_metadata()
    expected = metadata.get("artifacts") or {}
    if expected:
        actual = artifact_checksums()
        mismatches = [name for name, checksum in expected.items() if actual.get(name) != checksum]
        if mismatches and os.getenv("STRICT_ARTIFACT_CHECKSUMS", "false").lower() == "true":
            raise RuntimeError(f"Model artifact checksum validation failed: {mismatches}")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def artifact_checksums() -> Dict[str, str]:
    paths = {
        "model": MODEL_PATH,
        "label_encoder": ENCODER_PATH,
        "feature_columns": FEATURE_COLUMNS_PATH,
        "profiles": PROFILE_RANGES_PATH,
    }
    return {name: _sha256(path) for name, path in paths.items() if path.exists()}


def load_artifact_metadata() -> Dict:
    if ARTIFACT_METADATA_PATH.exists():
        try:
            return json.loads(ARTIFACT_METADATA_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {
        "model_version": os.getenv("MODEL_VERSION", "unversioned-local-artifacts"),
        "feature_columns": FEATURE_COLUMNS,
        "artifacts": artifact_checksums(),
        "metadata_warning": "model_metadata.json is missing; checksums were computed at runtime.",
    }
