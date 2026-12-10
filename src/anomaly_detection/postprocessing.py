"""Persistence filtering and temporal event grouping for anomaly alerts."""

from __future__ import annotations

import numpy as np
import pandas as pd


def apply_persistence_filter(
    is_anomaly: pd.Series | np.ndarray,
    operational_state: pd.Series | np.ndarray | None = None,
    min_consecutive: int = 3,
) -> np.ndarray:
    """Suppress isolated 1-2 sample blips while preserving sustained anomaly runs.

    Respects `operational_state` boundaries so transient state switches do not merge
    unrelated spikes into a single run.
    """
    flags = np.asarray(is_anomaly, dtype=bool)
    if min_consecutive <= 1 or len(flags) == 0:
        return flags.copy()

    states = np.asarray(operational_state, dtype=object) if operational_state is not None else None
    kept = np.zeros_like(flags, dtype=bool)

    n = len(flags)
    i = 0
    while i < n:
        if not flags[i]:
            i += 1
            continue
        j = i + 1
        while j < n and flags[j]:
            if states is not None and states[j] != states[i]:
                break
            j += 1
        if (j - i) >= min_consecutive:
            kept[i:j] = True
        i = j
    return kept


def group_anomaly_events(
    df: pd.DataFrame,
    flag_col: str,
    score_col: str,
    driver_col: str | None = None,
    timestamp_col: str = "timestamp",
    state_col: str = "operational_state",
    nominal_dt_sec: float = 10.0,
) -> pd.DataFrame:
    """Group consecutive flagged rows into discrete anomaly events."""
    columns = [
        "event_id",
        "start_idx",
        "end_idx",
        "start_time",
        "end_time",
        "duration_sec",
        "n_samples",
        "operational_state",
        "peak_score",
        "mean_score",
        "primary_driver",
    ]
    if len(df) == 0 or flag_col not in df.columns:
        return pd.DataFrame(columns=columns)

    work = df.reset_index(drop=True)
    flags = work[flag_col].fillna(False).to_numpy(dtype=bool)
    if not np.any(flags):
        return pd.DataFrame(columns=columns)

    states = work[state_col].astype(str).to_numpy() if state_col in work.columns else np.full(len(work), "unknown")
    scores = work[score_col].to_numpy(dtype=float) if score_col in work.columns else np.zeros(len(work))
    has_ts = timestamp_col in work.columns

    events: list[dict] = []
    n = len(work)
    i = 0
    event_num = 1
    while i < n:
        if not flags[i]:
            i += 1
            continue
        j = i + 1
        while j < n and flags[j] and states[j] == states[i]:
            j += 1

        seg_scores = scores[i:j]
        finite_scores = seg_scores[np.isfinite(seg_scores)]
        peak_score = float(np.max(finite_scores)) if len(finite_scores) else 0.0
        mean_score = float(np.mean(finite_scores)) if len(finite_scores) else 0.0

        start_time = work.loc[i, timestamp_col] if has_ts else i
        end_time = work.loc[j - 1, timestamp_col] if has_ts else (j - 1)
        if has_ts:
            dt = (pd.to_datetime(end_time) - pd.to_datetime(start_time)).total_seconds()
            dur_sec = float(max(dt + nominal_dt_sec, nominal_dt_sec))
        else:
            dur_sec = float((j - i) * nominal_dt_sec)

        driver = "multi_feature"
        if driver_col and driver_col in work.columns:
            mode_vals = work.iloc[i:j][driver_col].dropna().mode()
            if len(mode_vals) > 0:
                driver = str(mode_vals.iloc[0])

        events.append(
            {
                "event_id": f"EVT-{event_num:04d}",
                "start_idx": i,
                "end_idx": j - 1,
                "start_time": start_time,
                "end_time": end_time,
                "duration_sec": dur_sec,
                "n_samples": j - i,
                "operational_state": str(states[i]),
                "peak_score": round(peak_score, 4),
                "mean_score": round(mean_score, 4),
                "primary_driver": driver,
            }
        )
        event_num += 1
        i = j

    return pd.DataFrame(events, columns=columns)
