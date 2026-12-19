"""End-to-end DrillSense pipeline service decoupled from the Streamlit UI (Spec Section 14)."""

from __future__ import annotations

import io
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.anomaly_detection import (
    DrillSenseIsolationForest,
    DrillSenseLOF,
    StateConditionedMADBaseline,
    apply_persistence_filter,
    group_anomaly_events,
)
from src.data_processing import (
    DataAuditResult,
    chronological_split,
    clean_drilling_timeseries,
    detect_frozen_sensors_and_spikes,
    load_drillsense_csv,
    load_drillsense_parquet,
    run_data_audit,
)
from src.evaluation import compute_unsupervised_eval_metrics
from src.explainability import compute_state_reference_stats, explain_anomaly_events
from src.i18n import MODEL_LABELS_BY_LANG
from src.operational_states import (
    OperationalStateThresholds,
    classify_operational_states,
    summarize_operational_states,
)
from src.physics import PhysicsResidualModel, engineer_physics_features

RAW_FEATURES: list[str] = [
    "wob_n",
    "rpm_rev_min",
    "torque_nm",
    "rop_m_s",
    "spp_pa",
    "hook_load_n",
]

PHYSICS_FEATURES: list[str] = RAW_FEATURES + [
    "mse_surface_proxy_mpa",
    "torque_residual_nm",
    "rop_residual_m_s",
    "torque_per_rpm_nm",
    "mse_deviation_ratio",
    "delta_torque_nm",
    "delta_rop_m_s",
]

MODEL_LABELS: dict[str, str] = {
    "exp_c": "Exp C — State-conditioned physics + Isolation Forest",
    "exp_d1": "Exp D1 — State-conditioned physics + LOF",
    "exp_d0": "Exp D0 — State-conditioned physics + Robust MAD",
    "exp_a": "Exp A — Unconditioned raw + Isolation Forest",
}

MODEL_LABELS_AZ: dict[str, str] = {
    "exp_c": "Exp C — Vəziyyətə uyğun + Fizika + Isolation Forest",
    "exp_d1": "Exp D1 — Vəziyyətə uyğun + Fizika + LOF",
    "exp_d0": "Exp D0 — Vəziyyətə uyğun + Fizika + Robust MAD",
    "exp_a": "Exp A — Xam parametrlər + Isolation Forest",
}

DRILLING_PROFILES: dict[str, OperationalStateThresholds] = {
    "standard": OperationalStateThresholds(),
    "caspian_offshore": OperationalStateThresholds(
        min_wob_n=15_000.0,
        min_spp_pa=3.0e6,
        on_bottom_tol_m=2.0,
    ),
    "onshore_az": OperationalStateThresholds(
        min_wob_n=10_000.0,
        min_spp_pa=1.5e6,
        on_bottom_tol_m=1.5,
    ),
}


@dataclass
class PipelineBundle:
    """Complete outputs produced by the DrillSense end-to-end workflow."""

    scored_df: pd.DataFrame
    events_df: pd.DataFrame
    explained_events_df: pd.DataFrame
    metrics: dict[str, Any]
    audit: DataAuditResult
    state_summary: pd.DataFrame
    model_key: str
    model_label: str
    reference_stats: dict[str, dict[str, float]]


def load_enriched_or_csv(
    parquet_path: str | Path | None = None,
    uploaded_csv_bytes: bytes | None = None,
    default_bit_diameter_in: float = 8.75,
    max_rows: int | None = None,
) -> pd.DataFrame:
    """Load either an uploaded Pason CSV (bytes) or the local SI Parquet dataset."""
    if uploaded_csv_bytes is not None:
        buf = io.BytesIO(uploaded_csv_bytes)
        df = load_drillsense_csv(
            buf,
            normalize_si=True,
            default_bit_diameter_in=default_bit_diameter_in,
            nrows=max_rows,
        )
        return df

    if parquet_path is None:
        raise ValueError("Either parquet_path or uploaded_csv_bytes must be provided.")
    p = Path(parquet_path)
    if not p.exists():
        raise FileNotFoundError(f"Processed dataset not found: {p}")
    df = load_drillsense_parquet(p)
    if max_rows is not None and len(df) > max_rows:
        df = df.tail(max_rows).reset_index(drop=True)
    return df


def run_drillsense_pipeline(
    df_si: pd.DataFrame,
    model_key: str = "exp_c",
    target_val_alert_rate: float = 0.05,
    min_consecutive: int = 3,
    max_lof_fit_samples: int = 15_000,
    eval_partition: str = "val_and_test",
    lang: str = "en",
    profile_key: str = "standard",
) -> PipelineBundle:
    """Run cleaning, rig-state classification, physics features, ML scoring, and explainability.

    Parameters
    ----------
    df_si:
        SI-normalized drilling DataFrame.
    model_key:
        One of `'exp_c'`, `'exp_d1'`, `'exp_d0'`, `'exp_a'`.
    target_val_alert_rate:
        Validation quantile budget used to calibrate alert thresholds without test leakage.
    min_consecutive:
        Minimum consecutive anomalous samples required by persistence filter.
    max_lof_fit_samples:
        Deterministic subsample cap per state for LOF (keeps 8 GB RAM responsive).
    eval_partition:
        `'val_and_test'` (default, unseen 30% holding both active drilling and post-TD)
        or `'test_only'` (final 15%) or `'full'` (all rows, still fitted strictly on Train).
    profile_key:
        Operational threshold profile (`'standard'`, `'caspian_offshore'`, `'onshore_az'`).
    """
    if model_key not in MODEL_LABELS:
        raise ValueError(f"Unsupported model_key '{model_key}'. Choose from {list(MODEL_LABELS)}.")
    if profile_key not in DRILLING_PROFILES:
        raise ValueError(
            f"Unsupported profile_key '{profile_key}'. Choose from {list(DRILLING_PROFILES)}."
        )

    thresholds = DRILLING_PROFILES[profile_key]
    work = df_si.copy()
    if "dt_sec" not in work.columns:
        work = clean_drilling_timeseries(work, max_interp_gap_sec=30.0)
    if "frozen_sensor_flag" not in work.columns or "sensor_spike_flag" not in work.columns:
        work = detect_frozen_sensors_and_spikes(work)
    work["sensor_qa_flag"] = work["frozen_sensor_flag"].astype(bool) | work["sensor_spike_flag"].astype(bool)
    recompute_state = "operational_state" not in work.columns or profile_key != "standard"
    if recompute_state:
        work = classify_operational_states(work, thresholds=thresholds)
    if "mse_surface_proxy_mpa" not in work.columns or recompute_state:
        work = engineer_physics_features(work, rolling_window=18)

    audit = run_data_audit(work)
    state_summary = summarize_operational_states(work)

    train_df, val_df, test_df = chronological_split(work, train_frac=0.70, val_frac=0.15)

    if "torque_residual_nm" not in work.columns or "rop_residual_m_s" not in work.columns or recompute_state:
        phys = PhysicsResidualModel().fit(train_df)
        train_df = phys.transform(train_df)
        val_df = phys.transform(val_df)
        test_df = phys.transform(test_df)
        work = phys.transform(work)

    if eval_partition == "test_only" and len(test_df) > 0:
        eval_df = test_df.copy().reset_index(drop=True)
    elif eval_partition == "val_and_test" and (len(val_df) + len(test_df)) > 0:
        eval_df = pd.concat([val_df, test_df], ignore_index=True)
    else:
        eval_df = work.copy().reset_index(drop=True)

    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Skipping features without any observed values")

        if model_key == "exp_a":
            model = DrillSenseIsolationForest(
                feature_cols=RAW_FEATURES,
                state_conditioned=False,
                target_val_alert_rate=target_val_alert_rate,
                random_state=42,
            ).fit(train_df)
            model.calibrate_threshold(val_df)
            scored = model.score_and_flag(eval_df, prefix="anomaly")
            scored["primary_driver"] = "raw_multivariate"
        elif model_key == "exp_c":
            model = DrillSenseIsolationForest(
                feature_cols=PHYSICS_FEATURES,
                state_conditioned=True,
                target_val_alert_rate=target_val_alert_rate,
                random_state=42,
            ).fit(train_df)
            model.calibrate_threshold(val_df)
            scored = model.score_and_flag(eval_df, prefix="anomaly")
            scored["primary_driver"] = "physics_multivariate"
        elif model_key == "exp_d1":
            model = DrillSenseLOF(
                feature_cols=PHYSICS_FEATURES,
                state_conditioned=True,
                n_neighbors=20,
                max_fit_samples=max_lof_fit_samples,
                target_val_alert_rate=target_val_alert_rate,
                random_state=42,
            ).fit(train_df)
            model.calibrate_threshold(val_df)
            scored = model.score_and_flag(eval_df, prefix="anomaly")
            scored["primary_driver"] = "local_density_physics"
        else:
            mad = StateConditionedMADBaseline(feature_cols=PHYSICS_FEATURES, z_threshold=3.5).fit(train_df)
            val_scored = mad.score_and_flag(val_df)
            q = float(np.clip(1.0 - target_val_alert_rate, 0.5, 0.999))
            mad.z_threshold = float(np.nanquantile(val_scored["mad_anomaly_score"].to_numpy(), q))
            mad_eval = mad.score_and_flag(eval_df)
            scored = eval_df.copy()
            scored["anomaly_score"] = mad_eval["mad_anomaly_score"]
            scored["anomaly_is_anomaly"] = mad_eval["mad_is_anomaly"]
            scored["primary_driver"] = mad_eval["mad_top_driver"]

    scored["anomaly_kept"] = apply_persistence_filter(
        scored["anomaly_is_anomaly"],
        operational_state=scored["operational_state"],
        min_consecutive=min_consecutive,
    )

    metrics = compute_unsupervised_eval_metrics(
        scored,
        flag_col="anomaly_kept",
        score_col="anomaly_score",
    )
    events_df = group_anomaly_events(
        scored,
        flag_col="anomaly_kept",
        score_col="anomaly_score",
        driver_col="primary_driver",
    )
    refs = compute_state_reference_stats(train_df)
    explained_events_df = explain_anomaly_events(scored, events_df, reference_stats=refs, top_k=30, lang=lang)
    labels_map = MODEL_LABELS_BY_LANG.get(lang, MODEL_LABELS)

    return PipelineBundle(
        scored_df=scored,
        events_df=events_df,
        explained_events_df=explained_events_df,
        metrics=metrics,
        audit=audit,
        state_summary=state_summary,
        model_key=model_key,
        model_label=labels_map[model_key],
        reference_stats=refs,
    )
