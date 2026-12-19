"""Memory-efficient CSV and Parquet data loaders optimized for 8 GB RAM laptops."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from src.data_processing.units import normalize_dataframe_to_si

# Standard Pason / LAS null sentinels encountered in Utah FORGE and oilfield logs
PASON_NULL_SENTINELS: tuple[float, ...] = (-999.25, -9999.0, -999.0, -9999.25)

# Mapping from intermediate field-unit names to common Pason, Metric/SI, AZ, and RU aliases.
# Explicit unit-tagged Metric/SI entries appear BEFORE generic unitless US Imperial aliases
# so metric/Caspian CSV files are never mistakenly treated as imperial units.
PASON_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "timestamp": (
        "Date/Time",
        "Timestamp",
        "DateTime",
        "TIME",
        "date_time",
        "timestamp",
        "datetime",
        "time_utc",
        "Tarix/Saat",
        "Tarix və Saat",
        "Vaxt",
        "Дата/Время",
        "Время",
    ),
    "date_part": ("YYYY/MM/DD", "Date", "DATE", "Tarix", "Дата"),
    "time_part": ("HH:MM:SS", "Time", "Saat", "Время суток"),
    # --- Hole depth ---
    "hole_depth_m": (
        "Hole Depth (m)",
        "Total Depth (m)",
        "Measured Depth (m)",
        "MD (m)",
        "Depth (m)",
        "Quyu dərinliyi (m)",
        "Dərinlik (m)",
        "Глубина скважины (м)",
        "Глубина (м)",
        "hole_depth_m",
    ),
    "hole_depth_ft": (
        "Hole Depth (feet)",
        "Hole Depth (ft)",
        "Hole Depth",
        "DEPT",
        "hole_depth_ft",
    ),
    # --- Bit depth ---
    "bit_depth_m": (
        "Bit Depth (m)",
        "Balta dərinliyi (m)",
        "Глубина долота (м)",
        "bit_depth_m",
    ),
    "bit_depth_ft": (
        "Bit Depth (feet)",
        "Bit Depth (ft)",
        "Bit Depth",
        "DBTM",
        "bit_depth_ft",
    ),
    # --- Rate of Penetration ---
    "rop_m_h": (
        "Rate Of Penetration (m/hr)",
        "Rate of Penetration (m/hr)",
        "Rate Of Penetration (m/h)",
        "ROP (m/hr)",
        "ROP (m/h)",
        "ROP (m/saat)",
        "Qazma sürəti (m/saat)",
        "Qazma sürəti (m/h)",
        "Механическая скорость (м/ч)",
        "Скорость проходки (м/ч)",
        "rop_m_h",
    ),
    "rop_m_s": ("ROP (m/s)", "rop_m_s"),
    "rop_fthr": (
        "Rate Of Penetration (ft_per_hr)",
        "Rate of Penetration (ft_per_hr)",
        "Rate Of Penetration (ft/hr)",
        "Rate of Penetration",
        "ROP (ft/hr)",
        "ROP",
        "rop_fthr",
    ),
    # --- Weight on Bit ---
    "wob_kn": (
        "Weight on Bit (kN)",
        "Weight On Bit (kN)",
        "WOB (kN)",
        "Baltaya yük (kN)",
        "Нагрузка на долото (кН)",
        "wob_kn",
    ),
    "wob_t": (
        "Weight on Bit (t)",
        "Weight On Bit (t)",
        "WOB (t)",
        "WOB (ton)",
        "WOB (tonne)",
        "Baltaya yük (t)",
        "Baltaya yük (ton)",
        "Нагрузка на долото (т)",
        "wob_t",
    ),
    "wob_n": ("Weight on Bit (N)", "WOB (N)", "wob_n"),
    "wob_klbf": (
        "Weight on Bit (klbs)",
        "Weight On Bit (klbs)",
        "Weight on Bit",
        "WOB (klbs)",
        "WOB",
        "wob_klbf",
    ),
    # --- Rotary speed ---
    "rpm": (
        "Rotary RPM (RPM)",
        "Top Drive RPM (RPM)",
        "Rotary RPM",
        "RPM",
        "rpm",
        "rpm_rev_min",
        "Fırlanma sürəti (RPM)",
        "Fırlanma (RPM)",
        "Rotor (RPM)",
        "Обороты ротора (об/мин)",
        "Частота вращения (об/мин)",
    ),
    # --- Torque ---
    "torque_knm": (
        "Convertible Torque (kN·m)",
        "Surface Torque (kN·m)",
        "Rotary Torque (kN·m)",
        "Torque (kN·m)",
        "Torque (kN-m)",
        "Torque (kNm)",
        "Torque (kN_m)",
        "Burucu moment (kN·m)",
        "Burucu moment (kNm)",
        "Moment (kN·m)",
        "Крутящий момент (кН·м)",
        "Момент (кН·м)",
        "torque_knm",
    ),
    "torque_nm": ("Torque (N·m)", "Torque (Nm)", "torque_nm"),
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
    # --- Standpipe pressure ---
    "spp_mpa": (
        "Standpipe Pressure (MPa)",
        "SPP (MPa)",
        "Pump Pressure (MPa)",
        "Nasos təzyiqi (MPa)",
        "Təzyiq (MPa)",
        "Давление на стояке (МПа)",
        "Давление (МПа)",
        "spp_mpa",
    ),
    "spp_bar": (
        "Standpipe Pressure (bar)",
        "SPP (bar)",
        "Pump Pressure (bar)",
        "Nasos təzyiqi (bar)",
        "Давление (бар)",
        "spp_bar",
    ),
    "spp_atm": (
        "Standpipe Pressure (atm)",
        "SPP (atm)",
        "Nasos təzyiqi (atm)",
        "Давление (атм)",
        "spp_atm",
    ),
    "spp_pa": ("SPP (Pa)", "spp_pa"),
    "spp_psi": (
        "Standpipe Pressure (psi)",
        "Stand Pipe Pressure (psi)",
        "Standpipe Pressure",
        "SPP (psi)",
        "SPP",
        "spp_psi",
    ),
    # --- Hook load ---
    "hook_load_kn": (
        "Hook Load (kN)",
        "Hookload (kN)",
        "Qarmaq yükü (kN)",
        "Вес на крюке (кН)",
        "hook_load_kn",
    ),
    "hook_load_t": (
        "Hook Load (t)",
        "Hookload (t)",
        "Qarmaq yükü (t)",
        "Вес на крюке (т)",
        "hook_load_t",
    ),
    "hook_load_n": ("Hook Load (N)", "hook_load_n"),
    "hook_load_klbf": (
        "Hook Load (klbs)",
        "Hookload (klbs)",
        "Hook Load",
        "HKLD",
        "hook_load_klbf",
    ),
    # --- Flow in ---
    "flow_in_lpm": (
        "Total Pump Output (L/min)",
        "Flow In (L/min)",
        "Flow In (lpm)",
        "Nasos sərfi (L/dəq)",
        "Расход (л/мин)",
        "flow_in_lpm",
    ),
    "flow_in_ls": (
        "Total Pump Output (L/s)",
        "Flow In (L/s)",
        "Nasos sərfi (L/s)",
        "Расход (л/с)",
        "flow_in_ls",
    ),
    "flow_in_m3_s": ("Flow In (m3/s)", "flow_in_m3_s"),
    "flow_in_gpm": (
        "Total Pump Output (gal_per_min)",
        "Flow In (gal_per_min)",
        "Flow In (gpm)",
        "Total Pump Output",
        "Pump Flow",
        "flow_in_gpm",
    ),
    # --- Bit diameter ---
    "bit_diameter_mm": (
        "Hole Diameter (mm)",
        "Bit Diameter (mm)",
        "Bit Size (mm)",
        "Balta diametri (mm)",
        "Диаметр долота (мм)",
        "bit_diameter_mm",
    ),
    "bit_diameter_m": ("Bit Diameter (m)", "bit_diameter_m"),
    "bit_diameter_in": (
        "Hole Diameter (in)",
        "Bit Diameter (in)",
        "Bit Size (inches)",
        "Bit Size (in)",
        "bit_diameter_in",
    ),
}

# Physical channel families prevent matching two unit variants onto the same SI column.
_CHANNEL_FAMILY: dict[str, str] = {
    "hole_depth_m": "hole_depth",
    "hole_depth_ft": "hole_depth",
    "bit_depth_m": "bit_depth",
    "bit_depth_ft": "bit_depth",
    "rop_m_h": "rop",
    "rop_m_s": "rop",
    "rop_fthr": "rop",
    "wob_kn": "wob",
    "wob_t": "wob",
    "wob_n": "wob",
    "wob_klbf": "wob",
    "rpm": "rpm",
    "torque_knm": "torque",
    "torque_nm": "torque",
    "torque_kftlbf": "torque",
    "spp_mpa": "spp",
    "spp_bar": "spp",
    "spp_atm": "spp",
    "spp_pa": "spp",
    "spp_psi": "spp",
    "hook_load_kn": "hook_load",
    "hook_load_t": "hook_load",
    "hook_load_n": "hook_load",
    "hook_load_klbf": "hook_load",
    "flow_in_lpm": "flow_in",
    "flow_in_ls": "flow_in",
    "flow_in_m3_s": "flow_in",
    "flow_in_gpm": "flow_in",
    "bit_diameter_mm": "bit_diameter",
    "bit_diameter_m": "bit_diameter",
    "bit_diameter_in": "bit_diameter",
}


def _clean_header(name: str) -> str:
    """Strip UTF-8 BOM and normalize whitespace for robust header matching."""
    return re.sub(r"\s+", " ", str(name).lstrip("\ufeff").strip()).lower()


def _source_display_name(csv_source: str | Path | io.BytesIO) -> str:
    if isinstance(csv_source, (str, Path)):
        return Path(csv_source).name
    return getattr(csv_source, "name", "uploaded.csv")


def _detect_csv_read_kwargs(csv_source: str | Path | io.BytesIO) -> dict[str, str]:
    """Detect delimiter (',', ';', '\\t'), decimal separator, and UTF-8 BOM encoding."""
    sample = ""
    if isinstance(csv_source, (str, Path)):
        with open(csv_source, "r", encoding="utf-8-sig", errors="replace") as fh:
            sample = fh.read(4096)
    elif hasattr(csv_source, "read") and hasattr(csv_source, "seek"):
        pos = csv_source.tell()
        raw = csv_source.read(4096)
        csv_source.seek(pos)
        if isinstance(raw, bytes):
            sample = raw.decode("utf-8-sig", errors="replace")
        else:
            sample = str(raw).lstrip("\ufeff")

    lines = [ln for ln in sample.splitlines() if ln.strip()]
    header = lines[0] if lines else ""

    sep = ","
    best_count = header.count(",")
    for candidate in (";", "\t"):
        cnt = header.count(candidate)
        if cnt > best_count:
            best_count = cnt
            sep = candidate

    kwargs: dict[str, str] = {"sep": sep, "encoding": "utf-8-sig"}
    if sep == ";" and len(lines) > 1:
        data_sample = "\n".join(lines[1:6])
        comma_decimals = len(re.findall(r"\d+,\d+", data_sample))
        dot_decimals = len(re.findall(r"\d+\.\d+", data_sample))
        if comma_decimals > dot_decimals:
            kwargs["decimal"] = ","
    return kwargs


def _rewind_if_buffer(csv_source: str | Path | io.BytesIO) -> str | Path | io.BytesIO:
    if hasattr(csv_source, "seek") and not isinstance(csv_source, (str, Path)):
        csv_source.seek(0)
    return csv_source


def inspect_csv_columns(
    csv_path: str | Path | io.BytesIO,
    read_kwargs: dict[str, str] | None = None,
) -> list[str]:
    """Read only the header row of a CSV file (zero row memory cost)."""
    kwargs = read_kwargs if read_kwargs is not None else _detect_csv_read_kwargs(csv_path)
    src = _rewind_if_buffer(csv_path)
    header_df = pd.read_csv(src, nrows=0, **kwargs)
    return list(header_df.columns)


def resolve_pason_column_map(available_columns: Iterable[str]) -> dict[str, str]:
    """Match available CSV headers against known Pason, Metric/SI, AZ, and RU aliases.

    Returns a dict `{raw_csv_column: canonical_field_column}`.
    """
    avail_list = list(available_columns)
    lower_lookup = {_clean_header(col): col for col in avail_list}

    resolved: dict[str, str] = {}
    matched_families: set[str] = set()
    for field_key, aliases in PASON_FIELD_ALIASES.items():
        family = _CHANNEL_FAMILY.get(field_key)
        if family and family in matched_families:
            continue
        for alias in aliases:
            exact_or_ci = lower_lookup.get(_clean_header(alias))
            if exact_or_ci is not None and exact_or_ci not in resolved:
                resolved[exact_or_ci] = field_key
                if family:
                    matched_families.add(family)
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
    csv_path: str | Path | io.BytesIO,
    normalize_si: bool = True,
    default_bit_diameter_in: float | None = 8.75,
    nrows: int | None = None,
) -> pd.DataFrame:
    """Load only essential DrillSense channels from a Pason/Metric CSV (8 GB RAM safe).

    Instead of loading all ~143 Pason channels into RAM, this function inspects
    the header first and passes `usecols` so Pandas parses only the ~10-12 core
    drilling columns. Supports comma/semicolon/tab delimiters, UTF-8 BOM, and
    European comma decimals.
    """
    read_kwargs = _detect_csv_read_kwargs(csv_path)
    all_cols = inspect_csv_columns(csv_path, read_kwargs=read_kwargs)
    col_map = resolve_pason_column_map(all_cols)
    if not col_map:
        raise ValueError(
            f"Could not match any known Pason/DrillSense columns in {_source_display_name(csv_path)}. "
            f"Found headers: {all_cols[:15]}"
        )

    src = _rewind_if_buffer(csv_path)
    raw_df = pd.read_csv(
        src,
        usecols=list(col_map.keys()),
        nrows=nrows,
        low_memory=False,
        **read_kwargs,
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
    """Stream a large Pason/Metric CSV in memory-bounded chunks into a compressed Parquet file."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    csv_path = Path(csv_path)
    parquet_path = Path(parquet_path)
    parquet_path.parent.mkdir(parents=True, exist_ok=True)

    read_kwargs = _detect_csv_read_kwargs(csv_path)
    all_cols = inspect_csv_columns(csv_path, read_kwargs=read_kwargs)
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
            **read_kwargs,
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
