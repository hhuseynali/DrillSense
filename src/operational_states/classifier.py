"""Heuristic operational-state classifier for surface time-series drilling data."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

OPERATIONAL_STATES: tuple[str, ...] = (
    "drilling",
    "circulating",
    "connection",
    "tripping",
    "idle",
    "unknown",
)


@dataclass(frozen=True)
class OperationalStateThresholds:
    """SI thresholds governing heuristic rig-state classification."""

    on_bottom_tol_m: float = 1.5
    connection_depth_window_m: float = 35.0  # ~1 drillpipe stand (~30 m)
    min_wob_n: float = 8_900.0               # ~2.0 klbf
    min_rpm_rev_min: float = 15.0
    min_rop_m_s: float = 2.5e-4              # ~3.0 ft/hr
    min_spp_pa: float = 1.0e6                # ~145 psi
    min_flow_m3_s: float = 0.005             # ~80 gpm
    min_trip_speed_m_s: float = 0.03         # ~3.5 ft/min axial bit travel


def classify_operational_states(
    df: pd.DataFrame,
    thresholds: OperationalStateThresholds | None = None,
    output_col: str = "operational_state",
) -> pd.DataFrame:
    """Assign an engineering operational state to each row of a SI-normalized DataFrame.

    States
    ------
    - `drilling`: Bit near bottom, WOB >= threshold, RPM >= threshold, ROP >= threshold.
    - `tripping`: Not drilling, significant axial bit velocity while hole depth is static.
    - `circulating`: Not drilling/tripping, mud pumps active (SPP or flow_in above threshold).
    - `connection`: Pumps & rotation down while bit sits within 1 stand of total hole depth
      immediately adjacent to active operations (or off-bottom slip transition near TD).
    - `idle`: Pumps off, rotation off, bit stationary.
    - `unknown`: Core channels (`wob_n`, `rpm_rev_min`, `rop_m_s`) missing.
    """
    cfg = thresholds or OperationalStateThresholds()
    out = df.copy()

    required = ["wob_n", "rpm_rev_min", "rop_m_s"]
    for col in required:
        if col not in out.columns:
            raise ValueError(f"Missing required SI column '{col}' for operational state classification.")

    missing_core = out[required].isna().any(axis=1)

    has_depths = {"hole_depth_m", "bit_depth_m"}.issubset(out.columns)
    if has_depths:
        dist_from_bottom = (out["hole_depth_m"] - out["bit_depth_m"]).clip(lower=0.0)
        near_bottom = dist_from_bottom <= cfg.on_bottom_tol_m
        in_stand_window = (dist_from_bottom > cfg.on_bottom_tol_m) & (
            dist_from_bottom <= cfg.connection_depth_window_m
        )
    else:
        near_bottom = pd.Series(True, index=out.index)
        in_stand_window = pd.Series(False, index=out.index)

    # Active circulation indicator
    pumps_on = pd.Series(False, index=out.index)
    if "spp_pa" in out.columns:
        pumps_on = pumps_on | (out["spp_pa"].fillna(0.0) >= cfg.min_spp_pa)
    if "flow_in_m3_s" in out.columns:
        pumps_on = pumps_on | (out["flow_in_m3_s"].fillna(0.0) >= cfg.min_flow_m3_s)

    is_drilling = (
        (~missing_core)
        & near_bottom
        & (out["wob_n"] >= cfg.min_wob_n)
        & (out["rpm_rev_min"] >= cfg.min_rpm_rev_min)
        & (out["rop_m_s"] >= cfg.min_rop_m_s)
    )

    # Compute axial bit travel speed for tripping detection
    if has_depths:
        if "dt_sec" in out.columns:
            dt = out["dt_sec"].replace(0, np.nan)
        elif "timestamp" in out.columns:
            dt = pd.to_datetime(out["timestamp"], utc=True).diff().dt.total_seconds().replace(0, np.nan)
        else:
            dt = pd.Series(10.0, index=out.index)

        bit_speed = (out["bit_depth_m"].diff().abs() / dt).fillna(0.0)
        hole_growth = (out["hole_depth_m"].diff().abs() / dt).fillna(0.0)
        is_tripping = (~missing_core) & (~is_drilling) & (bit_speed >= cfg.min_trip_speed_m_s) & (
            hole_growth < (0.25 * cfg.min_trip_speed_m_s)
        )
    else:
        is_tripping = pd.Series(False, index=out.index)

    is_circulating = (~missing_core) & (~is_drilling) & (~is_tripping) & pumps_on

    # Connection: pumps & rotary paused with bit pulled slightly off bottom (within 1 stand)
    is_connection = (
        (~missing_core)
        & (~is_drilling)
        & (~is_tripping)
        & (~is_circulating)
        & in_stand_window
        & (out["rpm_rev_min"] < cfg.min_rpm_rev_min)
        & (out["rop_m_s"] < cfg.min_rop_m_s)
    )

    state = np.full(len(out), "idle", dtype=object)
    state[is_connection.to_numpy()] = "connection"
    state[is_circulating.to_numpy()] = "circulating"
    state[is_tripping.to_numpy()] = "tripping"
    state[is_drilling.to_numpy()] = "drilling"
    state[missing_core.to_numpy()] = "unknown"

    out[output_col] = state
    return out


def summarize_operational_states(
    df: pd.DataFrame,
    state_col: str = "operational_state",
    nominal_dt_sec: float = 10.0,
) -> pd.DataFrame:
    """Produce a summary table of row counts, percentages, and estimated hours per state."""
    if state_col not in df.columns:
        raise ValueError(f"Column '{state_col}' not present in DataFrame.")

    total = len(df)
    dt_series = (
        df["dt_sec"].clip(lower=0.0, upper=nominal_dt_sec * 3.0).fillna(nominal_dt_sec)
        if "dt_sec" in df.columns
        else pd.Series(nominal_dt_sec, index=df.index)
    )

    temp = pd.DataFrame({state_col: df[state_col], "dur_sec": dt_series})
    grouped = (
        temp.groupby(state_col, dropna=False)
        .agg(sample_count=("dur_sec", "count"), duration_sec=("dur_sec", "sum"))
        .reset_index()
    )
    grouped["share_pct"] = (100.0 * grouped["sample_count"] / max(total, 1)).round(2)
    grouped["duration_hours"] = (grouped["duration_sec"] / 3600.0).round(3)
    return grouped.sort_values("sample_count", ascending=False).reset_index(drop=True)
