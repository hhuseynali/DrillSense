# Data Quality Audit Report — Utah FORGE Well 16B(78)-32 (SI Cleaned & Enriched)

## 1. Dataset Overview & Temporal Integrity
- **Rows x Columns:** `746,904` x `31`
- **In-Memory Footprint:** `171.438 MB`
- **Time Window (UTC):** `2023-04-26T02:30:00+00:00` to `2023-07-21T18:00:00+00:00`
- **Monotonic Timestamp Order:** `True`
- **Duplicate Timestamps:** `0`
- **Nominal Sampling Interval (Median dt):** `10.0` s (95th pct: `10.0` s, max gap: `8260.0` s)
- **Time Gaps > 60 s:** `11`

## 2. Channel Completeness & Physical Range Summary

| Column | Dtype | Missing (%) | Min | Median | P95 | Max | Zero (%) | Negatives |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `timestamp` | `datetime64[us, UTC]` | 0.00% | - | - | - | - | - | 0 |
| `hole_depth_m` | `float64` | 0.00% | 35.71 | 3128 | 3337 | 3339 | 0.00% | 0 |
| `bit_depth_m` | `float64` | 0.00% | 0 | 1462 | 3180 | 3339 | 7.40% | 0 |
| `rop_m_s` | `float64` | 0.01% | 0 | 0 | 0.003872 | 0.3746 | 87.71% | 0 |
| `wob_n` | `float64` | 0.00% | 0 | 0 | 5.053e+05 | 1.006e+06 | 61.38% | 0 |
| `rpm_rev_min` | `float64` | 0.83% | 0 | 0.03 | 71.02 | 240.9 | 24.79% | 0 |
| `torque_nm` | `float64` | 0.81% | 0 | 0 | 3.266e+04 | 1.015e+05 | 79.27% | 0 |
| `spp_pa` | `float64` | 0.01% | 0 | 0 | 1.577e+07 | 3.184e+07 | 65.98% | 0 |
| `hook_load_n` | `float64` | 0.06% | 0 | 1.922e+05 | 1.149e+06 | 3.446e+06 | 1.32% | 0 |
| `flow_in_m3_s` | `float64` | 0.03% | 0 | 0 | 0.06087 | 0.1679 | 63.12% | 0 |
| `bit_diameter_m` | `float64` | 0.00% | 0.2223 | 0.2413 | 0.3746 | 0.5588 | 0.00% | 0 |
| `dt_sec` | `float64` | 0.00% | 10 | 10 | 10 | 8260 | 0.00% | 0 |
| `is_time_gap` | `bool` | 0.00% | - | - | - | - | - | 0 |
| `sensor_glitch_flag` | `bool` | 0.00% | - | - | - | - | - | 0 |
| `operational_state` | `str` | 0.00% | - | - | - | - | - | 0 |
| `bit_area_m2` | `float64` | 0.00% | 0.03879 | 0.04573 | 0.1102 | 0.2452 | 0.00% | 0 |
| `mse_axial_mpa` | `float64` | 93.30% | 0.03809 | 3.92 | 6.906 | 18.92 | 0.00% | 0 |
| `mse_torsional_mpa` | `float64` | 93.30% | 0 | 424.6 | 8944 | 2.593e+04 | 0.03% | 0 |
| `mse_surface_proxy_mpa` | `float64` | 93.30% | 0.456 | 428.8 | 8945 | 2.593e+04 | 0.00% | 0 |
| `rop_rolling_med_m_s` | `float64` | 0.00% | 0 | 0 | 0.003845 | 0.1453 | 87.65% | 0 |
| `torque_rolling_med_nm` | `float64` | 0.79% | 0 | 0 | 3.242e+04 | 4.824e+04 | 79.45% | 0 |
| `mse_rolling_med_mpa` | `float64` | 92.48% | 2.811 | 413 | 9112 | 2.239e+04 | 0.00% | 0 |
| `delta_torque_nm` | `float64` | 0.81% | -1.015e+05 | 0 | 165.4 | 9.333e+04 | 80.06% | 72953 |
| `delta_rop_m_s` | `float64` | 0.01% | -0.2114 | 0 | 8.467e-07 | 0.1785 | 88.74% | 42932 |
| `torque_per_rpm_nm` | `float64` | 79.89% | 0 | 435.5 | 948.1 | 1.364e+04 | 0.28% | 0 |
| `wob_per_rop_n_s_m` | `float64` | 90.22% | 0 | 6.051e+07 | 6.234e+08 | 4.412e+09 | 2.05% | 0 |
| `mse_deviation_ratio` | `float64` | 93.42% | -0.9979 | 0.003074 | 0.3618 | 73.44 | 0.90% | 22786 |
| `torque_expected_nm` | `float64` | 93.30% | 0 | 2.396e+04 | 3.343e+04 | 4.775e+04 | 0.77% | 0 |
| `torque_residual_nm` | `float64` | 93.30% | -3.541e+04 | 47.63 | 1.122e+04 | 3.456e+04 | 0.00% | 24897 |
| `rop_expected_m_s` | `float64` | 93.30% | 0 | 0.008395 | 0.01868 | 0.0231 | 0.02% | 0 |
| `rop_residual_m_s` | `float64` | 93.30% | -0.02268 | 4.37e-05 | 0.01178 | 0.1513 | 0.00% | 24720 |

## 3. Operational State Distribution

| Operational State | Sample Count | Share (%) | Estimated Duration (hrs) |
|---|---:|---:|---:|
| `idle` | 404,830 | 54.20% | 1124.55 |
| `circulating` | 192,896 | 25.83% | 535.82 |
| `tripping` | 61,965 | 8.30% | 172.12 |
| `drilling` | 50,018 | 6.70% | 138.94 |
| `connection` | 31,020 | 4.15% | 86.17 |
| `unknown` | 6,175 | 0.83% | 17.21 |

## 4. Leak-Free Chronological Split

- **Train (70%):** `522,833` rows (`2023-04-26 02:30:00+00:00` -> `2023-06-25 17:56:00+00:00`)
- **Validation (15%):** `112,035` rows (`2023-06-25 17:56:10+00:00` -> `2023-07-08 18:07:00+00:00`)
- **Test (15%):** `112,036` rows (`2023-07-08 18:07:10+00:00` -> `2023-07-21 18:00:00+00:00`)
- **Raw Selective Load Audit Rows:** `746,904` rows (`62.68 MB` in RAM)
