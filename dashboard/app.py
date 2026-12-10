"""DrillSense — Interactive Drilling Anomaly Detection & Replay Dashboard."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.pipeline import (
    MODEL_LABELS,
    PipelineBundle,
    load_enriched_or_csv,
    run_drillsense_pipeline,
)

DEFAULT_PARQUET = PROJECT_ROOT / "data" / "processed" / "utah_forge_16B_week1_enriched.parquet"
WEEK2_TABLES_DIR = PROJECT_ROOT / "reports" / "tables"

st.set_page_config(
    page_title="DrillSense — Drilling Anomaly Detection",
    page_icon=":material/precision_manufacturing:",
    layout="wide",
)


def _init_session_state() -> None:
    defaults = {
        "replay_cursor": 60,
        "replay_playing": False,
        "last_data_sig": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


@st.cache_data(show_spinner="Loading SI-normalized drilling log...")
def cached_load_data(
    uploaded_bytes: bytes | None,
    bit_diameter_in: float,
    max_rows: int | None,
) -> pd.DataFrame:
    if uploaded_bytes is not None:
        return load_enriched_or_csv(
            uploaded_csv_bytes=uploaded_bytes,
            default_bit_diameter_in=bit_diameter_in,
            max_rows=max_rows,
        )
    if DEFAULT_PARQUET.exists():
        return load_enriched_or_csv(
            parquet_path=DEFAULT_PARQUET,
            max_rows=max_rows,
        )
    # Fallback minimal demo sample only if no local Parquet or CSV is present
    ts = pd.date_range("2023-07-01 00:00:00", periods=300, freq="10s", tz="UTC")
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


@st.cache_data(show_spinner="Running physics engine and anomaly detection...")
def cached_run_pipeline(
    data_sig: str,
    df: pd.DataFrame,
    model_key: str,
    val_alert_rate: float,
    min_consecutive: int,
    eval_partition: str,
) -> PipelineBundle:
    _ = data_sig
    return run_drillsense_pipeline(
        df_si=df,
        model_key=model_key,
        target_val_alert_rate=val_alert_rate,
        min_consecutive=min_consecutive,
        eval_partition=eval_partition,
    )


def _build_timeline_figure(df: pd.DataFrame, title_text: str, max_points: int = 2500) -> go.Figure:
    """Build a 3-panel drilling telemetry + surface MSE + anomaly figure."""
    if len(df) > max_points:
        step = max(1, len(df) // max_points)
        plot_df = df.iloc[::step].copy()
        anom_pts = df[df["anomaly_kept"]].copy()
    else:
        plot_df = df.copy()
        anom_pts = df[df["anomaly_kept"]].copy()

    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        subplot_titles=(
            "Surface torque vs. physics expectation (kN·m)",
            "Rate of penetration vs. physics expectation (m/hr)",
            "Surface-derived MSE proxy (MPa, log scale) & sustained anomaly alerts",
        ),
    )

    x_vals = plot_df["timestamp"] if "timestamp" in plot_df.columns else plot_df.index

    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=plot_df["torque_nm"] * 1e-3,
            name="Actual torque (kN·m)",
            line={"color": "#1f78b4", "width": 1.3},
        ),
        row=1,
        col=1,
    )
    if "torque_expected_nm" in plot_df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=plot_df["torque_expected_nm"] * 1e-3,
                name="Expected torque (kN·m)",
                line={"color": "#33a02c", "width": 1.3, "dash": "dash"},
            ),
            row=1,
            col=1,
        )

    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=plot_df["rop_m_s"] * 3600.0,
            name="Actual ROP (m/hr)",
            line={"color": "#6a3d9a", "width": 1.3},
        ),
        row=2,
        col=1,
    )
    if "rop_expected_m_s" in plot_df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=plot_df["rop_expected_m_s"] * 3600.0,
                name="Expected ROP (m/hr)",
                line={"color": "#ff7f00", "width": 1.3, "dash": "dash"},
            ),
            row=2,
            col=1,
        )

    mse_vals = plot_df["mse_surface_proxy_mpa"]
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=mse_vals,
            name="Surface MSE proxy (MPa)",
            line={"color": "#262730", "width": 1.3},
        ),
        row=3,
        col=1,
    )

    if len(anom_pts) > 0:
        ax = anom_pts["timestamp"] if "timestamp" in anom_pts.columns else anom_pts.index
        ay = anom_pts["mse_surface_proxy_mpa"].fillna(1.0)
        fig.add_trace(
            go.Scatter(
                x=ax,
                y=ay,
                mode="markers",
                name="Sustained anomaly alert",
                marker={"color": "#d62728", "size": 7, "symbol": "diamond"},
            ),
            row=3,
            col=1,
        )

    fig.update_yaxes(type="log", row=3, col=1)
    fig.update_layout(
        height=680,
        title_text=title_text,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "left", "x": 0.0},
        margin={"l": 45, "r": 25, "t": 85, "b": 40},
    )
    return fig


def _render_sidebar() -> dict:
    with st.sidebar:
        st.header(":material/tune: Configuration")
        uploaded_file = st.file_uploader(
            "Upload Pason drilling CSV (optional)",
            type=["csv"],
            help="Leave empty to use the processed Utah FORGE Well 16B(78)-32 dataset.",
        )
        uploaded_bytes = uploaded_file.getvalue() if uploaded_file is not None else None

        scope_choice = st.segmented_control(
            "Dataset scope",
            options=["Recent 150k rows", "Full log"],
            default="Recent 150k rows",
            key="dataset_scope",
        )
        max_rows = 150_000 if scope_choice == "Recent 150k rows" else None

        bit_diam_in = st.number_input(
            "Fallback bit diameter (in)",
            min_value=3.0,
            max_value=36.0,
            value=8.75,
            step=0.25,
            help="Used only if no hole/bit diameter column is present in an uploaded CSV.",
        )

        st.divider()
        model_key = st.selectbox(
            "Anomaly detection model",
            options=list(MODEL_LABELS.keys()),
            format_func=lambda k: MODEL_LABELS[k],
            index=0,
        )
        eval_partition = st.segmented_control(
            "Evaluation window",
            options=["val_and_test", "test_only"],
            format_func=lambda x: "Val + Test (30%)" if x == "val_and_test" else "Test only (15%)",
            default="val_and_test",
        )
        val_alert_rate = st.slider(
            "Validation calibration rate",
            min_value=0.01,
            max_value=0.10,
            value=0.05,
            step=0.01,
            help="Target alert quantile calibrated strictly on the chronological validation split.",
        )
        min_consecutive = st.slider(
            "Persistence filter (min samples)",
            min_value=1,
            max_value=10,
            value=3,
            step=1,
            help="Suppresses transient 1–2 sample blips; 3 samples = 30 s at 10-s cadence.",
        )

    return {
        "uploaded_bytes": uploaded_bytes,
        "uploaded_name": uploaded_file.name if uploaded_file is not None else "utah_forge_16B_week1_enriched.parquet",
        "max_rows": max_rows,
        "bit_diam_in": float(bit_diam_in),
        "model_key": model_key,
        "eval_partition": eval_partition or "val_and_test",
        "val_alert_rate": float(val_alert_rate),
        "min_consecutive": int(min_consecutive),
    }


def _render_overview_view(bundle: PipelineBundle) -> None:
    m = bundle.metrics
    cols = st.columns(4)
    kpi_items = [
        ("Evaluated samples", f"{m['n_rows']:,}", f"{bundle.model_key.upper()} mode"),
        ("Sustained alerts", f"{m['n_alerts']:,}", f"{m['alert_rate_pct']:.2f}% of samples"),
        ("Active drilling alerts", f"{m['drilling_alerts']:,}", f"{m['drilling_alert_rate_pct']:.2f}% of drilling"),
        ("Grouped events", f"{m['n_events']:,}", f"Median {m['median_event_dur_sec']:.0f} s"),
    ]
    for col, (label, value, sub) in zip(cols, kpi_items):
        with col:
            with st.container(border=True):
                st.metric(label=label, value=value, delta=sub, delta_color="off")

    fig = _build_timeline_figure(
        bundle.scored_df,
        title_text=f"Telemetry & surface MSE proxy timeline — {bundle.model_label}",
    )
    st.plotly_chart(
        fig,
        width="stretch",
        alt="Three-panel time-series chart showing surface torque, rate of penetration, and surface MSE proxy with sustained anomaly markers.",
    )

    with st.container(border=True):
        st.subheader("Operational-state distribution")
        st.dataframe(
            bundle.state_summary,
            width="stretch",
            hide_index=True,
            alt="Summary table of drilling operational states with sample counts, shares, and cumulative hours.",
        )


def _render_replay_view(bundle: PipelineBundle) -> None:
    scored = bundle.scored_df
    n_total = len(scored)
    if n_total < 10:
        st.warning("Not enough rows for replay playback.", title="Insufficient rows")
        return

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.2, 1.5, 1.5, 1.0], vertical_alignment="bottom")
        with c1:
            playing = st.toggle(
                "Auto-play replay",
                key="replay_playing",
                help="Advances the historical cursor every 1.5 seconds without blocking the app.",
            )
        with c2:
            window_len = st.slider(
                "Replay window (samples)",
                min_value=60,
                max_value=min(1200, n_total),
                value=min(300, n_total),
                step=30,
            )
        with c3:
            step_size = st.slider(
                "Step per tick (samples)",
                min_value=5,
                max_value=100,
                value=20,
                step=5,
            )
        with c4:
            if st.button("Reset", icon=":material/replay:", width="stretch"):
                st.session_state["replay_cursor"] = window_len
                st.session_state["replay_playing"] = False

    run_every = 1.5 if playing else None

    @st.fragment(run_every=run_every)
    def _replay_fragment() -> None:
        if st.session_state.get("replay_playing", False):
            next_pos = st.session_state["replay_cursor"] + step_size
            if next_pos >= n_total:
                st.session_state["replay_cursor"] = n_total
                st.session_state["replay_playing"] = False
            else:
                st.session_state["replay_cursor"] = next_pos

        cursor = st.slider(
            "Playback position (sample index)",
            min_value=min(window_len, n_total),
            max_value=n_total,
            value=min(max(st.session_state["replay_cursor"], min(window_len, n_total)), n_total),
            key="replay_slider_pos",
        )
        st.session_state["replay_cursor"] = cursor

        start_idx = max(0, cursor - window_len)
        win_df = scored.iloc[start_idx:cursor].copy()
        latest = win_df.iloc[-1]

        is_anom = bool(latest["anomaly_kept"])
        st_name = str(latest.get("operational_state", "unknown"))
        mse_val = latest.get("mse_surface_proxy_mpa", np.nan)
        mse_str = f"{mse_val:.1f} MPa" if pd.notna(mse_val) else "N/A (non-drilling)"

        if is_anom:
            st.error(
                f"Time: {latest.get('timestamp', cursor)} | State: {st_name} | Surface MSE: {mse_str} | Score: {latest['anomaly_score']:.3f}",
                title="Advisory anomaly alert — engineering inspection recommended",
                icon=":material/warning:",
            )
        else:
            st.success(
                f"Time: {latest.get('timestamp', cursor)} | State: {st_name} | Surface MSE: {mse_str} | Score: {latest['anomaly_score']:.3f}",
                title="Normal operating envelope relative to state baseline",
                icon=":material/check_circle:",
            )

        fig = _build_timeline_figure(
            win_df,
            title_text=f"Replay window [{start_idx:,} : {cursor:,}] — {st_name}",
            max_points=1200,
        )
        st.plotly_chart(
            fig,
            width="stretch",
            alt="Sliding-window replay chart of torque, ROP, and surface MSE proxy up to the current playback timestamp.",
        )

    _replay_fragment()


def _render_explain_and_export_view(bundle: PipelineBundle) -> None:
    st.subheader("Explainable anomaly alerts & CSV export")
    explained = bundle.explained_events_df

    c1, c2 = st.columns(2)
    with c1:
        flagged_only = bundle.scored_df[bundle.scored_df["anomaly_kept"]].copy()
        flagged_csv = flagged_only.to_csv(index=False).encode("utf-8")
        st.download_button(
            f"Download flagged rows CSV ({len(flagged_only):,} rows)",
            data=flagged_csv,
            file_name=f"drillsense_{bundle.model_key}_flagged_rows.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )
    with c2:
        events_csv = explained.to_csv(index=False).encode("utf-8")
        st.download_button(
            f"Download explained events CSV ({len(explained):,} events)",
            data=events_csv,
            file_name=f"drillsense_{bundle.model_key}_explained_events.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )

    if len(explained) == 0:
        st.info(
            "No sustained anomaly events exceeded the persistence threshold in the selected window.",
            title="No sustained events",
        )
        return

    st.dataframe(
        explained[
            [
                "event_id",
                "operational_state",
                "n_samples",
                "duration_sec",
                "peak_score",
                "evidence",
                "interpretation",
            ]
        ],
        width="stretch",
        hide_index=True,
        alt="Table of grouped anomaly events with operational state, duration, peak score, evidence, and engineering interpretation.",
    )

    st.subheader("Detailed engineering alert cards (top 5)")
    for _, evt in explained.head(5).iterrows():
        with st.container(border=True):
            st.markdown(f"**{evt['event_id']} — {evt['time_window']}**")
            st.caption(
                f"Status: {evt['status']} | Operational state: `{evt['operational_state']}` | Peak score: `{evt['peak_score']}`"
            )
            st.markdown(f"- **Evidence:** {evt['evidence']}")
            st.markdown(f"- **Interpretation:** {evt['interpretation']}")
            st.markdown(f"- **Inspection context:** {evt['inspection_context']}")


def _render_experiments_and_audit_view(bundle: PipelineBundle) -> None:
    st.subheader("Week 2 benchmark results (Experiments A–D)")
    comp_path = WEEK2_TABLES_DIR / "week2_experiment_comparison.csv"
    rob_path = WEEK2_TABLES_DIR / "week2_synthetic_robustness.csv"

    if comp_path.exists():
        comp_df = pd.read_csv(comp_path)
        st.dataframe(
            comp_df,
            width="stretch",
            hide_index=True,
            alt="Comparison table of Experiments A through D showing alert counts, alert rates, transition alert shares, and event durations.",
        )
    if rob_path.exists():
        st.subheader("Controlled synthetic fault robustness (explicitly synthetic)")
        rob_df = pd.read_csv(rob_path)
        st.dataframe(
            rob_df,
            width="stretch",
            hide_index=True,
            alt="Synthetic fault robustness test table showing recall and detection latency across four controlled fault scenarios.",
        )

    st.subheader("Live dataset quality audit")
    a = bundle.audit
    st.caption(
        f"Rows x Cols: {a.n_rows:,} x {a.n_cols} | RAM: {a.memory_mb:.2f} MB | "
        f"Monotonic UTC: {a.is_monotonic_time} | Duplicates: {a.duplicate_timestamps} | "
        f"Median dt: {a.median_dt_sec} s | Gaps > 60 s: {a.gaps_over_60s}"
    )
    st.dataframe(
        a.column_summary,
        width="stretch",
        hide_index=True,
        alt="Channel completeness and physical range summary table for the loaded drilling dataset.",
    )


def main() -> None:
    _init_session_state()
    cfg = _render_sidebar()

    st.title(":material/oil_barrel: DrillSense — Physics-informed drilling anomaly prototype")
    st.caption(
        "Research prototype combining SI-normalized surface telemetry, operational-state conditioning, "
        "Teale (1965) surface MSE proxy, and unsupervised ML. Not a real-time rig control system."
    )

    df_si = cached_load_data(
        uploaded_bytes=cfg["uploaded_bytes"],
        bit_diameter_in=cfg["bit_diam_in"],
        max_rows=cfg["max_rows"],
    )
    sig_raw = f"{cfg['uploaded_name']}:{len(df_si)}:{cfg['max_rows']}:{cfg['bit_diam_in']}"
    data_sig = hashlib.sha256(sig_raw.encode("utf-8")).hexdigest()[:12]

    if st.session_state["last_data_sig"] != data_sig:
        st.session_state["last_data_sig"] = data_sig
        st.session_state["replay_cursor"] = min(300, len(df_si))
        st.session_state["replay_playing"] = False

    bundle = cached_run_pipeline(
        data_sig=data_sig,
        df=df_si,
        model_key=cfg["model_key"],
        val_alert_rate=cfg["val_alert_rate"],
        min_consecutive=cfg["min_consecutive"],
        eval_partition=cfg["eval_partition"],
    )

    view = st.segmented_control(
        "Dashboard view",
        options=[
            "Overview & timeline",
            "Replay mode",
            "Explainable alerts & export",
            "Experiments & data audit",
        ],
        default="Overview & timeline",
        label_visibility="collapsed",
    )

    if view == "Overview & timeline":
        _render_overview_view(bundle)
    elif view == "Replay mode":
        _render_replay_view(bundle)
    elif view == "Explainable alerts & export":
        _render_explain_and_export_view(bundle)
    else:
        _render_experiments_and_audit_view(bundle)


if __name__ == "__main__":
    main()
