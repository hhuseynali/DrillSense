"""Unsupervised Isolation Forest anomaly detector with optional state conditioning."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler


@dataclass
class DrillSenseIsolationForest:
    """Isolation Forest wrapper supporting global (Exp A/B) and state-conditioned (Exp C) modes.

    Convention:
        `score = -model.decision_function(X)` so **higher scores indicate stronger anomalies**.
        Thresholds are calibrated strictly on `val_df` at `1 - target_val_alert_rate` quantile.
    """

    feature_cols: list[str]
    state_col: str = "operational_state"
    state_conditioned: bool = True
    n_estimators: int = 200
    max_samples: int | str = 256
    random_state: int = 42
    target_val_alert_rate: float = 0.05
    min_state_samples: int = 30
    _pipelines: dict[str, Pipeline] = field(default_factory=dict, init=False, repr=False)
    _thresholds: dict[str, float] = field(default_factory=dict, init=False, repr=False)

    def _build_pipeline(self) -> Pipeline:
        return Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", RobustScaler()),
                (
                    "iforest",
                    IsolationForest(
                        n_estimators=self.n_estimators,
                        max_samples=self.max_samples,
                        contamination="auto",
                        random_state=self.random_state,
                        n_jobs=-1,
                    ),
                ),
            ]
        )

    def _usable_cols(self, df: pd.DataFrame) -> list[str]:
        return [c for c in self.feature_cols if c in df.columns]

    def fit(self, train_df: pd.DataFrame) -> "DrillSenseIsolationForest":
        """Fit pipeline(s) exclusively on `train_df`."""
        self._pipelines.clear()
        self._thresholds.clear()
        cols = self._usable_cols(train_df)
        if not cols:
            raise ValueError("None of the configured feature_cols exist in train_df.")

        if not self.state_conditioned or self.state_col not in train_df.columns:
            sub = train_df[cols].dropna(how="all")
            pipe = self._build_pipeline()
            pipe.fit(sub)
            self._pipelines["_all"] = pipe
            return self

        for state_val, group in train_df.groupby(self.state_col, dropna=False):
            sub = group[cols].dropna(how="all")
            if len(sub) < self.min_state_samples:
                continue
            pipe = self._build_pipeline()
            pipe.fit(sub)
            self._pipelines[str(state_val)] = pipe

        if not self._pipelines:
            sub = train_df[cols].dropna(how="all")
            pipe = self._build_pipeline()
            pipe.fit(sub)
            self._pipelines["_all"] = pipe

        return self

    def score(self, df: pd.DataFrame) -> np.ndarray:
        """Compute continuous anomaly scores (higher = more anomalous)."""
        if not self._pipelines:
            raise RuntimeError("Model must be fitted before calling score().")

        cols = self._usable_cols(df)
        scores = np.full(len(df), np.nan, dtype=float)

        if "_all" in self._pipelines and not self.state_conditioned:
            valid = df[cols].notna().any(axis=1).to_numpy()
            if np.any(valid):
                scores[valid] = -self._pipelines["_all"].decision_function(df.loc[valid, cols])
            return scores

        states = df[self.state_col].astype(str).to_numpy() if self.state_col in df.columns else np.full(len(df), "_all")
        for st, pipe in self._pipelines.items():
            mask = (states == st) & df[cols].notna().any(axis=1).to_numpy()
            if np.any(mask):
                scores[mask] = -pipe.decision_function(df.loc[mask, cols])
        return scores

    def calibrate_threshold(self, val_df: pd.DataFrame) -> dict[str, float]:
        """Calibrate alert threshold(s) strictly on `val_df` using target alert quantile."""
        val_scores = self.score(val_df)
        q = float(np.clip(1.0 - self.target_val_alert_rate, 0.5, 0.999))
        self._thresholds.clear()

        if not self.state_conditioned or self.state_col not in val_df.columns:
            clean = val_scores[np.isfinite(val_scores)]
            self._thresholds["_all"] = float(np.quantile(clean, q)) if len(clean) else 0.0
            return dict(self._thresholds)

        states = val_df[self.state_col].astype(str).to_numpy()
        for st in self._pipelines:
            st_scores = val_scores[(states == st) & np.isfinite(val_scores)]
            if len(st_scores) >= 10:
                self._thresholds[st] = float(np.quantile(st_scores, q))
            else:
                clean = val_scores[np.isfinite(val_scores)]
                self._thresholds[st] = float(np.quantile(clean, q)) if len(clean) else 0.0
        return dict(self._thresholds)

    def score_and_flag(self, df: pd.DataFrame, prefix: str = "iforest") -> pd.DataFrame:
        """Append `{prefix}_score` and `{prefix}_is_anomaly` columns to a copy of `df`."""
        out = df.copy()
        scores = self.score(out)
        flags = np.zeros(len(out), dtype=bool)

        if not self.state_conditioned or self.state_col not in out.columns:
            thr = self._thresholds.get("_all", 0.0)
            flags = np.isfinite(scores) & (scores >= thr)
        else:
            states = out[self.state_col].astype(str).to_numpy()
            for st, thr in self._thresholds.items():
                mask = (states == st) & np.isfinite(scores)
                flags[mask] = scores[mask] >= thr

        out[f"{prefix}_score"] = scores
        out[f"{prefix}_is_anomaly"] = flags
        return out
