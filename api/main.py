"""FastAPI backend for DrillSense (Vercel Services & local development)."""

from __future__ import annotations

import math
import os
import sys
import tempfile
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.i18n import (
    LANGUAGE_LABELS,
    MODEL_LABELS_BY_LANG,
    STATE_LABELS_BY_LANG,
    SUPPORTED_LANGUAGES,
    UI_STRINGS,
)
from src.data_processing import load_drillsense_file_with_metadata
from src.pipeline.workflow import (
    DRILLING_PROFILES,
    MODEL_LABELS,
    PipelineBundle,
    load_enriched_or_csv,
    run_drillsense_pipeline,
)

CLOUD_SAMPLE_PARQUET = PROJECT_ROOT / "data" / "sample" / "utah_forge_16B_cloud_sample.parquet"
PROCESSED_PARQUET = PROJECT_ROOT / "data" / "processed" / "utah_forge_16B_week1_enriched.parquet"
TABLES_DIR = PROJECT_ROOT / "reports" / "tables"

DEFAULT_WELL_NAME = "Utah FORGE 16B(78)-32"
SYNTHETIC_WELL_NAME = "Synthetic Demo Well"

app = FastAPI(
    title="DrillSense API",
    version="1.0.0",
    description="Physics-informed drilling anomaly detection API for DrillSense.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _normalize_lang(lang: str) -> str:
    code = (lang or "az").strip().lower()
    return code if code in SUPPORTED_LANGUAGES else "az"


def _sanitize_for_json(obj: Any) -> Any:
    """Recursively convert NaN/Inf, numpy scalars, and timestamps into JSON-safe Python types."""
    if obj is None:
        return None
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return None if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(obj, (pd.Timestamp, datetime, date)):
        if pd.isna(obj):
            return None
        return obj.isoformat()
    if isinstance(obj, dict):
        return {str(k): _sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_for_json(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_sanitize_for_json(v) for v in obj.tolist()]
    try:
        if pd.isna(obj):
            return None
    except (TypeError, ValueError):
        pass
    return obj


def _df_to_clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df is None or len(df) == 0:
        return []
    records = df.to_dict(orient="records")
    return _sanitize_for_json(records)


def _build_synthetic_demo_df() -> pd.DataFrame:
    ts = pd.date_range("2026-12-01 00:00:00", periods=300, freq="10s", tz="UTC")
    rng = np.random.default_rng(42)
    wob = rng.normal(120_000.0, 4_000.0, size=300)
    rpm = rng.normal(110.0, 3.0, size=300)
    torque = 0.09 * wob + 24.0 * rpm + rng.normal(0.0, 300.0, size=300)
    rop = 1.1e-7 * wob + 4e-5 * rpm + rng.normal(0.0, 3e-4, size=300)
    torque[250:262] += 15_000.0
    rop[250:262] *= 0.3
    return pd.DataFrame(
        {
            "timestamp": ts,
            "hole_depth_m": 2800.0 + np.cumsum(np.full(300, 0.1)),
            "bit_depth_m": 2800.0 + np.cumsum(np.full(300, 0.1)),
            "wob_n": wob,
            "rpm_rev_min": rpm,
            "torque_nm": torque,
            "rop_m_s": rop,
            "spp_pa": rng.normal(15e6, 3e5, size=300),
            "hook_load_n": 9.5e5,
            "bit_diameter_m": 0.22225,
        }
    )


@lru_cache(maxsize=2)
def _load_default_dataset() -> tuple[pd.DataFrame, str, str]:
    """Load cloud sample parquet first for fast serverless cold starts, with fallbacks."""
    if CLOUD_SAMPLE_PARQUET.exists():
        df = load_enriched_or_csv(parquet_path=CLOUD_SAMPLE_PARQUET)
        return df, "src_cloud", DEFAULT_WELL_NAME
    if PROCESSED_PARQUET.exists():
        df = load_enriched_or_csv(parquet_path=PROCESSED_PARQUET, max_rows=150_000)
        return df, "src_full", DEFAULT_WELL_NAME
    return _build_synthetic_demo_df(), "src_demo", SYNTHETIC_WELL_NAME


def _downsample_telemetry(scored_df: pd.DataFrame, max_points: int) -> dict[str, list[Any]]:
    n = len(scored_df)
    if n == 0:
        return {
            "timestamp": [],
            "hole_depth_m": [],
            "bit_depth_m": [],
            "wob_kn": [],
            "rpm": [],
            "torque_knm": [],
            "torque_expected_knm": [],
            "rop_m_h": [],
            "rop_expected_m_h": [],
            "mse_mpa": [],
            "anomaly_score": [],
            "anomaly_kept": [],
            "operational_state": [],
        }

    limit = max(10, int(max_points))
    if n > limit:
        idx = np.unique(np.linspace(0, n - 1, limit, dtype=int))
        sub = scored_df.iloc[idx]
    else:
        sub = scored_df

    def _scaled_col(col: str, scale: float = 1.0) -> list[Any]:
        if col not in sub.columns:
            return [None] * len(sub)
        vals = (pd.to_numeric(sub[col], errors="coerce") * scale).tolist()
        return _sanitize_for_json(vals)

    if "timestamp" in sub.columns:
        ts_series = pd.to_datetime(sub["timestamp"], utc=True, errors="coerce")
        ts_list = [t.isoformat() if pd.notna(t) else None for t in ts_series]
    else:
        ts_list = [str(i) for i in sub.index]

    anom_kept = (
        [bool(x) for x in sub["anomaly_kept"].fillna(False).tolist()]
        if "anomaly_kept" in sub.columns
        else [False] * len(sub)
    )
    op_state = (
        [str(x) if pd.notna(x) else "unknown" for x in sub["operational_state"].tolist()]
        if "operational_state" in sub.columns
        else ["unknown"] * len(sub)
    )

    return {
        "timestamp": ts_list,
        "hole_depth_m": _scaled_col("hole_depth_m"),
        "bit_depth_m": _scaled_col("bit_depth_m"),
        "wob_kn": _scaled_col("wob_n", 1e-3),
        "rpm": _scaled_col("rpm_rev_min"),
        "torque_knm": _scaled_col("torque_nm", 1e-3),
        "torque_expected_knm": _scaled_col("torque_expected_nm", 1e-3),
        "rop_m_h": _scaled_col("rop_m_s", 3600.0),
        "rop_expected_m_h": _scaled_col("rop_expected_m_s", 3600.0),
        "mse_mpa": _scaled_col("mse_surface_proxy_mpa"),
        "anomaly_score": _scaled_col("anomaly_score"),
        "anomaly_kept": anom_kept,
        "operational_state": op_state,
    }


def _default_ingestion_meta(source_key: str, scored_df: pd.DataFrame) -> dict[str, Any]:
    si_cols = [
        ("timestamp", "timestamp", "UTC"),
        ("hole_depth_m", "hole_depth_m", "m"),
        ("bit_depth_m", "bit_depth_m", "m"),
        ("wob_n", "wob_n", "N"),
        ("rpm_rev_min", "rpm_rev_min", "rev/min"),
        ("torque_nm", "torque_nm", "N·m"),
        ("rop_m_s", "rop_m_s", "m/s"),
        ("spp_pa", "spp_pa", "Pa"),
        ("hook_load_n", "hook_load_n", "N"),
        ("flow_in_m3_s", "flow_in_m3_s", "m³/s"),
        ("bit_diameter_m", "bit_diameter_m", "m"),
    ]
    detected = [
        {
            "raw_column": col,
            "matched_field": col,
            "target_si": target,
            "source_unit": unit,
        }
        for col, target, unit in si_cols
        if col in scored_df.columns
    ]
    return {
        "file_format": "synthetic" if source_key == "src_demo" else "parquet",
        "well_name_from_file": None,
        "delimiter": None,
        "decimal": ".",
        "detected_columns": detected,
        "unmapped_columns": [],
    }


def _serialize_bundle(
    bundle: PipelineBundle,
    source_key: str,
    well_name: str,
    max_points: int,
    profile_key: str = "standard",
    ingestion_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    scored = bundle.scored_df
    max_depth_m: float | None = None
    if "hole_depth_m" in scored.columns:
        depth_series = pd.to_numeric(scored["hole_depth_m"], errors="coerce").dropna()
        if len(depth_series) > 0:
            max_depth_m = _sanitize_for_json(float(depth_series.max()))

    drill_median_mse_mpa: float | None = None
    if "mse_surface_proxy_mpa" in scored.columns and "operational_state" in scored.columns:
        drill_mse = pd.to_numeric(
            scored.loc[scored["operational_state"] == "drilling", "mse_surface_proxy_mpa"],
            errors="coerce",
        ).dropna()
        if len(drill_mse) > 0:
            drill_median_mse_mpa = _sanitize_for_json(float(drill_mse.median()))

    audit_obj = bundle.audit
    audit_payload = {
        "n_rows": int(audit_obj.n_rows),
        "n_cols": int(audit_obj.n_cols),
        "memory_mb": _sanitize_for_json(round(float(audit_obj.memory_mb), 3)),
        "duplicate_timestamps": int(audit_obj.duplicate_timestamps),
        "is_monotonic_time": bool(audit_obj.is_monotonic_time),
        "min_timestamp": audit_obj.min_timestamp,
        "max_timestamp": audit_obj.max_timestamp,
        "median_dt_sec": _sanitize_for_json(audit_obj.median_dt_sec),
        "p95_dt_sec": _sanitize_for_json(audit_obj.p95_dt_sec),
        "max_dt_sec": _sanitize_for_json(audit_obj.max_dt_sec),
        "gaps_over_60s": int(audit_obj.gaps_over_60s),
        "column_summary": _df_to_clean_records(audit_obj.column_summary),
    }

    flagged_df = (
        scored[scored["anomaly_kept"].astype(bool)]
        if "anomaly_kept" in scored.columns
        else scored.iloc[0:0]
    )
    flagged_rows_csv = flagged_df.to_csv(index=False)
    explained_events_csv = bundle.explained_events_df.to_csv(index=False)

    payload = {
        "source_key": source_key,
        "well_name": well_name,
        "profile_key": profile_key,
        "ingestion": ingestion_meta or _default_ingestion_meta(source_key, scored),
        "max_depth_m": max_depth_m,
        "drill_median_mse_mpa": drill_median_mse_mpa,
        "model_key": bundle.model_key,
        "model_label": bundle.model_label,
        "metrics": _sanitize_for_json(bundle.metrics),
        "audit": audit_payload,
        "state_summary": _df_to_clean_records(bundle.state_summary),
        "explained_events": _df_to_clean_records(bundle.explained_events_df),
        "telemetry": _downsample_telemetry(scored, max_points=max_points),
        "flagged_rows_csv": flagged_rows_csv,
        "explained_events_csv": explained_events_csv,
    }
    return _sanitize_for_json(payload)


def _validate_pipeline_params(
    model_key: str,
    val_alert_rate: float,
    min_consecutive: int,
    eval_partition: str,
    profile_key: str = "standard",
) -> tuple[str, float, int, str, str]:
    if model_key not in MODEL_LABELS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported model_key '{model_key}'. Choose from {list(MODEL_LABELS)}.",
        )
    if not (0.001 <= val_alert_rate <= 0.5):
        raise HTTPException(status_code=400, detail="val_alert_rate must be between 0.001 and 0.5.")
    if min_consecutive < 1 or min_consecutive > 50:
        raise HTTPException(status_code=400, detail="min_consecutive must be between 1 and 50.")
    if eval_partition not in {"val_and_test", "test_only", "full"}:
        raise HTTPException(
            status_code=400,
            detail="eval_partition must be one of 'val_and_test', 'test_only', 'full'.",
        )
    if profile_key not in DRILLING_PROFILES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported profile_key '{profile_key}'. Choose from {list(DRILLING_PROFILES)}.",
        )
    return model_key, float(val_alert_rate), int(min_consecutive), eval_partition, profile_key


@lru_cache(maxsize=24)
def _run_default_analysis_cached(
    model_key: str,
    val_alert_rate: float,
    min_consecutive: int,
    eval_partition: str,
    lang: str,
    max_points: int,
    profile_key: str = "standard",
) -> dict[str, Any]:
    df_si, source_key, well_name = _load_default_dataset()
    bundle = run_drillsense_pipeline(
        df_si=df_si,
        model_key=model_key,
        target_val_alert_rate=val_alert_rate,
        min_consecutive=min_consecutive,
        eval_partition=eval_partition,
        lang=lang,
        profile_key=profile_key,
    )
    return _serialize_bundle(
        bundle,
        source_key=source_key,
        well_name=well_name,
        max_points=max_points,
        profile_key=profile_key,
    )


@app.get("/api/health")
def get_health() -> dict[str, str]:
    return {"status": "ok", "service": "drillsense-api"}


@app.get("/api/translations")
def get_translations(lang: str = Query("az")) -> dict[str, Any]:
    norm_lang = _normalize_lang(lang)
    return {
        "lang": norm_lang,
        "supported_languages": list(SUPPORTED_LANGUAGES),
        "language_labels": LANGUAGE_LABELS,
        "ui": UI_STRINGS[norm_lang],
        "model_labels": MODEL_LABELS_BY_LANG[norm_lang],
        "state_labels": STATE_LABELS_BY_LANG[norm_lang],
    }


@app.get("/api/analyze")
def analyze_default(
    model_key: str = Query("exp_c"),
    val_alert_rate: float = Query(0.05),
    min_consecutive: int = Query(3),
    eval_partition: str = Query("val_and_test"),
    lang: str = Query("az"),
    max_points: int = Query(1200, ge=10, le=10000),
    profile_key: str = Query("standard"),
) -> dict[str, Any]:
    m_key, v_rate, m_cons, e_part, p_key = _validate_pipeline_params(
        model_key, val_alert_rate, min_consecutive, eval_partition, profile_key
    )
    norm_lang = _normalize_lang(lang)
    return _run_default_analysis_cached(
        m_key, round(v_rate, 6), m_cons, e_part, norm_lang, int(max_points), p_key
    )


@app.post("/api/analyze/csv")
@app.post("/api/analyze/upload")
async def analyze_csv(
    request: Request,
    file: UploadFile = File(...),
    bit_diam_in: float | None = Form(None),
    model_key: str | None = Form(None),
    val_alert_rate: float | None = Form(None),
    min_consecutive: int | None = Form(None),
    eval_partition: str | None = Form(None),
    lang: str | None = Form(None),
    max_points: int | None = Form(None),
    profile_key: str | None = Form(None),
) -> dict[str, Any]:
    qp = request.query_params
    resolved_bit_diam = float(
        bit_diam_in if bit_diam_in is not None else qp.get("bit_diam_in", 8.75)
    )
    resolved_model_key = str(
        model_key if model_key is not None else qp.get("model_key", "exp_c")
    )
    resolved_val_rate = float(
        val_alert_rate if val_alert_rate is not None else qp.get("val_alert_rate", 0.05)
    )
    resolved_min_cons = int(
        min_consecutive if min_consecutive is not None else qp.get("min_consecutive", 3)
    )
    resolved_eval_part = str(
        eval_partition if eval_partition is not None else qp.get("eval_partition", "val_and_test")
    )
    resolved_lang = _normalize_lang(
        str(lang if lang is not None else qp.get("lang", "az"))
    )
    resolved_max_points = max(
        10,
        min(
            10000,
            int(max_points if max_points is not None else qp.get("max_points", 1200)),
        ),
    )
    resolved_profile_key = str(
        profile_key if profile_key is not None else qp.get("profile_key", "standard")
    )

    m_key, v_rate, m_cons, e_part, p_key = _validate_pipeline_params(
        resolved_model_key,
        resolved_val_rate,
        resolved_min_cons,
        resolved_eval_part,
        resolved_profile_key,
    )

    file_bytes = await file.read()
    if not file_bytes or len(file_bytes.strip()) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    orig_name = file.filename or "uploaded_well.csv"
    suffix = Path(orig_name).suffix.lower()
    if suffix not in {".csv", ".xlsx", ".las"}:
        suffix = ".csv"

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name
        df_si, ingestion_meta = load_drillsense_file_with_metadata(
            tmp_path,
            filename=orig_name,
            normalize_si=True,
            default_bit_diameter_in=resolved_bit_diam,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse uploaded file: {exc}") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    if len(df_si) < 10:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file must contain at least 10 valid telemetry rows.",
        )

    well_name = (
        str(ingestion_meta["well_name_from_file"])
        if ingestion_meta.get("well_name_from_file")
        else (Path(orig_name).stem or "Uploaded Well File")
    )
    try:
        bundle = run_drillsense_pipeline(
            df_si=df_si,
            model_key=m_key,
            target_val_alert_rate=v_rate,
            min_consecutive=m_cons,
            eval_partition=e_part,
            lang=resolved_lang,
            profile_key=p_key,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"File is missing required telemetry channels or could not be analyzed: {exc}",
        ) from exc
    return _serialize_bundle(
        bundle,
        source_key="src_uploaded",
        well_name=well_name,
        max_points=resolved_max_points,
        profile_key=p_key,
        ingestion_meta=ingestion_meta,
    )


@app.get("/api/export/flagged")
def export_flagged_csv(
    model_key: str = Query("exp_c"),
    val_alert_rate: float = Query(0.05),
    min_consecutive: int = Query(3),
    eval_partition: str = Query("val_and_test"),
    lang: str = Query("az"),
    profile_key: str = Query("standard"),
) -> Response:
    m_key, v_rate, m_cons, e_part, p_key = _validate_pipeline_params(
        model_key, val_alert_rate, min_consecutive, eval_partition, profile_key
    )
    norm_lang = _normalize_lang(lang)
    result = _run_default_analysis_cached(
        m_key, round(v_rate, 6), m_cons, e_part, norm_lang, 1200, p_key
    )
    return Response(
        content=result["flagged_rows_csv"],
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="drillsense_flagged_rows.csv"'},
    )


@app.get("/api/export/events")
def export_events_csv(
    model_key: str = Query("exp_c"),
    val_alert_rate: float = Query(0.05),
    min_consecutive: int = Query(3),
    eval_partition: str = Query("val_and_test"),
    lang: str = Query("az"),
    profile_key: str = Query("standard"),
) -> Response:
    m_key, v_rate, m_cons, e_part, p_key = _validate_pipeline_params(
        model_key, val_alert_rate, min_consecutive, eval_partition, profile_key
    )
    norm_lang = _normalize_lang(lang)
    result = _run_default_analysis_cached(
        m_key, round(v_rate, 6), m_cons, e_part, norm_lang, 1200, p_key
    )
    return Response(
        content=result["explained_events_csv"],
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="drillsense_explained_events.csv"'},
    )


def _read_table_records(filename: str) -> list[dict[str, Any]]:
    path = TABLES_DIR / filename
    if not path.exists():
        return []
    df = pd.read_csv(path)
    return _df_to_clean_records(df)


@app.get("/api/experiments")
def get_experiments() -> dict[str, list[dict[str, Any]]]:
    return {
        "week2_experiment_comparison": _read_table_records("week2_experiment_comparison.csv"),
        "week2_pre_td_active_drilling_comparison": _read_table_records(
            "week2_pre_td_active_drilling_comparison.csv"
        ),
        "week2_synthetic_robustness": _read_table_records("week2_synthetic_robustness.csv"),
    }
