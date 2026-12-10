"""Run DrillSense Week 2 Experiments A-D, model agreement, explainability, and synthetic robustness.

Usage:
    python scripts/run_week2_experiments.py
"""

from __future__ import annotations

import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message="Skipping features without any observed values")

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.anomaly_detection import (
    DrillSenseIsolationForest,
    DrillSenseLOF,
    StateConditionedMADBaseline,
    apply_persistence_filter,
    group_anomaly_events,
)
from src.data_processing import chronological_split, load_drillsense_parquet
from src.evaluation import (
    compute_model_agreement,
    compute_unsupervised_eval_metrics,
    run_synthetic_robustness_suite,
)
from src.explainability import compute_state_reference_stats, explain_anomaly_events
from src.physics import PhysicsResidualModel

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


def _df_to_markdown(df: pd.DataFrame) -> str:
    """Render a DataFrame as a clean GitHub-Flavored Markdown table without optional deps."""
    if len(df) == 0:
        return "_No rows._"
    headers = [str(c) for c in df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in df.iterrows():
        vals = [str(row[c]).replace("|", "\\|") for c in df.columns]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def _pick_clean_drilling_window(
    primary_df: pd.DataFrame,
    fallback_df: pd.DataFrame | None = None,
    min_len: int = 120,
) -> pd.DataFrame:
    """Find a contiguous active-drilling slice for controlled synthetic fault tests."""
    for candidate in (primary_df, fallback_df):
        if candidate is None or len(candidate) == 0:
            continue
        is_drill = (candidate["operational_state"] == "drilling").to_numpy()
        best_start, best_len = 0, 0
        i = 0
        n = len(is_drill)
        while i < n:
            if not is_drill[i]:
                i += 1
                continue
            j = i + 1
            while j < n and is_drill[j]:
                j += 1
            if (j - i) > best_len:
                best_start, best_len = i, j - i
            i = j
        if best_len >= 40:
            end = min(best_start + max(min_len, 80), best_start + best_len)
            return candidate.iloc[best_start:end].copy().reset_index(drop=True)
    raise RuntimeError("No contiguous active-drilling window (>= 40 rows) found.")


def main() -> None:
    t0 = time.perf_counter()
    parquet_path = PROJECT_ROOT / "data" / "processed" / "utah_forge_16B_week1_enriched.parquet"
    if not parquet_path.exists():
        raise FileNotFoundError(
            f"Missing {parquet_path}. Run scripts/fetch_utah_forge.py first."
        )

    print(f"Loading enriched SI Parquet: {parquet_path}")
    df = load_drillsense_parquet(parquet_path)
    train_df, val_df, test_df = chronological_split(df, train_frac=0.70, val_frac=0.15)
    print(f"Split sizes -> Train: {len(train_df):,} | Val: {len(val_df):,} | Test: {len(test_df):,}")

    tables_dir = PROJECT_ROOT / "reports" / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    reports_dir = PROJECT_ROOT / "reports"

    eval_df = test_df.copy()
    exp_rows: list[dict] = []

    # 1. Exp D0: State-Conditioned Robust Median/MAD Baseline (calibrated at 5% on val_df)
    print("Running Exp D0: State-Conditioned Robust MAD Baseline...")
    mad = StateConditionedMADBaseline(feature_cols=PHYSICS_FEATURES, z_threshold=3.5).fit(train_df)
    val_mad = mad.score_and_flag(val_df)
    val_q95 = float(np.nanquantile(val_mad["mad_anomaly_score"].to_numpy(), 0.95))
    mad.z_threshold = val_q95
    scored_mad = mad.score_and_flag(eval_df)
    eval_df["exp_d0_score"] = scored_mad["mad_anomaly_score"]
    eval_df["exp_d0_raw_flag"] = scored_mad["mad_is_anomaly"]
    eval_df["exp_d0_driver"] = scored_mad["mad_top_driver"]
    eval_df["exp_d0_flag"] = apply_persistence_filter(
        eval_df["exp_d0_raw_flag"], eval_df["operational_state"], min_consecutive=3
    )
    m_d0 = compute_unsupervised_eval_metrics(eval_df, "exp_d0_flag", "exp_d0_score")
    exp_rows.append({"experiment": "Exp D0 — MAD Baseline (State-Cond + Physics)", **m_d0})

    # 2. Exp A: Unconditioned Raw Parameters + Isolation Forest
    print("Running Exp A: Unconditioned Raw + Isolation Forest...")
    exp_a = DrillSenseIsolationForest(
        feature_cols=RAW_FEATURES, state_conditioned=False, target_val_alert_rate=0.05, random_state=42
    ).fit(train_df)
    exp_a.calibrate_threshold(val_df)
    scored_a = exp_a.score_and_flag(eval_df, prefix="exp_a")
    eval_df["exp_a_score"] = scored_a["exp_a_score"]
    eval_df["exp_a_flag"] = apply_persistence_filter(
        scored_a["exp_a_is_anomaly"], eval_df["operational_state"], min_consecutive=3
    )
    m_a = compute_unsupervised_eval_metrics(eval_df, "exp_a_flag", "exp_a_score")
    exp_rows.append({"experiment": "Exp A — Raw + Unconditioned IForest", **m_a})

    # 3. Exp B: Unconditioned Raw + Physics + Isolation Forest
    print("Running Exp B: Unconditioned Physics + Isolation Forest...")
    exp_b = DrillSenseIsolationForest(
        feature_cols=PHYSICS_FEATURES, state_conditioned=False, target_val_alert_rate=0.05, random_state=42
    ).fit(train_df)
    exp_b.calibrate_threshold(val_df)
    scored_b = exp_b.score_and_flag(eval_df, prefix="exp_b")
    eval_df["exp_b_score"] = scored_b["exp_b_score"]
    eval_df["exp_b_flag"] = apply_persistence_filter(
        scored_b["exp_b_is_anomaly"], eval_df["operational_state"], min_consecutive=3
    )
    m_b = compute_unsupervised_eval_metrics(eval_df, "exp_b_flag", "exp_b_score")
    exp_rows.append({"experiment": "Exp B — Physics + Unconditioned IForest", **m_b})

    # 4. Exp C: State-Conditioned + Physics + Isolation Forest
    print("Running Exp C: State-Conditioned Physics + Isolation Forest...")
    exp_c = DrillSenseIsolationForest(
        feature_cols=PHYSICS_FEATURES, state_conditioned=True, target_val_alert_rate=0.05, random_state=42
    ).fit(train_df)
    exp_c.calibrate_threshold(val_df)
    scored_c = exp_c.score_and_flag(eval_df, prefix="exp_c")
    eval_df["exp_c_score"] = scored_c["exp_c_score"]
    eval_df["exp_c_flag"] = apply_persistence_filter(
        scored_c["exp_c_is_anomaly"], eval_df["operational_state"], min_consecutive=3
    )
    m_c = compute_unsupervised_eval_metrics(eval_df, "exp_c_flag", "exp_c_score")
    exp_rows.append({"experiment": "Exp C — State-Cond + Physics + IForest", **m_c})

    # 5. Exp D1: State-Conditioned + Physics + Local Outlier Factor (novelty=True)
    print("Running Exp D1: State-Conditioned Physics + LOF...")
    exp_d1 = DrillSenseLOF(
        feature_cols=PHYSICS_FEATURES,
        state_conditioned=True,
        n_neighbors=20,
        max_fit_samples=25_000,
        target_val_alert_rate=0.05,
        random_state=42,
    ).fit(train_df)
    exp_d1.calibrate_threshold(val_df)
    scored_d1 = exp_d1.score_and_flag(eval_df, prefix="exp_d1")
    eval_df["exp_d1_score"] = scored_d1["exp_d1_score"]
    eval_df["exp_d1_flag"] = apply_persistence_filter(
        scored_d1["exp_d1_is_anomaly"], eval_df["operational_state"], min_consecutive=3
    )
    m_d1 = compute_unsupervised_eval_metrics(eval_df, "exp_d1_flag", "exp_d1_score")
    exp_rows.append({"experiment": "Exp D1 — State-Cond + Physics + LOF", **m_d1})

    comp_df = pd.DataFrame(exp_rows).drop(columns=["state_alert_counts"])
    comp_csv = tables_dir / "week2_experiment_comparison.csv"
    comp_df.to_csv(comp_csv, index=False)

    # Pairwise agreement on active drilling (Test if available, else unseen Val drilling)
    test_drill = eval_df[eval_df["operational_state"] == "drilling"].copy()
    if len(test_drill) >= 30:
        drill_eval_df = test_drill
        drill_partition_label = "Test active drilling"
    else:
        val_scored = val_df.copy()
        val_scored["exp_d0_score"] = val_mad["mad_anomaly_score"]
        val_scored["exp_d0_driver"] = val_mad["mad_top_driver"]
        val_scored["exp_d0_flag"] = apply_persistence_filter(
            val_mad["mad_is_anomaly"], val_scored["operational_state"], min_consecutive=3
        )
        for name_p, mod in [("exp_a", exp_a), ("exp_b", exp_b), ("exp_c", exp_c), ("exp_d1", exp_d1)]:
            sc = mod.score_and_flag(val_scored, prefix=name_p)
            val_scored[f"{name_p}_score"] = sc[f"{name_p}_score"]
            val_scored[f"{name_p}_flag"] = apply_persistence_filter(
                sc[f"{name_p}_is_anomaly"], val_scored["operational_state"], min_consecutive=3
            )
        drill_eval_df = val_scored[val_scored["operational_state"] == "drilling"].copy()
        drill_partition_label = "Validation active drilling (Test is 100% post-TD non-drilling)"

    pairs = [
        ("Exp A (Raw IF)", "exp_a_flag", "exp_a_score", "Exp B (Phys IF)", "exp_b_flag", "exp_b_score"),
        ("Exp B (Phys IF)", "exp_b_flag", "exp_b_score", "Exp C (State IF)", "exp_c_flag", "exp_c_score"),
        ("Exp C (State IF)", "exp_c_flag", "exp_c_score", "Exp D1 (State LOF)", "exp_d1_flag", "exp_d1_score"),
        ("Exp C (State IF)", "exp_c_flag", "exp_c_score", "Exp D0 (MAD Base)", "exp_d0_flag", "exp_d0_score"),
        ("Exp D1 (State LOF)", "exp_d1_flag", "exp_d1_score", "Exp D0 (MAD Base)", "exp_d0_flag", "exp_d0_score"),
    ]
    agree_rows = []
    for name_a, fa, sa, name_b, fb, sb in pairs:
        ag = compute_model_agreement(drill_eval_df, fa, sa, fb, sb)
        agree_rows.append({"partition": drill_partition_label, "model_a": name_a, "model_b": name_b, **ag})
    agree_df = pd.DataFrame(agree_rows)
    agree_csv = tables_dir / "week2_model_agreement.csv"
    agree_df.to_csv(agree_csv, index=False)

    # Explain top 15 active-drilling anomaly events from Exp C
    event_source = eval_df if len(test_drill) >= 30 else drill_eval_df.reset_index(drop=True)
    events_c = group_anomaly_events(
        event_source,
        flag_col="exp_c_flag",
        score_col="exp_c_score",
        driver_col="exp_d0_driver",
    )
    drill_events_c = events_c[events_c["operational_state"] == "drilling"].copy()
    refs = compute_state_reference_stats(train_df)
    explained_df = explain_anomaly_events(event_source, drill_events_c, reference_stats=refs, top_k=15)
    explained_csv = tables_dir / "week2_top_explained_events.csv"
    explained_df.to_csv(explained_csv, index=False)

    # Controlled Synthetic Fault Robustness Suite (Spec Section 10.3)
    print("Running controlled synthetic fault robustness suite...")
    clean_slice = _pick_clean_drilling_window(test_df, fallback_df=val_df, min_len=120)
    phys_model = PhysicsResidualModel().fit(train_df)
    rob_c = run_synthetic_robustness_suite(
        clean_slice, detector=exp_c, residual_model=phys_model, prefix="exp_c", min_consecutive=3
    )
    rob_c["model"] = "Exp C — State-Cond IForest"
    rob_d1 = run_synthetic_robustness_suite(
        clean_slice, detector=exp_d1, residual_model=phys_model, prefix="exp_d1", min_consecutive=3
    )
    rob_d1["model"] = "Exp D1 — State-Cond LOF"
    rob_df = pd.concat([rob_c, rob_d1], ignore_index=True)
    rob_csv = tables_dir / "week2_synthetic_robustness.csv"
    rob_df.to_csv(rob_csv, index=False)

    # Pre-TD Active Drilling Campaign 70/15/15 Chronological Evaluation
    print("Running Pre-TD Active Drilling Campaign 70/15/15 split...")
    drill_indices = np.flatnonzero((df["operational_state"] == "drilling").to_numpy())
    last_drill_idx = int(drill_indices[-1])
    pre_td_df = df.iloc[: last_drill_idx + 1].copy().reset_index(drop=True)
    pt_train, pt_val, pt_test = chronological_split(pre_td_df, train_frac=0.70, val_frac=0.15)
    pt_eval = pt_test.copy()
    pt_rows: list[dict] = []

    pt_mad = StateConditionedMADBaseline(feature_cols=PHYSICS_FEATURES, z_threshold=3.5).fit(pt_train)
    pt_val_mad = pt_mad.score_and_flag(pt_val)
    pt_mad.z_threshold = float(np.nanquantile(pt_val_mad["mad_anomaly_score"].to_numpy(), 0.95))
    pt_sc_mad = pt_mad.score_and_flag(pt_eval)
    pt_eval["pt_d0_score"] = pt_sc_mad["mad_anomaly_score"]
    pt_eval["pt_d0_flag"] = apply_persistence_filter(pt_sc_mad["mad_is_anomaly"], pt_eval["operational_state"], min_consecutive=3)
    pt_rows.append({"experiment": "Exp D0 — MAD Baseline (State-Cond + Physics)", **compute_unsupervised_eval_metrics(pt_eval, "pt_d0_flag", "pt_d0_score")})

    for exp_name, feats, state_cond, prefix in [
        ("Exp A — Raw + Unconditioned IForest", RAW_FEATURES, False, "pt_a"),
        ("Exp B — Physics + Unconditioned IForest", PHYSICS_FEATURES, False, "pt_b"),
        ("Exp C — State-Cond + Physics + IForest", PHYSICS_FEATURES, True, "pt_c"),
    ]:
        mod = DrillSenseIsolationForest(feature_cols=feats, state_conditioned=state_cond, target_val_alert_rate=0.05, random_state=42).fit(pt_train)
        mod.calibrate_threshold(pt_val)
        sc = mod.score_and_flag(pt_eval, prefix=prefix)
        pt_eval[f"{prefix}_score"] = sc[f"{prefix}_score"]
        pt_eval[f"{prefix}_flag"] = apply_persistence_filter(sc[f"{prefix}_is_anomaly"], pt_eval["operational_state"], min_consecutive=3)
        pt_rows.append({"experiment": exp_name, **compute_unsupervised_eval_metrics(pt_eval, f"{prefix}_flag", f"{prefix}_score")})

    pt_lof = DrillSenseLOF(feature_cols=PHYSICS_FEATURES, state_conditioned=True, n_neighbors=20, max_fit_samples=25_000, target_val_alert_rate=0.05, random_state=42).fit(pt_train)
    pt_lof.calibrate_threshold(pt_val)
    sc_pt_lof = pt_lof.score_and_flag(pt_eval, prefix="pt_d1")
    pt_eval["pt_d1_score"] = sc_pt_lof["pt_d1_score"]
    pt_eval["pt_d1_flag"] = apply_persistence_filter(sc_pt_lof["pt_d1_is_anomaly"], pt_eval["operational_state"], min_consecutive=3)
    pt_rows.append({"experiment": "Exp D1 — State-Cond + Physics + LOF", **compute_unsupervised_eval_metrics(pt_eval, "pt_d1_flag", "pt_d1_score")})

    pt_comp_df = pd.DataFrame(pt_rows).drop(columns=["state_alert_counts"])
    pt_comp_csv = tables_dir / "week2_pre_td_active_drilling_comparison.csv"
    pt_comp_df.to_csv(pt_comp_csv, index=False)

    elapsed = time.perf_counter() - t0
    report_path = reports_dir / "week2_experiments_report.md"
    lines = [
        "# DrillSense — Week 2 Experiments Report (A–D, Explainability & Robustness)",
        "",
        f"- **Dataset:** Utah FORGE Well 16B(78)-32 (`{len(df):,}` rows, chronological 70% / 15% / 15% split)",
        f"- **Train / Val / Test:** `{len(train_df):,}` / `{len(val_df):,}` / `{len(test_df):,}` rows",
        "- **Threshold Calibration:** Strict `5.0%` quantile on `val_df` (`0` leakage from `test_df`), followed by `min_consecutive=3` (`30 s`) persistence filtering.",
        f"- **Total Pipeline Runtime:** `{elapsed:.2f} s`",
        "",
        "## 1. Unsupervised Experiment Comparison on Full-Campaign Test Partition (Post-TD)",
        "",
        _df_to_markdown(comp_df),
        "",
        f"## 1b. Pre-TD Active Drilling Campaign Test Partition (`{len(pt_test):,}` rows, `{int(pt_comp_df['drilling_samples'].iloc[0]):,}` active drilling)",
        "",
        _df_to_markdown(pt_comp_df),
        "",
        "## 2. Pairwise Model Agreement on Active Drilling",
        "",
        _df_to_markdown(agree_df),
        "",
        "## 3. Controlled Synthetic Fault Robustness Suite (Explicitly Synthetic — Spec 10.3)",
        "",
        _df_to_markdown(rob_df),
        "",
        "## 4. Top Explained Active-Drilling Events (Exp C, Spec Section 11)",
        "",
    ]
    if len(explained_df) > 0:
        for _, r in explained_df.head(5).iterrows():
            lines.extend(
                [
                    f"### {r['event_id']} — {r['time_window']}",
                    f"- **Status:** {r['status']}",
                    f"- **Operational State:** `{r['operational_state']}` (`{int(r['n_samples'])}` samples, peak score `{r['peak_score']}`)",
                    f"- **Evidence:** {r['evidence']}",
                    f"- **Interpretation:** {r['interpretation']}",
                    f"- **Inspection Context:** {r['inspection_context']}",
                    "",
                ]
            )
    else:
        lines.append("No active-drilling events exceeded the persistence threshold in the test partition.\n")

    lines.extend(
        [
            "## 5. Methodological Limitations",
            "- No ground-truth failure/stuck-pipe labels exist in the public Utah FORGE Pason log; therefore, real-data metrics quantify alert behavior, state-transition suppression, and cross-model consistency rather than supervised Precision/Recall.",
            "- Synthetic robustness scenarios (`is_synthetic=True`) test pipeline sensitivity to controlled perturbations and must not be reported as confirmed field-incident detections.",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Week 2 report saved -> {report_path} (completed in {elapsed:.2f}s)")


if __name__ == "__main__":
    main()
