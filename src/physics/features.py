"""Physics-informed feature engineering and leak-free physics residual modeling."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler

from src.physics.mse import compute_bit_area_m2, compute_surface_mse_components_si


def engineer_physics_features(
    df: pd.DataFrame,
    rolling_window: int = 18,
    mechanical_efficiency: float = 1.0,
    min_rop_m_s: float = 1e-4,
    min_rpm_rev_min: float = 5.0,
) -> pd.DataFrame:
    """Compute DrillSense Layer-3 physics-informed indicators on SI-normalized data.

    Default `rolling_window=18` corresponds to 3 minutes at a nominal 10-second cadence.
    """
    out = df.copy()
    required = ["wob_n", "torque_nm", "rpm_rev_min", "rop_m_s", "bit_diameter_m"]
    for col in required:
        if col not in out.columns:
            raise ValueError(f"Missing required SI column '{col}' for physics feature engineering.")

    out["bit_area_m2"] = compute_bit_area_m2(out["bit_diameter_m"])

    mse_ax_pa, mse_tor_pa, mse_tot_pa = compute_surface_mse_components_si(
        wob_n=out["wob_n"],
        torque_nm=out["torque_nm"],
        rpm_rev_min=out["rpm_rev_min"],
        rop_m_s=out["rop_m_s"],
        bit_diameter_m=out["bit_diameter_m"],
        mechanical_efficiency=mechanical_efficiency,
        min_rop_m_s=min_rop_m_s,
    )

    # Mask MSE outside active drilling when operational_state is available
    if "operational_state" in out.columns:
        not_drilling = (out["operational_state"] != "drilling").to_numpy()
        mse_ax_pa = np.where(not_drilling, np.nan, mse_ax_pa)
        mse_tor_pa = np.where(not_drilling, np.nan, mse_tor_pa)
        mse_tot_pa = np.where(not_drilling, np.nan, mse_tot_pa)

    out["mse_axial_mpa"] = mse_ax_pa * 1e-6
    out["mse_torsional_mpa"] = mse_tor_pa * 1e-6
    out["mse_surface_proxy_mpa"] = mse_tot_pa * 1e-6

    # Causal rolling medians (no look-ahead / future leakage!)
    min_periods = max(1, min(3, rolling_window))
    out["rop_rolling_med_m_s"] = (
        out["rop_m_s"].rolling(window=rolling_window, min_periods=min_periods).median()
    )
    out["torque_rolling_med_nm"] = (
        out["torque_nm"].rolling(window=rolling_window, min_periods=min_periods).median()
    )
    out["mse_rolling_med_mpa"] = (
        out["mse_surface_proxy_mpa"]
        .rolling(window=rolling_window, min_periods=min_periods)
        .median()
    )

    # Short-term dynamic deltas & mechanical coupling ratios
    out["delta_torque_nm"] = out["torque_nm"].diff()
    out["delta_rop_m_s"] = out["rop_m_s"].diff()

    rotating = out["rpm_rev_min"] >= min_rpm_rev_min
    out["torque_per_rpm_nm"] = np.where(rotating, out["torque_nm"] / out["rpm_rev_min"], np.nan)

    making_hole = out["rop_m_s"] >= min_rop_m_s
    out["wob_per_rop_n_s_m"] = np.where(making_hole, out["wob_n"] / out["rop_m_s"], np.nan)

    valid_mse_med = out["mse_rolling_med_mpa"] > 0.0
    out["mse_deviation_ratio"] = np.where(
        valid_mse_med,
        (out["mse_surface_proxy_mpa"] - out["mse_rolling_med_mpa"]) / out["mse_rolling_med_mpa"],
        np.nan,
    )

    return out


@dataclass
class PhysicsResidualModel:
    """Leak-free robust physics residual estimator (r = y_actual - y_expected).

    Fitted strictly on active `drilling` records of the training partition:
    1. Torque response model: E[Torque | WOB, RPM, bit_depth_m]
       Positive residuals signal abnormal torsional resistance (stick-slip, pack-off, drag).
    2. Penetration response model: E[ROP | WOB, RPM, SPP]
       Negative residuals signal impaired drilling efficiency (bit wear/balling, founder).
    """

    min_train_samples: int = 20
    _torque_pipe: Pipeline | None = field(default=None, init=False, repr=False)
    _rop_pipe: Pipeline | None = field(default=None, init=False, repr=False)
    _torque_features: list[str] = field(default_factory=list, init=False)
    _rop_features: list[str] = field(default_factory=list, init=False)

    def fit(self, train_df: pd.DataFrame) -> "PhysicsResidualModel":
        """Fit expected torque and ROP response surfaces on active drilling training rows."""
        drill = (
            train_df[train_df["operational_state"] == "drilling"].copy()
            if "operational_state" in train_df.columns
            else train_df[train_df["rop_m_s"] > 1e-4].copy()
        )

        self._torque_features = [
            c for c in ["wob_n", "rpm_rev_min", "bit_depth_m"] if c in drill.columns
        ]
        self._rop_features = [
            c for c in ["wob_n", "rpm_rev_min", "spp_pa"] if c in drill.columns
        ]

        t_sub = drill[self._torque_features + ["torque_nm"]].dropna()
        if len(t_sub) >= self.min_train_samples:
            self._torque_pipe = Pipeline(
                [
                    ("scaler", RobustScaler()),
                    ("huber", HuberRegressor(max_iter=500)),
                ]
            )
            self._torque_pipe.fit(t_sub[self._torque_features], t_sub["torque_nm"])

        r_sub = drill[self._rop_features + ["rop_m_s"]].dropna()
        if len(r_sub) >= self.min_train_samples:
            self._rop_pipe = Pipeline(
                [
                    ("scaler", RobustScaler()),
                    ("huber", HuberRegressor(max_iter=500)),
                ]
            )
            self._rop_pipe.fit(r_sub[self._rop_features], r_sub["rop_m_s"])

        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Append expected values and physics residuals (`actual - expected`) to DataFrame."""
        out = df.copy()
        is_drill = (
            (out["operational_state"] == "drilling")
            if "operational_state" in out.columns
            else (out["rop_m_s"] > 1e-4)
        )

        out["torque_expected_nm"] = np.nan
        out["torque_residual_nm"] = np.nan
        if self._torque_pipe is not None and self._torque_features:
            valid_t = is_drill & out[self._torque_features + ["torque_nm"]].notna().all(axis=1)
            if valid_t.any():
                pred_t = np.clip(
                    self._torque_pipe.predict(out.loc[valid_t, self._torque_features]),
                    a_min=0.0,
                    a_max=None,
                )
                out.loc[valid_t, "torque_expected_nm"] = pred_t
                out.loc[valid_t, "torque_residual_nm"] = out.loc[valid_t, "torque_nm"] - pred_t

        out["rop_expected_m_s"] = np.nan
        out["rop_residual_m_s"] = np.nan
        if self._rop_pipe is not None and self._rop_features:
            valid_r = is_drill & out[self._rop_features + ["rop_m_s"]].notna().all(axis=1)
            if valid_r.any():
                pred_r = np.clip(
                    self._rop_pipe.predict(out.loc[valid_r, self._rop_features]),
                    a_min=0.0,
                    a_max=None,
                )
                out.loc[valid_r, "rop_expected_m_s"] = pred_r
                out.loc[valid_r, "rop_residual_m_s"] = out.loc[valid_r, "rop_m_s"] - pred_r

        return out
