# Research Questions & Experimental Mapping

## Core Research Question
> *"How can physics-based drilling indicators and unsupervised machine learning be combined to identify abnormal drilling behavior under different operational conditions?"*

## Working Hypothesis
Integrating physics-informed drilling indicators (surface-derived MSE proxy and physics residuals) with operational-state-conditioned unsupervised machine learning produces more mechanically meaningful and transition-stable anomaly alerts than raw-parameter detectors. *(Treated strictly as a testable hypothesis, not a pre-proven claim.)*

## Research Questions (RQ1–RQ5)

| ID | Research Question | Experimental Evidence |
|---|---|---|
| **RQ1** | To what extent is a surface-derived MSE proxy useful in identifying abnormal drilling performance? | `01_initial_data_analysis.ipynb`, `reports/week1_data_audit.md`, `reports/figures/fig2_surface_mse_by_section.png` |
| **RQ2** | Do physics-informed features improve anomaly detection compared to raw surface parameters alone? | **Experiment A** (Raw IForest) vs. **Experiment B** (Raw + Physics IForest) |
| **RQ3** | Does operational-state conditioning reduce false alerts during normal rig-state transitions? | **Experiment B** (Unconditioned) vs. **Experiment C** (State-Conditioned) & `transition_alert_share_pct` |
| **RQ4** | How do Isolation Forest and Local Outlier Factor (LOF) compare on the selected dataset? | **Experiment C** (State-Cond IForest) vs. **Experiment D1** (State-Cond LOF) vs. **Exp D0** (MAD Baseline) |
| **RQ5** | Can model outputs be translated into transparent, engineering-grounded explanations? | 6-field alert cards in `src/explainability/explanations.py` & `dashboard/app.py` |
