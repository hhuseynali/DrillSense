"""Controlled synthetic fault injection tests for robustness verification (Spec Section 10.3).

All synthetic intervals are explicitly tagged `is_synthetic=True` and kept strictly
separate from real dataset observations.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.anomaly_detection.postprocessing import apply_persistence_filter
from src.data_processing.cleaning import detect_frozen_sensors_and_spikes
from src.physics.features import PhysicsResidualModel, engineer_physics_features


def inject_synthetic_fault(
    clean_drilling_df: pd.DataFrame,
    fault_type: str,
    start_idx: int = 40,
    duration_samples: int = 12,
    random_state: int = 42,
) -> pd.DataFrame:
    """Inject a controlled synthetic fault into a clean active-drilling sequence."""
    out = clean_drilling_df.copy().reset_index(drop=True)
    end_idx = min(len(out), start_idx + duration_samples)
    if end_idx <= start_idx:
        raise ValueError("start_idx and duration_samples must fit inside clean_drilling_df.")

    rng = np.random.default_rng(random_state)
    out["is_synthetic"] = False
    out.loc[start_idx : end_idx - 1, "is_synthetic"] = True

    if fault_type == "torque_step_stick_slip":
        # +45% torque surge with torsional oscillation
        base_t = out.loc[start_idx : end_idx - 1, "torque_nm"].to_numpy(dtype=float)
        osc = np.sin(np.arange(end_idx - start_idx) * 1.4) * (0.15 * np.maximum(base_t, 5_000.0))
        out.loc[start_idx : end_idx - 1, "torque_nm"] = base_t * 1.45 + 6_000.0 + osc
    elif fault_type == "rop_collapse_founder":
        # -65% ROP drop under sustained WOB/RPM -> severe MSE rise
        out.loc[start_idx : end_idx - 1, "rop_m_s"] = (
            out.loc[start_idx : end_idx - 1, "rop_m_s"].to_numpy(dtype=float) * 0.35
        ).clip(min=2e-4)
    elif fault_type == "frozen_sensor":
        # Flatlined/stuck torque & ROP channels
        out.loc[start_idx : end_idx - 1, "torque_nm"] = float(out.loc[start_idx, "torque_nm"])
        out.loc[start_idx : end_idx - 1, "rop_m_s"] = float(out.loc[start_idx, "rop_m_s"])
        out.loc[start_idx : end_idx - 1, "spp_pa"] = float(out.loc[start_idx, "spp_pa"])
    elif fault_type == "noise_spike":
        # High-variance sensor/hydraulic noise burst
        t_std = max(float(out["torque_nm"].std()), 2_000.0)
        p_std = max(float(out["spp_pa"].std()), 5e5) if "spp_pa" in out.columns else 5e5
        n_seg = end_idx - start_idx
        out.loc[start_idx : end_idx - 1, "torque_nm"] = np.clip(
            out.loc[start_idx : end_idx - 1, "torque_nm"].to_numpy(dtype=float)
            + rng.normal(0.0, 3.5 * t_std, size=n_seg),
            a_min=0.0,
            a_max=None,
        )
        if "spp_pa" in out.columns:
            out.loc[start_idx : end_idx - 1, "spp_pa"] = np.clip(
                out.loc[start_idx : end_idx - 1, "spp_pa"].to_numpy(dtype=float)
                + rng.normal(0.0, 3.5 * p_std, size=n_seg),
                a_min=0.0,
                a_max=None,
            )
    else:
        raise ValueError(f"Unknown synthetic fault_type '{fault_type}'.")

    return out


def run_synthetic_robustness_suite(
    clean_drilling_df: pd.DataFrame,
    detector: Any,
    residual_model: PhysicsResidualModel | None = None,
    prefix: str = "model",
    min_consecutive: int = 3,
    nominal_dt_sec: float = 10.0,
    random_state: int = 42,
) -> pd.DataFrame:
    """Evaluate detector recall & latency across 4 controlled synthetic fault scenarios."""
    fault_types = [
        "torque_step_stick_slip",
        "rop_collapse_founder",
        "frozen_sensor",
        "noise_spike",
    ]
    start_idx = min(40, max(5, len(clean_drilling_df) // 3))
    duration = min(15, max(5, len(clean_drilling_df) - start_idx - 2))

    rows: list[dict[str, Any]] = []
    for ftype in fault_types:
        injected = inject_synthetic_fault(
            clean_drilling_df,
            fault_type=ftype,
            start_idx=start_idx,
            duration_samples=duration,
            random_state=random_state,
        )
        # Recompute physics features, sensor QA flags & residuals on the injected test sequence
        injected = detect_frozen_sensors_and_spikes(injected)
        injected = engineer_physics_features(injected, rolling_window=18)
        if residual_model is not None:
            injected = residual_model.transform(injected)

        scored = detector.score_and_flag(injected, prefix=prefix)
        raw_flags = scored[f"{prefix}_is_anomaly"].to_numpy(dtype=bool)
        qa_flags = (
            scored["frozen_sensor_flag"].to_numpy(dtype=bool)
            | scored["sensor_spike_flag"].to_numpy(dtype=bool)
        )
        combined_flags = raw_flags | qa_flags
        kept_flags = apply_persistence_filter(
            combined_flags,
            operational_state=scored.get("operational_state"),
            min_consecutive=min_consecutive,
        )

        fault_mask = scored["is_synthetic"].to_numpy(dtype=bool)
        fault_indices = np.flatnonzero(fault_mask)
        detected_in_fault = kept_flags[fault_mask]
        recall_pct = 100.0 * float(detected_in_fault.mean()) if len(detected_in_fault) else 0.0

        # Detection latency from fault onset
        hit_rel = np.flatnonzero(detected_in_fault)
        latency_sec = float(hit_rel[0] * nominal_dt_sec) if len(hit_rel) > 0 else np.nan

        bg_mask = ~fault_mask
        bg_false_rate_pct = 100.0 * float(kept_flags[bg_mask].mean()) if np.any(bg_mask) else 0.0

        rows.append(
            {
                "fault_type": ftype,
                "is_synthetic": True,
                "injected_samples": int(len(fault_indices)),
                "detected_samples": int(detected_in_fault.sum()),
                "synthetic_recall_pct": round(recall_pct, 2),
                "detection_latency_sec": latency_sec,
                "background_alert_rate_pct": round(bg_false_rate_pct, 2),
            }
        )

    return pd.DataFrame(rows)
