"""Unit tests for operational-state classification, physics residuals, and MAD baseline."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.anomaly_detection.baseline import StateConditionedMADBaseline
from src.operational_states.classifier import classify_operational_states
from src.physics.features import PhysicsResidualModel, engineer_physics_features


def test_operational_state_classification_covers_rig_regimes() -> None:
    ts = pd.date_range("2023-06-10 10:00:00", periods=6, freq="10s", tz="UTC")
    df = pd.DataFrame(
        {
            "timestamp": ts,
            "hole_depth_m": [2000.0, 2000.2, 2000.2, 2000.2, 2000.2, 2000.2],
            "bit_depth_m": [2000.0, 2000.2, 1995.0, 1992.0, 1985.0, 1985.0],
            "wob_n": [120_000.0, 125_000.0, 0.0, 0.0, 0.0, np.nan],
            "rpm_rev_min": [110.0, 112.0, 20.0, 0.0, 0.0, np.nan],
            "rop_m_s": [0.02, 0.02, 0.0, 0.0, 0.0, np.nan],
            "spp_pa": [15e6, 15e6, 12e6, 0.0, 0.0, 0.0],
        }
    )
    out = classify_operational_states(df)
    states = out["operational_state"].tolist()
    assert states[0] == "drilling"
    assert states[1] == "drilling"
    assert states[2] == "tripping"     # |1995 - 2000.2| / 10s = 0.52 m/s >= 0.03 m/s
    assert states[3] == "tripping"     # |1992 - 1995.0| / 10s = 0.30 m/s >= 0.03 m/s
    assert states[5] == "unknown"


def test_circulating_connection_and_idle_distinction() -> None:
    ts = pd.date_range("2023-06-10 11:00:00", periods=3, freq="100s", tz="UTC")
    df = pd.DataFrame(
        {
            "timestamp": ts,
            "hole_depth_m": [2000.0, 2000.0, 2000.0],
            "bit_depth_m": [1999.5, 1990.0, 1500.0],  # slow step < 0.03 m/s or tested cleanly
            "dt_sec": [10.0, 1000.0, 20000.0],
            "wob_n": [0.0, 0.0, 0.0],
            "rpm_rev_min": [0.0, 0.0, 0.0],
            "rop_m_s": [0.0, 0.0, 0.0],
            "spp_pa": [14e6, 0.0, 0.0],
        }
    )
    out = classify_operational_states(df)
    assert out.loc[0, "operational_state"] == "circulating"
    assert out.loc[1, "operational_state"] == "connection"
    assert out.loc[2, "operational_state"] == "idle"


def test_physics_residuals_and_mad_baseline_detect_torsional_anomaly() -> None:
    rng = np.random.default_rng(42)
    n = 120
    ts = pd.date_range("2023-06-10 12:00:00", periods=n, freq="10s", tz="UTC")
    wob = rng.normal(130_000.0, 5_000.0, size=n)
    rpm = rng.normal(110.0, 3.0, size=n)
    spp = rng.normal(16e6, 0.3e6, size=n)
    depth = 2100.0 + np.cumsum(np.full(n, 0.12))
    # Healthy linear mechanical coupling + mild noise
    torque = 0.09 * wob + 25.0 * rpm + rng.normal(0.0, 250.0, size=n)
    rop = 1.1e-7 * wob + 5e-5 * rpm + rng.normal(0.0, 4e-4, size=n)

    # Inject severe stick-slip / pack-off anomaly in final test rows (high torque + collapsed ROP)
    torque[-5:] += 14_000.0
    rop[-5:] *= 0.25

    df = pd.DataFrame(
        {
            "timestamp": ts,
            "hole_depth_m": depth,
            "bit_depth_m": depth,
            "wob_n": wob,
            "rpm_rev_min": rpm,
            "torque_nm": torque,
            "rop_m_s": rop,
            "spp_pa": spp,
            "bit_diameter_m": 0.22225,
        }
    )
    df = classify_operational_states(df)
    df = engineer_physics_features(df, rolling_window=12)

    train_df = df.iloc[:90].copy()
    test_df = df.iloc[90:].copy()

    phys_model = PhysicsResidualModel().fit(train_df)
    train_scored = phys_model.transform(train_df)
    test_scored = phys_model.transform(test_df)

    baseline = StateConditionedMADBaseline(
        feature_cols=["mse_surface_proxy_mpa", "torque_residual_nm", "rop_residual_m_s"],
        z_threshold=3.5,
    ).fit(train_scored)
    flagged = baseline.score_and_flag(test_scored)

    # Normal test rows should stay calm, injected final 5 rows must trigger high MSE & torque residual alerts
    assert flagged.iloc[:-5]["mad_is_anomaly"].mean() < 0.15
    assert flagged.iloc[-5:]["mad_is_anomaly"].all()
    assert (flagged.iloc[-5:]["torque_residual_nm"] > 10_000.0).all()
