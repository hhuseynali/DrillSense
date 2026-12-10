# DrillSense

**Operational-state-conditioned, physics-informed machine learning for drilling anomaly detection.**

> *"How can physics-based drilling indicators and unsupervised machine learning be combined to identify abnormal drilling behavior under different operational conditions?"*

DrillSense is a reproducible research prototype and interactive Streamlit dashboard combining SI/UTC unit normalization, heuristic rig-state conditioning, Teale (1965) surface-derived Mechanical Specific Energy (MSE) proxy, leak-free `HuberRegressor` physics residuals, and comparative unsupervised anomaly detection (**Robust MAD**, **Isolation Forest**, **Local Outlier Factor**).

> **Scope Notice:** This project is a research and educational prototype validated on unlabeled geothermal drilling logs (**Utah FORGE Well 16B(78)-32**). It is **not** a real-time rig control system or a confirmed downhole failure diagnostic tool.

---

## Repository Structure

```text
DrillSense/
├── .streamlit/config.toml            # Streamlit client & headless configuration
├── CITATION.cff                      # Academic citation metadata (v1.0.0)
├── LICENSE                           # MIT License
├── pyproject.toml                    # Package & pytest configuration
├── requirements.txt                  # 8 GB RAM-friendly Python dependencies
├── requirements-deploy.txt           # Lean cloud runtime dependencies for Render
├── requirements-lock.txt             # Exact pinned environment lockfile
├── render.yaml                       # 1-click Render Blueprint deployment config
├── dashboard/
│   └── app.py                        # Week 3 Streamlit Replay Dashboard + CSV export
├── data/
│   ├── data_dictionary.csv           # Canonical SI schema & Pason field aliases
│   └── raw/README.md                 # Utah FORGE GDR 1516 download & license guide
├── docs/
│   ├── contribution_guide.md         # Branch strategy (main/develop/feature/*) & PR checklist
│   ├── dataset_card.md               # Well 16B(78)-32 provenance, SHA-256 & limitations
│   ├── demo_script.md                # 3-minute technical demo walkthrough
│   └── week1_architecture.md         # Data & physics pipeline architecture
├── notebooks/
│   ├── 01_initial_data_analysis.ipynb # Week 1 exploratory & physics data audit
│   └── 02_anomaly_experiments.ipynb   # Week 2/4 Experiments A–D & robustness notebook
├── reports/
│   ├── figures/                      # Publication-ready PNG figures (fig1–fig4)
│   ├── tables/                       # Week 2 CSV experiment & robustness tables
│   ├── technical_report.md           # Full 9-section Week 4 technical report
│   ├── week1_data_audit.md           # 746,904-row SI & operational-state audit
│   └── week2_experiments_report.md   # Experiments A–D benchmark report
├── research/
│   ├── literature_review.md          # Structured review of 5 core references
│   ├── methodology.md                # 5-layer physics-informed ML methodology
│   ├── problem_statement.md          # Engineering & ML problem formulation
│   ├── references.bib                # BibTeX bibliography
│   └── research_questions.md         # RQ1–RQ5 & experimental mapping
├── scripts/
│   ├── fetch_utah_forge.py           # Selective 8 GB RAM CSV->Parquet fetcher & audit
│   ├── generate_week4_figures.py     # Publication figure generator
│   └── run_week2_experiments.py      # Reproducible Experiments A–D runner
├── src/
│   ├── anomaly_detection/            # MAD baseline, Isolation Forest, LOF, persistence
│   ├── data_processing/              # Selective loader, SI units, audit, cleaning
│   ├── evaluation/                   # Unsupervised metrics & synthetic fault suite
│   ├── explainability/               # 6-field engineering alert explanations
│   ├── operational_states/           # 6-regime heuristic rig-state classifier
│   ├── physics/                      # Teale (1965) surface MSE proxy & Huber residuals
│   └── pipeline/                     # Decoupled end-to-end orchestration service
└── tests/                            # 18 automated pytest + Streamlit AppTest tests
```

---

## Key Benchmark Highlights (Utah FORGE Well 16B(78)-32)

- **8 GB RAM Optimization:** `1,734.83 MB` (`412`-column) raw Pason CSV compressed via selective column projection to `12.79 MB` Snappy Parquet (`746,904` rows, `10.0 s` cadence, `0` duplicate timestamps).
- **Operational-State Conditioning:** Active on-bottom `drilling` accounts for only **`6.70%`** (`138.94 hrs`) of the 86.5-day rig log (`idle` `54.20%`, `circulating` `25.83%`, `tripping` `8.30%`, `connection` `4.15%`, `unknown` `0.83%`).
- **Surface MSE Proxy Grounding:** Median active-drilling `mse_surface_proxy_mpa` is **`428.8 MPa`** (`~150.1 MPa` effective specific energy at $E_m=0.35$, matching Milford granitoid UCS), while sustained dysfunction events such as `EVT-0006` spike to **`6,642.8 MPa`** (`15.17x` state median).
- **Technical Report & Artifacts:** See [reports/technical_report.md](reports/technical_report.md), [docs/dataset_card.md](docs/dataset_card.md), and [docs/demo_script.md](docs/demo_script.md).

---

## Quick Start

```powershell
# 1. Create & activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
.\.venv\Scripts\pip.exe install -r requirements.txt

# 3. Run full test suite (18 tests)
.\.venv\Scripts\pytest.exe

# 4. Run Week 2 Experiments A–D (requires processed Parquet)
.\.venv\Scripts\python.exe scripts\run_week2_experiments.py

# 5. Launch interactive Streamlit Replay Dashboard (Azerbaijani UI)
.\.venv\Scripts\streamlit.exe run dashboard\app.py
```

---

## Deploy to Render (Free Cloud Hosting)

DrillSense includes `render.yaml`, `requirements-deploy.txt`, and a real 25,000-row Utah FORGE Well 16B(78)-32 cloud sample (`data/sample/utah_forge_16B_cloud_sample.parquet`, `0.84 MB`) for 1-click deployment on Render's Free Tier:

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/hhuseynali/DrillSense)

Or open directly: `https://render.com/deploy?repo=https://github.com/hhuseynali/DrillSense`

---

## License

Released under the [MIT License](LICENSE).
