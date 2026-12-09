# Raw Drilling Datasets (`data/raw/`)

Raw CSV / archive files are excluded from Git tracking via `.gitignore` to keep the repository lightweight.

## Primary Dataset: Utah FORGE Well 16B(78)-32 Pason Drilling Data

- **Source:** U.S. Department of Energy — Geothermal Data Repository (GDR) / OpenEI
- **Submission URL:** https://gdr.openei.org/submissions/1516
- **Nominal Resolution:** 10-second surface time-series records (~746,904 rows, ~143 raw Pason channels)
- **Expected Placement:**
  Place downloaded Pason CSV file(s) inside `data/raw/`, for example:
  `data/raw/utah_forge_16B_pason.csv`

## 8 GB RAM Workflow (Selective Loading + Parquet Conversion)

To prevent high memory usage on 8 GB RAM laptops:
1. `src.data_processing.loader.load_drillsense_csv()` reads **only** the required canonical drilling channels (`usecols`) and replaces Pason null sentinels (`-999.25`, `-9999`) on load.
2. `src.data_processing.loader.convert_csv_to_parquet()` streams large CSV files in chunks and writes compressed Parquet files to `data/processed/`.

## Methodological Scope Disclaimer

Utah FORGE Well 16B(78)-32 is a hard-rock geothermal well (granitoid basement). Findings validate the **DrillSense physics-informed anomaly detection methodology** and must not be generalized directly to sedimentary oil & gas formations without domain recalibration.
