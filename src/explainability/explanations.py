"""Engineering explainability for DrillSense anomaly events (Spec Section 11)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def compute_state_reference_stats(
    train_df: pd.DataFrame,
    state_col: str = "operational_state",
) -> dict[str, dict[str, float]]:
    """Compute per-state training medians used as transparent physical reference baselines."""
    channels = [
        "rop_m_s",
        "torque_nm",
        "mse_surface_proxy_mpa",
        "wob_n",
        "rpm_rev_min",
        "spp_pa",
        "torque_residual_nm",
        "rop_residual_m_s",
    ]
    refs: dict[str, dict[str, float]] = {}
    if state_col not in train_df.columns:
        refs["_all"] = {
            c: float(train_df[c].median())
            for c in channels
            if c in train_df.columns and train_df[c].notna().any()
        }
        return refs

    for st, group in train_df.groupby(state_col, dropna=False):
        refs[str(st)] = {
            c: float(group[c].median())
            for c in channels
            if c in group.columns and group[c].notna().any()
        }
    return refs


def explain_anomaly_events(
    df: pd.DataFrame,
    events_df: pd.DataFrame,
    reference_stats: dict[str, dict[str, float]] | None = None,
    top_k: int = 20,
) -> pd.DataFrame:
    """Attach structured 6-field engineering explanations (Spec Section 11) to anomaly events.

    Fields added:
        - `status`: Advisory label (never claims confirmed failure).
        - `time_window`: Formatted UTC start -> end window and duration.
        - `operational_state`: Classified rig regime during the event.
        - `evidence`: Quantified deviations vs. reference medians / physics residuals.
        - `interpretation`: Engineering hypothesis (never a control command).
        - `inspection_context`: Recommended engineering checks (formation, WOB-RPM, sensor QA).
    """
    if len(events_df) == 0:
        return events_df.copy()

    work = df.reset_index(drop=True)
    refs = reference_stats or compute_state_reference_stats(work)

    ordered = events_df.sort_values(["peak_score", "n_samples"], ascending=[False, False]).head(top_k).copy()
    records: list[dict[str, Any]] = []

    for _, evt in ordered.iterrows():
        s_idx = int(evt["start_idx"])
        e_idx = int(evt["end_idx"])
        seg = work.iloc[s_idx : e_idx + 1]
        st = str(evt["operational_state"])
        st_ref = refs.get(st, refs.get("_all", {}))

        evidences: list[str] = []
        interpretations: list[str] = []

        # 1. Surface MSE proxy deviation
        if "mse_surface_proxy_mpa" in seg.columns and seg["mse_surface_proxy_mpa"].notna().any():
            seg_mse = float(seg["mse_surface_proxy_mpa"].median())
            ref_mse = st_ref.get("mse_surface_proxy_mpa")
            if ref_mse and ref_mse > 0:
                ratio = seg_mse / ref_mse
                evidences.append(f"Surface MSE proxy {seg_mse:.1f} MPa ({ratio:.2f}x state median {ref_mse:.1f} MPa)")
                if ratio >= 1.5:
                    interpretations.append("elevated specific energy expenditure / reduced rock-breaking efficiency")
            else:
                evidences.append(f"Surface MSE proxy median {seg_mse:.1f} MPa")

        # 2. Torque & torque residual
        if "torque_residual_nm" in seg.columns and seg["torque_residual_nm"].notna().any():
            t_res = float(seg["torque_residual_nm"].median())
            if abs(t_res) > 1500.0:
                direction = "above" if t_res > 0 else "below"
                evidences.append(f"Torque {abs(t_res) * 1e-3:.2f} kN·m {direction} physics expectation")
                if t_res > 0:
                    interpretations.append("excessive torsional resistance (possible stick-slip, drag, or pack-off)")
        elif "torque_nm" in seg.columns and seg["torque_nm"].notna().any():
            seg_t = float(seg["torque_nm"].median())
            ref_t = st_ref.get("torque_nm")
            if ref_t is not None and abs(seg_t - ref_t) > 1000.0:
                direction = "above" if seg_t > ref_t else "below"
                evidences.append(f"Surface torque {seg_t * 1e-3:.2f} kN·m ({direction} median {ref_t * 1e-3:.2f} kN·m)")

        # 3. ROP & ROP residual
        if "rop_residual_m_s" in seg.columns and seg["rop_residual_m_s"].notna().any():
            r_res = float(seg["rop_residual_m_s"].median())
            if r_res < -5e-4:
                evidences.append(f"ROP {abs(r_res) * 3600.0:.2f} m/hr below physics expectation")
                interpretations.append("impaired penetration efficiency (possible bit wear, balling, or harder rock)")
        elif "rop_m_s" in seg.columns and seg["rop_m_s"].notna().any():
            seg_r = float(seg["rop_m_s"].median())
            ref_r = st_ref.get("rop_m_s")
            if ref_r and ref_r > 1e-4 and seg_r < 0.7 * ref_r:
                evidences.append(f"ROP {seg_r * 3600.0:.2f} m/hr vs. state median {ref_r * 3600.0:.2f} m/hr")

        # 4. SPP & WOB context
        if "spp_pa" in seg.columns and seg["spp_pa"].notna().any():
            seg_spp = float(seg["spp_pa"].median())
            ref_spp = st_ref.get("spp_pa")
            if ref_spp and abs(seg_spp - ref_spp) > 1.0e6:
                evidences.append(f"SPP {seg_spp * 1e-6:.2f} MPa (state median {ref_spp * 1e-6:.2f} MPa)")

        if not evidences:
            evidences.append(f"Multivariate score {float(evt['peak_score']):.3f} exceeded state-calibrated threshold")
        if not interpretations:
            interpretations.append("unusual multivariate parameter combination relative to training baseline")

        row_dict = evt.to_dict()
        row_dict.update(
            {
                "status": "Anomalous interval — engineering review recommended",
                "time_window": f"{evt['start_time']} -> {evt['end_time']} ({float(evt['duration_sec']):.0f} s)",
                "evidence": "; ".join(evidences),
                "interpretation": "; ".join(dict.fromkeys(interpretations)),
                "inspection_context": (
                    f"Review lithology/bit-wear logs, WOB-RPM-SPP coupling, sensor QA, and '{st}' regime stability"
                ),
            }
        )
        records.append(row_dict)

    return pd.DataFrame(records)
