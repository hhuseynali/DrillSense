"""Unsupervised evaluation metrics and model agreement diagnostics (Spec Section 10)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from src.anomaly_detection.postprocessing import group_anomaly_events


def compute_unsupervised_eval_metrics(
    df: pd.DataFrame,
    flag_col: str,
    score_col: str,
    state_col: str = "operational_state",
    timestamp_col: str = "timestamp",
    transition_window_samples: int = 3,
    nominal_dt_sec: float = 10.0,
) -> dict[str, Any]:
    """Evaluate an unsupervised detector without ground-truth failure labels.

    Measures overall alert rate, active-drilling alert rate, alerts per operating hour,
    state-transition false-alert share (alerts within +-30 s of an operational-state switch),
    and persistence-grouped event duration statistics.
    """
    n_total = len(df)
    flags = df[flag_col].fillna(False).to_numpy(dtype=bool)
    n_alerts = int(flags.sum())
    alert_rate_pct = (100.0 * n_alerts / max(n_total, 1))

    # Active drilling alert rate
    if state_col in df.columns:
        drill_mask = (df[state_col] == "drilling").to_numpy()
        n_drill = int(drill_mask.sum())
        drill_alerts = int((flags & drill_mask).sum())
        drilling_alert_rate_pct = (100.0 * drill_alerts / max(n_drill, 1))
    else:
        n_drill = n_total
        drill_alerts = n_alerts
        drilling_alert_rate_pct = alert_rate_pct

    # Operating hours
    if "dt_sec" in df.columns:
        total_hours = float(df["dt_sec"].clip(lower=0.0, upper=nominal_dt_sec * 3.0).fillna(nominal_dt_sec).sum()) / 3600.0
    else:
        total_hours = (n_total * nominal_dt_sec) / 3600.0
    alerts_per_hour = n_alerts / max(total_hours, 1e-6)

    # State-transition proximity share (RQ3 indicator)
    transition_alert_share_pct = 0.0
    if state_col in df.columns and n_alerts > 0:
        states = df[state_col].astype(str)
        is_change = (states != states.shift(1)).fillna(False).to_numpy()
        near_transition = np.zeros(n_total, dtype=bool)
        change_indices = np.flatnonzero(is_change)
        for idx in change_indices:
            lo = max(0, idx - transition_window_samples)
            hi = min(n_total, idx + transition_window_samples + 1)
            near_transition[lo:hi] = True
        transition_alerts = int((flags & near_transition).sum())
        transition_alert_share_pct = 100.0 * transition_alerts / n_alerts

    events_df = group_anomaly_events(
        df,
        flag_col=flag_col,
        score_col=score_col,
        timestamp_col=timestamp_col,
        state_col=state_col,
        nominal_dt_sec=nominal_dt_sec,
    )
    n_events = len(events_df)
    med_dur = float(events_df["duration_sec"].median()) if n_events > 0 else 0.0
    max_dur = float(events_df["duration_sec"].max()) if n_events > 0 else 0.0

    state_dist: dict[str, int] = {}
    if state_col in df.columns:
        flagged_states = df.loc[flags, state_col].astype(str).value_counts().to_dict()
        state_dist = {str(k): int(v) for k, v in flagged_states.items()}

    return {
        "n_rows": n_total,
        "n_alerts": n_alerts,
        "alert_rate_pct": round(alert_rate_pct, 3),
        "drilling_samples": n_drill,
        "drilling_alerts": drill_alerts,
        "drilling_alert_rate_pct": round(drilling_alert_rate_pct, 3),
        "alerts_per_hour": round(alerts_per_hour, 3),
        "transition_alert_share_pct": round(transition_alert_share_pct, 2),
        "n_events": n_events,
        "median_event_dur_sec": round(med_dur, 1),
        "max_event_dur_sec": round(max_dur, 1),
        "state_alert_counts": state_dist,
    }


def compute_model_agreement(
    df: pd.DataFrame,
    flag_col_a: str,
    score_col_a: str,
    flag_col_b: str,
    score_col_b: str,
) -> dict[str, float]:
    """Compute Jaccard overlap on binary flags and Spearman rank correlation on scores."""
    fa = df[flag_col_a].fillna(False).to_numpy(dtype=bool)
    fb = df[flag_col_b].fillna(False).to_numpy(dtype=bool)

    union = int((fa | fb).sum())
    inter = int((fa & fb).sum())
    jaccard = (inter / union) if union > 0 else 1.0

    sa = df[score_col_a].to_numpy(dtype=float)
    sb = df[score_col_b].to_numpy(dtype=float)
    valid = np.isfinite(sa) & np.isfinite(sb)
    if int(valid.sum()) >= 3:
        rho, _ = spearmanr(sa[valid], sb[valid])
        spearman_val = float(rho) if np.isfinite(rho) else 0.0
    else:
        spearman_val = 0.0

    return {
        "jaccard_overlap": round(jaccard, 4),
        "spearman_corr": round(spearman_val, 4),
        "intersection_count": inter,
        "union_count": union,
    }
