# DrillSense — Week 2 Experiments Report (A–D, Explainability & Robustness)

- **Dataset:** Utah FORGE Well 16B(78)-32 (`746,904` rows, chronological 70% / 15% / 15% split)
- **Train / Val / Test:** `522,833` / `112,035` / `112,036` rows
- **Threshold Calibration:** Strict `5.0%` quantile on `val_df` (`0` leakage from `test_df`), followed by `min_consecutive=3` (`30 s`) persistence filtering.
- **Total Pipeline Runtime:** `38.60 s`

## 1. Unsupervised Experiment Comparison on Full-Campaign Test Partition (Post-TD)

| experiment | n_rows | n_alerts | alert_rate_pct | drilling_samples | drilling_alerts | drilling_alert_rate_pct | alerts_per_hour | transition_alert_share_pct | n_events | median_event_dur_sec | max_event_dur_sec |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Exp D0 — MAD Baseline (State-Cond + Physics) | 112036 | 5151 | 4.598 | 0 | 0 | 0.0 | 16.551 | 37.78 | 349 | 70.0 | 8210.0 |
| Exp A — Raw + Unconditioned IForest | 112036 | 3009 | 2.686 | 0 | 0 | 0.0 | 9.668 | 7.81 | 68 | 100.0 | 3030.0 |
| Exp B — Physics + Unconditioned IForest | 112036 | 164 | 0.146 | 0 | 0 | 0.0 | 0.527 | 20.73 | 32 | 30.0 | 280.0 |
| Exp C — State-Cond + Physics + IForest | 112036 | 3208 | 2.863 | 0 | 0 | 0.0 | 10.308 | 15.15 | 151 | 70.0 | 2980.0 |
| Exp D1 — State-Cond + Physics + LOF | 112036 | 8300 | 7.408 | 0 | 0 | 0.0 | 26.669 | 14.29 | 581 | 40.0 | 8790.0 |

## 1b. Pre-TD Active Drilling Campaign Test Partition (`95,194` rows, `3,075` active drilling)

| experiment | n_rows | n_alerts | alert_rate_pct | drilling_samples | drilling_alerts | drilling_alert_rate_pct | alerts_per_hour | transition_alert_share_pct | n_events | median_event_dur_sec | max_event_dur_sec |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Exp D0 — MAD Baseline (State-Cond + Physics) | 95194 | 742 | 0.779 | 3075 | 0 | 0.0 | 2.806 | 63.48 | 84 | 60.0 | 440.0 |
| Exp A — Raw + Unconditioned IForest | 95194 | 466 | 0.49 | 3075 | 415 | 13.496 | 1.762 | 16.52 | 45 | 70.0 | 470.0 |
| Exp B — Physics + Unconditioned IForest | 95194 | 1118 | 1.174 | 3075 | 1118 | 36.358 | 4.228 | 12.34 | 106 | 70.0 | 650.0 |
| Exp C — State-Cond + Physics + IForest | 95194 | 868 | 0.912 | 3075 | 143 | 4.65 | 3.283 | 47.24 | 193 | 40.0 | 240.0 |
| Exp D1 — State-Cond + Physics + LOF | 95194 | 7892 | 8.29 | 3075 | 44 | 1.431 | 29.846 | 4.16 | 321 | 50.0 | 29220.0 |

## 2. Pairwise Model Agreement on Active Drilling

| partition | model_a | model_b | jaccard_overlap | spearman_corr | intersection_count | union_count |
| --- | --- | --- | --- | --- | --- | --- |
| Validation active drilling (Test is 100% post-TD non-drilling) | Exp A (Raw IF) | Exp B (Phys IF) | 1.0 | 0.2331 | 3048 | 3048 |
| Validation active drilling (Test is 100% post-TD non-drilling) | Exp B (Phys IF) | Exp C (State IF) | 0.0374 | 0.6093 | 114 | 3048 |
| Validation active drilling (Test is 100% post-TD non-drilling) | Exp C (State IF) | Exp D1 (State LOF) | 0.0 | 0.0042 | 0 | 203 |
| Validation active drilling (Test is 100% post-TD non-drilling) | Exp C (State IF) | Exp D0 (MAD Base) | 0.0498 | 0.3241 | 114 | 2288 |
| Validation active drilling (Test is 100% post-TD non-drilling) | Exp D1 (State LOF) | Exp D0 (MAD Base) | 0.0389 | -0.299 | 89 | 2288 |

## 3. Controlled Synthetic Fault Robustness Suite (Explicitly Synthetic — Spec 10.3)

| fault_type | is_synthetic | injected_samples | detected_samples | synthetic_recall_pct | detection_latency_sec | background_alert_rate_pct | model |
| --- | --- | --- | --- | --- | --- | --- | --- |
| torque_step_stick_slip | True | 15 | 15 | 100.0 | 0.0 | 0.0 | Exp C — State-Cond IForest |
| rop_collapse_founder | True | 15 | 5 | 33.33 | 30.0 | 0.0 | Exp C — State-Cond IForest |
| frozen_sensor | True | 15 | 6 | 40.0 | 90.0 | 0.0 | Exp C — State-Cond IForest |
| noise_spike | True | 15 | 0 | 0.0 | nan | 0.0 | Exp C — State-Cond IForest |
| torque_step_stick_slip | True | 15 | 0 | 0.0 | nan | 0.0 | Exp D1 — State-Cond LOF |
| rop_collapse_founder | True | 15 | 0 | 0.0 | nan | 0.0 | Exp D1 — State-Cond LOF |
| frozen_sensor | True | 15 | 6 | 40.0 | 90.0 | 0.0 | Exp D1 — State-Cond LOF |
| noise_spike | True | 15 | 0 | 0.0 | nan | 0.0 | Exp D1 — State-Cond LOF |

## 4. Top Explained Active-Drilling Events (Exp C, Spec Section 11)

### EVT-0001 — 2023-07-03 08:53:30+00:00 -> 2023-07-03 08:54:10+00:00 (50 s)
- **Status:** Anomalous interval — engineering review recommended
- **Operational State:** `drilling` (`5` samples, peak score `0.1129`)
- **Evidence:** Surface MSE proxy 43.5 MPa (0.10x state median 437.8 MPa); Torque 5.62 kN·m below physics expectation; SPP 17.76 MPa (state median 11.90 MPa)
- **Interpretation:** unusual multivariate parameter combination relative to training baseline
- **Inspection Context:** Review lithology/bit-wear logs, WOB-RPM-SPP coupling, sensor QA, and 'drilling' regime stability

### EVT-0006 — 2023-07-03 14:20:20+00:00 -> 2023-07-03 14:21:50+00:00 (100 s)
- **Status:** Anomalous interval — engineering review recommended
- **Operational State:** `drilling` (`10` samples, peak score `0.102`)
- **Evidence:** Surface MSE proxy 6642.8 MPa (15.17x state median 437.8 MPa); Torque 2.78 kN·m above physics expectation; ROP 63.06 m/hr below physics expectation; SPP 17.99 MPa (state median 11.90 MPa)
- **Interpretation:** elevated specific energy expenditure / reduced rock-breaking efficiency; excessive torsional resistance (possible stick-slip, drag, or pack-off); impaired penetration efficiency (possible bit wear, balling, or harder rock)
- **Inspection Context:** Review lithology/bit-wear logs, WOB-RPM-SPP coupling, sensor QA, and 'drilling' regime stability

### EVT-0013 — 2023-07-03 21:46:20+00:00 -> 2023-07-03 21:47:40+00:00 (90 s)
- **Status:** Anomalous interval — engineering review recommended
- **Operational State:** `drilling` (`9` samples, peak score `0.1006`)
- **Evidence:** Surface MSE proxy 167.7 MPa (0.38x state median 437.8 MPa); Torque 13.84 kN·m above physics expectation; SPP 10.67 MPa (state median 11.90 MPa)
- **Interpretation:** excessive torsional resistance (possible stick-slip, drag, or pack-off)
- **Inspection Context:** Review lithology/bit-wear logs, WOB-RPM-SPP coupling, sensor QA, and 'drilling' regime stability

### EVT-0007 — 2023-07-03 15:26:50+00:00 -> 2023-07-03 15:27:30+00:00 (50 s)
- **Status:** Anomalous interval — engineering review recommended
- **Operational State:** `drilling` (`5` samples, peak score `0.098`)
- **Evidence:** Surface MSE proxy 3500.2 MPa (7.99x state median 437.8 MPa); Torque 5.63 kN·m above physics expectation; ROP 56.46 m/hr below physics expectation; SPP 18.20 MPa (state median 11.90 MPa)
- **Interpretation:** elevated specific energy expenditure / reduced rock-breaking efficiency; excessive torsional resistance (possible stick-slip, drag, or pack-off); impaired penetration efficiency (possible bit wear, balling, or harder rock)
- **Inspection Context:** Review lithology/bit-wear logs, WOB-RPM-SPP coupling, sensor QA, and 'drilling' regime stability

### EVT-0008 — 2023-07-03 15:32:30+00:00 -> 2023-07-03 15:33:10+00:00 (50 s)
- **Status:** Anomalous interval — engineering review recommended
- **Operational State:** `drilling` (`5` samples, peak score `0.0974`)
- **Evidence:** Surface MSE proxy 4402.5 MPa (10.06x state median 437.8 MPa); Torque 5.85 kN·m above physics expectation; ROP 58.67 m/hr below physics expectation; SPP 18.20 MPa (state median 11.90 MPa)
- **Interpretation:** elevated specific energy expenditure / reduced rock-breaking efficiency; excessive torsional resistance (possible stick-slip, drag, or pack-off); impaired penetration efficiency (possible bit wear, balling, or harder rock)
- **Inspection Context:** Review lithology/bit-wear logs, WOB-RPM-SPP coupling, sensor QA, and 'drilling' regime stability

## 5. Methodological Limitations
- No ground-truth failure/stuck-pipe labels exist in the public Utah FORGE Pason log; therefore, real-data metrics quantify alert behavior, state-transition suppression, and cross-model consistency rather than supervised Precision/Recall.
- Synthetic robustness scenarios (`is_synthetic=True`) test pipeline sensitivity to controlled perturbations and must not be reported as confirmed field-incident detections.
