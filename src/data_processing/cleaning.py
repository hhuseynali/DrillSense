"""Physics-preserving cleaning and chronological splitting for drilling logs."""

from __future__ import annotations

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


def clean_drilling_timeseries(
    df: pd.DataFrame,
    timestamp_col: str = "timestamp",
    max_interp_gap_sec: float = 30.0,
    interpolate_short_gaps: bool = False,
) -> pd.DataFrame:
    """Clean time-series drilling records without corrupting operational physics.

    Key engineering guarantees:
    1. Replaces Pason null sentinels (-999.25, -9999) with NaN.
    2. Sorts timestamps chronologically and removes duplicate timestamps.
    3. Preserves valid `rop_m_s == 0` stops (circulating, connections, tripping, idle).
    4. Never interpolates across time gaps exceeding `max_interp_gap_sec`.
    5. Distinguishes minor negative zero-drift (clamped to 0) from large negative
       sensor glitches (masked to NaN and recorded in `sensor_glitch_flag`).
    """
    out = replace_null_sentinels(df)

    if timestamp_col in out.columns:
        out[timestamp_col] = pd.to_datetime(out[timestamp_col], utc=True, errors="coerce")
        out = out.dropna(subset=[timestamp_col])
        out = out.sort_values(timestamp_col, kind="mergesort")
        out = out.drop_duplicates(subset=[timestamp_col], keep="first")
        out = out.reset_index(drop=True)

        dt_sec = out[timestamp_col].diff().dt.total_seconds()
        out["dt_sec"] = dt_sec
        out["is_time_gap"] = (dt_sec > max_interp_gap_sec).fillna(False)
    else:
        out = out.reset_index(drop=True)
        out["dt_sec"] = np.nan
        out["is_time_gap"] = False

    glitch_mask = pd.Series(False, index=out.index)
    for col in NON_NEGATIVE_CHANNELS:
        if col not in out.columns:
            continue
        tol = ZERO_DRIFT_TOLERANCE_SI.get(col, 0.0)
        vals = out[col]
        minor_drift = (vals < 0.0) & (vals >= -tol)
        severe_glitch = vals < -tol

        if minor_drift.any():
            out.loc[minor_drift, col] = 0.0
        if severe_glitch.any():
            glitch_mask = glitch_mask | severe_glitch
            out.loc[severe_glitch, col] = np.nan

    out["sensor_glitch_flag"] = glitch_mask

    if interpolate_short_gaps and len(out) > 2:
        # Group into contiguous temporal segments separated by gaps > max_interp_gap_sec
        segment_id = out["is_time_gap"].cumsum()
        interp_cols = [c for c in NON_NEGATIVE_CHANNELS if c in out.columns]
        out[interp_cols] = out.groupby(segment_id, group_keys=False)[interp_cols].apply(
            lambda seg: seg.interpolate(method="linear", limit=2, limit_area="inside")
        )

    return out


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
