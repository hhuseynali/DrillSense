"""Physics-preserving cleaning, sensor QA watchdogs, and chronological splitting."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.data_processing.loader import replace_null_sentinels

NON_NEGATIVE_CHANNELS: tuple[str, ...] = (
    "hole_depth_m",
    "bit_depth_m",
    "rop_m_s",
    "wob_n",
    "rpm_rev_min",
    "torque_nm",
    "spp_pa",
    "hook_load_n",
    "flow_in_m3_s",
)

# Small negative sensor zero-drift tolerances (values in [-tol, 0) are clamped to 0.0;
# values below -tol are flagged as sensor glitches and masked to NaN)
ZERO_DRIFT_TOLERANCE_SI: dict[str, float] = {
    "hole_depth_m": 0.05,
    "bit_depth_m": 0.05,
    "rop_m_s": 1e-4,
    "wob_n": 2500.0,       # ~0.56 klbf surface tare drift
    "rpm_rev_min": 1.0,
    "torque_nm": 500.0,    # ~0.37 kft-lbf tare drift
    "spp_pa": 35000.0,     # ~5 psi transducer zero offset
    "hook_load_n": 5000.0,
    "flow_in_m3_s": 5e-4,
}

# Minimum local scale floors so quiet drilling sections do not trigger division-by-zero spikes
_SPIKE_MIN_FLOOR_SI: dict[str, float] = {
    "torque_nm": 2_000.0,   # 2.0 kN·m
    "spp_pa": 500_000.0,    # 0.5 MPa
}


def detect_frozen_sensors_and_spikes(
    df: pd.DataFrame,
    frozen_window: int = 10,
    spike_window: int = 12,
    spike_mad_threshold: float = 8.0,
) -> pd.DataFrame:
    """Flag flatlined (frozen) channels during active operations and sharp local spikes.

    - `frozen_sensor_flag`: True when the rig is actively rotating/making hole
      (`rop_m_s > 1e-4` or `rpm_rev_min > 10.0`) yet `torque_nm` or `rop_m_s`
      exhibits near-zero rolling standard deviation across `frozen_window` samples.
    - `sensor_spike_flag`: True when causal rolling MAD Z-score on `torque_nm` or
      `spp_pa` exceeds `spike_mad_threshold` above a physically meaningful floor.
    """
    out = df.copy()
    n = len(out)
    if n == 0:
        out["frozen_sensor_flag"] = pd.Series(dtype=bool)
        out["sensor_spike_flag"] = pd.Series(dtype=bool)
        return out

    active = pd.Series(False, index=out.index)
    if "rop_m_s" in out.columns:
        active = active | (out["rop_m_s"].fillna(0.0) > 1e-4)
    if "rpm_rev_min" in out.columns:
        active = active | (out["rpm_rev_min"].fillna(0.0) > 10.0)

    frozen_mask = pd.Series(False, index=out.index)
    for col in ("torque_nm", "rop_m_s"):
        if col in out.columns:
            rstd = out[col].rolling(window=frozen_window, min_periods=frozen_window).std()
            frozen_mask = frozen_mask | (active & rstd.notna() & (rstd <= 1e-9))

    spike_mask = pd.Series(False, index=out.index)
    for col, floor_val in _SPIKE_MIN_FLOOR_SI.items():
        if col not in out.columns:
            continue
        s = out[col].astype(float)
        rmed = s.rolling(window=spike_window, min_periods=max(3, spike_window // 2)).median().shift(1)
        rmad = (s - rmed).abs().rolling(window=spike_window, min_periods=max(3, spike_window // 2)).median().shift(1)
        scale = np.maximum(rmad.fillna(floor_val), floor_val)
        z = 0.67448975 * (s - rmed).abs() / scale
        spike_mask = spike_mask | (z.notna() & (z >= spike_mad_threshold))

    out["frozen_sensor_flag"] = frozen_mask.fillna(False)
    out["sensor_spike_flag"] = spike_mask.fillna(False)
    return out


def clean_drilling_timeseries_with_log(
    df: pd.DataFrame,
    timestamp_col: str = "timestamp",
    max_interp_gap_sec: float = 30.0,
    interpolate_short_gaps: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean time-series drilling records and return a transformation audit log."""
    input_rows = len(df)
    out = replace_null_sentinels(df)

    dropped_invalid_ts = 0
    dropped_duplicates = 0
    if timestamp_col in out.columns:
        out[timestamp_col] = pd.to_datetime(out[timestamp_col], utc=True, errors="coerce")
        before_ts = len(out)
        out = out.dropna(subset=[timestamp_col])
        dropped_invalid_ts = before_ts - len(out)

        out = out.sort_values(timestamp_col, kind="mergesort")
        before_dup = len(out)
        out = out.drop_duplicates(subset=[timestamp_col], keep="first")
        dropped_duplicates = before_dup - len(out)
        out = out.reset_index(drop=True)

        dt_sec = out[timestamp_col].diff().dt.total_seconds()
        out["dt_sec"] = dt_sec
        out["is_time_gap"] = (dt_sec > max_interp_gap_sec).fillna(False)
    else:
        out = out.reset_index(drop=True)
        out["dt_sec"] = np.nan
        out["is_time_gap"] = False

    glitch_mask = pd.Series(False, index=out.index)
    drift_clamped_cells = 0
    for col in NON_NEGATIVE_CHANNELS:
        if col not in out.columns:
            continue
        tol = ZERO_DRIFT_TOLERANCE_SI.get(col, 0.0)
        vals = out[col]
        minor_drift = (vals < 0.0) & (vals >= -tol)
        severe_glitch = vals < -tol

        if minor_drift.any():
            drift_clamped_cells += int(minor_drift.sum())
            out.loc[minor_drift, col] = 0.0
        if severe_glitch.any():
            glitch_mask = glitch_mask | severe_glitch
            out.loc[severe_glitch, col] = np.nan

    out["sensor_glitch_flag"] = glitch_mask
    out = detect_frozen_sensors_and_spikes(out)

    if interpolate_short_gaps and len(out) > 2:
        segment_id = out["is_time_gap"].cumsum()
        interp_cols = [c for c in NON_NEGATIVE_CHANNELS if c in out.columns]
        out[interp_cols] = out.groupby(segment_id, group_keys=False)[interp_cols].apply(
            lambda seg: seg.interpolate(method="linear", limit=2, limit_area="inside")
        )

    audit_log: dict[str, Any] = {
        "input_rows": input_rows,
        "dropped_invalid_ts": dropped_invalid_ts,
        "dropped_duplicates": dropped_duplicates,
        "drift_clamped_cells": drift_clamped_cells,
        "severe_glitch_rows": int(glitch_mask.sum()),
        "frozen_sensor_rows": int(out["frozen_sensor_flag"].sum()),
        "spike_rows": int(out["sensor_spike_flag"].sum()),
        "time_gap_rows": int(out["is_time_gap"].sum()),
        "output_rows": len(out),
    }
    return out, audit_log


def clean_drilling_timeseries(
    df: pd.DataFrame,
    timestamp_col: str = "timestamp",
    max_interp_gap_sec: float = 30.0,
    interpolate_short_gaps: bool = False,
) -> pd.DataFrame:
    """Clean time-series drilling records without corrupting operational physics."""
    cleaned, _ = clean_drilling_timeseries_with_log(
        df,
        timestamp_col=timestamp_col,
        max_interp_gap_sec=max_interp_gap_sec,
        interpolate_short_gaps=interpolate_short_gaps,
    )
    return cleaned


def chronological_split(
    df: pd.DataFrame,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
    timestamp_col: str = "timestamp",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split time-series data strictly chronologically (default 70% / 15% / 15%)."""
    if not (0.0 < train_frac < 1.0) or not (0.0 <= val_frac < 1.0) or (train_frac + val_frac >= 1.0):
        raise ValueError("train_frac and val_frac must satisfy 0 < train_frac + val_frac < 1.")

    ordered = df
    if timestamp_col in df.columns and not df[timestamp_col].is_monotonic_increasing:
        ordered = df.sort_values(timestamp_col, kind="mergesort").reset_index(drop=True)

    n = len(ordered)
    i_train = int(round(n * train_frac))
    i_val = int(round(n * (train_frac + val_frac)))

    train_df = ordered.iloc[:i_train].copy()
    val_df = ordered.iloc[i_train:i_val].copy()
    test_df = ordered.iloc[i_val:].copy()

    if timestamp_col in ordered.columns and len(train_df) > 0 and len(val_df) > 0 and len(test_df) > 0:
        assert train_df[timestamp_col].max() <= val_df[timestamp_col].min()
        assert val_df[timestamp_col].max() <= test_df[timestamp_col].min()

    return train_df, val_df, test_df
