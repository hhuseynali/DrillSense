"""Unit tests for Pason selective loading, Parquet streaming, cleaning, and splits."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.data_processing.audit import run_data_audit
from src.data_processing.cleaning import (
    chronological_split,
    clean_drilling_timeseries,
    clean_drilling_timeseries_with_log,
    detect_frozen_sensors_and_spikes,
)
from src.data_processing.loader import (
    convert_csv_to_parquet,
    load_drillsense_csv,
    load_drillsense_parquet,
)


def test_pason_loader_handles_split_date_time_sentinels_and_extra_columns(tmp_path: Path) -> None:
    """Verify selective loading ignores unused Pason channels and masks -999.25 sentinels."""
    csv_file = tmp_path / "utah_forge_sample.csv"
    df_raw = pd.DataFrame(
        {
            "YYYY/MM/DD": ["2023/06/10", "2023/06/10", "2023/06/10"],
            "HH:MM:SS": ["08:00:00", "08:00:10", "08:00:20"],
            "Hole Depth (feet)": [6100.0, 6100.2, 6100.4],
            "Bit Depth (feet)": [6100.0, 6100.2, 6100.4],
            "Rate Of Penetration (ft_per_hr)": [45.0, 0.0, -999.25],
            "Weight on Bit (klbs)": [30.0, 0.0, -999.25],
            "Rotary RPM (RPM)": [90.0, 0.0, 85.0],
            "Convertible Torque (kft_lb)": [11.5, 0.0, 12.0],
            "Standpipe Pressure (psi)": [2200.0, 1800.0, 2250.0],
            "Unused Channel 1": [1, 2, 3],
            "Unused Channel 2": [4, 5, 6],
        }
    )
    df_raw.to_csv(csv_file, index=False)

    loaded = load_drillsense_csv(csv_file, default_bit_diameter_in=8.75)
    assert "Unused Channel 1" not in loaded.columns
    assert len(loaded) == 3
    assert loaded.loc[1, "rop_m_s"] == 0.0  # Valid ROP=0 stop preserved
    assert np.isnan(loaded.loc[2, "rop_m_s"])  # -999.25 converted to NaN
    assert np.isnan(loaded.loc[2, "wob_n"])

    pq_file = tmp_path / "utah_forge_sample.parquet"
    convert_csv_to_parquet(csv_file, pq_file, chunksize=2)
    from_pq = load_drillsense_parquet(pq_file)
    assert len(from_pq) == 3
    assert from_pq.loc[1, "rop_m_s"] == 0.0


def test_cleaning_preserves_zero_rop_flags_gaps_and_clamps_drift() -> None:
    df = pd.DataFrame(
        {
            "timestamp": [
                "2023-06-10T08:00:10Z",
                "2023-06-10T08:00:00Z",  # out-of-order
                "2023-06-10T08:00:10Z",  # duplicate
                "2023-06-10T08:05:10Z",  # 300s gap (> 30s)
            ],
            "rop_m_s": [0.0, 0.015, 0.0, 0.012],
            "wob_n": [-200.0, 110_000.0, -200.0, -50_000.0],  # -200 N tare drift vs -50 kN glitch
            "rpm_rev_min": [0.0, 100.0, 0.0, 95.0],
            "torque_nm": [0.0, 14_000.0, 0.0, 13_500.0],
        }
    )
    cleaned = clean_drilling_timeseries(df, max_interp_gap_sec=30.0)
    assert len(cleaned) == 3
    assert cleaned["timestamp"].is_monotonic_increasing
    assert cleaned.loc[1, "rop_m_s"] == 0.0  # ROP=0 untouched
    assert cleaned.loc[1, "wob_n"] == 0.0  # minor tare drift clamped to 0
    assert np.isnan(cleaned.loc[2, "wob_n"])  # severe glitch masked to NaN
    assert bool(cleaned.loc[2, "sensor_glitch_flag"]) is True
    assert bool(cleaned.loc[2, "is_time_gap"]) is True

    audit = run_data_audit(cleaned)
    assert audit.duplicate_timestamps == 0
    assert audit.is_monotonic_time is True
    assert audit.gaps_over_60s == 1


def test_chronological_split_has_no_temporal_leakage() -> None:
    ts = pd.date_range("2023-06-10", periods=100, freq="10s", tz="UTC")
    df = pd.DataFrame({"timestamp": ts, "rop_m_s": np.linspace(0.01, 0.02, 100)})
    train, val, test = chronological_split(df, train_frac=0.70, val_frac=0.15)
    assert (len(train), len(val), len(test)) == (70, 15, 15)
    assert train["timestamp"].max() < val["timestamp"].min()
    assert val["timestamp"].max() < test["timestamp"].min()


def test_frozen_sensor_and_spike_watchdog_with_audit_log() -> None:
    n = 30
    ts = pd.date_range("2023-06-10 09:00:00", periods=n, freq="10s", tz="UTC")
    rng = np.random.default_rng(7)
    torque = rng.normal(14_000.0, 200.0, size=n)
    rop = rng.normal(0.015, 0.0005, size=n)
    # Inject 12 frozen samples in active drilling
    torque[10:22] = 14_000.0
    rop[10:22] = 0.015
    # Inject a sharp torque spike at index 26
    torque[26] = 45_000.0

    df = pd.DataFrame(
        {
            "timestamp": ts,
            "rop_m_s": rop,
            "rpm_rev_min": np.full(n, 100.0),
            "torque_nm": torque,
            "spp_pa": np.full(n, 15e6),
        }
    )
    cleaned, log = clean_drilling_timeseries_with_log(df)
    assert log["input_rows"] == n
    assert log["output_rows"] == n
    assert log["frozen_sensor_rows"] >= 2
    assert log["spike_rows"] >= 1
    assert bool(cleaned.loc[21, "frozen_sensor_flag"]) is True
    assert bool(cleaned.loc[26, "sensor_spike_flag"]) is True
