# DrillSense

**A physics-informed machine learning framework for drilling anomaly detection, combining drilling engineering indicators, operational-state classification, and explainable AI.**

---

## 1. Research Objective & Core Question

> *"How can physics-based drilling indicators and unsupervised machine learning be combined to identify abnormal drilling behavior under different operational conditions?"*

**DrillSense** integrates fundamental drilling engineering physics (surface-derived Mechanical Specific Energy proxy, axial/torsional efficiency ratios, and physics residuals) with operational-state conditioning (`drilling`, `circulating`, `connection`, `tripping`, `idle`) and unsupervised anomaly detection (**Robust Median/MAD Baseline**, **Isolation Forest**, and **Local Outlier Factor**).

## 2. Week 1 Infrastructure & Modules

```text
DrillSense/
├── data/
│   ├── raw/                        # Raw Pason CSV files (Utah FORGE Well 16B(78)-32)
│   ├── processed/                  # Compressed SI-normalized Parquet datasets
│   └── data_dictionary.csv         # Canonical schema, field aliases & SI conversions
├── docs/
│   └── week1_architecture.md       # Week 1 engineering & data pipeline specification
├── notebooks/
│   └── 01_initial_data_analysis.ipynb  # Week 1 exploratory & physics data audit notebook
├── scripts/
│   └── fetch_or_ audit_utah_forge.py   # CLI tool for Utah FORGE download / Week 1 audit
├── src/
│   ├── data_processing/            # Selective 8GB-RAM CSV/Parquet loader, SI units, audit & cleaning
│   ├── operational_states/         # Heuristic rig-state classifier (6 states)
│   ├── physics/                    # Teale (1965) surface MSE proxy & physics residuals
│   └── anomaly_detection/          # State-conditioned Robust MAD statistical baseline
├── tests/                          # Pytest suite (SI conversions, MSE dimensional parity, cleaning, states)
├── pyproject.toml
├── requirements.txt
├── LICENSE
└── README.md
```

## 3. Quick Start (Local 64-bit Python Virtual Environment)

```powershell
# 1. Create & activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies & editable package
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pip.exe install -e . --no-deps

# 3. Run unit tests
.\.venv\Scripts\pytest.exe

# 4. Launch Week 3 Streamlit Replay Dashboard
.\.venv\Scripts\streamlit.exe run dashboard\app.py
```

## 4. Research Scope & Methodological Notes

- **Surface-Derived MSE Proxy:** Because open Pason logs measure torque and RPM at the surface rather than downhole at the bit, DrillSense explicitly labels computed MSE values as `mse_surface_proxy_mpa` (uncorrected for drillstring friction unless a mechanical efficiency factor $E_m$ is specified).
- **Operational-State Conditioning:** Valid `ROP = 0` intervals represent non-drilling states (`circulating`, `connection`, `tripping`, `idle`) and are preserved rather than dropped or interpolated across long gaps.
- **Dataset Domain:** Primary validation uses **Utah FORGE Well 16B(78)-32** (hard-rock geothermal drilling data, DOE GDR Submission 1516). Results demonstrate methodological validity and require domain recalibration before deployment on sedimentary oil & gas wells.

## 5. License

Released under the [MIT License](LICENSE).
