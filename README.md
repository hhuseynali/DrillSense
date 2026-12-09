# DrillSense

### Physics-Informed Machine Learning for Drilling Anomaly Detection

**DrillSense** is a research-oriented project focused on developing a hybrid framework that combines drilling engineering principles, operational-state classification, and unsupervised machine learning to identify potentially abnormal drilling behavior.

The project aims to explore how physics-based indicators can improve anomaly detection under different drilling operational conditions.

> **Project Status:** Research and prototype development.

---

## Research Objective

Drilling operations generate large volumes of operational data. Identifying unusual behavior in these data streams can support operational awareness, early investigation, and more informed engineering decisions.

DrillSense investigates the combination of:

- Drilling engineering indicators
- Physics-informed feature engineering
- Operational-state classification
- Unsupervised machine learning
- Explainable anomaly detection

## Core Research Question

How can physics-based drilling indicators and unsupervised machine learning be combined to identify abnormal drilling behavior under different operational conditions?

## Methodology

The proposed framework consists of five main stages:

1. **Data Acquisition** – Obtain and inspect publicly available drilling datasets.
2. **Data Processing** – Clean, normalize, and validate operational parameters.
3. **Physics-Based Feature Engineering** – Calculate drilling indicators such as Mechanical Specific Energy (MSE), where input data and assumptions permit.
4. **Operational-State Classification** – Distinguish drilling, circulating, connection, tripping, idle, and unknown states.
5. **Anomaly Detection** – Evaluate unsupervised machine learning models and generate interpretable anomaly indicators.

## Technical Approach

| Component            | Proposed Technology |
| -------------------- | ------------------- |
| Programming          | Python              |
| Data Processing      | Pandas, NumPy       |
| Scientific Computing | SciPy               |
| Machine Learning     | Scikit-learn        |
| Visualization        | Matplotlib, Plotly  |
| Dashboard            | Streamlit           |
| Testing              | Pytest              |
| Version Control      | Git, GitHub         |

### Machine Learning Models

- Isolation Forest
- Local Outlier Factor (LOF)
- Robust statistical baseline using Median and MAD

### Physics-Informed Features

The project will investigate drilling parameters such as:

- Weight on Bit (WOB)
- Rate of Penetration (ROP)
- Rotary Speed (RPM)
- Torque
- Standpipe Pressure (SPP)
- Mechanical Specific Energy (MSE)

**MSE note:** MSE calculations depend on valid inputs, consistent units, and engineering assumptions. When surface measurements are used instead of actual bit-level measurements, the result will be treated as a surface-derived MSE proxy rather than true bit MSE.

## Dataset Strategy

The initial dataset candidate is:

**Utah FORGE – Well 16B(78)-32 Pason Drilling Data**

Source: [https://gdr.openei.org/submissions/1516](https://gdr.openei.org/submissions/1516)

The dataset will be inspected to verify available columns, sampling intervals, units, and licensing conditions before being used in experiments.

Dataset attribution and license requirements will be respected. Dataset licensing is separate from the software license of this repository.

## Research Experiments

The project plans to investigate the following configurations:

- **Experiment A:** Raw drilling parameters with Isolation Forest.
- **Experiment B:** Raw parameters and physics-informed features.
- **Experiment C:** Operational-state-conditioned anomaly detection.
- **Experiment D:** Comparison of Isolation Forest and LOF.

The experiments will use time-aware data splitting and leakage prevention.

Where verified ground-truth anomaly labels are unavailable, model performance will not be presented as conventional classification accuracy.

## Repository Structure

```text
DrillSense/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── README.md
│
├── notebooks/
│
├── src/
│   ├── data_processing/
│   ├── physics/
│   ├── operational_states/
│   ├── anomaly_detection/
│   └── visualization/
│
├── tests/
│
├── docs/
│
├── .gitignore
├── README.md
└── requirements.txt
```

*This represents the proposed project structure; directories and modules will be added during development.*

## Development Roadmap

- [ ] Dataset acquisition and inspection
- [ ] Data cleaning and unit normalization
- [ ] Physics-informed feature engineering
- [ ] MSE proxy implementation
- [ ] Operational-state classification
- [ ] Baseline anomaly detection
- [ ] Isolation Forest implementation
- [ ] LOF comparison
- [ ] Explainable anomaly reporting
- [ ] Interactive prototype dashboard
- [ ] Research evaluation and documentation

## Research Scope and Limitations

DrillSense is an experimental research prototype, not a certified drilling monitoring or well-control system.

Anomaly scores indicate unusual data patterns and do not independently establish equipment failure, well-control events, or drilling hazards.

The initial dataset is geothermal drilling data. Results must not be generalized to all oil and gas drilling environments without further validation.

## Project Team

**Huseynali Hanifazada** – Petroleum Engineering / Drilling Engineering Research

**Collaborator** – Software Engineering / Machine Learning Development

## License

The source code is intended to be distributed under the MIT License. Third-party datasets remain subject to their own licensing and attribution requirements.

---

**DrillSense — Connecting Drilling Engineering with Intelligent Data Analysis.**
