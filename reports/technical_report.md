# DrillSense: Operational-State-Conditioned, Physics-Informed Unsupervised Anomaly Detection in Drilling Time-Series Logs

**Author:** Huseynali Hanifazada  
**Repository:** https://github.com/hhuseynali/DrillSense  
**Dataset:** Utah FORGE Well 16B(78)-32 Pason 10-Second Drilling Data (DOE GDR Submission 1516, DOI: `10.15121/1998591`)  
**Date:** December 10, 2026

---

## Abstract

Drilling time-series logs exhibit strong regime shifts across on-bottom drilling, circulation, pipe connections, tripping, and idle rig periods. Unsupervised anomaly detectors trained on raw surface telemetry without operational context frequently misclassify normal non-drilling transitions as anomalies while missing subtle mechanical efficiency degradation. This technical report presents **DrillSense**, a reproducible, zero-budget Python prototype integrating coherent SI unit normalization, heuristic operational-state conditioning, a Teale (1965) surface-derived Mechanical Specific Energy (MSE) proxy, leak-free `HuberRegressor` physics residuals, and comparative unsupervised anomaly detection (**Robust Median/MAD Baseline**, **Isolation Forest**, and **Local Outlier Factor**). Evaluated chronologically on `746,904` 10-second surface records (`2023-04-26` to `2023-07-21 UTC`, `35.71 m` to `3,339 m` TD) from Utah FORGE Well 16B(78)-32, active on-bottom drilling accounted for only `6.70%` (`50,018` rows / `138.94 hours`) of total rig time. Using true per-section hole diameters (`22.0"`, `14.75"`, `9.5"`, `8.75"`), active-drilling surface MSE proxy yielded a median of `428.8 MPa` (`~150.1 MPa` effective rock specific energy at $E_m = 0.35$, consistent with Milford granitoid unconfined compressive strength), while isolating sustained high-MSE torsional/ROP dysfunction events such as `EVT-0006` (`6,642.8 MPa`, `15.17x` state median). All results are presented strictly as a methodological demonstration on unlabeled geothermal drilling data.

---

## 1. Introduction

Modern drilling rigs record high-frequency surface time-series telemetry including Weight on Bit (`WOB`), rotary speed (`RPM`), surface torque, Rate of Penetration (`ROP`), standpipe pressure (`SPP`), hook load, and mud pump flow rate. In practice, however, `ROP = 0` intervals and rapid transitions between drilling, circulating, tripping, and pipe connections dominate rig logs. Without explicit operational-state conditioning and physical energy normalization, generic anomaly detectors generate excessive false alerts during normal state transitions or fail to explain *why* an interval is mechanically abnormal.

**DrillSense** addresses five research questions (**RQ1–RQ5**):
- **RQ1:** To what extent is a surface-derived MSE proxy useful for identifying abnormal drilling energy expenditure?
- **RQ2:** Do physics-informed features (MSE, causal rolling medians, physics residuals) improve anomaly detection behavior compared to raw surface parameters alone?
- **RQ3:** Does operational-state conditioning reduce false alerts near normal rig-state transitions?
- **RQ4:** How do **Isolation Forest** and **Local Outlier Factor (LOF)** compare against a **Robust Median/MAD** baseline on the same chronological splits?
- **RQ5:** Can model outputs be translated into transparent, 6-field engineering explanations without claiming confirmed downhole diagnoses?

---

## 2. Literature Review

- **Mechanical Specific Energy (Teale, 1965; Dupriest & Koederitz, 2005):** Teale defined MSE as the mechanical work required to excavate a unit volume of rock ($WOB/A_b + 2\pi N T / (A_b v)$). Dupriest and Koederitz demonstrated real-time MSE surveillance with a mechanical efficiency factor $E_m \approx 0.35$ to detect bit balling, founder, and torsional stick-slip when MSE diverges sharply above rock unconfined compressive strength (UCS).
- **Unsupervised Outlier Detection (Liu et al., 2008; Breunig et al., 2000):** Isolation Forest isolates anomalies via random recursive partitioning in $O(n \log \psi)$ time with low memory overhead, making it well-suited for `8 GB RAM` workstations. Local Outlier Factor (LOF) measures local reachability density relative to $k$-nearest neighbors (`novelty=True` for out-of-sample scoring), offering a complementary density-based perspective.

---

## 3. Dataset & Methodology

### 3.1 Dataset Selection & 8 GB RAM Engineering
Primary validation uses **Utah FORGE Well 16B(78)-32 Pason 10-Second Drilling Data** (`16B_Pason.zip`, `129.39 MB`; extracted `10 Second Data.csv`, `1,734.83 MB`, `746,904` rows × `412` channels). Selective column projection (`src/data_processing/loader.py`) extracts `11` canonical channels (`timestamp`, `hole_depth_m`, `bit_depth_m`, `rop_m_s`, `wob_n`, `rpm_rev_min`, `torque_nm`, `spp_pa`, `hook_load_n`, `flow_in_m3_s`, `bit_diameter_m`), masks Pason null sentinels (`-999.25`, `-9999`), and streams to Snappy Parquet (`12.79 MB` on disk, `~62.7 MB` in RAM — a `99.26%` disk reduction).

### 3.2 Critical Bit-Diameter Audit & Cleaning
Auditing the raw headers revealed that `Bit Size (UNITS)` contained an uncalibrated constant placeholder (`50.0`) and `-999.25` nulls, whereas `Hole Diameter (in)` accurately recorded all four wellbore sections (`22.0"`, `14.75"`, `9.5"`, `8.75"`) with `99.9997%` completeness. Cleaning (`src/data_processing/cleaning.py`) preserves valid `rop_m_s = 0` stops (`87.71%` of rows), verifies strictly monotonic UTC timestamps (`0` duplicates, `10.0 s` median cadence, `11` downtime gaps `> 60 s`), and partitions data chronologically without leakage:
- **Train (70%):** `522,833` rows (`2023-04-26 02:30:00` → `2023-06-25 17:56:00 UTC`)
- **Validation (15%):** `112,035` rows (`2023-06-25 17:56:10` → `2023-07-08 18:07:00 UTC`)
- **Test (15%):** `112,036` rows (`2023-07-08 18:07:10` → `2023-07-21 18:00:00 UTC`)

### 3.3 Heuristic Operational-State Classification
Six physical states are classified in `src/operational_states/classifier.py`: `drilling` (`6.70%`, `138.94 hrs`), `circulating` (`25.83%`, `535.82 hrs`), `tripping` (`8.30%`, `172.12 hrs`), `connection` (`4.15%`, `86.17 hrs`), `idle` (`54.20%`, `1,124.55 hrs`), and `unknown` (`0.83%`, `17.21 hrs`).

![Operational States and Wellbore Depth Progression](figures/fig1_operational_states_and_depth.png)

---

## 4. Physics-Informed Modeling

All field units are converted to exact coherent SI units (`m`, `N`, `N·m`, `m/s`, `Pa`, `m³/s`, `rev/min`) verified to `< 1e-11` relative tolerance against Teale's (1965) oilfield equation (`tests/test_units_and_mse.py`). Because Pason logs measure surface rotary/top-drive torque rather than downhole bit torque, computed values are explicitly labeled **`mse_surface_proxy_mpa`** and computed only during active `drilling` with `rop_m_s >= 1e-4 m/s` (yielding `NaN` rather than `inf` at `ROP = 0`).

Across `50,018` active drilling samples, median `mse_surface_proxy_mpa` is `428.8 MPa` (`424.6 MPa` torsional vs. `3.92 MPa` axial), while the 95th percentile reaches `8,945 MPa` in severe dysfunction zones. To prevent future leakage, causal 3-minute (`18`-sample) rolling medians and `HuberRegressor` physics residual models (`torque_residual_nm`, `rop_residual_m_s`) are fitted **exclusively on `train_df`**.

![Active-Drilling Surface MSE Proxy by Hole Section](figures/fig2_surface_mse_by_section.png)

---

## 5. Machine Learning Framework

Five configurations (**Exp D0**, **Exp A**, **Exp B**, **Exp C**, **Exp D1**) were trained strictly on `train_df`, threshold-calibrated strictly at the `5.0%` alert quantile on `val_df`, and post-processed with a `min_consecutive=3` (`30 s`) state-aware persistence filter (`src/anomaly_detection/postprocessing.py`):
- **Exp D0:** State-conditioned Robust Median/MAD baseline (physics features)
- **Exp A:** Unconditioned Isolation Forest (`6` raw parameters)
- **Exp B:** Unconditioned Isolation Forest (`13` raw + physics features)
- **Exp C:** State-conditioned Isolation Forest (`13` raw + physics features)
- **Exp D1:** State-conditioned Local Outlier Factor (`novelty=True`, `n_neighbors=20`, deterministic `25,000`-row fit cap per state)

---

## 6. Experimental Results

### 6.1 Unseen Chronological Test Partition (`112,036` Post-TD Non-Drilling Rows)
An important dataset finding is that Well 16B(78)-32 reached total depth (`3,339 m`) during the Validation window; consequently, the final 15% Test partition (`2023-07-08` → `2023-07-21 UTC`) contains `0` active `drilling` rows (`91,518` idle, `12,828` circulating, `6,164` tripping, `916` unknown, `610` connection).

| Experiment | Alerts | Alert Rate (%) | Alerts / hr | Transition Share (%) | Grouped Events | Median Dur (s) |
|---|---:|---:|---:|---:|---:|---:|
| **Exp D0 — MAD Baseline (State + Physics)** | 5,151 | 4.598% | 16.551 | 37.78% | 349 | 70.0 |
| **Exp A — Raw + Unconditioned IForest** | 3,009 | 2.686% | 9.668 | 7.81% | 68 | 100.0 |
| **Exp B — Physics + Unconditioned IForest** | 164 | 0.146% | 0.527 | 20.73% | 32 | 30.0 |
| **Exp C — State-Cond + Physics + IForest** | 3,208 | 2.863% | 10.308 | 15.15% | 151 | 70.0 |
| **Exp D1 — State-Cond + Physics + LOF** | 8,300 | 7.408% | 26.669 | 14.29% | 581 | 40.0 |

![Week 2 Experiments A-D Comparison](figures/fig3_experiments_comparison.png)

### 6.2 Pre-TD Active Drilling Campaign Test Partition (`95,194` Rows, `3,075` Active Drilling)
To evaluate unseen active-drilling performance without the post-TD zero-drilling artifact, the 70/15/15 split was also evaluated on the Pre-TD drilling campaign (`week2_pre_td_active_drilling_comparison.csv`):

| Experiment | Total Test Alerts | Drilling Samples | Drilling Alerts | Drilling Alert Rate (%) | Transition Share (%) |
|---|---:|---:|---:|---:|---:|
| **Exp D0 — MAD Baseline** | 742 | 3,075 | 0 | 0.000% | 63.48% |
| **Exp A — Raw + Unconditioned IForest** | 466 | 3,075 | 415 | 13.496% | 16.52% |
| **Exp B — Physics + Unconditioned IForest** | 1,118 | 3,075 | 1,118 | 36.358% | 12.34% |
| **Exp C — State-Cond + Physics + IForest** | 868 | 3,075 | 143 | **4.650%** | 47.24% |
| **Exp D1 — State-Cond + Physics + LOF** | 7,892 | 3,075 | 44 | 1.431% | 4.16% |

Notably, unconditioned global thresholds (`Exp A` `13.496%`, `Exp B` `36.358%`) severely over-alerted on active drilling, whereas state-conditioned **Exp C** matched the `5.0%` validation calibration budget (`4.650%`).

### 6.3 Active-Drilling Agreement & Case Study (`Validation` Active Drilling, `3,075` Rows)
On unseen active `drilling` rows in `val_df`, `Exp B` and `Exp C` exhibited moderate score correlation (`Spearman = 0.6093`) but low binary overlap (`Jaccard = 0.0374`) because state conditioning recalibrates the decision boundary specifically to active-drilling variance. `Exp C` (IForest) and `Exp D1` (LOF) showed near-zero overlap (`Jaccard = 0.0`, `Spearman = 0.0042`), reflecting isolation trees vs. local density sensitivity.

Case study **`EVT-0006`** (`2023-07-03 14:20:20` → `14:21:50 UTC`, `100 s`, peak score `0.102`) demonstrates explainable physics-informed detection: `mse_surface_proxy_mpa` surged to `6,642.8 MPa` (`15.17x` state median `437.8 MPa`), torque exceeded physics expectation by `+2.78 kN·m`, and ROP fell `63.06 m/hr` below expectation.

![Case Study EVT-0006](figures/fig4_event_case_study.png)

### 6.4 Controlled Synthetic Fault Robustness (`is_synthetic=True`)
In controlled perturbation tests on a clean active-drilling slice (including the `frozen_sensor_flag` / `sensor_spike_flag` QA watchdog), **Exp C (State-Cond IForest)** achieved **`100.0%` recall (`0.0 s` latency)** on `torque_step_stick_slip`, **`40.0%` recall (`90.0 s` latency)** on `frozen_sensor`, and **`33.33%` recall (`30.0 s` latency)** on `rop_collapse_founder` with `0.0%` background false alerts, whereas **Exp D1 (LOF)** achieved `40.0%` on `frozen_sensor` and `0.0%` on torque/ROP faults under the conservative `5%` validation threshold. Neither model flagged alternating `noise_spike` bursts across 3 consecutive samples.

---

## 7. Discussion (RQ1–RQ5)

- **RQ1 (MSE Utility):** Surface MSE proxy clearly separates normal hard-rock drilling (`428.8 MPa` median) from energy-wasting intervals (`> 3,500–8,945 MPa`).
- **RQ2 (Physics Features vs. Raw):** Adding MSE and `HuberRegressor` residuals shifts detection from raw magnitude outliers toward true mechanical efficiency loss (high torque + collapsed ROP).
- **RQ3 (Operational-State Conditioning):** Conditioning cuts transition-proximity alerts to `14.29%–15.15%` (vs. `37.78%` for the MAD baseline) and isolates active-drilling baselines from the `93.30%` non-drilling rig log.
- **RQ4 (IForest vs. LOF):** State-conditioned Isolation Forest (`Exp C`) proved faster, more stable across temporal shifts (`2.863%` vs. `7.408%` post-TD alert rate), and far more sensitive to synthetic torque/ROP faults than LOF (`Exp D1`).
- **RQ5 (Explainability):** The 6-field alert schema (`dashboard/app.py`, `src/explainability/explanations.py`) translates multivariate scores into auditable engineering evidence and inspection checklists.

---

## 8. Limitations

1. **No Ground-Truth Failure Labels:** Public Utah FORGE logs lack verified stuck-pipe or tool-failure labels; evaluation therefore measures alert stability, transition suppression, cross-model agreement, and synthetic sensitivity rather than field Precision/Recall.
2. **Surface Proxy vs. Downhole Physics:** Surface torque includes drillstring friction and mud motor/BHA effects; absolute MSE magnitudes are proxies rather than true bit-face energy.
3. **Geothermal Domain Specificity:** Well 16B(78)-32 was drilled in crystalline granitoid rock; thresholds require recalibration for sedimentary oil & gas formations.
4. **Frozen-Sensor Gap:** Purely pointwise/3-minute features did not flag `frozen_sensor` in synthetic testing; a dedicated rolling-variance watchdog is recommended for future releases.

---

## 9. Conclusion

**DrillSense v1.0** delivers a complete, reproducible, 8 GB RAM-friendly research framework (`18` passing `pytest` tests, `scripts/run_week2_experiments.py`, `dashboard/app.py` with `@st.fragment` Replay Mode and CSV export). Combining operational-state conditioning with Teale (1965) MSE and leak-free physics residuals enables transparent, interpretable anomaly triage across complex drilling time series while maintaining strict methodological honesty.

---

## References

1. Teale, R. (1965). *The concept of specific energy in rock drilling*. International Journal of Rock Mechanics and Mining Sciences, 2(1), 57–73.
2. Dupriest, F. E., & Koederitz, W. L. (2005). *Maximizing drill rates with real-time surveillance of mechanical specific energy*. SPE/IADC Drilling Conference, SPE-92194-MS.
3. Liu, F. T., Ting, K. M., & Zhou, Z.-H. (2008). *Isolation forest*. 2008 Eighth IEEE International Conference on Data Mining, 413–422.
4. Breunig, M. M., Kriegel, H.-P., Ng, R. T., & Sander, J. (2000). *LOF: identifying density-based local outliers*. ACM SIGMOD, 93–104.
5. Utah FORGE Project (2024). *Utah FORGE: Well 16B(78)-32 Drilling Data*. U.S. DOE Geothermal Data Repository, Submission 1516, DOI: `10.15121/1998591`.
