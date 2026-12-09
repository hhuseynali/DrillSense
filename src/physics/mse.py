"""Teale (1965) Mechanical Specific Energy (MSE) surface-derived proxy equations."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd


def compute_bit_area_m2(
    bit_diameter_m: pd.Series | np.ndarray | float,
) -> pd.Series | np.ndarray | float:
    """Compute cross-sectional wellbore / bit area A_b = (pi / 4) * D_b^2 [m^2]."""
    arr = np.asarray(bit_diameter_m, dtype=float)
    if np.any(arr <= 0):
        raise ValueError("Bit diameter must be strictly positive (in meters).")
    return (math.pi / 4.0) * (bit_diameter_m**2)


def compute_surface_mse_components_si(
    wob_n: pd.Series | np.ndarray | float,
    torque_nm: pd.Series | np.ndarray | float,
    rpm_rev_min: pd.Series | np.ndarray | float,
    rop_m_s: pd.Series | np.ndarray | float,
    bit_diameter_m: pd.Series | np.ndarray | float,
    mechanical_efficiency: float = 1.0,
    min_rop_m_s: float = 1e-4,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute axial, torsional, and total surface-derived MSE proxy in Pascals (Pa = J/m^3).

    Teale (1965) formulation in exact coherent SI units:
        omega [rad/s]     = 2 * pi * RPM / 60
        MSE_axial [Pa]    = E_m * (WOB / A_b)
        MSE_torsional [Pa]= E_m * (omega * Torque) / (A_b * ROP)
        MSE_total [Pa]    = MSE_axial + MSE_torsional

    Note:
        Because surface Pason logs record top-drive/rotary torque rather than
        downhole bit torque, outputs represent a *surface-derived MSE proxy*.
        Rows where `rop_m_s < min_rop_m_s` (e.g. non-drilling states with ROP = 0)
        yield `NaN` rather than infinite energy values.
    """
    if not (0.0 < mechanical_efficiency <= 1.0):
        raise ValueError("mechanical_efficiency must lie in (0, 1].")

    wob = np.asarray(wob_n, dtype=float)
    torque = np.asarray(torque_nm, dtype=float)
    rpm = np.asarray(rpm_rev_min, dtype=float)
    rop = np.asarray(rop_m_s, dtype=float)
    area = np.asarray(compute_bit_area_m2(bit_diameter_m), dtype=float)

    omega_rad_s = (2.0 * math.pi / 60.0) * rpm

    valid = (
        np.isfinite(wob)
        & np.isfinite(torque)
        & np.isfinite(rpm)
        & np.isfinite(rop)
        & np.isfinite(area)
        & (rop >= min_rop_m_s)
        & (area > 0.0)
    )

    mse_axial = np.full(np.broadcast(wob, torque, rpm, rop, area).shape, np.nan, dtype=float)
    mse_tors = np.full_like(mse_axial, np.nan)

    # Broadcast inputs safely for masked division
    wob_b, torque_b, omega_b, rop_b, area_b = np.broadcast_arrays(wob, torque, omega_rad_s, rop, area)

    mse_axial[valid] = mechanical_efficiency * (wob_b[valid] / area_b[valid])
    mse_tors[valid] = mechanical_efficiency * (
        (omega_b[valid] * torque_b[valid]) / (area_b[valid] * rop_b[valid])
    )
    mse_total = mse_axial + mse_tors
    return mse_axial, mse_tors, mse_total


def compute_surface_mse_si(
    wob_n: pd.Series | np.ndarray | float,
    torque_nm: pd.Series | np.ndarray | float,
    rpm_rev_min: pd.Series | np.ndarray | float,
    rop_m_s: pd.Series | np.ndarray | float,
    bit_diameter_m: pd.Series | np.ndarray | float,
    mechanical_efficiency: float = 1.0,
    min_rop_m_s: float = 1e-4,
    as_mpa: bool = False,
) -> np.ndarray | float:
    """Return total surface-derived MSE proxy in Pa (or MPa when `as_mpa=True`)."""
    _, _, total_pa = compute_surface_mse_components_si(
        wob_n=wob_n,
        torque_nm=torque_nm,
        rpm_rev_min=rpm_rev_min,
        rop_m_s=rop_m_s,
        bit_diameter_m=bit_diameter_m,
        mechanical_efficiency=mechanical_efficiency,
        min_rop_m_s=min_rop_m_s,
    )
    scaled = total_pa * 1e-6 if as_mpa else total_pa
    if scaled.ndim == 0:
        return float(scaled)
    return scaled


def compute_teale_mse_field_psi(
    wob_lbf: float | np.ndarray,
    torque_ftlbf: float | np.ndarray,
    rpm: float | np.ndarray,
    rop_fthr: float | np.ndarray,
    bit_diameter_in: float | np.ndarray,
    mechanical_efficiency: float = 1.0,
) -> float | np.ndarray:
    """Reference oilfield-unit Teale (1965) equation in psi (for verification & testing).

    MSE [psi] = E_m * ( 4 * WOB_lbf / (pi * D_in^2) + 480 * RPM * T_ftlbf / (D_in^2 * ROP_fthr) )
    """
    area_in2 = (math.pi / 4.0) * (np.asarray(bit_diameter_in, dtype=float) ** 2)
    axial_psi = np.asarray(wob_lbf, dtype=float) / area_in2
    tors_psi = (
        480.0
        * np.asarray(rpm, dtype=float)
        * np.asarray(torque_ftlbf, dtype=float)
        / ((np.asarray(bit_diameter_in, dtype=float) ** 2) * np.asarray(rop_fthr, dtype=float))
    )
    res = mechanical_efficiency * (axial_psi + tors_psi)
    return float(res) if np.ndim(res) == 0 else res
