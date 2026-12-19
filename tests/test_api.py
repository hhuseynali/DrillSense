"""Integration tests for the DrillSense FastAPI backend."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)

EXPECTED_ANALYZE_KEYS = {
    "source_key",
    "well_name",
    "profile_key",
    "ingestion",
    "max_depth_m",
    "drill_median_mse_mpa",
    "model_key",
    "model_label",
    "metrics",
    "audit",
    "state_summary",
    "explained_events",
    "telemetry",
    "flagged_rows_csv",
    "explained_events_csv",
}

EXPECTED_TELEMETRY_KEYS = {
    "timestamp",
    "hole_depth_m",
    "bit_depth_m",
    "wob_kn",
    "rpm",
    "torque_knm",
    "torque_expected_knm",
    "rop_m_h",
    "rop_expected_m_h",
    "mse_mpa",
    "anomaly_score",
    "anomaly_kept",
    "operational_state",
}


def _assert_strict_json(payload: object) -> None:
    """Verify payload serializes strictly with allow_nan=False (no NaN/Inf)."""
    encoded = json.dumps(payload, allow_nan=False)
    assert isinstance(encoded, str)


def test_health_endpoint() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"status": "ok", "service": "drillsense-api"}


@pytest.mark.parametrize("lang", ["az", "en", "ru", "tr"])
def test_translations_endpoint_all_languages(lang: str) -> None:
    resp = client.get("/api/translations", params={"lang": lang})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    _assert_strict_json(data)
    assert data["lang"] == lang
    assert data["supported_languages"] == ["az", "en", "ru", "tr"]
    assert set(data["language_labels"].keys()) == {"az", "en", "ru", "tr"}
    assert "hero_title" in data["ui"]
    assert set(data["model_labels"].keys()) == {"exp_c", "exp_d1", "exp_d0", "exp_a"}
    assert "drilling" in data["state_labels"]


def test_translations_unknown_language_falls_back_to_az() -> None:
    resp = client.get("/api/translations", params={"lang": "xx"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["lang"] == "az"


def test_analyze_default_endpoint_schema_and_sanitization() -> None:
    resp = client.get(
        "/api/analyze",
        params={
            "model_key": "exp_c",
            "val_alert_rate": 0.05,
            "min_consecutive": 3,
            "eval_partition": "val_and_test",
            "lang": "en",
            "max_points": 250,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    _assert_strict_json(data)

    assert EXPECTED_ANALYZE_KEYS.issubset(data.keys())
    assert data["model_key"] == "exp_c"
    assert data["profile_key"] == "standard"
    assert data["source_key"] in {"src_cloud", "src_full", "src_demo"}
    assert isinstance(data["well_name"], str) and len(data["well_name"]) > 0
    assert data["ingestion"]["file_format"] in {"parquet", "synthetic"}
    assert isinstance(data["ingestion"]["detected_columns"], list)
    assert len(data["ingestion"]["detected_columns"]) > 0

    audit = data["audit"]
    for field in (
        "n_rows",
        "n_cols",
        "memory_mb",
        "duplicate_timestamps",
        "is_monotonic_time",
        "min_timestamp",
        "max_timestamp",
        "median_dt_sec",
        "p95_dt_sec",
        "max_dt_sec",
        "gaps_over_60s",
        "column_summary",
    ):
        assert field in audit
    assert isinstance(audit["column_summary"], list)
    assert len(audit["column_summary"]) > 0

    assert isinstance(data["state_summary"], list)
    assert isinstance(data["explained_events"], list)
    assert isinstance(data["flagged_rows_csv"], str)
    assert isinstance(data["explained_events_csv"], str)

    telemetry = data["telemetry"]
    assert set(telemetry.keys()) == EXPECTED_TELEMETRY_KEYS
    lengths = {len(v) for v in telemetry.values()}
    assert len(lengths) == 1
    n_pts = next(iter(lengths))
    assert 0 < n_pts <= 250


def test_analyze_rejects_invalid_model_key() -> None:
    resp = client.get("/api/analyze", params={"model_key": "invalid_model"})
    assert resp.status_code == 400


def test_analyze_csv_upload_returns_matching_schema() -> None:
    n = 180
    ts = pd.date_range("2024-01-01 00:00:00", periods=n, freq="10s", tz="UTC")
    rng = np.random.default_rng(7)
    wob_klbs = rng.normal(25.0, 1.0, size=n)
    rpm = rng.normal(115.0, 2.5, size=n)
    torque_kftlb = 8.0 + 0.05 * wob_klbs + rng.normal(0.0, 0.2, size=n)
    rop_fth = rng.normal(60.0, 4.0, size=n)
    torque_kftlb[140:150] += 10.0
    rop_fth[140:150] *= 0.25

    csv_df = pd.DataFrame(
        {
            "YYYY/MM/DD": ts.strftime("%Y/%m/%d"),
            "HH:MM:SS": ts.strftime("%H:%M:%S"),
            "Hole Depth (feet)": 9000.0 + np.cumsum(np.full(n, 0.2)),
            "Bit Depth (feet)": 9000.0 + np.cumsum(np.full(n, 0.2)),
            "Weight on Bit (klbs)": wob_klbs,
            "Rotary RPM (RPM)": rpm,
            "Torque (kft_lb)": torque_kftlb,
            "Rate Of Penetration (ft/hr)": rop_fth,
            "Standpipe Pressure (psi)": rng.normal(2200.0, 40.0, size=n),
            "Hook Load (klbs)": np.full(n, 210.0),
        }
    )
    csv_bytes = csv_df.to_csv(index=False).encode("utf-8")

    resp = client.post(
        "/api/analyze/csv",
        files={"file": ("custom_test_well.csv", csv_bytes, "text/csv")},
        data={
            "bit_diam_in": "8.75",
            "model_key": "exp_d0",
            "val_alert_rate": "0.05",
            "min_consecutive": "3",
            "eval_partition": "val_and_test",
            "lang": "tr",
            "max_points": "100",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    _assert_strict_json(data)

    assert EXPECTED_ANALYZE_KEYS.issubset(data.keys())
    assert data["source_key"] == "src_uploaded"
    assert data["well_name"] == "custom_test_well"
    assert data["profile_key"] == "standard"
    assert data["ingestion"]["file_format"] == "csv"
    assert len(data["ingestion"]["detected_columns"]) > 0
    assert data["model_key"] == "exp_d0"
    assert set(data["telemetry"].keys()) == EXPECTED_TELEMETRY_KEYS
    assert len(data["telemetry"]["timestamp"]) <= 100


def test_analyze_csv_empty_file_returns_400() -> None:
    resp = client.post(
        "/api/analyze/csv",
        files={"file": ("empty.csv", b"   ", "text/csv")},
    )
    assert resp.status_code == 400


def test_analyze_upload_las_with_caspian_profile() -> None:
    n = 120
    rng = np.random.default_rng(11)
    depths = 3850.0 + np.cumsum(np.full(n, 0.1))
    wob = rng.normal(130.0, 4.0, size=n)
    rpm = rng.normal(115.0, 3.0, size=n)
    torq = 16.0 + 0.04 * wob + rng.normal(0.0, 0.3, size=n)
    rop = rng.normal(15.0, 1.0, size=n)
    spp = rng.normal(22.5, 0.4, size=n)
    torq[95:105] += 12.0
    rop[95:105] *= 0.25

    lines = [
        "~Version Information",
        " VERS.                 2.0 : CWLS LOG ASCII STANDARD - VERSION 2.0",
        " WRAP.                  NO : ONE LINE PER DEPTH STEP",
        "~Well Information",
        " NULL.            -999.25 : NULL VALUE",
        " WELL.     CASPIAN-TEST-01 : WELL NAME",
        "~Curve Information",
        " DEPT.m                    : HOLE DEPTH",
        " WOB.kN                    : WEIGHT ON BIT",
        " RPM.RPM                   : ROTARY RPM",
        " TORQ.kNm                  : SURFACE TORQUE",
        " ROP.m/h                   : RATE OF PENETRATION",
        " SPP.MPa                   : STANDPIPE PRESSURE",
        "~ASCII",
    ]
    for i in range(n):
        lines.append(
            f" {depths[i]:.2f} {wob[i]:.2f} {rpm[i]:.2f} {torq[i]:.2f} {rop[i]:.2f} {spp[i]:.2f}"
        )
    las_bytes = "\n".join(lines).encode("utf-8")

    resp = client.post(
        "/api/analyze/upload",
        files={"file": ("caspian_log.las", las_bytes, "text/plain")},
        data={
            "profile_key": "caspian_offshore",
            "model_key": "exp_c",
            "val_alert_rate": "0.05",
            "min_consecutive": "3",
            "eval_partition": "val_and_test",
            "lang": "az",
            "max_points": "100",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    _assert_strict_json(data)
    assert EXPECTED_ANALYZE_KEYS.issubset(data.keys())
    assert data["source_key"] == "src_uploaded"
    assert data["well_name"] == "CASPIAN-TEST-01"
    assert data["profile_key"] == "caspian_offshore"
    assert data["ingestion"]["file_format"] == "las"
    assert len(data["ingestion"]["detected_columns"]) >= 6
    assert isinstance(data["metrics"], dict) and "n_rows" in data["metrics"]


def test_analyze_rejects_invalid_profile_key() -> None:
    resp = client.get("/api/analyze", params={"profile_key": "nonexistent_profile"})
    assert resp.status_code == 400


def test_export_csv_endpoints() -> None:
    r_flagged = client.get("/api/export/flagged", params={"model_key": "exp_c", "lang": "en"})
    assert r_flagged.status_code == 200
    assert "text/csv" in r_flagged.headers["content-type"]

    r_events = client.get("/api/export/events", params={"model_key": "exp_c", "lang": "en"})
    assert r_events.status_code == 200
    assert "text/csv" in r_events.headers["content-type"]


def test_experiments_endpoint() -> None:
    resp = client.get("/api/experiments")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    _assert_strict_json(data)
    assert set(data.keys()) == {
        "week2_experiment_comparison",
        "week2_pre_td_active_drilling_comparison",
        "week2_synthetic_robustness",
    }
    assert len(data["week2_experiment_comparison"]) > 0
    assert len(data["week2_pre_td_active_drilling_comparison"]) > 0
    assert len(data["week2_synthetic_robustness"]) > 0


def test_analyze_csv_azerbaijan_metric_fixture_end_to_end() -> None:
    """Upload simulated 2026 South Caspian metric CSV (AZ headers) to /api/analyze/csv.

    Note: Fixture is synthetic Caspian-profile test data, NOT real SOCAR/BP telemetry.
    """
    from pathlib import Path

    fixture = Path(__file__).parent / "fixtures" / "azerbaijan_caspian_metric_test_2026.csv"
    csv_bytes = fixture.read_bytes()

    resp = client.post(
        "/api/analyze/csv",
        files={"file": ("azerbaijan_caspian_metric_test_2026.csv", csv_bytes, "text/csv")},
        data={
            "bit_diam_in": "8.5",
            "model_key": "exp_c",
            "val_alert_rate": "0.05",
            "min_consecutive": "3",
            "eval_partition": "val_and_test",
            "lang": "az",
            "max_points": "300",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    _assert_strict_json(data)

    assert data["source_key"] == "src_uploaded"
    assert data["well_name"] == "azerbaijan_caspian_metric_test_2026"
    assert 3840.0 <= data["max_depth_m"] <= 3900.0
    assert data["drill_median_mse_mpa"] is not None and data["drill_median_mse_mpa"] > 0.0
    assert data["metrics"]["n_alerts"] > 0
    assert len(data["explained_events"]) > 0
    assert str(data["telemetry"]["timestamp"][0]).startswith("2026-12-19")


def test_analyze_csv_missing_required_channel_returns_400() -> None:
    """CSV missing required Torque/ROP channels must return 400 instead of 500."""
    incomplete = (
        "Tarix/Saat,Quyu dərinliyi (m),Fırlanma (RPM)\n"
        + "\n".join(f"2026-12-19 06:00:{i:02d}+00:00,{3850 + i * 0.1:.1f},110" for i in range(15))
    ).encode("utf-8")

    resp = client.post(
        "/api/analyze/csv",
        files={"file": ("incomplete.csv", incomplete, "text/csv")},
    )
    assert resp.status_code == 400, resp.text
    assert "missing required" in resp.json()["detail"].lower()
