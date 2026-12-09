"""Operational-state-conditioned Robust Median / MAD statistical anomaly baseline."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

CONSISTENCY_CONSTANT_NORMAL: float = 0.6744897501960817


@dataclass
class StateConditionedMADBaseline:
    """Modified Z-score baseline using Median & Median Absolute Deviation (MAD) per state.

    Fitted exclusively on training data to avoid temporal leakage and used as
    the transparent engineering benchmark prior to Isolation Forest & LOF (Sprint 2).
    """

    feature_cols: list[str]
    z_threshold: float = 3.5
    state_col: str = "operational_state"
    eps: float = 1e-9
    _stats: dict[str, dict[str, tuple[float, float]]] = field(default_factory=dict, init=False)

    def fit(self, train_df: pd.DataFrame) -> "StateConditionedMADBaseline":
        """Compute per-state `(median, mad)` for each configured feature."""
        self._stats.clear()
        states = (
            train_df[self.state_col].dropna().unique().tolist()
            if self.state_col in train_df.columns
            else ["_all"]
        )

        for st in states:
            sub = train_df[train_df[self.state_col] == st] if st != "_all" else train_df
            st_map: dict[str, tuple[float, float]] = {}
            for col in self.feature_cols:
                if col not in sub.columns:
                    continue
                vals = sub[col].dropna()
                if len(vals) < 5:
                    continue
                med = float(vals.median())
                mad = float((vals - med).abs().median())
                st_map[col] = (med, max(mad, self.eps))
            self._stats[str(st)] = st_map
        return self

    def score_and_flag(self, df: pd.DataFrame) -> pd.DataFrame:
        """Append `mad_anomaly_score`, `mad_is_anomaly`, and `mad_top_driver` columns."""
        out = df.copy()
        n = len(out)
        z_matrix = np.zeros((n, len(self.feature_cols)), dtype=float)

        states = (
            out[self.state_col].astype(str).to_numpy()
            if self.state_col in out.columns
            else np.full(n, "_all", dtype=object)
        )

        for st, st_map in self._stats.items():
            mask = states == st
            if not np.any(mask):
                continue
            for j, col in enumerate(self.feature_cols):
                if col not in st_map or col not in out.columns:
                    continue
                med, mad = st_map[col]
                col_vals = out.loc[mask, col].to_numpy(dtype=float)
                z = CONSISTENCY_CONSTANT_NORMAL * np.abs(col_vals - med) / mad
                z_matrix[mask, j] = np.nan_to_num(z, nan=0.0)

        max_z = z_matrix.max(axis=1) if len(self.feature_cols) > 0 else np.zeros(n)
        top_idx = z_matrix.argmax(axis=1) if len(self.feature_cols) > 0 else np.zeros(n, dtype=int)

        drivers = [
            self.feature_cols[idx] if max_z[i] > 0 else "none"
            for i, idx in enumerate(top_idx)
        ]

        out["mad_anomaly_score"] = max_z
        out["mad_is_anomaly"] = max_z >= self.z_threshold
        out["mad_top_driver"] = drivers
        return out
