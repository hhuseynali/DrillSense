"""Week 3 tests for end-to-end pipeline service and Streamlit dashboard rendering."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from src.pipeline import MODEL_LABELS, run_drillsense_pipeline


def _make_si_sample(n_rows: int = 240, seed: int = 101) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    ts = pd.date_range("2023-06-20 00:00:00", periods=n_rows, freq="10s", tz="UTC")
    wob = rng.normal(125_000.0, 4_000.0, size=n_rows)
    rpm = rng.normal(110.0, 3.0, size=n_rows)
    torque = 0.09 * wob + 24.0 * rpm + rng.normal(0.0, 250.0, size=n_rows)
    rop = 1.1e-7 * wob + 4e-5 * rpm + rng.normal(0.0, 3e-4, size=n_rows)

    # Inject a sustained anomaly in the test tail
    torque[-12:-2] += 18_000.0
    rop[-12:-2] *= 0.25

    depth = 2700.0 + np.cumsum(np.full(n_rows, 0.1))
    return pd.DataFrame(
        {
            "timestamp": ts,
            "hole_depth_m": depth,
            "bit_depth_m": depth,
            "wob_n": wob,
            "rpm_rev_min": rpm,
            "torque_nm": torque,
            "rop_m_s": rop,
            "spp_pa": rng.normal(15e6, 2.5e5, size=n_rows),
            "hook_load_n": 9.5e5,
            "bit_diameter_m": 0.22225,
        }
    )


@pytest.mark.parametrize("model_key", list(MODEL_LABELS.keys()))
def test_end_to_end_pipeline_supports_all_models(model_key: str) -> None:
    df_si = _make_si_sample(n_rows=260)
    bundle = run_drillsense_pipeline(
        df_si,
        model_key=model_key,
        target_val_alert_rate=0.05,
        min_consecutive=3,
        max_lof_fit_samples=500,
        lang="az",
    )
    assert len(bundle.scored_df) > 0
    assert "anomaly_kept" in bundle.scored_df.columns
    assert "sensor_qa_flag" in bundle.scored_df.columns
    assert bundle.metrics["n_rows"] == len(bundle.scored_df)
    assert bundle.audit.n_rows == len(df_si)


@pytest.mark.parametrize("lang", ["az", "en", "ru", "tr"])
def test_pipeline_supports_all_four_languages(lang: str) -> None:
    df_si = _make_si_sample(n_rows=260)
    bundle = run_drillsense_pipeline(
        df_si,
        model_key="exp_c",
        target_val_alert_rate=0.05,
        min_consecutive=3,
        lang=lang,
    )
    assert bundle.model_label
    if len(bundle.explained_events_df) > 0:
        assert bundle.explained_events_df.iloc[0]["status"]


def test_streamlit_dashboard_renders_without_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    app_path = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"
    # Keep AppTest fast by pointing both local & cloud Parquet paths to nonexistent paths
    import dashboard.app as dash_mod

    monkeypatch.setattr(dash_mod, "DEFAULT_PARQUET", Path("nonexistent_for_fast_test.parquet"))
    monkeypatch.setattr(dash_mod, "CLOUD_SAMPLE_PARQUET", Path("nonexistent_cloud_for_fast_test.parquet"))
    at = AppTest.from_file(str(app_path), default_timeout=20)
    at.run()
    assert not at.exception
    assert len(at.title) == 1
    assert "DrillSense" in at.title[0].value
