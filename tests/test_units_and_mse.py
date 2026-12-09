"""Unit tests verifying SI conversions and Teale (1965) MSE dimensional parity."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from src.data_processing.units import (
    ft_to_m,
    ftlbf_to_nm,
    gpm_to_m3s,
    in_to_m,
    kftlbf_to_nm,
    klbf_to_n,
    lbf_to_n,
    normalize_dataframe_to_si,
    psi_to_pa,
    rop_fthr_to_ms,
)
from src.physics.mse import (
    compute_bit_area_m2,
    compute_surface_mse_si,
    compute_teale_mse_field_psi,
)


def test_exact_teale_1965_field_vs_si_parity() -> None:
    """Prove SI MSE [Pa] matches Teale (1965) field formula [psi] * PSI_TO_PA to machine precision."""
    wob_klbf = 32.5
    torque_kftlbf = 14.2
    rpm = 115.0
    rop_fthr = 68.0
    bit_in = 8.75
    eff = 0.35

    mse_psi = compute_teale_mse_field_psi(
        wob_lbf=wob_klbf * 1000.0,
        torque_ftlbf=torque_kftlbf * 1000.0,
        rpm=rpm,
        rop_fthr=rop_fthr,
        bit_diameter_in=bit_in,
        mechanical_efficiency=eff,
    )
    expected_pa = psi_to_pa(mse_psi)

    actual_pa = compute_surface_mse_si(
        wob_n=klbf_to_n(wob_klbf),
        torque_nm=kftlbf_to_nm(torque_kftlbf),
        rpm_rev_min=rpm,
        rop_m_s=rop_fthr_to_ms(rop_fthr),
        bit_diameter_m=in_to_m(bit_in),
        mechanical_efficiency=eff,
        as_mpa=False,
    )

    assert math.isclose(actual_pa, expected_pa, rel_tol=1e-11)


def test_mse_returns_nan_when_rop_is_zero() -> None:
    """Ensure non-drilling rows with ROP = 0 return NaN instead of +-inf."""
    rop_arr = np.array([0.0, 1e-6, 0.01])
    mse_mpa = compute_surface_mse_si(
        wob_n=np.array([0.0, 50_000.0, 120_000.0]),
        torque_nm=np.array([0.0, 5_000.0, 15_000.0]),
        rpm_rev_min=np.array([0.0, 80.0, 120.0]),
        rop_m_s=rop_arr,
        bit_diameter_m=in_to_m(8.75),
        min_rop_m_s=1e-4,
        as_mpa=True,
    )
    assert np.isnan(mse_mpa[0])
    assert np.isnan(mse_mpa[1])
    assert np.isfinite(mse_mpa[2]) and mse_mpa[2] > 0.0


def test_bit_area_rejects_non_positive_diameter() -> None:
    with pytest.raises(ValueError, match="strictly positive"):
        compute_bit_area_m2(0.0)


def test_normalize_dataframe_to_si_schema() -> None:
    raw = pd.DataFrame(
        {
            "timestamp": ["2024-05-01 12:00:00"],
            "hole_depth_ft": [5000.0],
            "bit_depth_ft": [5000.0],
            "rop_fthr": [60.0],
            "wob_klbf": [25.0],
            "rpm": [100.0],
            "torque_kftlbf": [12.0],
            "spp_psi": [2500.0],
            "hook_load_klbf": [180.0],
            "flow_in_gpm": [500.0],
            "bit_diameter_in": [12.25],
        }
    )
    si = normalize_dataframe_to_si(raw)
    assert str(si["timestamp"].dtype) == "datetime64[ns, UTC]" or "UTC" in str(si["timestamp"].dtype)
    assert math.isclose(si.loc[0, "hole_depth_m"], ft_to_m(5000.0), rel_tol=1e-12)
    assert math.isclose(si.loc[0, "wob_n"], lbf_to_n(25_000.0), rel_tol=1e-12)
    assert math.isclose(si.loc[0, "torque_nm"], ftlbf_to_nm(12_000.0), rel_tol=1e-12)
    assert math.isclose(si.loc[0, "flow_in_m3_s"], gpm_to_m3s(500.0), rel_tol=1e-12)
    assert math.isclose(si.loc[0, "bit_diameter_m"], in_to_m(12.25), rel_tol=1e-12)
