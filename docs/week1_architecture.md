# DrillSense — Week 1 Technical Architecture & Data Pipeline Guide

## 1. Week 1 Objectives

1. **Reproducible Python Infrastructure:** Modular package structure (`src/data_processing`, `src/operational_states`, `src/physics`, `src/anomaly_detection`) backed by `pytest` automated verification and optimized for **8 GB RAM** workstations.
2. **Coherent SI & UTC Normalization:** Eliminate mixed oilfield units (`ft`, `klbs`, `kft-lb`, `ft/hr`, `psi`, `gpm`, `in`) prior to physics calculations so dimensional consistency holds to machine precision.
3. **Physics-Preserving Cleaning & Operational-State Conditioning:** Preserve `ROP = 0` non-drilling states (`circulating`, `connection`, `tripping`, `idle`), prevent interpolation across rig downtime gaps (`> 30 s`), and mask Pason null sentinels (`-999.25`).
4. **Surface-Derived MSE Proxy & Physics Residuals:** Implement Teale (1965) MSE in exact SI units (`Pa` / `MPa`) and fit leak-free `HuberRegressor` physics residual baselines exclusively on the chronological 70% training partition.

## 2. Data Flow Pipeline

```text
Raw Pason CSV (Utah FORGE 16B(78)-32, ~143 cols)
   │  [src.data_processing.loader] -> Header scan + selective usecols (~11 cols) + Parquet compression
   ▼
SI + UTC Normalized Table (m, N, N·m, m/s, Pa, m³/s, rev/min)
   │  [src.data_processing.audit & cleaning] -> Sentinel masking, monotonic UTC sort, preserve ROP=0
   ▼
Rig-State Conditioned Log (drilling | circulating | connection | tripping | idle | unknown)
   │  [src.physics.mse & features] -> Surface MSE proxy (MPa), causal 3-min rolling medians, Huber residuals
   ▼
Chronological Split (70% Train / 15% Val / 15% Test) -> Ready for Week 1 EDA & Week 2 Experiments A–D
```
