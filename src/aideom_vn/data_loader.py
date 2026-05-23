"""Data loading and validation utilities."""

from __future__ import annotations

from pathlib import Path
import json

import pandas as pd

from .constants import DATA_FILES, REGION_NAME_VI, SECTOR_NAME_VI


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


def _read_csv(name: str, data_dir: Path | None = None) -> pd.DataFrame:
    path = (data_dir or DATA_DIR) / name
    if not path.exists():
        raise FileNotFoundError(f"Missing data file: {path}")
    return pd.read_csv(path)


def load_macro(data_dir: Path | None = None) -> pd.DataFrame:
    """Load macro data for 2020-2025."""

    df = _read_csv(DATA_FILES["macro"], data_dir)
    return df.sort_values("year").reset_index(drop=True)


def load_sectors(data_dir: Path | None = None) -> pd.DataFrame:
    """Load 2024 sector data and attach Vietnamese labels."""

    df = _read_csv(DATA_FILES["sectors"], data_dir)
    df["sector_name_vi"] = df["sector_name_en"].map(SECTOR_NAME_VI).fillna(df["sector_name_en"])
    return df


def load_regions(data_dir: Path | None = None) -> pd.DataFrame:
    """Load 2024 regional data and attach Vietnamese labels."""

    df = _read_csv(DATA_FILES["regions"], data_dir)
    df["region_name_vi"] = df["region_name_en"].map(REGION_NAME_VI).fillna(df["region_name_en"])
    return df


def load_priorities(data_dir: Path | None = None) -> pd.DataFrame:
    """Load student-created policy priority weights and scenario metadata."""

    return _read_csv(DATA_FILES["priorities"], data_dir)


def load_vietnam_geojson(data_dir: Path | None = None) -> dict:
    """Load the Vietnam GeoJSON boundary used by the M2 readiness map."""

    path = (data_dir or DATA_DIR) / DATA_FILES["geojson"]
    if not path.exists():
        raise FileNotFoundError(f"Missing GeoJSON file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_data(data_dir: Path | None = None) -> pd.DataFrame:
    """Return a compact data quality report for all bundled CSV files."""

    checks = []
    for key, name in DATA_FILES.items():
        if not name.endswith(".csv"):
            continue
        path = (data_dir or DATA_DIR) / name
        df = _read_csv(name, data_dir)
        checks.append(
            {
                "dataset": key,
                "file": name,
                "rows": len(df),
                "columns": len(df.columns),
                "missing_values": int(df.isna().sum().sum()),
                "path": str(path),
            }
        )
    geojson_path = (data_dir or DATA_DIR) / DATA_FILES["geojson"]
    if geojson_path.exists():
        geojson = load_vietnam_geojson(data_dir)
        checks.append(
            {
                "dataset": "geojson",
                "file": DATA_FILES["geojson"],
                "rows": len(geojson.get("features", [])),
                "columns": len(geojson.get("features", [{}])[0].get("properties", {})) if geojson.get("features") else 0,
                "missing_values": 0,
                "path": str(geojson_path),
            }
        )
    return pd.DataFrame(checks)
