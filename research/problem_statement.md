# Problem Statement — DrillSense

Surface drilling logs (`WOB`, `RPM`, `Torque`, `ROP`, `SPP`, `Hook Load`, `Flow In`) are recorded continuously across heterogeneous rig activities: active on-bottom drilling, off-bottom circulation, pipe connections, tripping in/out of hole, and idle periods.

In real field datasets such as **Utah FORGE Well 16B(78)-32** (`746,904` 10-second records), non-drilling operations account for `93.30%` of total rig time (`87.71%` of rows have `ROP = 0`). Generic unsupervised anomaly detectors trained on raw surface telemetry without operational-state conditioning or physical energy context suffer from two complementary failure modes:

1. **Transition False Alerts:** Normal operational switches (e.g., pumps turning off during connections or pipe moving off bottom) trigger spurious anomaly alerts.
2. **Mechanical Blindness:** Raw-value models miss efficiency degradation where `WOB` and `RPM` appear nominal but `ROP` collapses relative to torsional energy input.

**DrillSense** addresses this problem by coupling coherent SI normalization, heuristic operational-state conditioning, Teale (1965) surface-derived Mechanical Specific Energy (`MSE`) proxy, and leak-free `HuberRegressor` physics residuals with unsupervised anomaly detection and 6-field engineering explainability.
