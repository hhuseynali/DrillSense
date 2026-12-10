# DrillSense — 3-Minute Technical Demo Script

## 1. Problem & Research Framing (0:00 – 0:40)
- **Hook:** In real drilling logs (such as Utah FORGE Well 16B(78)-32, `746,904` 10-second records), active on-bottom drilling represents only **`6.70%`** of total rig time, while `93.30%` consists of circulating, tripping, connections, and idle periods.
- **Core Problem:** Unconditioned anomaly detectors treat normal operational transitions and `ROP = 0` intervals as abnormal, while raw-parameter models miss mechanical efficiency loss.
- **DrillSense Solution:** Combine SI unit normalization, heuristic operational-state conditioning, Teale (1965) surface-derived MSE proxy + `HuberRegressor` physics residuals, and unsupervised ML (`Isolation Forest`, `LOF`, `Robust MAD`) with transparent 6-field engineering explanations.

## 2. Live Dashboard Walkthrough (0:40 – 2:15)
Launch locally:
```powershell
.\.venv\Scripts\streamlit.exe run dashboard\app.py
```
1. **Sidebar Configuration:** Show optional Pason CSV upload, `Recent 150k rows` vs. `Full log` 8 GB RAM selector, model switcher (`Exp C`, `Exp D1`, `Exp D0`, `Exp A`), validation quantile budget (`5%`), and persistence filter (`3 samples = 30 s`).
2. **Overview & Timeline:** Highlight the 4 KPI cards, 3-panel Plotly telemetry (`Torque vs. Expected`, `ROP vs. Expected`, log-scale `Surface MSE Proxy` with diamond anomaly markers), and the operational-state table.
3. **Replay Mode:** Toggle **Auto-play replay** (`@st.fragment`), scrub the slider, and show how the advisory status banner updates live without blocking the UI.
4. **Explainable Alerts & Export:** Show a 6-field alert card (`Status`, `Time window`, `Operational state`, `Evidence`, `Interpretation`, `Inspection context`) and click **Download explained events CSV** (`FR-10`).

## 3. Key Quantitative Findings & Honest Scope (2:15 – 3:00)
- **Physical Grounding:** Median active-drilling surface MSE proxy across true per-section hole diameters (`22.0"`, `14.75"`, `9.5"`, `8.75"`) is `428.8 MPa` (~`150.1 MPa` at $E_m=0.35$, matching Milford granitoid UCS), while dysfunction events like `EVT-0006` spike to `6,642.8 MPa` (`15.17x` median).
- **Methodological Honesty:** No ground-truth failure labels exist in the public Pason log; Utah FORGE is a hard-rock geothermal well, so DrillSense is presented as a reproducible methodological prototype rather than a real-time rig control system.
