"""Memory-efficient CSV and Parquet data loaders optimized for 8 GB RAM laptops."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from src.data_processing.units import normalize_dataframe_to_si

# Standard Pason / LAS null sentinels encountered in Utah FORGE and oilfield logs
PASON_NULL_SENTINELS: tuple[float, ...] = (-999.25, -9999.0, -999.0, -9999.25)

# Mapping from intermediate field-unit names to common Pason / Utah FORGE header variants
PASON_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "timestamp": (
        "Date/Time",
        "Timestamp",
        "DateTime",
        "TIME",
        "date_time",
        "timestamp",
    ),
    "date_part": ("YYYY/MM/DD", "Date", "DATE"),
    "time_part": ("HH:MM:SS", "Time"),
    "hole_depth_ft": (
        "Hole Depth (feet)",
        "Hole Depth (ft)",
        "Hole Depth",
        "DEPT",
        "hole_depth_ft",
    ),
    "bit_depth_ft": (
        "Bit Depth (feet)",
        "Bit Depth (ft)",
        "Bit Depth",
        "DBTM",
        "bit_depth_ft",
    ),
    "rop_fthr": (
        "Rate Of Penetration (ft_per_hr)",
        "Rate of Penetration (ft_per_hr)",
        "Rate Of Penetration (ft/hr)",
        "Rate of Penetration",
        "ROP (ft/hr)",
        "ROP",
        "rop_fthr",
    ),
    "wob_klbf": (
        "Weight on Bit (klbs)",
        "Weight On Bit (klbs)",
        "Weight on Bit",
        "WOB (klbs)",
        "WOB",
        "wob_klbf",
    ),
    "rpm": (
        "Rotary RPM (RPM)",
        "Top Drive RPM (RPM)",
        "Rotary RPM",
        "RPM",
        "rpm",
    ),
    "torque_kftlbf": (
        "Convertible Torque (kft_lb)",
        "Rotary Torque (kft_lb)",
        "Surface Torque (kft_lb)",
        "Surface Torque (kft-lb)",
        "Torque (kft_lb)",
        "Convertible Torque",
        "Torque",
        "torque_kftlbf",
    ),
    "spp_psi": (
        "Standpipe Pressure (psi)",
        "Stand Pipe Pressure (psi)",
        "Standpipe Pressure",
        "SPP (psi)",
        "SPP",
        "spp_psi",
    ),
    "hook_load_klbf": (
        "Hook Load (klbs)",
        "Hookload (klbs)",
        "Hook Load",
        "HKLD",
        "hook_load_klbf",
    ),
    "flow_in_gpm": (
        "Total Pump Output (gal_per_min)",
        "Flow In (gal_per_min)",
        "Flow In (gpm)",
        "Total Pump Output",
        "Pump Flow",
        "flow_in_gpm",
    ),
    "bit_diameter_in": (
        "Hole Diameter (in)",
        "Bit Diameter (in)",
        "Bit Size (inches)",
        "Bit Size (in)",
        "bit_diameter_in",
    ),
}


def inspect_csv_columns(csv_path: str | Path) -> list[str]:
    """Read only the header row of a CSV file (zero row memory cost)."""
    header_df = pd.read_csv(csv_path, nrows=0)
    return list(header_df.columns)


def resolve_pason_column_map(available_columns: Iterable[str]) -> dict[str, str]:
    """Match available CSV headers against known Pason / Utah FORGE aliases.

    Returns a dict `{raw_csv_column: canonical_field_column}`.
    """
    avail_list = list(available_columns)
    lower_lookup = {col.strip().lower(): col for col in avail_list}

    resolved: dict[str, str] = {}
    for field_key, aliases in PASON_FIELD_ALIASES.items():
        for alias in aliases:
            exact_or_ci = lower_lookup.get(alias.strip().lower())
            if exact_or_ci is not None and exact_or_ci not in resolved:
                resolved[exact_or_ci] = field_key
                break
    return resolved


def replace_null_sentinels(
    df: pd.DataFrame,
    sentinels: Iterable[float] = PASON_NULL_SENTINELS,
) -> pd.DataFrame:
    """Replace Pason/LAS null sentinel values (e.g. -999.25) with NaN on numeric columns."""
    out = df.copy()
    num_cols = out.select_dtypes(include=[np.number]).columns
    if len(num_cols) > 0:
        out[num_cols] = out[num_cols].replace(list(sentinels), np.nan)
    return out


def _assemble_timestamp_and_rename(
    chunk: pd.DataFrame,
    col_map: dict[str, str],
) -> pd.DataFrame:
    """Rename raw Pason columns to standardized field names and build `timestamp`."""
    renamed = chunk.rename(columns=col_map).copy()
    if "timestamp" not in renamed.columns and {"date_part", "time_part"}.issubset(renamed.columns):
        combined = (
            renamed["date_part"].astype(str).str.strip()
            + " "
            + renamed["time_part"].astype(str).str.strip()
        )
        renamed["timestamp"] = pd.to_datetime(combined, utc=True, errors="coerce")
        renamed = renamed.drop(columns=["date_part", "time_part"])
    elif "timestamp" in renamed.columns:
        renamed["timestamp"] = pd.to_datetime(renamed["timestamp"], utc=True, errors="coerce")
    return renamed


def load_drillsense_csv(
    csv_path: str | Path,
    normalize_si: bool = True,
    default_bit_diameter_in: float | None = 8.75,
    nrows: int | None = None,
) -> pd.DataFrame:
    """Load only essential DrillSense channels from a Pason CSV file (8 GB RAM safe).

    Instead of loading all ~143 Pason channels into RAM, this function inspects
    the header first and passes `usecols` so Pandas parses only the ~10-12 core
    drilling columns.
    """
    csv_path = Path(csv_path)
    all_cols = inspect_csv_columns(csv_path)
    col_map = resolve_pason_column_map(all_cols)
    if not col_map:
        raise ValueError(
            f"Could not match any known Pason/DrillSense columns in {csv_path.name}. "
            f"Found headers: {all_cols[:15]}"
        )

    raw_df = pd.read_csv(
        csv_path,
        usecols=list(col_map.keys()),
        nrows=nrows,
        low_memory=False,
    )
    field_df = _assemble_timestamp_and_rename(raw_df, col_map)
    field_df = replace_null_sentinels(field_df)

    if normalize_si:
        return normalize_dataframe_to_si(
            field_df,
            default_bit_diameter_in=default_bit_diameter_in,
        )
    return field_df


def convert_csv_to_parquet(
    csv_path: str | Path,
    parquet_path: str | Path,
    chunksize: int = 100_000,
    normalize_si: bool = True,
    default_bit_diameter_in: float | None = 8.75,
) -> Path:
    """Stream a large Pason CSV in memory-bounded chunks into a compressed Parquet file."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    csv_path = Path(csv_path)
    parquet_path = Path(parquet_path)
    parquet_path.parent.mkdir(parents=True, exist_ok=True)

    all_cols = inspect_csv_columns(csv_path)
    col_map = resolve_pason_column_map(all_cols)
    if not col_map:
        raise ValueError(f"No matching Pason/DrillSense columns found in {csv_path.name}.")

    writer: pq.ParquetWriter | None = None
    try:
        reader = pd.read_csv(
            csv_path,
            usecols=list(col_map.keys()),
            chunksize=chunksize,
            low_memory=False,
        )
        for chunk in reader:
            processed = _assemble_timestamp_and_rename(chunk, col_map)
            processed = replace_null_sentinels(processed)
            if normalize_si:
                processed = normalize_dataframe_to_si(
                    processed,
                    default_bit_diameter_in=default_bit_diameter_in,
                )
            table = pa.Table.from_pandas(processed, preserve_index=False)
            if writer is None:
                writer = pq.ParquetWriter(parquet_path, table.schema, compression="snappy")
            writer.write_table(table)
    finally:
        if writer is not None:
            writer.close()

    return parquet_path


def load_drillsense_parquet(
    parquet_path: str | Path,
    columns: list[str] | None = None,
) -> pd.DataFrame:
    """Load a processed DrillSense Parquet dataset with optional column projection."""
    return pd.read_parquet(parquet_path, columns=columns)
