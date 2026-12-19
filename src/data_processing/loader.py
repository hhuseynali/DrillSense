"""Memory-efficient CSV and Parquet data loaders optimized for 8 GB RAM laptops."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from src.data_processing.units import DEFAULT_FIELD_UNIT_SPECS, normalize_dataframe_to_si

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
        "DEPT (m)",
        "MD (m)",
        "TVD (m)",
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
        "DEPT (ft)",
        "MD (ft)",
        "Hole Depth",
        "DEPT",
        "hole_depth_ft",
    ),
    # --- Bit depth ---
    "bit_depth_m": (
        "Bit Depth (m)",
        "DBTM (m)",
        "BD (m)",
        "Balta dərinliyi (m)",
        "Глубина долота (м)",
        "bit_depth_m",
    ),
    "bit_depth_ft": (
        "Bit Depth (feet)",
        "Bit Depth (ft)",
        "DBTM (ft)",
        "Bit Depth",
        "DBTM",
        "bit_depth_ft",
    ),
    # --- Rate of Penetration ---
    "rop_m_h": (
        "Rate Of Penetration (m/hr)",
        "Rate of Penetration (m/hr)",
        "Rate Of Penetration (m/h)",
        "ROPA (m/h)",
        "ROPA (m/hr)",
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
        "ROPA (ft/hr)",
        "ROPA (ft/h)",
        "Rate of Penetration",
        "ROP (ft/hr)",
        "ROPA",
        "ROP",
        "rop_fthr",
    ),
    # --- Weight on Bit ---
    "wob_kn": (
        "Weight on Bit (kN)",
        "Weight On Bit (kN)",
        "WOBA (kN)",
        "WOB (kN)",
        "WOB (kn)",
        "Baltaya yük (kN)",
        "Нагрузка на долото (кН)",
        "wob_kn",
    ),
    "wob_t": (
        "Weight on Bit (t)",
        "Weight On Bit (t)",
        "WOBA (t)",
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
        "WOBA (klbs)",
        "WOBA (klbf)",
        "Weight on Bit",
        "WOB (klbs)",
        "WOBA",
        "WOB",
        "wob_klbf",
    ),
    # --- Rotary speed ---
    "rpm": (
        "Rotary RPM (RPM)",
        "Top Drive RPM (RPM)",
        "RPMA (RPM)",
        "RPMA (rpm)",
        "RPM (rev/min)",
        "RPM (RPM)",
        "Rotary RPM",
        "RPMA",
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
        "TORQ (kN·m)",
        "TORQ (kNm)",
        "TORQ (kN-m)",
        "TQA (kNm)",
        "TQA (kN·m)",
        "TRQ (kNm)",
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
        "TORQ (kft_lb)",
        "TORQ (kft-lb)",
        "TQA (kft-lb)",
        "Torque (kft_lb)",
        "Convertible Torque",
        "TORQ",
        "TQA",
        "Torque",
        "torque_kftlbf",
    ),
    # --- Standpipe pressure ---
    "spp_mpa": (
        "Standpipe Pressure (MPa)",
        "SPPA (MPa)",
        "SPPA (mpa)",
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
        "SPPA (bar)",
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
        "SPPA (psi)",
        "Standpipe Pressure",
        "SPP (psi)",
        "SPPA",
        "SPP",
        "spp_psi",
    ),
    # --- Hook load ---
    "hook_load_kn": (
        "Hook Load (kN)",
        "Hookload (kN)",
        "HKLD (kN)",
        "HKLA (kN)",
        "Qarmaq yükü (kN)",
        "Вес на крюке (кН)",
        "hook_load_kn",
    ),
    "hook_load_t": (
        "Hook Load (t)",
        "Hookload (t)",
        "HKLD (t)",
        "HKLA (t)",
        "Qarmaq yükü (t)",
        "Вес на крюке (т)",
        "hook_load_t",
    ),
    "hook_load_n": ("Hook Load (N)", "hook_load_n"),
    "hook_load_klbf": (
        "Hook Load (klbs)",
        "Hookload (klbs)",
        "HKLD (klbs)",
        "HKLA (klbs)",
        "Hook Load",
        "HKLD",
        "HKLA",
        "hook_load_klbf",
    ),
    # --- Flow in ---
    "flow_in_lpm": (
        "Total Pump Output (L/min)",
        "Flow In (L/min)",
        "Flow In (lpm)",
        "FLWI (L/min)",
        "FLWI (lpm)",
        "Nasos sərfi (L/dəq)",
        "Расход (л/мин)",
        "flow_in_lpm",
    ),
    "flow_in_ls": (
        "Total Pump Output (L/s)",
        "Flow In (L/s)",
        "FLWI (L/s)",
        "FLWI (l/s)",
        "Nasos sərfi (L/s)",
        "Расход (л/с)",
        "flow_in_ls",
    ),
    "flow_in_m3_s": ("Flow In (m3/s)", "flow_in_m3_s"),
    "flow_in_gpm": (
        "Total Pump Output (gal_per_min)",
        "Flow In (gal_per_min)",
        "FLWI (gpm)",
        "Flow In (gpm)",
        "Total Pump Output",
        "Pump Flow",
        "FLWI",
        "flow_in_gpm",
    ),
    # --- Bit diameter ---
    "bit_diameter_mm": (
        "Hole Diameter (mm)",
        "Bit Diameter (mm)",
        "Bit Size (mm)",
        "BS (mm)",
        "BIT (mm)",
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
        "BS (in)",
        "BIT (in)",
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


def _xml_local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _excel_col_to_index(cell_ref: str) -> int:
    """Convert Excel cell reference like 'AB12' to 0-based column index."""
    letters = "".join(ch for ch in cell_ref if ch.isalpha()).upper()
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _is_excel_date_format(num_fmt_id: int, fmt_code: str | None = None) -> bool:
    if num_fmt_id in {14, 15, 16, 17, 18, 19, 20, 21, 22, 45, 46, 47}:
        return True
    if not fmt_code:
        return False
    cleaned = re.sub(r'"[^"]*"', "", fmt_code)
    cleaned = re.sub(r"\[[^\]]*\]", "", cleaned).lower()
    has_date_tokens = any(tok in cleaned for tok in ("y", "d", "h", "s"))
    return has_date_tokens and "#" not in cleaned


def _excel_serial_to_iso(serial: float) -> str:
    epoch = datetime(1899, 12, 30, tzinfo=timezone.utc)
    dt = epoch + timedelta(days=float(serial))
    return dt.strftime("%Y-%m-%d %H:%M:%S+00:00")


def _read_xlsx_to_dataframe(file_source: str | Path | io.BytesIO) -> pd.DataFrame:
    """Pure-stdlib .xlsx reader (zero external deps like openpyxl for Vercel Python)."""
    if isinstance(file_source, (str, Path)):
        zf_ctx = zipfile.ZipFile(file_source, "r")
    else:
        file_source.seek(0)
        zf_ctx = zipfile.ZipFile(file_source, "r")

    try:
        with zf_ctx as zf:
            names = set(zf.namelist())

            # 1. Shared strings table
            shared_strings: list[str] = []
            if "xl/sharedStrings.xml" in names:
                root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in root:
                    if _xml_local_tag(si.tag) != "si":
                        continue
                    parts: list[str] = []
                    for elem in si.iter():
                        if _xml_local_tag(elem.tag) == "t" and elem.text is not None:
                            parts.append(elem.text)
                    shared_strings.append("".join(parts))

            # 2. Date-formatted cell style indices
            date_xf_indices: set[int] = set()
            if "xl/styles.xml" in names:
                s_root = ET.fromstring(zf.read("xl/styles.xml"))
                custom_fmts: dict[int, str] = {}
                for elem in s_root.iter():
                    if _xml_local_tag(elem.tag) == "numFmt":
                        fmt_id_str = elem.attrib.get("numFmtId")
                        if fmt_id_str and fmt_id_str.isdigit():
                            custom_fmts[int(fmt_id_str)] = elem.attrib.get("formatCode", "")
                for elem in s_root.iter():
                    if _xml_local_tag(elem.tag) == "cellXfs":
                        for xf_idx, xf in enumerate(elem):
                            if _xml_local_tag(xf.tag) != "xf":
                                continue
                            num_fmt_str = xf.attrib.get("numFmtId", "0")
                            num_fmt_id = int(num_fmt_str) if num_fmt_str.isdigit() else 0
                            if _is_excel_date_format(num_fmt_id, custom_fmts.get(num_fmt_id)):
                                date_xf_indices.add(xf_idx)
                        break

            # 3. Resolve first worksheet path
            sheet_path = "xl/worksheets/sheet1.xml"
            if "xl/workbook.xml" in names and "xl/_rels/workbook.xml.rels" in names:
                rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
                rel_map: dict[str, str] = {}
                for rel in rels_root:
                    rid = rel.attrib.get("Id")
                    target = rel.attrib.get("Target", "")
                    if rid and target:
                        target = target.lstrip("/")
                        if not target.startswith("xl/"):
                            target = f"xl/{target}"
                        rel_map[rid] = target
                wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
                for elem in wb_root.iter():
                    if _xml_local_tag(elem.tag) == "sheet":
                        for k, v in elem.attrib.items():
                            if k.endswith("}id") or k == "r:id":
                                if v in rel_map and rel_map[v] in names:
                                    sheet_path = rel_map[v]
                                break
                        break

            if sheet_path not in names:
                ws_candidates = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
                if not ws_candidates:
                    raise ValueError("Invalid .xlsx archive: no worksheet XML found.")
                sheet_path = ws_candidates[0]

            ws_root = ET.fromstring(zf.read(sheet_path))
            rows_parsed: list[dict[int, object]] = []
            max_col_idx = -1
            for row_elem in ws_root.iter():
                if _xml_local_tag(row_elem.tag) != "row":
                    continue
                row_vals: dict[int, object] = {}
                fallback_col = 0
                for c_elem in row_elem:
                    if _xml_local_tag(c_elem.tag) != "c":
                        continue
                    ref = c_elem.attrib.get("r", "")
                    col_idx = _excel_col_to_index(ref) if ref else fallback_col
                    fallback_col = col_idx + 1
                    cell_type = c_elem.attrib.get("t", "")
                    style_str = c_elem.attrib.get("s", "")
                    style_idx = int(style_str) if style_str.isdigit() else -1

                    v_text: str | None = None
                    inline_text: str | None = None
                    for child in c_elem:
                        ctag = _xml_local_tag(child.tag)
                        if ctag == "v" and child.text is not None:
                            v_text = child.text
                        elif ctag == "is":
                            inline_text = "".join(
                                t.text for t in child.iter() if _xml_local_tag(t.tag) == "t" and t.text
                            )

                    val: object = None
                    if cell_type == "s" and v_text is not None:
                        s_idx = int(v_text)
                        if 0 <= s_idx < len(shared_strings):
                            val = shared_strings[s_idx]
                    elif cell_type == "inlineStr":
                        val = inline_text
                    elif cell_type == "str":
                        val = v_text
                    elif cell_type == "b" and v_text is not None:
                        val = v_text == "1"
                    elif v_text is not None:
                        try:
                            num = float(v_text)
                            if style_idx in date_xf_indices and num > 0:
                                val = _excel_serial_to_iso(num)
                            else:
                                val = num
                        except ValueError:
                            val = v_text

                    if val is not None and str(val).strip() != "":
                        row_vals[col_idx] = val
                        if col_idx > max_col_idx:
                            max_col_idx = col_idx
                if row_vals:
                    rows_parsed.append(row_vals)
    except zipfile.BadZipFile as exc:
        raise ValueError("Uploaded .xlsx file is corrupted or not a valid Excel OpenXML archive.") from exc

    if len(rows_parsed) < 2 or max_col_idx < 0:
        raise ValueError("Uploaded .xlsx worksheet is empty or lacks data rows.")

    n_cols = max_col_idx + 1
    header_row = rows_parsed[0]
    headers = [
        str(header_row.get(i, f"Column_{i + 1}")).strip() or f"Column_{i + 1}"
        for i in range(n_cols)
    ]
    data_rows = [[r.get(i, np.nan) for i in range(n_cols)] for r in rows_parsed[1:]]
    return pd.DataFrame(data_rows, columns=headers)


def _read_las_to_dataframe(
    file_source: str | Path | io.BytesIO,
) -> tuple[pd.DataFrame, str | None, float | None]:
    """Zero-dependency CWLS LAS 2.0/3.0 parser returning (df, well_name, null_sentinel)."""
    if isinstance(file_source, (str, Path)):
        raw_bytes = Path(file_source).read_bytes()
    else:
        file_source.seek(0)
        raw = file_source.read()
        raw_bytes = raw if isinstance(raw, bytes) else str(raw).encode("utf-8")

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1", errors="replace")

    section: str | None = None
    well_name: str | None = None
    null_sentinel: float | None = -999.25
    curve_headers: list[str] = []
    ascii_rows: list[list[str]] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("~"):
            sec_char = line[1:2].upper()
            section = sec_char
            continue

        if section == "W":
            # Format: MNEM.UNIT  VALUE : DESCRIPTION
            before_colon = line.split(":", 1)[0]
            m = re.match(r"^([A-Za-z0-9_]+)\s*\.([^\s]*)\s+(.*)$", before_colon)
            if m:
                mnem = m.group(1).strip().upper()
                val_str = m.group(3).strip()
                if mnem == "WELL" and val_str:
                    well_name = val_str
                elif mnem == "NULL" and val_str:
                    try:
                        null_sentinel = float(val_str.replace(",", "."))
                    except ValueError:
                        pass
        elif section == "C":
            before_colon = line.split(":", 1)[0]
            m = re.match(r"^([A-Za-z0-9_/-]+)\s*\.([^\s]*)", before_colon)
            if m:
                mnem = m.group(1).strip()
                unit = m.group(2).strip()
                curve_headers.append(f"{mnem} ({unit})" if unit else mnem)
        elif section == "A":
            tokens = re.split(r"[\s,;]+", line)
            tokens = [tok for tok in tokens if tok != ""]
            if tokens:
                ascii_rows.append(tokens)

    if not curve_headers or not ascii_rows:
        raise ValueError("Invalid LAS file: missing ~Curve headers or ~ASCII data rows.")

    n_curves = len(curve_headers)
    # Handle wrapped LAS rows by flattening tokens if row widths don't match n_curves
    if any(len(r) != n_curves for r in ascii_rows):
        flat = [tok for row in ascii_rows for tok in row]
        if len(flat) < n_curves:
            raise ValueError("Invalid LAS file: insufficient numeric values in ~ASCII section.")
        usable = (len(flat) // n_curves) * n_curves
        ascii_rows = [flat[i : i + n_curves] for i in range(0, usable, n_curves)]

    df = pd.DataFrame(ascii_rows, columns=curve_headers)
    for col in df.columns:
        numeric_try = pd.to_numeric(df[col], errors="coerce")
        if numeric_try.notna().sum() > 0:
            df[col] = numeric_try
            if null_sentinel is not None:
                df[col] = df[col].replace(null_sentinel, np.nan)

    # Synthesize UTC timestamp if LAS file is depth-indexed with no time curve
    has_ts = any(
        _clean_header(c) in {_clean_header(a) for a in PASON_FIELD_ALIASES["timestamp"]}
        for c in df.columns
    )
    if not has_ts:
        synth_ts = pd.date_range("2026-12-19 00:00:00", periods=len(df), freq="10s", tz="UTC")
        df.insert(0, "Timestamp", synth_ts.strftime("%Y-%m-%d %H:%M:%S+00:00"))

    return df, well_name, null_sentinel


def _build_ingestion_meta(
    file_format: str,
    all_cols: list[str],
    col_map: dict[str, str],
    well_name_from_file: str | None = None,
    delimiter: str | None = None,
    decimal: str = ".",
) -> dict[str, object]:
    detected: list[dict[str, str]] = []
    for raw_col, field_key in col_map.items():
        if field_key in {"timestamp", "date_part", "time_part"}:
            target_si, unit_name = "timestamp", "UTC"
        elif field_key in DEFAULT_FIELD_UNIT_SPECS:
            target_si, unit_name = DEFAULT_FIELD_UNIT_SPECS[field_key]
        else:
            target_si, unit_name = field_key, "raw"
        detected.append(
            {
                "raw_column": str(raw_col),
                "matched_field": field_key,
                "target_si": target_si,
                "source_unit": unit_name,
            }
        )
    return {
        "file_format": file_format,
        "well_name_from_file": well_name_from_file,
        "delimiter": delimiter,
        "decimal": decimal,
        "detected_columns": detected,
        "unmapped_columns": [str(c) for c in all_cols if c not in col_map][:30],
    }


def load_drillsense_file_with_metadata(
    file_source: str | Path | io.BytesIO,
    filename: str | None = None,
    normalize_si: bool = True,
    default_bit_diameter_in: float | None = 8.75,
    nrows: int | None = None,
) -> tuple[pd.DataFrame, dict[str, object]]:
    """Load CSV, Excel (.xlsx), or CWLS LAS 2.0/3.0 file to SI + return mapping metadata."""
    display_name = filename or _source_display_name(file_source)
    suffix = Path(display_name).suffix.lower()

    las_well_name: str | None = None
    delimiter: str | None = None
    decimal: str = "."

    if suffix == ".xlsx":
        fmt = "xlsx"
        raw_all = _read_xlsx_to_dataframe(file_source)
        if nrows is not None:
            raw_all = raw_all.head(nrows)
        all_cols = list(raw_all.columns)
        col_map = resolve_pason_column_map(all_cols)
        if not col_map:
            raise ValueError(
                f"Could not match any known drilling columns in {display_name}. "
                f"Found headers: {all_cols[:15]}"
            )
        raw_df = raw_all[list(col_map.keys())].copy()
    elif suffix == ".las":
        fmt = "las"
        raw_all, las_well_name, _ = _read_las_to_dataframe(file_source)
        if nrows is not None:
            raw_all = raw_all.head(nrows)
        all_cols = list(raw_all.columns)
        col_map = resolve_pason_column_map(all_cols)
        if not col_map:
            raise ValueError(
                f"Could not match any known drilling curves in {display_name}. "
                f"Found curves: {all_cols[:15]}"
            )
        raw_df = raw_all[list(col_map.keys())].copy()
    else:
        fmt = "csv"
        read_kwargs = _detect_csv_read_kwargs(file_source)
        delimiter = read_kwargs.get("sep")
        decimal = read_kwargs.get("decimal", ".")
        all_cols = inspect_csv_columns(file_source, read_kwargs=read_kwargs)
        col_map = resolve_pason_column_map(all_cols)
        if not col_map:
            raise ValueError(
                f"Could not match any known Pason/DrillSense columns in {display_name}. "
                f"Found headers: {all_cols[:15]}"
            )
        src = _rewind_if_buffer(file_source)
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
        out_df = normalize_dataframe_to_si(
            field_df,
            default_bit_diameter_in=default_bit_diameter_in,
        )
    else:
        out_df = field_df

    well_stem = las_well_name or (Path(filename).stem if filename else None)
    meta = _build_ingestion_meta(
        file_format=fmt,
        all_cols=all_cols,
        col_map=col_map,
        well_name_from_file=well_stem,
        delimiter=delimiter,
        decimal=decimal,
    )
    return out_df, meta
