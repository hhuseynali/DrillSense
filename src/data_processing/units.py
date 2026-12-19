"""SI and UTC unit normalization for oilfield / geothermal drilling data."""

from __future__ import annotations

import math
from typing import Mapping

import numpy as np
import pandas as pd

# Exact fundamental conversion factors
FT_TO_M: float = 0.3048
IN_TO_M: float = 0.0254
FT_PER_HR_TO_M_PER_S: float = FT_TO_M / 3600.0
M_PER_HR_TO_M_PER_S: float = 1.0 / 3600.0

LBF_TO_N: float = 4.4482216152605
KLBF_TO_N: float = 1000.0 * LBF_TO_N
KDAN_TO_N: float = 10000.0
KN_TO_N: float = 1000.0
TONNE_FORCE_TO_N: float = 9806.65

# Derived exact constants (ensures machine-precision dimensional parity in MSE)
FT_LBF_TO_NM: float = FT_TO_M * LBF_TO_N
KFT_LBF_TO_NM: float = 1000.0 * FT_LBF_TO_NM
PSI_TO_PA: float = LBF_TO_N / (IN_TO_M**2)
PA_TO_MPA: float = 1e-6
MPA_TO_PA: float = 1e6
ATM_TO_PA: float = 101325.0
KGF_CM2_TO_PA: float = 98066.5
GPM_TO_M3_PER_S: float = (231.0 * (IN_TO_M**3)) / 60.0
LPS_TO_M3_PER_S: float = 1e-3
RPM_TO_RAD_PER_S: float = (2.0 * math.pi) / 60.0


def ft_to_m(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert length/depth from feet (ft) to meters (m)."""
    return values * FT_TO_M


def in_to_m(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert diameter/length from inches (in) to meters (m)."""
    return values * IN_TO_M


def rop_fthr_to_ms(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert Rate of Penetration from ft/hr to m/s."""
    return values * FT_PER_HR_TO_M_PER_S


def rop_mhr_to_ms(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert Rate of Penetration from m/hr to m/s."""
    return values * M_PER_HR_TO_M_PER_S


def klbf_to_n(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert axial force (WOB, Hook Load) from kilo-pounds-force (klbf / klbs) to Newtons (N)."""
    return values * KLBF_TO_N


def lbf_to_n(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert axial force from pounds-force (lbf) to Newtons (N)."""
    return values * LBF_TO_N


def kftlbf_to_nm(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert torque from kilo-foot-pounds (kft-lbf) to Newton-meters (N*m)."""
    return values * KFT_LBF_TO_NM


def ftlbf_to_nm(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert torque from foot-pounds (ft-lbf) to Newton-meters (N*m)."""
    return values * FT_LBF_TO_NM


def psi_to_pa(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert pressure from pounds per square inch (psi) to Pascals (Pa)."""
    return values * PSI_TO_PA


def pa_to_mpa(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert pressure/specific energy from Pascals (Pa) to Megapascals (MPa)."""
    return values * PA_TO_MPA


def gpm_to_m3s(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert volumetric mud pump flow rate from US gal/min (gpm) to m^3/s."""
    return values * GPM_TO_M3_PER_S


def rpm_to_rads(values: pd.Series | np.ndarray | float) -> pd.Series | np.ndarray | float:
    """Convert rotational speed from rev/min (RPM) to angular velocity (rad/s)."""
    return values * RPM_TO_RAD_PER_S


def to_utc_timestamp(series: pd.Series) -> pd.Series:
    """Parse or localize timestamps cleanly into UTC timezone-aware timestamps."""
    return pd.to_datetime(series, utc=True, errors="coerce")


DEFAULT_FIELD_UNIT_SPECS: dict[str, tuple[str, str]] = {
    # Metric / SI intermediate keys (preferred when explicitly matched)
    "hole_depth_m": ("hole_depth_m", "m"),
    "bit_depth_m": ("bit_depth_m", "m"),
    "rop_m_h": ("rop_m_s", "m/hr"),
    "rop_m_s": ("rop_m_s", "m/s"),
    "wob_kn": ("wob_n", "kN"),
    "wob_t": ("wob_n", "t"),
    "wob_n": ("wob_n", "N"),
    "rpm_rev_min": ("rpm_rev_min", "rev/min"),
    "torque_knm": ("torque_nm", "kN_m"),
    "torque_nm": ("torque_nm", "N_m"),
    "spp_mpa": ("spp_pa", "MPa"),
    "spp_bar": ("spp_pa", "bar"),
    "spp_atm": ("spp_pa", "atm"),
    "spp_pa": ("spp_pa", "Pa"),
    "hook_load_kn": ("hook_load_n", "kN"),
    "hook_load_t": ("hook_load_n", "t"),
    "hook_load_n": ("hook_load_n", "N"),
    "flow_in_lpm": ("flow_in_m3_s", "lpm"),
    "flow_in_ls": ("flow_in_m3_s", "l/s"),
    "flow_in_m3_s": ("flow_in_m3_s", "m3/s"),
    "bit_diameter_mm": ("bit_diameter_m", "mm"),
    "bit_diameter_m": ("bit_diameter_m", "m"),
    # Standard US Oilfield (Pason / Utah FORGE) intermediate keys
    "hole_depth_ft": ("hole_depth_m", "ft"),
    "bit_depth_ft": ("bit_depth_m", "ft"),
    "rop_fthr": ("rop_m_s", "ft/hr"),
    "wob_klbf": ("wob_n", "klbf"),
    "rpm": ("rpm_rev_min", "rev/min"),
    "torque_kftlbf": ("torque_nm", "kft_lbf"),
    "spp_psi": ("spp_pa", "psi"),
    "hook_load_klbf": ("hook_load_n", "klbf"),
    "flow_in_gpm": ("flow_in_m3_s", "gpm"),
    "bit_diameter_in": ("bit_diameter_m", "in"),
}

_UNIT_CONVERTERS = {
    "ft": ft_to_m,
    "m": lambda x: x,
    "in": in_to_m,
    "mm": lambda x: x * 1e-3,
    "ft/hr": rop_fthr_to_ms,
    "m/hr": rop_mhr_to_ms,
    "m/h": rop_mhr_to_ms,
    "m/s": lambda x: x,
    "klbf": klbf_to_n,
    "lbf": lbf_to_n,
    "kN": lambda x: x * KN_TO_N,
    "t": lambda x: x * TONNE_FORCE_TO_N,
    "tonne": lambda x: x * TONNE_FORCE_TO_N,
    "kdaN": lambda x: x * KDAN_TO_N,
    "N": lambda x: x,
    "kft_lbf": kftlbf_to_nm,
    "ft_lbf": ftlbf_to_nm,
    "kN_m": lambda x: x * 1000.0,
    "N_m": lambda x: x,
    "psi": psi_to_pa,
    "MPa": lambda x: x * MPA_TO_PA,
    "bar": lambda x: x * 1e5,
    "atm": lambda x: x * ATM_TO_PA,
    "kgf/cm2": lambda x: x * KGF_CM2_TO_PA,
    "kPa": lambda x: x * 1e3,
    "Pa": lambda x: x,
    "gpm": gpm_to_m3s,
    "lpm": lambda x: x / 60000.0,
    "l/s": lambda x: x * LPS_TO_M3_PER_S,
    "m3/s": lambda x: x,
    "rev/min": lambda x: x,
}


def normalize_dataframe_to_si(
    df: pd.DataFrame,
    unit_specs: Mapping[str, tuple[str, str]] | None = None,
    default_bit_diameter_in: float | None = 8.75,
) -> pd.DataFrame:
    """Convert a field-unit DataFrame into DrillSense canonical SI + UTC schema.

    Parameters
    ----------
    df:
        Input DataFrame containing raw/field columns (and/or already-SI columns).
    unit_specs:
        Mapping of `{source_col: (target_si_col, source_unit)}`. Defaults to
        standard Pason US oilfield units (`DEFAULT_FIELD_UNIT_SPECS`).
    default_bit_diameter_in:
        Fallback bit diameter in inches if no bit diameter column exists in `df`.
    """
    specs = dict(DEFAULT_FIELD_UNIT_SPECS)
    if unit_specs:
        specs.update(unit_specs)

    out = pd.DataFrame(index=df.index)

    if "timestamp" in df.columns:
        out["timestamp"] = to_utc_timestamp(df["timestamp"])

    for src_col, (dst_col, unit_name) in specs.items():
        if src_col in df.columns:
            if dst_col in out.columns:
                continue
            if unit_name not in _UNIT_CONVERTERS:
                raise ValueError(f"Unsupported source unit '{unit_name}' for column '{src_col}'.")
            numeric_vals = pd.to_numeric(df[src_col], errors="coerce")
            out[dst_col] = _UNIT_CONVERTERS[unit_name](numeric_vals)
        elif dst_col in df.columns and dst_col not in out.columns:
            out[dst_col] = pd.to_numeric(df[dst_col], errors="coerce")

    # Pass through any canonical SI columns already present on df
    canonical_si_cols = [
        "hole_depth_m",
        "bit_depth_m",
        "rop_m_s",
        "wob_n",
        "rpm_rev_min",
        "torque_nm",
        "spp_pa",
        "hook_load_n",
        "flow_in_m3_s",
        "bit_diameter_m",
    ]
    for col in canonical_si_cols:
        if col in df.columns and col not in out.columns:
            out[col] = pd.to_numeric(df[col], errors="coerce")

    if "bit_diameter_m" not in out.columns and default_bit_diameter_in is not None:
        out["bit_diameter_m"] = float(in_to_m(default_bit_diameter_in))
    elif "bit_diameter_m" in out.columns and default_bit_diameter_in is not None:
        out["bit_diameter_m"] = (
            out["bit_diameter_m"]
            .ffill()
            .bfill()
            .fillna(float(in_to_m(default_bit_diameter_in)))
        )

    return out
