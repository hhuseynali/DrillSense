"""Data quality audit utilities for time-series drilling logs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class DataAuditResult:
    """Structured Week 1 data quality audit metrics."""

    n_rows: int
    n_cols: int
    memory_mb: float
    duplicate_timestamps: int
    is_monotonic_time: bool
    min_timestamp: str | None
    max_timestamp: str | None
    median_dt_sec: float | None
    p95_dt_sec: float | None
    max_dt_sec: float | None
    gaps_over_60s: int
    column_summary: pd.DataFrame


def run_data_audit(
    df: pd.DataFrame,
    timestamp_col: str = "timestamp",
    gap_threshold_sec: float = 60.0,
) -> DataAuditResult:
    """Profile shape, missingness, timestamp cadence, zeros, and physical bounds."""
    n_rows, n_cols = df.shape
    memory_mb = float(df.memory_usage(deep=True).sum()) / (1024.0 * 1024.0)

    dup_ts = 0
    is_mono = True
    min_ts_str: str | None = None
    max_ts_str: str | None = None
    med_dt: float | None = None
    p95_dt: float | None = None
    max_dt: float | None = None
    gaps_count = 0

    if timestamp_col in df.columns and n_rows > 0:
        ts = pd.to_datetime(df[timestamp_col], utc=True, errors="coerce")
        valid_ts = ts.dropna()
        dup_ts = int(valid_ts.duplicated().sum())
        is_mono = bool(valid_ts.is_monotonic_increasing)
        if len(valid_ts) > 0:
            min_ts_str = valid_ts.min().isoformat()
            max_ts_str = valid_ts.max().isoformat()
        if len(valid_ts) > 1:
            diffs = valid_ts.sort_values().diff().dt.total_seconds().dropna()
            diffs_pos = diffs[diffs > 0]
            if len(diffs_pos) > 0:
                med_dt = float(diffs_pos.median())
                p95_dt = float(np.percentile(diffs_pos, 95))
                max_dt = float(diffs_pos.max())
                gaps_count = int((diffs_pos > gap_threshold_sec).sum())

    records: list[dict[str, Any]] = []
    for col in df.columns:
        s = df[col]
        missing_n = int(s.isna().sum())
        missing_pct = (100.0 * missing_n / n_rows) if n_rows > 0 else 0.0
        rec: dict[str, Any] = {
            "column": col,
            "dtype": str(s.dtype),
            "missing_count": missing_n,
            "missing_pct": round(missing_pct, 3),
        }
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            clean = s.dropna()
            rec.update(
                {
                    "min": float(clean.min()) if len(clean) else np.nan,
                    "median": float(clean.median()) if len(clean) else np.nan,
                    "p95": float(np.percentile(clean, 95)) if len(clean) else np.nan,
                    "max": float(clean.max()) if len(clean) else np.nan,
                    "zero_pct": round(100.0 * float((clean == 0).sum()) / len(clean), 2)
                    if len(clean)
                    else 0.0,
                    "negative_count": int((clean < 0).sum()),
                }
            )
        else:
            rec.update(
                {
                    "min": np.nan,
                    "median": np.nan,
                    "p95": np.nan,
                    "max": np.nan,
                    "zero_pct": np.nan,
                    "negative_count": 0,
                }
            )
        records.append(rec)

    return DataAuditResult(
        n_rows=n_rows,
        n_cols=n_cols,
        memory_mb=round(memory_mb, 3),
        duplicate_timestamps=dup_ts,
        is_monotonic_time=is_mono,
        min_timestamp=min_ts_str,
        max_timestamp=max_ts_str,
        median_dt_sec=med_dt,
        p95_dt_sec=p95_dt,
        max_dt_sec=max_dt,
        gaps_over_60s=gaps_count,
        column_summary=pd.DataFrame(records),
    )


def format_audit_markdown(audit: DataAuditResult, dataset_label: str = "Drilling Log") -> str:
    """Format a DataAuditResult into a clean Markdown report."""
    lines = [
        f"# Data Quality Audit Report — {dataset_label}",
        "",
        "## 1. Dataset Overview & Temporal Integrity",
        f"- **Rows x Columns:** `{audit.n_rows:,}` x `{audit.n_cols}`",
        f"- **In-Memory Footprint:** `{audit.memory_mb:.3f} MB`",
        f"- **Time Window (UTC):** `{audit.min_timestamp}` to `{audit.max_timestamp}`",
        f"- **Monotonic Timestamp Order:** `{audit.is_monotonic_time}`",
        f"- **Duplicate Timestamps:** `{audit.duplicate_timestamps}`",
        f"- **Nominal Sampling Interval (Median dt):** `{audit.median_dt_sec}` s "
        f"(95th pct: `{audit.p95_dt_sec}` s, max gap: `{audit.max_dt_sec}` s)",
        f"- **Time Gaps > 60 s:** `{audit.gaps_over_60s}`",
        "",
        "## 2. Channel Completeness & Physical Range Summary",
        "",
        "| Column | Dtype | Missing (%) | Min | Median | P95 | Max | Zero (%) | Negatives |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, row in audit.column_summary.iterrows():
        min_v = f"{row['min']:.4g}" if pd.notna(row["min"]) else "-"
        med_v = f"{row['median']:.4g}" if pd.notna(row["median"]) else "-"
        p95_v = f"{row['p95']:.4g}" if pd.notna(row["p95"]) else "-"
        max_v = f"{row['max']:.4g}" if pd.notna(row["max"]) else "-"
        zero_v = f"{row['zero_pct']:.2f}%" if pd.notna(row["zero_pct"]) else "-"
        lines.append(
            f"| `{row['column']}` | `{row['dtype']}` | {row['missing_pct']:.2f}% | "
            f"{min_v} | {med_v} | {p95_v} | {max_v} | {zero_v} | {int(row['negative_count'])} |"
        )
    return "\n".join(lines) + "\n"
