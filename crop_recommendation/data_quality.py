from __future__ import annotations

from datetime import datetime
from typing import Iterable, Optional

import pandas as pd


def reject_duplicate_rows(frame: pd.DataFrame, keys: Iterable[str], dataset_name: str) -> pd.DataFrame:
    present_keys = [key for key in keys if key in frame.columns]
    if not present_keys:
        return frame
    duplicates = frame.duplicated(subset=present_keys, keep="first")
    if duplicates.any():
        frame = frame.loc[~duplicates].copy()
    return frame


def reject_missing_required(frame: pd.DataFrame, columns: Iterable[str], dataset_name: str) -> pd.DataFrame:
    required = [column for column in columns if column in frame.columns]
    if not required:
        return frame
    cleaned = frame.dropna(subset=required).copy()
    if cleaned.empty:
        raise RuntimeError(f"{dataset_name} has no usable rows after required-field validation.")
    return cleaned


def reject_extreme_outliers(
    frame: pd.DataFrame,
    numeric_ranges: dict[str, tuple[float, float]],
    dataset_name: str,
) -> pd.DataFrame:
    cleaned = frame.copy()
    for column, (low, high) in numeric_ranges.items():
        if column not in cleaned.columns:
            continue
        values = pd.to_numeric(cleaned[column], errors="coerce")
        cleaned = cleaned[(values >= low) & (values <= high)].copy()
    if cleaned.empty:
        raise RuntimeError(f"{dataset_name} has no usable rows after outlier validation.")
    return cleaned


def stale_dataset_warning(last_updated_values, max_age_days: int = 730) -> Optional[str]:
    parsed = pd.to_datetime(last_updated_values, errors="coerce")
    if parsed.dropna().empty:
        return "Dataset freshness could not be verified."
    newest = parsed.max().to_pydatetime()
    if (datetime.utcnow() - newest.replace(tzinfo=None)).days > max_age_days:
        return f"Dataset appears stale; newest row is {newest.date().isoformat()}."
    return None
