"""Unit tests for Week 2 ML models, persistence filtering, explainability, and evaluation."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.anomaly_detection import (
    DrillSenseIsolationForest,
    DrillSenseLOF,
    apply_persistence_filter,
    group_anomaly_events,
)
from src.evaluation import (
    compute_model_agreement,
    compute_unsupervised_eval_metrics,
    run_synthetic_robustness_suite,
)
from src.explainability import compute_state_reference_stats, explain_anomaly_events
from src.operational_states import classify_operational_states
from src.physics import PhysicsResidualModel, engineer_physics_features


def _make_synthetic_rig_sequence(n_drill: int = 120, n_circ: int = 60, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n_total = n_drill + n_circ
    ts = pd.date_range("2023-06-15 00:00:00", periods=n_total, freq="10s", tz="UTC")

    wob = np.concatenate([rng.normal(125_000.0, 4_000.0, n_drill), np.zeros(n_circ)])
    rpm = np.concatenate([rng.normal(110.0, 2.5, n_drill), rng.normal(25.0, 1.0, n_circ)])
    spp = np.concatenate([rng.normal(16e6, 2.5e5, n_drill), rng.normal(12e6, 2.0e5, n_circ)])
    rop = np.concatenate([1.1e-7 * wob[:n_drill] + 4e-5 * rpm[:n_drill] + rng.normal(0.0, 3e-4, n_drill), np.zeros(n_circ)])
    torque = np.concatenate(
        [0.09 * wob[:n_drill] + 22.0 * rpm[:n_drill] + rng.normal(0.0, 250.0, n_drill), rng.normal(2_500.0, 100.0, n_circ)]
    )
    hole_depth = 2500.0 + np.cumsum(np.concatenate([np.full(n_drill, 0.12), np.zeros(n_circ)]))
    bit_depth = hole_depth.copy()
    bit_depth[n_drill:] -= 5.0  # off-bottom circulating

    df = pd.DataFrame(
        {
            "timestamp": ts,
            "hole_depth_m": hole_depth,
            "bit_depth_m": bit_depth,
            "wob_n": wob,
            "rpm_rev_min": rpm,
            "torque_nm": torque,
            "rop_m_s": rop,
            "spp_pa": spp,
            "hook_load_n": 9.5e5,
            "bit_diameter_m": 0.2413,
        }
    )
    df = classify_operational_states(df)
    df = engineer_physics_features(df, rolling_window=12)
    return df


def test_isolation_forest_and_lof_detect_sustained_anomaly_and_explain() -> None:
    train_df = _make_synthetic_rig_sequence(n_drill=140, n_circ=60, seed=11)
    val_df = _make_synthetic_rig_sequence(n_drill=90, n_circ=40, seed=22)
    test_df = _make_synthetic_rig_sequence(n_drill=90, n_circ=40, seed=33)

    # Inject a 6-sample torsional + ROP collapse anomaly in test drilling
    test_df.loc[50:55, "torque_nm"] += 18_000.0
    test_df.loc[50:55, "rop_m_s"] *= 0.25
    test_df = engineer_physics_features(test_df, rolling_window=12)

    phys = PhysicsResidualModel().fit(train_df)
    train_p = phys.transform(train_df)
    val_p = phys.transform(val_df)
    test_p = phys.transform(test_df)

    features = ["wob_n", "rpm_rev_min", "torque_nm", "rop_m_s", "mse_surface_proxy_mpa", "torque_residual_nm", "rop_residual_m_s"]

    iforest = DrillSenseIsolationForest(feature_cols=features, state_conditioned=True, target_val_alert_rate=0.05)
    iforest.fit(train_p)
    iforest.calibrate_threshold(val_p)
    scored_if = iforest.score_and_flag(test_p, prefix="iforest")

    lof = DrillSenseLOF(feature_cols=features, state_conditioned=True, n_neighbors=15, target_val_alert_rate=0.05)
    lof.fit(train_p)
    lof.calibrate_threshold(val_p)
    scored_both = lof.score_and_flag(scored_if, prefix="lof")

    assert scored_both.loc[50:55, "iforest_is_anomaly"].sum() >= 4
    assert scored_both.loc[50:55, "lof_is_anomaly"].sum() >= 4

    # Persistence filter removes 1-sample blips but preserves sustained runs
    scored_both["iforest_kept"] = apply_persistence_filter(
        scored_both["iforest_is_anomaly"], scored_both["operational_state"], min_consecutive=3
    )
    events = group_anomaly_events(scored_both, flag_col="iforest_kept", score_col="iforest_score")
    assert len(events) >= 1

    refs = compute_state_reference_stats(train_p)
    explained = explain_anomaly_events(scored_both, events, reference_stats=refs, top_k=5)
    for col in ["status", "time_window", "operational_state", "evidence", "interpretation", "inspection_context"]:
        assert col in explained.columns
    assert "MSE" in explained.iloc[0]["evidence"] or "Torque" in explained.iloc[0]["evidence"]

    metrics = compute_unsupervised_eval_metrics(scored_both, flag_col="iforest_kept", score_col="iforest_score")
    assert metrics["n_alerts"] >= 4
    assert metrics["n_events"] >= 1

    agree = compute_model_agreement(scored_both, "iforest_is_anomaly", "iforest_score", "lof_is_anomaly", "lof_score")
    assert agree["jaccard_overlap"] > 0.2
    assert agree["spearman_corr"] > 0.3


def test_persistence_filter_suppresses_isolated_blips_and_respects_state_boundary() -> None:
    raw = np.array([True, False, True, True, True, True, False, True, True])
    states = np.array(["drilling", "drilling", "drilling", "drilling", "circulating", "circulating", "drilling", "drilling", "drilling"])
    # Indices 2,3 are drilling (len 2 < 3), indices 4,5 are circulating (len 2 < 3) -> state boundary prevents merging!
    kept = apply_persistence_filter(raw, operational_state=states, min_consecutive=3)
    assert not kept.any()


def test_synthetic_robustness_suite_runs_cleanly() -> None:
    train_df = _make_synthetic_rig_sequence(n_drill=120, n_circ=0, seed=55)
    val_df = _make_synthetic_rig_sequence(n_drill=90, n_circ=0, seed=56)
    clean_test = _make_synthetic_rig_sequence(n_drill=80, n_circ=0, seed=57)

    phys = PhysicsResidualModel().fit(train_df)
    train_p = phys.transform(train_df)
    val_p = phys.transform(val_df)

    features = ["wob_n", "rpm_rev_min", "torque_nm", "rop_m_s", "mse_surface_proxy_mpa", "torque_residual_nm", "rop_residual_m_s"]
    iforest = DrillSenseIsolationForest(feature_cols=features, state_conditioned=True, target_val_alert_rate=0.05)
    iforest.fit(train_p)
    iforest.calibrate_threshold(val_p)

    rob = run_synthetic_robustness_suite(clean_test, detector=iforest, residual_model=phys, prefix="iforest")
    assert len(rob) == 4
    assert bool(rob["is_synthetic"].all()) is True
    assert rob.loc[rob["fault_type"] == "torque_step_stick_slip", "synthetic_recall_pct"].iloc[0] >= 50.0
    assert rob.loc[rob["fault_type"] == "rop_collapse_founder", "synthetic_recall_pct"].iloc[0] >= 50.0
    assert rob.loc[rob["fault_type"] == "frozen_sensor", "synthetic_recall_pct"].iloc[0] >= 30.0
