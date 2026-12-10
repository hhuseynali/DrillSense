# Dataset Card — Utah FORGE Well 16B(78)-32 (Pason 10-Second Drilling Data)

## 1. Source & Provenance
- **Well / Project:** Utah FORGE (Frontier Observatory for Research in Geothermal Energy), Production Well **16B(78)-32** (Milford, Utah, USA)
- **Primary Source:** U.S. Department of Energy — Geothermal Data Repository (GDR), Submission **1516**
  - URL: https://gdr.openei.org/submissions/1516
  - DOI: `10.15121/1998591`
  - Archive used: `16B_Pason.zip` (`129.39 MB`) → extracted `10 Second Data.csv` (`1,734.83 MB`, locally stored as `data/raw/utah_forge_16B_pason_10s.csv`)
- **License & Attribution:** Listed on DOE GDR under **CC BY 4.0** (users should verify individual resource attribution requirements before redistribution). Raw and processed data files are excluded from Git tracking via `.gitignore`.

## 2. Temporal & Structural Profile
- **Raw Dimensions:** `746,904` rows × `412` Pason surface sensor channels
- **Time Window (UTC):** `2023-04-26T02:30:00Z` to `2023-07-21T18:00:00Z` (`~86.6` days)
- **Nominal Sampling Cadence:** `10.0` seconds (median and 95th-percentile `dt = 10.0 s`; `0` duplicate timestamps; `11` downtime gaps `> 60 s`, max gap `8,260 s`)
- **Measured Depth Coverage:** `35.71 m` to `3,339.0 m` TD
- **Wellbore Sections (`Hole Diameter (in)`):** `22.0 in` (`0.5588 m`), `14.75 in` (`0.3747 m`), `9.5 in` (`0.2413 m`), and `8.75 in` (`0.2223 m`)

## 3. Canonical SI Channels & Quality Notes
- **8 GB RAM Workflow:** Selective column projection (`usecols`) extracts `11` canonical channels (`timestamp`, `hole_depth_m`, `bit_depth_m`, `rop_m_s`, `wob_n`, `rpm_rev_min`, `torque_nm`, `spp_pa`, `hook_load_n`, `flow_in_m3_s`, `bit_diameter_m`) and streams to Snappy Parquet (`12.79 MB` on disk, `~62.7 MB` in RAM).
- **Null Sentinels:** Pason `-999.25` / `-9999` values are converted to `NaN` prior to unit normalization.
- **Bit Diameter Caveat:** The raw `Bit Size (UNITS)` channel contains an uncalibrated constant `50.0` / `-999.25`; DrillSense uses `Hole Diameter (in)` (`99.9997%` complete) for accurate cross-sectional area $A_b$.
- **Zero ROP Preservation:** `87.71%` of `rop_m_s` values equal `0.0`, representing valid non-drilling states (`idle`, `circulating`, `tripping`, `connection`) rather than missing data.

## 4. Verified File Checksums (SHA-256)

| File | Size (MB) | SHA-256 Checksum |
|---|---:|---|
| `data/raw/16B_Pason.zip` | 129.39 | `858a6eaf56c2cb3cbf45b59f431e59f82fc0ef2502ced244608d4d7b76ac54a2` |
| `data/raw/utah_forge_16B_pason_10s.csv` | 1,734.83 | `7764504c5b08c6be335732dcd4178cd8ed1de61d09d748cf91f30d512006f5ea` |
| `data/processed/utah_forge_16B_si.parquet` | 12.79 | `262455c4f145d8cf3932a98cd9d367828cfeeebfd9b1cc743c0a85a6f36e8570` |

## 5. Intended Use & Domain Limitations
- **Intended Use:** Methodological validation of physics-informed, operational-state-conditioned unsupervised drilling anomaly detection (Experiments A–D).
- **Not Intended For:** Direct deployment as a real-time rig control system, confirmed stuck-pipe/failure diagnosis (no ground-truth failure labels exist in the public log), or automatic generalization to sedimentary oil & gas wells without domain recalibration.
