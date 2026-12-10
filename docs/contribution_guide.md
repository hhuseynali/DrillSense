# Contribution Guide — DrillSense

## 1. Branch Strategy (Spec Section 18.2)
- `main`: Stable, verified releases (`pytest` passing).
- `develop`: Integration branch for validated feature work.
- `feature/*`: Short-lived branches (e.g., `feature/physics-engine`, `feature/ml-models`, `feature/dashboard`) merged into `develop` via review before promotion to `main`.

## 2. Data & `.gitignore` Rules
- Never commit raw CSV/ZIP logs or processed `.parquet` files (`data/raw/*`, `data/processed/*` are gitignored).
- Document dataset provenance, license, and SHA-256 checksums in `docs/dataset_card.md` and `data/raw/README.md`.

## 3. Code Quality & Testing Checklist
- Keep engineering/ML logic in `src/` and UI rendering in `dashboard/app.py`.
- Run the full test suite before every commit:
  ```powershell
  .\.venv\Scripts\pytest.exe
  ```
- Reproduce experiments and figures cleanly with:
  ```powershell
  .\.venv\Scripts\python.exe scripts\run_week2_experiments.py
  .\.venv\Scripts\python.exe scripts\generate_week4_figures.py
  ```
