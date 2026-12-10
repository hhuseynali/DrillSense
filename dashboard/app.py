"""DrillSense — İnteraktiv Qazma Anomaliyalarının Aşkarlanması və Təkrar Oynatma Paneli."""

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
    MODEL_LABELS_AZ,
    PipelineBundle,
    load_enriched_or_csv,
    run_drillsense_pipeline,
)

DEFAULT_PARQUET = PROJECT_ROOT / "data" / "processed" / "utah_forge_16B_week1_enriched.parquet"
CLOUD_SAMPLE_PARQUET = PROJECT_ROOT / "data" / "sample" / "utah_forge_16B_cloud_sample.parquet"
WEEK2_TABLES_DIR = PROJECT_ROOT / "reports" / "tables"

STATE_LABELS_AZ: dict[str, str] = {
    "drilling": "Qazma",
    "circulating": "Dövriyyə",
    "connection": "Birləşmə",
    "tripping": "Boruların hərəkəti",
    "idle": "Boşdayanma",
    "unknown": "Naməlum",
}

STATE_COLORS: dict[str, str] = {
    "drilling": "#0F766E",
    "circulating": "#0284C7",
    "tripping": "#D97706",
    "connection": "#7C3AED",
    "idle": "#64748B",
    "unknown": "#EA580C",
}

st.set_page_config(
    page_title="DrillSense — Qazma anomaliyalarının analitik paneli",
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


@st.cache_data(show_spinner="SI normallaşdırılmış qazma jurnalı yüklənir...")
def cached_load_data(
    uploaded_bytes: bytes | None,
    bit_diameter_in: float,
    max_rows: int | None,
) -> tuple[pd.DataFrame, str]:
    if uploaded_bytes is not None:
        df = load_enriched_or_csv(
            uploaded_csv_bytes=uploaded_bytes,
            default_bit_diameter_in=bit_diameter_in,
            max_rows=max_rows,
        )
        return df, "Yüklənmiş Pason CSV"
    if DEFAULT_PARQUET.exists():
        df = load_enriched_or_csv(
            parquet_path=DEFAULT_PARQUET,
            max_rows=max_rows,
        )
        return df, "Utah FORGE 16B(78)-32 (tam jurnal)"
    if CLOUD_SAMPLE_PARQUET.exists():
        df = load_enriched_or_csv(
            parquet_path=CLOUD_SAMPLE_PARQUET,
            max_rows=max_rows,
        )
        return df, "Utah FORGE 16B(78)-32 (25 min sətir)"

    ts = pd.date_range("2023-07-01 00:00:00", periods=300, freq="10s", tz="UTC")
    rng = np.random.default_rng(42)
    wob = rng.normal(120_000.0, 4_000.0, size=300)
    rpm = rng.normal(110.0, 3.0, size=300)
    torque = 0.09 * wob + 24.0 * rpm + rng.normal(0.0, 300.0, size=300)
    rop = 1.1e-7 * wob + 4e-5 * rpm + rng.normal(0.0, 3e-4, size=300)
    torque[250:262] += 15_000.0
    rop[250:262] *= 0.3
    demo_df = pd.DataFrame(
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
    return demo_df, "Ehtiyat sintetik demo nümunəsi"


@st.cache_data(show_spinner="Fizika mühərriki və anomaliya modeli işlədilir...")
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
        lang="az",
    )


def _downsample_sparkline(series: pd.Series, n_pts: int = 36) -> list[float] | None:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2:
        return None
    step = max(1, len(clean) // n_pts)
    return [round(float(v), 4) for v in clean.iloc[::step].head(n_pts)]


def _build_timeline_figure(df: pd.DataFrame, max_points: int = 2500) -> go.Figure:
    """Burucu moment, ROP və səth MSE proksisi üzrə şəffaf fonlu 3-panelli qrafik."""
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
        vertical_spacing=0.13,
        subplot_titles=(
            "1. Səth burucu momenti (kN·m)",
            "2. Qazma sürəti — ROP (m/saat)",
            "3. Səth MSE proksisi (MPa, loq.) və anomaliyalar",
        ),
    )

    x_vals = plot_df["timestamp"] if "timestamp" in plot_df.columns else plot_df.index

    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=plot_df["torque_nm"] * 1e-3,
            name="Moment",
            line={"color": "#0284C7", "width": 1.5},
        ),
        row=1,
        col=1,
    )
    if "torque_expected_nm" in plot_df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=plot_df["torque_expected_nm"] * 1e-3,
                name="Moment (gözl.)",
                line={"color": "#059669", "width": 1.4, "dash": "dash"},
            ),
            row=1,
            col=1,
        )

    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=plot_df["rop_m_s"] * 3600.0,
            name="ROP",
            line={"color": "#7C3AED", "width": 1.5},
        ),
        row=2,
        col=1,
    )
    if "rop_expected_m_s" in plot_df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=plot_df["rop_expected_m_s"] * 3600.0,
                name="ROP (gözl.)",
                line={"color": "#EA580C", "width": 1.4, "dash": "dash"},
            ),
            row=2,
            col=1,
        )

    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=plot_df["mse_surface_proxy_mpa"],
            name="MSE proksisi",
            line={"color": "#0F766E", "width": 1.5},
            fill="tozeroy",
            fillcolor="rgba(15, 118, 110, 0.08)",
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
                name="Anomaliya",
                marker={"color": "#DC2626", "size": 7, "symbol": "diamond"},
            ),
            row=3,
            col=1,
        )

    grid_color = "rgba(148, 163, 184, 0.22)"
    fig.update_xaxes(showgrid=True, gridcolor=grid_color)
    fig.update_yaxes(showgrid=True, gridcolor=grid_color)
    fig.update_yaxes(type="log", row=3, col=1)
    fig.update_annotations(font={"size": 13}, x=0.0, xanchor="left", yshift=10)
    fig.update_layout(
        height=780,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.09,
            "xanchor": "center",
            "x": 0.5,
            "font": {"size": 11},
        },
        margin={"l": 48, "r": 18, "t": 44, "b": 110},
    )
    return fig


def _build_state_bar_figure(state_summary: pd.DataFrame) -> go.Figure:
    """Əməliyyat vəziyyətlərinin saat üzrə üfüqi diaqramı."""
    ordered = state_summary.sort_values("duration_hours", ascending=True)
    labels = [STATE_LABELS_AZ.get(str(s), str(s)) for s in ordered["operational_state"]]
    colors = [STATE_COLORS.get(str(s), "#64748B") for s in ordered["operational_state"]]

    fig = go.Figure(
        go.Bar(
            x=ordered["duration_hours"],
            y=labels,
            orientation="h",
            marker_color=colors,
            text=[f"{h:.1f} s ({p:.1f}%)" for h, p in zip(ordered["duration_hours"], ordered["share_pct"])],
            textposition="auto",
        )
    )
    fig.update_layout(
        height=300,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_title="Müddət (saat)",
        yaxis_title="",
        margin={"l": 10, "r": 20, "t": 15, "b": 35},
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(148, 163, 184, 0.22)")
    return fig


def _render_sidebar() -> dict:
    with st.sidebar:
        st.header(":material/database: Məlumat mənbəyi")
        uploaded_file = st.file_uploader(
            "Pason CSV faylı yüklə (istəyə bağlı)",
            type=["csv"],
            help="Boş saxlasanız, hazır Utah FORGE Well 16B(78)-32 dataseti istifadə olunacaq.",
        )
        uploaded_bytes = uploaded_file.getvalue() if uploaded_file is not None else None

        scope_choice = st.segmented_control(
            "Dataset həcmi",
            options=["Son 150 min sətir", "Tam jurnal"],
            default="Son 150 min sətir",
            key="dataset_scope",
        )
        max_rows = 150_000 if scope_choice == "Son 150 min sətir" else None

        bit_diam_in = st.number_input(
            "Ehtiyat balta diametri (düym)",
            min_value=3.0,
            max_value=36.0,
            value=8.75,
            step=0.25,
            help="Yalnız yüklənmiş CSV-də quyu/balta diametri sütunu olmadıqda istifadə olunur.",
        )

        st.header(":material/tune: Model və kalibrasiya")
        model_key = st.selectbox(
            "Anomaliya aşkarlama modeli",
            options=list(MODEL_LABELS_AZ.keys()),
            format_func=lambda k: MODEL_LABELS_AZ[k],
            index=0,
        )
        eval_partition = st.segmented_control(
            "Qiymətləndirmə pəncərəsi",
            options=["val_and_test", "test_only"],
            format_func=lambda x: "Val + Test (30%)" if x == "val_and_test" else "Yalnız Test (15%)",
            default="val_and_test",
        )
        val_alert_rate = st.slider(
            "Validasiya kalibrasiya həddi",
            min_value=0.01,
            max_value=0.10,
            value=0.05,
            step=0.01,
            help="Xəbərdarlıq həddi yalnız xronoloji validasiya hissəsində kalibrlənir.",
        )
        min_consecutive = st.slider(
            "Davamlılıq filtri (min. nümunə)",
            min_value=1,
            max_value=10,
            value=3,
            step=1,
            help="1–2 nümunəlik ani sıçrayışları süzür; 3 nümunə = 10-saniyəlik addımda 30 s.",
        )
        st.caption("8 GB RAM və Render bulud mühiti üçün Parquet axını ilə optimizasiya edilib.")

    return {
        "uploaded_bytes": uploaded_bytes,
        "uploaded_name": uploaded_file.name if uploaded_file is not None else "default_utah_forge",
        "max_rows": max_rows,
        "bit_diam_in": float(bit_diam_in),
        "model_key": model_key,
        "eval_partition": eval_partition or "val_and_test",
        "val_alert_rate": float(val_alert_rate),
        "min_consecutive": int(min_consecutive),
    }


def _render_overview_view(bundle: PipelineBundle) -> None:
    m = bundle.metrics
    scored = bundle.scored_df
    score_spark = _downsample_sparkline(scored["anomaly_score"])
    mse_spark = _downsample_sparkline(scored["mse_surface_proxy_mpa"])
    rop_spark = _downsample_sparkline(scored["rop_m_s"] * 3600.0)

    cols = st.columns(4)
    kpi_items = [
        ("Qiymətləndirilən nümunə", f"{m['n_rows']:,}", f"{bundle.model_key.upper()} rejimi", rop_spark),
        ("Davamlı xəbərdarlıqlar", f"{m['n_alerts']:,}", f"Nümunələrin {m['alert_rate_pct']:.2f}%-i", score_spark),
        ("Aktiv qazma siqnalları", f"{m['drilling_alerts']:,}", f"Qazmanın {m['drilling_alert_rate_pct']:.2f}%-i", mse_spark),
        ("Qruplaşdırılmış hadisə", f"{m['n_events']:,}", f"Median {m['median_event_dur_sec']:.0f} s", score_spark),
    ]
    for col, (label, value, sub, spark) in zip(cols, kpi_items):
        with col:
            with st.container(border=True, height="stretch"):
                st.metric(
                    label=label,
                    value=value,
                    delta=sub,
                    delta_color="off",
                    chart_data=spark,
                    chart_type="area",
                )

    with st.container(border=True):
        st.subheader("Telemetriya və səth MSE proksisi zaman xətti", icon=":material/show_chart:")
        st.caption(bundle.model_label)
        fig = _build_timeline_figure(scored)
        st.plotly_chart(
            fig,
            width="stretch",
            alt="Burucu moment, qazma sürəti və səth MSE proksisini davamlı anomaliya nöqtələri ilə göstərən üçpanelli zaman xətti qrafiki.",
        )

    with st.container(border=True):
        st.subheader("Əməliyyat vəziyyətlərinin paylanması", icon=":material/donut_large:")
        left_col, right_col = st.columns([1.25, 1.0])
        display_states = bundle.state_summary.copy()
        display_states["operational_state"] = display_states["operational_state"].map(
            lambda s: f"{STATE_LABELS_AZ.get(str(s), s)} ({s})"
        )
        display_states = display_states.rename(
            columns={
                "operational_state": "Əməliyyat vəziyyəti",
                "sample_count": "Nümunə sayı",
                "duration_sec": "Müddət (s)",
                "share_pct": "Pay (%)",
                "duration_hours": "Müddət (saat)",
            }
        )
        with left_col:
            st.dataframe(
                display_states,
                width="stretch",
                hide_index=True,
                column_config={
                    "Nümunə sayı": st.column_config.NumberColumn(format="%d"),
                    "Müddət (s)": st.column_config.NumberColumn(format="%.0f"),
                    "Pay (%)": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%"),
                    "Müddət (saat)": st.column_config.NumberColumn(format="%.2f"),
                },
                alt="Əməliyyat vəziyyətlərinin nümunə sayı, faiz payı və saat üzrə cədvəli.",
            )
        with right_col:
            st.plotly_chart(
                _build_state_bar_figure(bundle.state_summary),
                width="stretch",
                alt="Əməliyyat vəziyyətlərinin kumulyativ saat paylanmasını göstərən üfüqi sütun diaqramı.",
            )


def _render_replay_view(bundle: PipelineBundle) -> None:
    scored = bundle.scored_df
    n_total = len(scored)
    if n_total < 10:
        st.warning("Təkrar oynatma üçün kifayət qədər sətir yoxdur.", title="Məlumat azdır")
        return

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.2, 1.5, 1.5, 1.0], vertical_alignment="bottom")
        with c1:
            playing = st.toggle(
                "Avtomatik oynat (Replay)",
                key="replay_playing",
                help="Səhifəni bloklamadan hər 1.5 saniyədə tarixi kursoru irəli aparır.",
            )
        with c2:
            window_len = st.slider(
                "Görünüş pəncərəsi (nümunə)",
                min_value=60,
                max_value=min(1200, n_total),
                value=min(300, n_total),
                step=30,
            )
        with c3:
            step_size = st.slider(
                "Addım ölçüsü (nümunə)",
                min_value=5,
                max_value=100,
                value=20,
                step=5,
            )
        with c4:
            if st.button("Sıfırla", icon=":material/replay:", width="stretch"):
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
            "Oynatma mövqeyi (nümunə indeksi)",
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
        st_raw = str(latest.get("operational_state", "unknown"))
        st_name = STATE_LABELS_AZ.get(st_raw, st_raw)
        mse_val = latest.get("mse_surface_proxy_mpa", np.nan)
        mse_str = f"{mse_val:.1f} MPa" if pd.notna(mse_val) else "Yoxdur"
        depth_val = latest.get("bit_depth_m", np.nan)
        depth_str = f"{depth_val:.1f} m" if pd.notna(depth_val) else "—"
        rop_hr = latest.get("rop_m_s", 0.0) * 3600.0

        r_cols = st.columns(4)
        live_kpis = [
            ("Balta dərinliyi", depth_str, st_name),
            ("Faktiki ROP", f"{rop_hr:.1f} m/saat", "Cari sürət"),
            ("Səth MSE proksisi", mse_str, "Aktiv qazmada"),
            ("Anomaliya balı", f"{latest['anomaly_score']:.3f}", "Anomal" if is_anom else "Normal"),
        ]
        for col, (lbl, val, delta) in zip(r_cols, live_kpis):
            with col:
                with st.container(border=True, height="stretch"):
                    st.metric(label=lbl, value=val, delta=delta, delta_color="off")

        if is_anom:
            st.error(
                f"Zaman: {latest.get('timestamp', cursor)} | Vəziyyət: {st_name} | Səth MSE: {mse_str} | Bal: {latest['anomaly_score']:.3f}",
                title="Qeyri-adi nümunə — mühəndis yoxlaması tövsiyə olunur",
                icon=":material/warning:",
            )
        else:
            st.success(
                f"Zaman: {latest.get('timestamp', cursor)} | Vəziyyət: {st_name} | Səth MSE: {mse_str} | Bal: {latest['anomaly_score']:.3f}",
                title="Normal əməliyyat diapazonu (baza rejiminə uyğun)",
                icon=":material/check_circle:",
            )

        with st.container(border=True):
            st.subheader(f"Təkrar oynatma pəncərəsi [{start_idx:,} : {cursor:,}]", icon=":material/timeline:")
            st.caption(f"Cari əməliyyat vəziyyəti: {st_name}")
            fig = _build_timeline_figure(win_df, max_points=1200)
            st.plotly_chart(
                fig,
                width="stretch",
                alt="Cari oynatma anına qədər burucu moment, ROP və səth MSE proksisini göstərən sürüşən pəncərə qrafiki.",
            )

    _replay_fragment()


def _render_explain_and_export_view(bundle: PipelineBundle) -> None:
    st.subheader("İzahlı anomaliya xəbərdarlıqları və CSV ixracı", icon=":material/fact_check:")
    explained = bundle.explained_events_df

    c1, c2 = st.columns(2)
    with c1:
        flagged_only = bundle.scored_df[bundle.scored_df["anomaly_kept"]].copy()
        flagged_csv = flagged_only.to_csv(index=False).encode("utf-8")
        st.download_button(
            f"İşarələnmiş sətirləri yüklə — CSV ({len(flagged_only):,} sətir)",
            data=flagged_csv,
            file_name=f"drillsense_{bundle.model_key}_isarelenmis_setirler.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )
    with c2:
        events_csv = explained.to_csv(index=False).encode("utf-8")
        st.download_button(
            f"İzahlı hadisələri yüklə — CSV ({len(explained):,} hadisə)",
            data=events_csv,
            file_name=f"drillsense_{bundle.model_key}_izahli_hadiseler.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )

    if len(explained) == 0:
        st.info(
            "Seçilmiş pəncərədə davamlılıq həddini aşan anomaliya hadisəsi aşkarlanmadı.",
            title="Davamlı hadisə yoxdur",
        )
        return

    avail_states = sorted(explained["operational_state"].astype(str).unique().tolist())
    selected_states = st.pills(
        "Əməliyyat vəziyyətinə görə süzgəc",
        options=avail_states,
        default=avail_states,
        selection_mode="multi",
        format_func=lambda s: STATE_LABELS_AZ.get(s, s),
    )
    filtered = explained[explained["operational_state"].astype(str).isin(selected_states or avail_states)].copy()

    table_df = filtered[
        [
            "event_id",
            "operational_state",
            "n_samples",
            "duration_sec",
            "peak_score",
            "evidence",
            "interpretation",
        ]
    ].copy()
    table_df["operational_state"] = table_df["operational_state"].map(lambda s: STATE_LABELS_AZ.get(str(s), s))
    table_df = table_df.rename(
        columns={
            "event_id": "Hadisə ID",
            "operational_state": "Əməliyyat vəziyyəti",
            "n_samples": "Nümunə sayı",
            "duration_sec": "Müddət (s)",
            "peak_score": "Maks. bal",
            "evidence": "Sübut",
            "interpretation": "Şərh",
        }
    )
    st.dataframe(
        table_df,
        width="stretch",
        hide_index=True,
        column_config={
            "Nümunə sayı": st.column_config.NumberColumn(format="%d"),
            "Müddət (s)": st.column_config.NumberColumn(format="%.0f s"),
            "Maks. bal": st.column_config.NumberColumn(format="%.4f"),
        },
        alt="Qruplaşdırılmış anomaliya hadisələrinin müddət, bal, sübut və mühəndis şərhi cədvəli.",
    )

    st.subheader("Ətraflı mühəndislik xəbərdarlıq kartları (ilk 5)", icon=":material/assignment_late:")
    for _, evt in filtered.head(5).iterrows():
        st_az = STATE_LABELS_AZ.get(str(evt["operational_state"]), str(evt["operational_state"]))
        with st.container(border=True):
            with st.container(horizontal=True):
                st.markdown(f"**{evt['event_id']} — {evt['time_window']}**")
                st.badge("Yoxlama tövsiyə olunur", icon=":material/warning:", color="red")
                st.badge(st_az, icon=":material/engineering:", color="blue")
                st.badge(f"Bal: {evt['peak_score']}", color="orange")
            st.markdown(f"- **Sübut:** {evt['evidence']}")
            st.markdown(f"- **Şərh:** {evt['interpretation']}")
            st.markdown(f"- **Yoxlama konteksti:** {evt['inspection_context']}")


def _render_experiments_and_audit_view(bundle: PipelineBundle) -> None:
    st.subheader("Week 2 eksperiment nəticələri (Eksperiment A–D)", icon=":material/science:")
    comp_path = WEEK2_TABLES_DIR / "week2_experiment_comparison.csv"
    pre_td_path = WEEK2_TABLES_DIR / "week2_pre_td_active_drilling_comparison.csv"
    rob_path = WEEK2_TABLES_DIR / "week2_synthetic_robustness.csv"

    if comp_path.exists():
        with st.container(border=True):
            st.caption("Tam kampaniya Test hissəsi (112,036 sətir — TD sonrası qeyri-qazma dövrü)")
            st.dataframe(
                pd.read_csv(comp_path),
                width="stretch",
                hide_index=True,
                alt="Tam kampaniya üzrə Eksperiment A–D müqayisə cədvəli.",
            )
    if pre_td_path.exists():
        with st.container(border=True):
            st.caption("Pre-TD aktiv qazma kampaniyası Test hissəsi (95,194 sətir; 3,075 aktiv qazma)")
            st.dataframe(
                pd.read_csv(pre_td_path),
                width="stretch",
                hide_index=True,
                alt="Pre-TD aktiv qazma üzrə Eksperiment A–D müqayisə cədvəli.",
            )
    if rob_path.exists():
        with st.container(border=True):
            st.subheader("Nəzarətli sintetik nasazlıq dayanıqlığı (açıq şəkildə sintetikdir)", icon=":material/biotech:")
            st.dataframe(
                pd.read_csv(rob_path),
                width="stretch",
                hide_index=True,
                alt="Dörd sintetik nasazlıq ssenarisi üzrə aşkarlama faizi və gecikmə cədvəli.",
            )

    with st.container(border=True):
        st.subheader("Canlı dataset keyfiyyət auditi", icon=":material/verified:")
        a = bundle.audit
        st.caption(
            f"Sətir × Sütun: {a.n_rows:,} × {a.n_cols} | RAM: {a.memory_mb:.2f} MB | "
            f"Monoton UTC: {a.is_monotonic_time} | Dublikat: {a.duplicate_timestamps} | "
            f"Median dt: {a.median_dt_sec} s | Boşluqlar (> 60 s): {a.gaps_over_60s}"
        )
        st.dataframe(
            a.column_summary,
            width="stretch",
            hide_index=True,
            alt="Yüklənmiş qazma datasetinin sütunlar üzrə tamlıq və fiziki diapazon cədvəli.",
        )


def main() -> None:
    _init_session_state()
    cfg = _render_sidebar()

    st.title("DrillSense — Qazma anomaliyalarının analitik paneli", icon=":material/precision_manufacturing:")
    st.caption(
        "SI normallaşdırılmış səth telemetriyası, əməliyyat vəziyyəti şərtləndirilməsi, Teale (1965) səth MSE proksisi və "
        "nəzarətsiz maşın öyrənməsini birləşdirən tədqiqat prototipi. Real vaxt qazma idarəetmə sistemi deyil."
    )

    df_si, source_label = cached_load_data(
        uploaded_bytes=cfg["uploaded_bytes"],
        bit_diameter_in=cfg["bit_diam_in"],
        max_rows=cfg["max_rows"],
    )

    sig_raw = f"{cfg['uploaded_name']}:{source_label}:{len(df_si)}:{cfg['max_rows']}:{cfg['bit_diam_in']}"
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

    with st.container(horizontal=True):
        st.badge(f"{source_label} ({len(df_si):,} sətir)", icon=":material/database:", color="blue")
        st.badge(bundle.model_label, icon=":material/model_training:", color="green")
        st.badge("SI / UTC normallaşdırılıb", icon=":material/straighten:", color="gray")
        st.badge("Tədqiqat prototipi", icon=":material/science:", color="orange")

    view = st.segmented_control(
        "Panel bölməsi",
        options=[
            "Ümumi baxış və zaman xətti",
            "Təkrar oynatma (Replay)",
            "İzahlı xəbərdarlıqlar və ixrac",
            "Eksperimentlər və data auditi",
        ],
        default="Ümumi baxış və zaman xətti",
        label_visibility="collapsed",
    )

    if view == "Ümumi baxış və zaman xətti":
        _render_overview_view(bundle)
    elif view == "Təkrar oynatma (Replay)":
        _render_replay_view(bundle)
    elif view == "İzahlı xəbərdarlıqlar və ixrac":
        _render_explain_and_export_view(bundle)
    else:
        _render_experiments_and_audit_view(bundle)


if __name__ == "__main__":
    main()
