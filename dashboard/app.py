"""DrillSense — Interactive Drilling Anomaly Detection & Replay Dashboard (AZ / EN / RU / TR)."""

from __future__ import annotations

import hashlib
import html
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.i18n import (
    LANGUAGE_LABELS,
    MODEL_LABELS_BY_LANG,
    STATE_LABELS_BY_LANG,
    SUPPORTED_LANGUAGES,
    tr,
)
from src.explainability import explain_anomaly_events
from src.pipeline import (
    PipelineBundle,
    load_enriched_or_csv,
    run_drillsense_pipeline,
)

DEFAULT_PARQUET = PROJECT_ROOT / "data" / "processed" / "utah_forge_16B_week1_enriched.parquet"
CLOUD_SAMPLE_PARQUET = PROJECT_ROOT / "data" / "sample" / "utah_forge_16B_cloud_sample.parquet"
WEEK2_TABLES_DIR = PROJECT_ROOT / "reports" / "tables"
LOGO_PATH = PROJECT_ROOT / "assets" / "drillsense_logo.svg"
LOGO_LIGHT_PATH = PROJECT_ROOT / "assets" / "drillsense_logo_light.svg"
ICON_PATH = PROJECT_ROOT / "assets" / "drillsense_icon.svg"

STATE_COLORS: dict[str, str] = {
    "drilling": "#0F766E",
    "circulating": "#0284C7",
    "tripping": "#D97706",
    "connection": "#7C3AED",
    "idle": "#64748B",
    "unknown": "#EA580C",
}

_CHART_LEGEND = {
    "orientation": "h",
    "yanchor": "top",
    "y": -0.26,
    "xanchor": "center",
    "x": 0.5,
    "font": {"size": 12},
}

st.set_page_config(
    page_title="DrillSense — Drilling Anomaly Analytics",
    page_icon=":material/precision_manufacturing:",
    layout="wide",
)


def _init_session_state() -> None:
    defaults = {
        "replay_cursor": 60,
        "replay_playing": False,
        "last_data_sig": None,
        "ui_lang": "az",
        "last_valid_lang": "az",
        "ui_theme": "dark",
        "last_valid_theme": "dark",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_LANGUAGE_NAMES: dict[str, str] = {
    "az": "Azərbaycan",
    "en": "English",
    "ru": "Русский",
    "tr": "Türkçe",
}

_FLAG_DATA_URIS: dict[str, str] = {
    "az": "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 12'%3E%3CclipPath id='c'%3E%3Crect width='18' height='12' rx='2'/%3E%3C/clipPath%3E%3Cg clip-path='url(%23c)'%3E%3Crect width='18' height='4' fill='%2300B5E2'/%3E%3Crect y='4' width='18' height='4' fill='%23EF3340'/%3E%3Crect y='8' width='18' height='4' fill='%23509E2F'/%3E%3Ccircle cx='8.4' cy='6' r='2.1' fill='%23FFF'/%3E%3Ccircle cx='9.0' cy='6' r='1.7' fill='%23EF3340'/%3E%3Cpolygon points='10.8,5.1 11.1,5.8 11.8,5.8 11.2,6.2 11.5,6.9 10.8,6.5 10.1,6.9 10.4,6.2 9.8,5.8 10.5,5.8' fill='%23FFF'/%3E%3C/g%3E%3C/svg%3E",
    "en": "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 12'%3E%3CclipPath id='c'%3E%3Crect width='18' height='12' rx='2'/%3E%3C/clipPath%3E%3Cg clip-path='url(%23c)'%3E%3Crect width='18' height='12' fill='%23012169'/%3E%3Cpath d='M0,0 L18,12 M18,0 L0,12' stroke='%23FFF' stroke-width='2.4'/%3E%3Cpath d='M0,0 L18,12 M18,0 L0,12' stroke='%23C8102E' stroke-width='1.2'/%3E%3Cpath d='M9,0 V12 M0,6 H18' stroke='%23FFF' stroke-width='4'/%3E%3Cpath d='M9,0 V12 M0,6 H18' stroke='%23C8102E' stroke-width='2.4'/%3E%3C/g%3E%3C/svg%3E",
    "ru": "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 12'%3E%3CclipPath id='c'%3E%3Crect width='18' height='12' rx='2'/%3E%3C/clipPath%3E%3Cg clip-path='url(%23c)'%3E%3Crect width='18' height='4' fill='%23FFFFFF'/%3E%3Crect y='4' width='18' height='4' fill='%230039A6'/%3E%3Crect y='8' width='18' height='4' fill='%23D52B1E'/%3E%3Crect width='18' height='12' rx='2' fill='none' stroke='%23CBD5E1' stroke-width='0.8'/%3E%3C/g%3E%3C/svg%3E",
    "tr": "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 12'%3E%3CclipPath id='c'%3E%3Crect width='18' height='12' rx='2'/%3E%3C/clipPath%3E%3Cg clip-path='url(%23c)'%3E%3Crect width='18' height='12' fill='%23E30A17'/%3E%3Ccircle cx='7.2' cy='6' r='3' fill='%23FFF'/%3E%3Ccircle cx='8.0' cy='6' r='2.4' fill='%23E30A17'/%3E%3Cpolygon points='11.2,4.7 11.6,5.6 12.5,5.6 11.8,6.2 12.1,7.1 11.2,6.5 10.3,7.1 10.6,6.2 9.9,5.6 10.8,5.6' fill='%23FFF'/%3E%3C/g%3E%3C/svg%3E",
}


def _shared_motion_and_flag_css(lang: str) -> str:
    active_flag = _FLAG_DATA_URIS.get(lang, _FLAG_DATA_URIS["az"])
    return f"""
        @keyframes dsPopIn {{
            from {{ opacity: 0; transform: translateY(-6px) scale(0.97); }}
            to {{ opacity: 1; transform: translateY(0) scale(1); }}
        }}
        @keyframes dsSoftSwap {{
            from {{ opacity: 0.78; transform: translateY(3px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"],
        [data-testid="stHeader"], [data-testid="stSidebar"],
        [data-testid="stVerticalBlockBorderWrapper"], .ds-badge,
        .st-key-ds_top_controls button, [data-testid="stPopoverBody"] button {{
            transition: background-color 0.35s cubic-bezier(0.22, 1, 0.36, 1),
                        color 0.28s ease,
                        border-color 0.30s ease,
                        box-shadow 0.30s ease,
                        transform 0.20s cubic-bezier(0.22, 1, 0.36, 1) !important;
        }}
        .st-key-ds_hero_banner {{
            animation: dsSoftSwap 0.32s cubic-bezier(0.22, 1, 0.36, 1);
        }}
        .st-key-ds_top_controls button:hover {{
            transform: translateY(-1px);
        }}
        .st-key-ds_top_controls button:active {{
            transform: scale(0.97);
        }}
        [data-testid="stPopoverBody"] {{
            min-width: 184px !important;
            padding: 0.5rem !important;
            border-radius: 12px !important;
            box-shadow: 0 12px 28px -8px rgba(15, 23, 42, 0.24) !important;
            animation: dsPopIn 0.22s cubic-bezier(0.22, 1, 0.36, 1);
        }}
        [data-testid="stPopoverBody"] button {{
            justify-content: flex-start !important;
            gap: 9px !important;
            border-radius: 8px !important;
            font-weight: 500 !important;
            padding: 0.38rem 0.65rem !important;
        }}
        .st-key-ds_top_controls [data-testid="stPopoverButton"]::before,
        .st-key-lang_opt_az button::before,
        .st-key-lang_opt_en button::before,
        .st-key-lang_opt_ru button::before,
        .st-key-lang_opt_tr button::before {{
            content: "";
            display: inline-block;
            width: 18px;
            height: 12px;
            border-radius: 2px;
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
            flex-shrink: 0;
            box-shadow: 0 0 0 1px rgba(148, 163, 184, 0.35);
        }}
        .st-key-ds_top_controls [data-testid="stPopoverButton"]::before {{
            background-image: url("{active_flag}");
            margin-right: 6px;
        }}
        .st-key-lang_opt_az button::before {{ background-image: url("{_FLAG_DATA_URIS['az']}"); }}
        .st-key-lang_opt_en button::before {{ background-image: url("{_FLAG_DATA_URIS['en']}"); }}
        .st-key-lang_opt_ru button::before {{ background-image: url("{_FLAG_DATA_URIS['ru']}"); }}
        .st-key-lang_opt_tr button::before {{ background-image: url("{_FLAG_DATA_URIS['tr']}"); }}
    """


def _apply_theme_override(theme_mode: str, lang: str = "az") -> tuple[str, str]:
    """Apply crisp 1-click Dark or Light palette and return (plotly_font_color, plotly_grid_color)."""
    motion_css = _shared_motion_and_flag_css(lang)
    native_theme = getattr(getattr(st.context, "theme", None), "type", None) or "dark"
    invert_canvas = theme_mode != native_theme
    if invert_canvas and theme_mode == "light":
        canvas_invert_css = """
        [data-testid="stDataFrame"] {
            background-color: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
        }
        [data-testid="stDataFrame"] canvas {
            filter: invert(1) hue-rotate(180deg) brightness(1.06) contrast(1.06);
            border-radius: 6px;
        }
        """
    elif invert_canvas:
        canvas_invert_css = """
        [data-testid="stMetricChart"],
        [data-testid="stDataFrame"] canvas {
            filter: invert(1) hue-rotate(180deg);
            border-radius: 6px;
        }
        """
    else:
        canvas_invert_css = ""

    if theme_mode == "light":
        st.html(
            f"""
            <style>
            :root {{ color-scheme: light; }}
            .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {{
                background-color: #F8FAFC !important;
                color: #0F172A !important;
            }}
            [data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {{
                background-color: #EFF4F8 !important;
                color: #0F172A !important;
                border-right: 1px solid #CBD5E1 !important;
            }}
            [data-testid="stSidebar"] p,
            [data-testid="stSidebar"] span,
            [data-testid="stSidebar"] label,
            [data-testid="stSidebar"] h1,
            [data-testid="stSidebar"] h2,
            [data-testid="stSidebar"] h3 {{
                color: #0F172A !important;
            }}
            /* Header & sidebar toggle / menu icons next to logo */
            [data-testid="stHeader"] button,
            [data-testid="stHeader"] button *,
            [data-testid="stToolbar"] button,
            [data-testid="stToolbar"] button *,
            [data-testid="stMainMenu"] button,
            [data-testid="stMainMenu"] button *,
            [data-testid="stExpandSidebarButton"],
            [data-testid="stExpandSidebarButton"] *,
            [data-testid="stSidebarCollapseButton"],
            [data-testid="stSidebarCollapseButton"] *,
            [data-testid="stSidebarHeader"] button,
            [data-testid="stSidebarHeader"] button * {{
                color: #0F172A !important;
            }}
            [data-testid="stHeader"] svg path:not([fill="none"]),
            [data-testid="stHeader"] svg circle:not([fill="none"]),
            [data-testid="stToolbar"] svg path:not([fill="none"]),
            [data-testid="stToolbar"] svg circle:not([fill="none"]),
            [data-testid="stMainMenu"] svg path:not([fill="none"]),
            [data-testid="stMainMenu"] svg circle:not([fill="none"]),
            [data-testid="stSidebarHeader"] svg path:not([fill="none"]),
            [data-testid="stSidebarHeader"] svg circle:not([fill="none"]) {{
                fill: #0F172A !important;
            }}
            [data-testid="stTooltipIcon"],
            [data-testid="stTooltipHoverTarget"] button {{
                color: #475569 !important;
                background-color: transparent !important;
            }}
            [data-testid="stTooltipIcon"] svg,
            [data-testid="stTooltipHoverTarget"] svg {{
                color: #475569 !important;
                stroke: #475569 !important;
            }}
            [data-testid="stHeader"] button:hover,
            [data-testid="stExpandSidebarButton"]:hover,
            [data-testid="stSidebarCollapseButton"]:hover,
            [data-testid="stSidebarHeader"] button:hover {{
                background-color: #E2E8F0 !important;
            }}
            [data-testid="stMain"] h1,
            [data-testid="stMain"] h2,
            [data-testid="stMain"] h3,
            [data-testid="stMain"] h4,
            [data-testid="stMain"] p,
            [data-testid="stMain"] label,
            [data-testid="stMain"] [data-testid="stMetricValue"],
            [data-testid="stMain"] [data-testid="stMetricLabel"] {{
                color: #0F172A !important;
            }}
            [data-testid="stVerticalBlockBorderWrapper"] {{
                background-color: #FFFFFF !important;
                border-color: #CBD5E1 !important;
            }}
            [data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {{
                background-color: #FFFFFF !important;
                border-color: #CBD5E1 !important;
            }}
            /* Segmented controls & pills (React Aria in Streamlit 1.68) */
            button[data-variant="segmented_control"],
            button[data-variant="segmented_control"][role="radio"],
            button[data-variant="pills"],
            button[data-variant="pills"][role="checkbox"] {{
                background-color: #E2E8F0 !important;
                color: #0F172A !important;
                border-color: #CBD5E1 !important;
            }}
            button[data-variant="segmented_control"] *,
            button[data-variant="segmented_control"][role="radio"] *,
            button[data-variant="pills"] *,
            button[data-variant="pills"][role="checkbox"] * {{
                color: #0F172A !important;
            }}
            button[data-variant="segmented_control"][aria-checked="true"],
            button[data-variant="segmented_control"][data-selected="true"],
            button[data-variant="pills"][aria-checked="true"],
            button[data-variant="pills"][data-selected="true"] {{
                background-color: #0F766E !important;
                color: #FFFFFF !important;
                border-color: #0F766E !important;
            }}
            button[data-variant="segmented_control"][aria-checked="true"] *,
            button[data-variant="segmented_control"][data-selected="true"] *,
            button[data-variant="pills"][aria-checked="true"] *,
            button[data-variant="pills"][data-selected="true"] * {{
                color: #FFFFFF !important;
            }}
            /* Buttons & download buttons */
            [data-testid="stBaseButton-secondary"],
            [data-testid="stDownloadButton"] button,
            [data-testid="stPopoverButton"] {{
                background-color: #E2E8F0 !important;
                color: #0F172A !important;
                border-color: #CBD5E1 !important;
            }}
            [data-testid="stBaseButton-secondary"] *,
            [data-testid="stDownloadButton"] button *,
            [data-testid="stPopoverButton"] * {{
                color: #0F172A !important;
            }}
            [data-testid="stPopoverBody"] {{
                background-color: #FFFFFF !important;
                color: #0F172A !important;
                border: 1px solid #CBD5E1 !important;
            }}
            .st-key-ds_top_controls button {{
                background-color: #FFFFFF !important;
                color: #0F172A !important;
                border: 1px solid #CBD5E1 !important;
                border-radius: 999px !important;
                padding: 0.25rem 0.85rem !important;
                box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06) !important;
            }}
            .st-key-ds_top_controls button:hover {{
                background-color: #E2E8F0 !important;
            }}
            .st-key-ds_top_controls button * {{
                color: #0F172A !important;
            }}
            /* Metric delta pills & canvas charts/tables */
            [data-testid="stMetricDelta"] {{
                background-color: #E2E8F0 !important;
                color: #334155 !important;
            }}
            [data-testid="stMetricDelta"] * {{
                color: #334155 !important;
            }}
            {canvas_invert_css}
            /* File uploader & inputs & dropdowns */
            [data-testid="stFileUploaderDropzone"] {{
                background-color: #FFFFFF !important;
                border-color: #CBD5E1 !important;
                color: #0F172A !important;
            }}
            [data-testid="stFileUploaderDropzone"] small,
            [data-testid="stFileUploaderDropzone"] span {{
                color: #334155 !important;
            }}
            [data-testid="stFileUploaderDropzone"] button,
            [data-testid="stNumberInput"] button {{
                background-color: #E2E8F0 !important;
                color: #0F172A !important;
                border-color: #CBD5E1 !important;
            }}
            [data-baseweb="select"] > div,
            [data-baseweb="input"] > div,
            [data-testid="stSelectbox"] [role="group"],
            [data-testid="stSelectbox"] .react-aria-ComboBox > div,
            [data-testid="stSelectbox"] input,
            [data-testid="stSelectbox"] button,
            [data-testid="stNumberInputContainer"],
            [data-testid="stNumberInputContainer"] input {{
                background-color: #FFFFFF !important;
                color: #0F172A !important;
                border-color: #CBD5E1 !important;
            }}
            [data-testid="stSelectbox"] svg path:not([fill="none"]) {{
                fill: #334155 !important;
            }}
            [data-testid="stElementToolbar"],
            [data-testid="stElementToolbarButtonContainer"] {{
                background-color: #FFFFFF !important;
                border-color: #CBD5E1 !important;
                color: #0F172A !important;
            }}
            [data-testid="stElementToolbar"] {{
                border: 1px solid #CBD5E1 !important;
            }}
            [data-testid="stElementToolbar"] button,
            [data-testid="stElementToolbarButtonIcon"] {{
                color: #0F172A !important;
            }}
            [data-testid="stElementToolbar"] svg path:not([fill="none"]) {{
                fill: #0F172A !important;
            }}
            [data-testid="stPlotlyChart"] .modebar-group {{
                background-color: rgba(255, 255, 255, 0.92) !important;
                border: 1px solid #CBD5E1 !important;
                border-radius: 6px !important;
            }}
            [data-testid="stPlotlyChart"] .modebar-btn path {{
                fill: #334155 !important;
            }}
            [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{
                background-color: #ECFDF5 !important;
                border: 1px solid #6EE7B7 !important;
            }}
            [data-testid="stAlertContentSuccess"],
            [data-testid="stAlertContentSuccess"] * {{
                color: #065F46 !important;
            }}
            [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{
                background-color: #FEF2F2 !important;
                border: 1px solid #FCA5A5 !important;
            }}
            [data-testid="stAlertContentError"],
            [data-testid="stAlertContentError"] * {{
                color: #991B1B !important;
            }}
            [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{
                background-color: #FFFBEB !important;
                border: 1px solid #FCD34D !important;
            }}
            [data-testid="stAlertContentWarning"],
            [data-testid="stAlertContentWarning"] * {{
                color: #92400E !important;
            }}
            [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {{
                background-color: #EFF6FF !important;
                border: 1px solid #93C5FD !important;
            }}
            [data-testid="stAlertContentInfo"],
            [data-testid="stAlertContentInfo"] * {{
                color: #1E40AF !important;
            }}
            [data-testid="stMetricChart"],
            [data-testid="stMetricChart"] svg,
            [data-testid="stMetricChart"] .background {{
                background: transparent !important;
                background-color: transparent !important;
                fill: transparent !important;
            }}
            [data-testid="stMetricChart"] .mark-area path {{
                fill: #0F766E !important;
                fill-opacity: 0.14 !important;
            }}
            [data-testid="stMetricChart"] .mark-line path {{
                stroke: #0F766E !important;
                stroke-width: 1.75 !important;
            }}
            [data-testid="stCheckbox"] label > div:first-of-type {{
                background: #CBD5E1 !important;
                border: 1px solid #94A3B8 !important;
            }}
            [data-testid="stCheckbox"] label:has(input:checked) > div:first-of-type {{
                background: #0F766E !important;
                border-color: #0F766E !important;
            }}
            .ds-badge-row {{
                display: flex;
                flex-wrap: wrap;
                gap: 8px;
                align-items: center;
                margin-top: 0.35rem;
            }}
            .ds-badge {{
                display: inline-flex;
                align-items: center;
                gap: 6px;
                padding: 4px 11px;
                border-radius: 999px;
                font-size: 0.80rem;
                font-weight: 600;
                line-height: 1.3;
                white-space: nowrap;
            }}
            .ds-badge svg {{
                width: 14px;
                height: 14px;
                flex-shrink: 0;
            }}
            .ds-badge-blue {{
                background-color: #EFF6FF !important;
                border: 1px solid #93C5FD !important;
                color: #1D4ED8 !important;
            }}
            .ds-badge-blue * {{
                color: #1D4ED8 !important;
            }}
            .ds-badge-green {{
                background-color: #ECFDF5 !important;
                border: 1px solid #6EE7B7 !important;
                color: #047857 !important;
            }}
            .ds-badge-green * {{
                color: #047857 !important;
            }}
            .ds-badge-red {{
                background-color: #FEF2F2 !important;
                border: 1px solid #FCA5A5 !important;
                color: #B91C1C !important;
            }}
            .ds-badge-red * {{
                color: #B91C1C !important;
            }}
            .ds-badge-orange {{
                background-color: #FFF7ED !important;
                border: 1px solid #FDBA74 !important;
                color: #C2410C !important;
            }}
            .ds-badge-orange * {{
                color: #C2410C !important;
            }}
            .ds-badge-gray {{
                background-color: #F1F5F9 !important;
                border: 1px solid #CBD5E1 !important;
                color: #334155 !important;
            }}
            .ds-badge-gray * {{
                color: #334155 !important;
            }}
            [data-baseweb="popover"],
            [data-baseweb="menu"],
            [data-testid="stMainMenuPopover"],
            [data-testid="stMainMenuList"],
            [role="menu"],
            [role="menuitem"],
            [role="listbox"],
            [role="option"] {{
                background-color: #FFFFFF !important;
                color: #0F172A !important;
            }}
            [role="menuitem"] *,
            [data-testid="stMainMenuList"] * {{
                color: #0F172A !important;
            }}
            [role="option"]:hover,
            [role="menuitem"]:hover {{
                background-color: #E2E8F0 !important;
            }}
            code {{
                background-color: #E2E8F0 !important;
                color: #0F172A !important;
            }}
            [data-testid="stSidebarHeader"] img,
            [data-testid="stHeader"] img {{
                border-radius: 10px;
                transition: transform 0.15s ease;
            }}
            .st-key-ds_hero_banner [data-testid="stVerticalBlockBorderWrapper"] {{
                background: linear-gradient(135deg, #FFFFFF 0%, #F0FDFA 55%, #EFF6FF 100%) !important;
                border: 1px solid #CBD5E1 !important;
                border-top: 3px solid #0F766E !important;
                border-radius: 16px !important;
                box-shadow: 0 10px 28px -12px rgba(15, 23, 42, 0.12) !important;
                padding: 0.35rem 0.5rem !important;
            }}
            .st-key-ds_hero_summary [data-testid="stVerticalBlockBorderWrapper"] {{
                background: rgba(255, 255, 255, 0.88) !important;
                border: 1px solid #CBD5E1 !important;
                border-left: 3px solid #0F766E !important;
                border-radius: 12px !important;
                box-shadow: 0 4px 14px -6px rgba(15, 23, 42, 0.08) !important;
            }}
            .st-key-ds_hero_banner h1 {{
                letter-spacing: -0.025em;
                line-height: 1.15;
                margin-top: 0.1rem;
            }}
            .ds-eyebrow {{
                display: inline-flex;
                align-items: center;
                gap: 8px;
                padding: 4px 10px;
                border-radius: 999px;
                font-size: 0.72rem;
                font-weight: 600;
                letter-spacing: 0.08em;
                text-transform: uppercase;
                background-color: #CCFBF1;
                color: #0F766E;
                border: 1px solid #99F6E4;
                margin-bottom: 0.35rem;
            }}
            .ds-live-dot {{
                width: 7px;
                height: 7px;
                border-radius: 50%;
                background-color: #0F766E;
                display: inline-block;
            }}
            [data-testid="stPopoverBody"] button[data-testid="stBaseButton-primary"] {{
                background-color: #0F766E !important;
                border-color: #0F766E !important;
                color: #FFFFFF !important;
            }}
            [data-testid="stPopoverBody"] button[data-testid="stBaseButton-primary"] * {{
                color: #FFFFFF !important;
            }}
            {motion_css}
            </style>
            """
        )
        return "#0F172A", "rgba(100, 116, 139, 0.22)"

    st.html(
        f"""
        <style>
        :root {{ color-scheme: dark; }}
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {{
            background-color: #0B1120 !important;
            color: #F1F5F9 !important;
        }}
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {{
            background-color: #070B14 !important;
            color: #F1F5F9 !important;
            border-right: 1px solid #26334D !important;
        }}
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] h1,
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3 {{
            color: #F1F5F9 !important;
        }}
        [data-testid="stHeader"] button,
        [data-testid="stHeader"] button *,
        [data-testid="stToolbar"] button,
        [data-testid="stToolbar"] button *,
        [data-testid="stMainMenu"] button,
        [data-testid="stMainMenu"] button *,
        [data-testid="stExpandSidebarButton"],
        [data-testid="stExpandSidebarButton"] *,
        [data-testid="stSidebarCollapseButton"],
        [data-testid="stSidebarCollapseButton"] *,
        [data-testid="stSidebarHeader"] button,
        [data-testid="stSidebarHeader"] button * {{
            color: #F1F5F9 !important;
        }}
        [data-testid="stHeader"] svg path:not([fill="none"]),
        [data-testid="stHeader"] svg circle:not([fill="none"]),
        [data-testid="stToolbar"] svg path:not([fill="none"]),
        [data-testid="stToolbar"] svg circle:not([fill="none"]),
        [data-testid="stMainMenu"] svg path:not([fill="none"]),
        [data-testid="stMainMenu"] svg circle:not([fill="none"]),
        [data-testid="stSidebarHeader"] svg path:not([fill="none"]),
        [data-testid="stSidebarHeader"] svg circle:not([fill="none"]) {{
            fill: #F1F5F9 !important;
        }}
        [data-testid="stTooltipIcon"],
        [data-testid="stTooltipHoverTarget"] button {{
            color: #94A3B8 !important;
            background-color: transparent !important;
        }}
        [data-testid="stTooltipIcon"] svg,
        [data-testid="stTooltipHoverTarget"] svg {{
            color: #94A3B8 !important;
            stroke: #94A3B8 !important;
        }}
        [data-testid="stHeader"] button:hover,
        [data-testid="stExpandSidebarButton"]:hover,
        [data-testid="stSidebarCollapseButton"]:hover,
        [data-testid="stSidebarHeader"] button:hover {{
            background-color: #1E293B !important;
        }}
        [data-testid="stPopoverButton"] {{
            background-color: #131C31 !important;
            color: #F1F5F9 !important;
            border-color: #26334D !important;
        }}
        [data-testid="stPopoverButton"] * {{
            color: #F1F5F9 !important;
        }}
        [data-testid="stPopoverBody"] {{
            background-color: #131C31 !important;
            color: #F1F5F9 !important;
            border: 1px solid #26334D !important;
        }}
        .st-key-ds_top_controls button {{
            background-color: #131C31 !important;
            color: #F1F5F9 !important;
            border: 1px solid #26334D !important;
            border-radius: 999px !important;
            padding: 0.25rem 0.85rem !important;
        }}
        .st-key-ds_top_controls button:hover {{
            background-color: #1E293B !important;
        }}
        .st-key-ds_top_controls button * {{
            color: #F1F5F9 !important;
        }}
        [data-testid="stMain"] h1,
        [data-testid="stMain"] h2,
        [data-testid="stMain"] h3,
        [data-testid="stMain"] h4,
        [data-testid="stMain"] p,
        [data-testid="stMain"] label,
        [data-testid="stMain"] [data-testid="stMetricValue"],
        [data-testid="stMain"] [data-testid="stMetricLabel"] {{
            color: #F1F5F9 !important;
        }}
        [data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: #131C31 !important;
            border-color: #26334D !important;
        }}
        [data-testid="stSidebar"] [data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: #0F172A !important;
            border-color: #26334D !important;
        }}
        button[data-variant="segmented_control"],
        button[data-variant="segmented_control"][role="radio"],
        button[data-variant="pills"],
        button[data-variant="pills"][role="checkbox"] {{
            background-color: #131C31 !important;
            color: #E2E8F0 !important;
            border-color: #26334D !important;
        }}
        button[data-variant="segmented_control"][aria-checked="true"],
        button[data-variant="segmented_control"][data-selected="true"],
        button[data-variant="pills"][aria-checked="true"],
        button[data-variant="pills"][data-selected="true"] {{
            background-color: #14B8A6 !important;
            color: #042F2E !important;
            border-color: #14B8A6 !important;
        }}
        button[data-variant="segmented_control"][aria-checked="true"] *,
        button[data-variant="segmented_control"][data-selected="true"] *,
        button[data-variant="pills"][aria-checked="true"] *,
        button[data-variant="pills"][data-selected="true"] * {{
            color: #042F2E !important;
        }}
        [data-testid="stBaseButton-secondary"],
        [data-testid="stDownloadButton"] button {{
            background-color: #131C31 !important;
            color: #F1F5F9 !important;
            border-color: #26334D !important;
        }}
        {canvas_invert_css}
        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div,
        [data-testid="stSelectbox"] [role="group"],
        [data-testid="stSelectbox"] .react-aria-ComboBox > div,
        [data-testid="stSelectbox"] input,
        [data-testid="stSelectbox"] button,
        [data-testid="stNumberInputContainer"],
        [data-testid="stNumberInputContainer"] input {{
            background-color: #131C31 !important;
            color: #F1F5F9 !important;
            border-color: #26334D !important;
        }}
        [data-testid="stSelectbox"] svg path:not([fill="none"]) {{
            fill: #94A3B8 !important;
        }}
        [data-baseweb="popover"],
        [data-baseweb="menu"],
        [data-testid="stMainMenuPopover"],
        [data-testid="stMainMenuList"],
        [role="menu"],
        [role="menuitem"],
        [role="listbox"],
        [role="option"] {{
            background-color: #131C31 !important;
            color: #F1F5F9 !important;
        }}
        [role="menuitem"] *,
        [data-testid="stMainMenuList"] * {{
            color: #F1F5F9 !important;
        }}
        [role="option"]:hover,
        [role="menuitem"]:hover {{
            background-color: #1E293B !important;
        }}
        [data-testid="stSidebarHeader"] img,
        [data-testid="stHeader"] img {{
            border-radius: 10px;
            transition: transform 0.15s ease;
        }}
        .st-key-ds_hero_banner [data-testid="stVerticalBlockBorderWrapper"] {{
            background: radial-gradient(circle at 88% 12%, rgba(20, 184, 166, 0.16), transparent 45%), linear-gradient(135deg, #0F172A 0%, #131C31 60%, #0D2234 100%) !important;
            border: 1px solid #263A59 !important;
            border-top: 3px solid #14B8A6 !important;
            border-radius: 16px !important;
            box-shadow: 0 14px 34px -14px rgba(2, 6, 23, 0.75) !important;
            padding: 0.35rem 0.5rem !important;
        }}
        .st-key-ds_hero_summary [data-testid="stVerticalBlockBorderWrapper"] {{
            background: rgba(11, 17, 32, 0.72) !important;
            border: 1px solid #263A59 !important;
            border-left: 3px solid #14B8A6 !important;
            border-radius: 12px !important;
        }}
        .st-key-ds_hero_banner h1 {{
            letter-spacing: -0.025em;
            line-height: 1.15;
            margin-top: 0.1rem;
        }}
        .ds-eyebrow {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            background-color: rgba(20, 184, 166, 0.14);
            color: #5EEAD4;
            border: 1px solid rgba(45, 212, 191, 0.35);
            margin-bottom: 0.35rem;
        }}
        .ds-live-dot {{
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background-color: #2DD4BF;
            display: inline-block;
        }}
        .ds-badge-row {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            align-items: center;
            margin-top: 0.35rem;
        }}
        .ds-badge {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.80rem;
            font-weight: 600;
            line-height: 1.3;
            white-space: nowrap;
        }}
        .ds-badge svg {{
            width: 14px;
            height: 14px;
            flex-shrink: 0;
        }}
        .ds-badge-blue {{
            background-color: rgba(56, 189, 248, 0.14) !important;
            border: 1px solid rgba(56, 189, 248, 0.36) !important;
            color: #7DD3FC !important;
        }}
        .ds-badge-blue * {{
            color: #7DD3FC !important;
        }}
        .ds-badge-green {{
            background-color: rgba(16, 185, 129, 0.14) !important;
            border: 1px solid rgba(52, 211, 153, 0.36) !important;
            color: #6EE7B7 !important;
        }}
        .ds-badge-green * {{
            color: #6EE7B7 !important;
        }}
        .ds-badge-red {{
            background-color: rgba(244, 63, 94, 0.16) !important;
            border: 1px solid rgba(251, 113, 133, 0.40) !important;
            color: #FDA4AF !important;
        }}
        .ds-badge-red * {{
            color: #FDA4AF !important;
        }}
        .ds-badge-orange {{
            background-color: rgba(245, 158, 11, 0.16) !important;
            border: 1px solid rgba(251, 191, 36, 0.40) !important;
            color: #FCD34D !important;
        }}
        .ds-badge-orange * {{
            color: #FCD34D !important;
        }}
        .ds-badge-gray {{
            background-color: rgba(148, 163, 184, 0.14) !important;
            border: 1px solid rgba(148, 163, 184, 0.32) !important;
            color: #CBD5E1 !important;
        }}
        .ds-badge-gray * {{
            color: #CBD5E1 !important;
        }}
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {{
            background-color: rgba(16, 185, 129, 0.14) !important;
            border: 1px solid rgba(52, 211, 153, 0.36) !important;
        }}
        [data-testid="stAlertContentSuccess"],
        [data-testid="stAlertContentSuccess"] * {{
            color: #6EE7B7 !important;
        }}
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{
            background-color: rgba(244, 63, 94, 0.16) !important;
            border: 1px solid rgba(251, 113, 133, 0.40) !important;
        }}
        [data-testid="stAlertContentError"],
        [data-testid="stAlertContentError"] * {{
            color: #FDA4AF !important;
        }}
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {{
            background-color: rgba(245, 158, 11, 0.16) !important;
            border: 1px solid rgba(251, 191, 36, 0.40) !important;
        }}
        [data-testid="stAlertContentWarning"],
        [data-testid="stAlertContentWarning"] * {{
            color: #FCD34D !important;
        }}
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {{
            background-color: rgba(56, 189, 248, 0.14) !important;
            border: 1px solid rgba(56, 189, 248, 0.36) !important;
        }}
        [data-testid="stAlertContentInfo"],
        [data-testid="stAlertContentInfo"] * {{
            color: #7DD3FC !important;
        }}
        [data-testid="stPopoverBody"] button[data-testid="stBaseButton-primary"] {{
            background-color: #14B8A6 !important;
            border-color: #14B8A6 !important;
            color: #042F2E !important;
        }}
        [data-testid="stPopoverBody"] button[data-testid="stBaseButton-primary"] * {{
            color: #042F2E !important;
        }}
        {motion_css}
        </style>
        """
    )
    return "#F1F5F9", "rgba(148, 163, 184, 0.22)"


_BADGE_ICONS: dict[str, str] = {
    "database": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/></svg>',
    "model": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/></svg>',
    "ruler": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21.3 8.7 8.7 21.3c-1 1-2.5 1-3.4 0l-2.6-2.6c-1-1-1-2.5 0-3.4L15.3 2.7c1-1 2.5-1 3.4 0l2.6 2.6c1 1 1 2.5 0 3.4Z"/><path d="m7.5 10.5 2 2"/><path d="m10.5 7.5 2 2"/><path d="m13.5 4.5 2 2"/></svg>',
    "science": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2v7.31"/><path d="M14 9.3V1.99"/><path d="M8.5 2h7"/><path d="M14 9.3a6.5 6.5 0 1 1-4 0"/><path d="M5.52 16h12.96"/></svg>',
    "warning": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/></svg>',
    "engineering": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.77 1.02 1.42 1.09H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>',
    "pulse": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
}


def _render_semantic_badges(items: list[tuple[str, str, str]], theme_mode: str = "dark") -> None:
    _ = theme_mode
    chips = []
    for label, color_key, icon_key in items:
        svg = _BADGE_ICONS.get(icon_key, "")
        safe_lbl = html.escape(str(label))
        chips.append(f'<span class="ds-badge ds-badge-{color_key}">{svg}<span>{safe_lbl}</span></span>')
    st.html(f'<div class="ds-badge-row">{"".join(chips)}</div>')


@st.cache_data(show_spinner=False)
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
        return df, "src_uploaded"
    if DEFAULT_PARQUET.exists():
        df = load_enriched_or_csv(
            parquet_path=DEFAULT_PARQUET,
            max_rows=max_rows,
        )
        return df, "src_full"
    if CLOUD_SAMPLE_PARQUET.exists():
        df = load_enriched_or_csv(
            parquet_path=CLOUD_SAMPLE_PARQUET,
            max_rows=max_rows,
        )
        return df, "src_cloud"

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
    return demo_df, "src_demo"


@st.cache_data(show_spinner=False)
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
        lang="en",
    )


@st.cache_data(show_spinner=False)
def cached_explain_events(
    data_sig: str,
    model_key: str,
    val_alert_rate: float,
    min_consecutive: int,
    eval_partition: str,
    lang: str,
    _bundle: PipelineBundle,
) -> pd.DataFrame:
    _ = (data_sig, model_key, val_alert_rate, min_consecutive, eval_partition)
    return explain_anomaly_events(
        _bundle.scored_df,
        _bundle.events_df,
        reference_stats=_bundle.reference_stats,
        top_k=30,
        lang=lang,
    )


def _downsample_sparkline(series: pd.Series, n_pts: int = 36) -> list[float] | None:
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if len(clean) < 2:
        return None
    step = max(1, len(clean) // n_pts)
    return [round(float(v), 4) for v in clean.iloc[::step].head(n_pts)]


def _apply_clean_chart_layout(
    fig: go.Figure,
    y_title: str,
    font_color: str,
    grid_color: str,
    height: int = 310,
    log_y: bool = False,
) -> go.Figure:
    fig.update_xaxes(showgrid=True, gridcolor=grid_color, tickfont={"color": font_color})
    fig.update_yaxes(
        showgrid=True,
        gridcolor=grid_color,
        title_text=y_title,
        title_font={"color": font_color},
        tickfont={"color": font_color},
        type="log" if log_y else "linear",
    )
    is_light = font_color == "#0F172A"
    hoverlabel = {
        "bgcolor": "#FFFFFF" if is_light else "#0F172A",
        "bordercolor": "#CBD5E1" if is_light else "#26334D",
        "font": {"color": font_color, "size": 12},
    }
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": font_color},
        hovermode="x unified",
        hoverlabel=hoverlabel,
        legend={**_CHART_LEGEND, "font": {"size": 12, "color": font_color}},
        margin={"l": 58, "r": 24, "t": 18, "b": 78},
    )
    return fig


def _build_torque_figure(plot_df: pd.DataFrame, lang: str, font_color: str, grid_color: str) -> go.Figure:
    x_vals = plot_df["timestamp"] if "timestamp" in plot_df.columns else plot_df.index
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=plot_df["torque_nm"] * 1e-3,
            name=tr(lang, "torque_leg_act"),
            line={"color": "#0284C7", "width": 1.6},
        )
    )
    if "torque_expected_nm" in plot_df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=plot_df["torque_expected_nm"] * 1e-3,
                name=tr(lang, "torque_leg_exp"),
                line={"color": "#059669", "width": 1.5, "dash": "dash"},
            )
        )
    return _apply_clean_chart_layout(fig, y_title=tr(lang, "torque_y"), font_color=font_color, grid_color=grid_color, height=310)


def _build_rop_figure(plot_df: pd.DataFrame, lang: str, font_color: str, grid_color: str) -> go.Figure:
    x_vals = plot_df["timestamp"] if "timestamp" in plot_df.columns else plot_df.index
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=plot_df["rop_m_s"] * 3600.0,
            name=tr(lang, "rop_leg_act"),
            line={"color": "#7C3AED", "width": 1.6},
        )
    )
    if "rop_expected_m_s" in plot_df.columns:
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=plot_df["rop_expected_m_s"] * 3600.0,
                name=tr(lang, "torque_leg_exp"),
                line={"color": "#EA580C", "width": 1.5, "dash": "dash"},
            )
        )
    return _apply_clean_chart_layout(fig, y_title=tr(lang, "rop_y"), font_color=font_color, grid_color=grid_color, height=310)


def _build_mse_figure(
    plot_df: pd.DataFrame, anom_pts: pd.DataFrame, lang: str, font_color: str, grid_color: str
) -> go.Figure:
    x_vals = plot_df["timestamp"] if "timestamp" in plot_df.columns else plot_df.index
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=plot_df["mse_surface_proxy_mpa"],
            name=tr(lang, "mse_leg"),
            line={"color": "#0F766E", "width": 1.6},
            fill="tozeroy",
            fillcolor="rgba(15, 118, 110, 0.12)",
        )
    )
    if len(anom_pts) > 0:
        ax = anom_pts["timestamp"] if "timestamp" in anom_pts.columns else anom_pts.index
        ay = anom_pts["mse_surface_proxy_mpa"].fillna(1.0)
        fig.add_trace(
            go.Scatter(
                x=ax,
                y=ay,
                mode="markers",
                name=tr(lang, "anom_leg"),
                marker={"color": "#DC2626", "size": 7, "symbol": "diamond"},
            )
        )
    return _apply_clean_chart_layout(
        fig, y_title=tr(lang, "mse_y"), font_color=font_color, grid_color=grid_color, height=330, log_y=True
    )


def _render_telemetry_cards(
    df: pd.DataFrame, lang: str, font_color: str, grid_color: str, max_points: int = 2500
) -> None:
    if len(df) > max_points:
        step = max(1, len(df) // max_points)
        plot_df = df.iloc[::step].copy()
    else:
        plot_df = df.copy()
    anom_pts = df[df["anomaly_kept"]].copy()

    with st.container(border=True, gap="small"):
        st.markdown(f"#### :material/speed: {tr(lang, 'torque_hdr')}")
        st.caption(tr(lang, "torque_cap"))
        st.plotly_chart(
            _build_torque_figure(plot_df, lang, font_color, grid_color),
            width="stretch",
            alt=tr(lang, "torque_hdr"),
        )

    st.space("small")

    with st.container(border=True, gap="small"):
        st.markdown(f"#### :material/trending_up: {tr(lang, 'rop_hdr')}")
        st.caption(tr(lang, "rop_cap"))
        st.plotly_chart(
            _build_rop_figure(plot_df, lang, font_color, grid_color),
            width="stretch",
            alt=tr(lang, "rop_hdr"),
        )

    st.space("small")

    with st.container(border=True, gap="small"):
        st.markdown(f"#### :material/bolt: {tr(lang, 'mse_hdr')}")
        st.caption(tr(lang, "mse_cap"))
        st.plotly_chart(
            _build_mse_figure(plot_df, anom_pts, lang, font_color, grid_color),
            width="stretch",
            alt=tr(lang, "mse_hdr"),
        )


def _render_depth_log_cards(
    df: pd.DataFrame, lang: str, font_color: str, grid_color: str, max_points: int = 2000
) -> None:
    drill_df = df[df["operational_state"] == "drilling"].dropna(subset=["hole_depth_m"]).copy()
    if len(drill_df) < 10:
        st.info(tr(lang, "depth_few"), title=tr(lang, "depth_few_title"))
        return

    if len(drill_df) > max_points:
        step = max(1, len(drill_df) // max_points)
        plot_d = drill_df.iloc[::step].copy()
    else:
        plot_d = drill_df.copy()
    anom_d = drill_df[drill_df["anomaly_kept"]].copy()

    col_a, col_b = st.columns(2, gap="medium")
    with col_a:
        with st.container(border=True, gap="small"):
            st.markdown(f"#### :material/straighten: {tr(lang, 'depth_rop_hdr')}")
            st.caption(tr(lang, "depth_rop_cap"))
            fig_rop = go.Figure(
                go.Scatter(
                    x=plot_d["rop_m_s"] * 3600.0,
                    y=plot_d["hole_depth_m"],
                    mode="markers",
                    name=tr(lang, "rop_leg_act"),
                    marker={"color": "#7C3AED", "size": 4, "opacity": 0.65},
                )
            )
            fig_rop.update_xaxes(title_text=tr(lang, "rop_y"), showgrid=True, gridcolor=grid_color, tickfont={"color": font_color}, title_font={"color": font_color})
            fig_rop.update_yaxes(title_text=tr(lang, "depth_y"), autorange="reversed", showgrid=True, gridcolor=grid_color, tickfont={"color": font_color}, title_font={"color": font_color})
            fig_rop.update_layout(
                height=520,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font={"color": font_color},
                legend={**_CHART_LEGEND, "font": {"size": 12, "color": font_color}},
                margin={"l": 60, "r": 20, "t": 16, "b": 70},
            )
            st.plotly_chart(fig_rop, width="stretch", alt=tr(lang, "depth_rop_hdr"))

    with col_b:
        with st.container(border=True, gap="small"):
            st.markdown(f"#### :material/bolt: {tr(lang, 'depth_mse_hdr')}")
            st.caption(tr(lang, "depth_mse_cap"))
            fig_mse = go.Figure()
            fig_mse.add_trace(
                go.Scatter(
                    x=plot_d["mse_surface_proxy_mpa"],
                    y=plot_d["hole_depth_m"],
                    mode="markers",
                    name=tr(lang, "depth_norm_leg"),
                    marker={"color": "#0F766E", "size": 4, "opacity": 0.6},
                )
            )
            if len(anom_d) > 0:
                fig_mse.add_trace(
                    go.Scatter(
                        x=anom_d["mse_surface_proxy_mpa"],
                        y=anom_d["hole_depth_m"],
                        mode="markers",
                        name=tr(lang, "anom_leg"),
                        marker={"color": "#DC2626", "size": 7, "symbol": "diamond"},
                    )
                )
            fig_mse.update_xaxes(title_text=tr(lang, "depth_mse_x"), type="log", showgrid=True, gridcolor=grid_color, tickfont={"color": font_color}, title_font={"color": font_color})
            fig_mse.update_yaxes(title_text=tr(lang, "depth_y"), autorange="reversed", showgrid=True, gridcolor=grid_color, tickfont={"color": font_color}, title_font={"color": font_color})
            fig_mse.update_layout(
                height=520,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font={"color": font_color},
                legend={**_CHART_LEGEND, "font": {"size": 12, "color": font_color}},
                margin={"l": 60, "r": 20, "t": 16, "b": 70},
            )
            st.plotly_chart(fig_mse, width="stretch", alt=tr(lang, "depth_mse_hdr"))


def _build_scada_gauge(
    title: str, value: float, max_val: float, warn_start: float, crit_start: float, unit: str, font_color: str
) -> go.Figure:
    val_clean = float(value) if np.isfinite(value) else 0.0
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=val_clean,
            number={"suffix": f" {unit}", "font": {"size": 20, "color": font_color}},
            title={"text": title, "font": {"size": 14, "color": font_color}},
            gauge={
                "axis": {"range": [0, max_val], "tickfont": {"color": font_color}},
                "bar": {"color": "#0F766E"},
                "steps": [
                    {"range": [0, warn_start], "color": "rgba(15, 118, 110, 0.18)"},
                    {"range": [warn_start, crit_start], "color": "rgba(217, 119, 6, 0.24)"},
                    {"range": [crit_start, max_val], "color": "rgba(220, 38, 38, 0.26)"},
                ],
            },
        )
    )
    fig.update_layout(
        height=210,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": font_color},
        margin={"l": 20, "r": 20, "t": 44, "b": 16},
    )
    return fig


def _build_state_bar_figure(
    state_summary: pd.DataFrame, lang: str, font_color: str, grid_color: str
) -> go.Figure:
    state_map = STATE_LABELS_BY_LANG.get(lang, {})
    ordered = state_summary.sort_values("duration_hours", ascending=True)
    labels = [state_map.get(str(s), str(s)) for s in ordered["operational_state"]]
    colors = [STATE_COLORS.get(str(s), "#64748B") for s in ordered["operational_state"]]

    fig = go.Figure(
        go.Bar(
            x=ordered["duration_hours"],
            y=labels,
            orientation="h",
            marker_color=colors,
            text=[f"{h:.1f} h ({p:.1f}%)" for h, p in zip(ordered["duration_hours"], ordered["share_pct"])],
            textposition="auto",
        )
    )
    fig.update_layout(
        height=310,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": font_color},
        xaxis_title=tr(lang, "col_dur_h"),
        yaxis_title="",
        margin={"l": 10, "r": 24, "t": 16, "b": 40},
    )
    fig.update_xaxes(showgrid=True, gridcolor=grid_color, tickfont={"color": font_color}, title_font={"color": font_color})
    fig.update_yaxes(tickfont={"color": font_color})
    return fig


def _render_top_right_controls() -> tuple[str, str]:
    """Render compact Language popover and 1-click Theme toggle on the top-right."""
    cur_lang = st.session_state.get("ui_lang") or st.session_state.get("last_valid_lang", "az")
    cur_theme = st.session_state.get("ui_theme") or st.session_state.get("last_valid_theme", "dark")

    with st.container(
        horizontal=True,
        horizontal_alignment="right",
        vertical_alignment="center",
        gap="small",
        key="ds_top_controls",
    ):
        with st.popover(
            LANGUAGE_LABELS.get(cur_lang, cur_lang.upper()),
            help=tr(cur_lang, "sb_lang"),
        ):
            st.caption(tr(cur_lang, "sb_lang"))
            for code in SUPPORTED_LANGUAGES:
                is_active = code == cur_lang
                lbl = f"{_LANGUAGE_NAMES.get(code, code.upper())} ✓" if is_active else _LANGUAGE_NAMES.get(code, code.upper())
                if st.button(
                    lbl,
                    key=f"lang_opt_{code}",
                    type="primary" if is_active else "secondary",
                    width="stretch",
                ):
                    st.session_state["ui_lang"] = code
                    st.session_state["last_valid_lang"] = code
                    st.rerun()

        next_theme = "light" if cur_theme == "dark" else "dark"
        btn_lbl = tr(cur_lang, "theme_light") if cur_theme == "dark" else tr(cur_lang, "theme_dark")
        btn_icon = ":material/light_mode:" if cur_theme == "dark" else ":material/dark_mode:"
        if st.button(
            btn_lbl,
            icon=btn_icon,
            help=tr(cur_lang, "sb_theme"),
            key="ds_theme_toggle_btn",
        ):
            st.session_state["ui_theme"] = next_theme
            st.session_state["last_valid_theme"] = next_theme
            st.rerun()

    return cur_lang, cur_theme


def _render_sidebar(lang: str, theme_mode: str) -> dict:
    active_logo = LOGO_LIGHT_PATH if theme_mode == "light" and LOGO_LIGHT_PATH.exists() else LOGO_PATH
    if active_logo.exists() and ICON_PATH.exists():
        st.logo(str(active_logo), icon_image=str(ICON_PATH), size="large")

    with st.sidebar:
        meta_slot = st.empty()

        st.space("small")
        st.header(f":material/database: {tr(lang, 'sb_data_hdr')}")
        uploaded_file = st.file_uploader(
            tr(lang, "sb_upload"),
            type=["csv"],
            help=tr(lang, "sb_upload_help"),
            key="sb_csv_upload",
        )
        uploaded_bytes = uploaded_file.getvalue() if uploaded_file is not None else None

        scope_choice = st.segmented_control(
            tr(lang, "sb_scope"),
            options=["150k", "full"],
            format_func=lambda s: tr(lang, "scope_150k") if s == "150k" else tr(lang, "scope_full"),
            default="150k",
            key="dataset_scope",
        )
        max_rows = 150_000 if (scope_choice or "150k") == "150k" else None

        bit_diam_in = st.number_input(
            tr(lang, "sb_bit_diam"),
            min_value=3.0,
            max_value=36.0,
            value=8.75,
            step=0.25,
            help=tr(lang, "sb_bit_help"),
            key="sb_bit_input",
        )

        st.space("medium")
        st.header(f":material/tune: {tr(lang, 'sb_model_hdr')}")
        model_labels = MODEL_LABELS_BY_LANG.get(lang, MODEL_LABELS_BY_LANG["en"])
        model_key = st.selectbox(
            tr(lang, "sb_model_lbl"),
            options=list(model_labels.keys()),
            format_func=lambda k: model_labels[k],
            index=0,
            key="sb_model_select",
        )
        eval_partition = st.segmented_control(
            tr(lang, "sb_eval_win"),
            options=["val_and_test", "test_only"],
            format_func=lambda x: tr(lang, "eval_vt") if x == "val_and_test" else tr(lang, "eval_t"),
            default="val_and_test",
            key="sb_eval_part",
        )
        val_alert_rate = st.slider(
            tr(lang, "sb_val_rate"),
            min_value=0.01,
            max_value=0.10,
            value=0.05,
            step=0.01,
            help=tr(lang, "sb_val_help"),
            key="sb_val_slider",
        )
        min_consecutive = st.slider(
            tr(lang, "sb_persist"),
            min_value=1,
            max_value=10,
            value=3,
            step=1,
            help=tr(lang, "sb_persist_help"),
            key="sb_persist_slider",
        )

        st.space("small")
        st.caption(tr(lang, "sb_footer"))

    return {
        "lang": lang,
        "theme_mode": theme_mode,
        "uploaded_bytes": uploaded_bytes,
        "uploaded_name": uploaded_file.name if uploaded_file is not None else "default_utah_forge",
        "max_rows": max_rows,
        "bit_diam_in": float(bit_diam_in),
        "model_key": model_key,
        "eval_partition": eval_partition or "val_and_test",
        "val_alert_rate": float(val_alert_rate),
        "min_consecutive": int(min_consecutive),
        "meta_slot": meta_slot,
    }


def _render_overview_view(bundle: PipelineBundle, lang: str, font_color: str, grid_color: str) -> None:
    m = bundle.metrics
    scored = bundle.scored_df
    score_spark = _downsample_sparkline(scored["anomaly_score"])
    mse_spark = _downsample_sparkline(scored["mse_surface_proxy_mpa"])
    rop_spark = _downsample_sparkline(scored["rop_m_s"] * 3600.0)

    kpi_items = [
        (tr(lang, "kpi_samples"), f"{m['n_rows']:,}", tr(lang, "kpi_mode_sub", mode=bundle.model_key.upper()), rop_spark),
        (tr(lang, "kpi_alerts"), f"{m['n_alerts']:,}", tr(lang, "kpi_rate_sub", pct=m["alert_rate_pct"]), score_spark),
        (tr(lang, "kpi_drill_alerts"), f"{m['drilling_alerts']:,}", tr(lang, "kpi_drill_sub", pct=m["drilling_alert_rate_pct"]), mse_spark),
        (tr(lang, "kpi_events"), f"{m['n_events']:,}", tr(lang, "kpi_dur_sub", dur=m["median_event_dur_sec"]), score_spark),
    ]
    with st.grid(4, gap="medium"):
        for label, value, sub, spark in kpi_items:
            st.metric(
                label=label,
                value=value,
                delta=sub,
                delta_color="off",
                chart_data=spark,
                chart_type="area",
                border=True,
                height="stretch",
            )

    st.space("medium")
    chart_mode = st.segmented_control(
        tr(lang, "chart_mode_lbl"),
        options=["time", "depth"],
        format_func=lambda x: tr(lang, "chart_mode_time") if x == "time" else tr(lang, "chart_mode_depth"),
        default="time",
        key="overview_chart_mode",
    )
    st.space("small")

    if chart_mode == "depth":
        _render_depth_log_cards(scored, lang, font_color, grid_color, max_points=2000)
    else:
        _render_telemetry_cards(scored, lang, font_color, grid_color, max_points=2500)

    st.space("medium")

    state_map = STATE_LABELS_BY_LANG.get(lang, {})
    with st.container(border=True, gap="medium"):
        st.subheader(tr(lang, "states_hdr"), icon=":material/donut_large:")
        left_col, right_col = st.columns([1.2, 1.0], gap="large")
        display_states = bundle.state_summary.copy()
        display_states["operational_state"] = display_states["operational_state"].map(
            lambda s: f"{state_map.get(str(s), s)} ({s})"
        )
        col_state = tr(lang, "col_state")
        col_count = tr(lang, "col_count")
        col_dur_s = tr(lang, "col_dur_s")
        col_share = tr(lang, "col_share")
        col_dur_h = tr(lang, "col_dur_h")
        display_states = display_states.rename(
            columns={
                "operational_state": col_state,
                "sample_count": col_count,
                "duration_sec": col_dur_s,
                "share_pct": col_share,
                "duration_hours": col_dur_h,
            }
        )
        with left_col:
            st.dataframe(
                display_states,
                width="stretch",
                hide_index=True,
                column_config={
                    col_count: st.column_config.NumberColumn(format="%d"),
                    col_dur_s: st.column_config.NumberColumn(format="%.0f"),
                    col_share: st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%"),
                    col_dur_h: st.column_config.NumberColumn(format="%.2f"),
                },
                alt=tr(lang, "states_hdr"),
            )
        with right_col:
            st.plotly_chart(
                _build_state_bar_figure(bundle.state_summary, lang, font_color, grid_color),
                width="stretch",
                alt=tr(lang, "states_hdr"),
            )


def _render_replay_view(bundle: PipelineBundle, lang: str, font_color: str, grid_color: str) -> None:
    scored = bundle.scored_df
    n_total = len(scored)
    if n_total < 10:
        st.warning(tr(lang, "replay_few"), title=tr(lang, "replay_few_title"))
        return

    with st.container(border=True, gap="small"):
        c1, c2, c3, c4 = st.columns([1.2, 1.5, 1.5, 1.0], gap="medium", vertical_alignment="bottom")
        with c1:
            playing = st.toggle(
                tr(lang, "replay_play"),
                key="replay_playing",
                help=tr(lang, "replay_play_help"),
            )
        with c2:
            window_len = st.slider(
                tr(lang, "replay_win"),
                min_value=60,
                max_value=min(1200, n_total),
                value=min(300, n_total),
                step=30,
            )
        with c3:
            step_size = st.slider(
                tr(lang, "replay_step"),
                min_value=5,
                max_value=100,
                value=20,
                step=5,
            )
        with c4:
            if st.button(tr(lang, "replay_reset"), icon=":material/replay:", width="stretch"):
                st.session_state["replay_cursor"] = window_len
                st.session_state["replay_playing"] = False

    st.space("small")
    run_every = 1.5 if playing else None
    state_map = STATE_LABELS_BY_LANG.get(lang, {})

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
            tr(lang, "replay_pos"),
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
        st_name = state_map.get(st_raw, st_raw)
        mse_val = latest.get("mse_surface_proxy_mpa", np.nan)
        mse_str = f"{mse_val:.1f} MPa" if pd.notna(mse_val) else tr(lang, "none_val")
        depth_val = latest.get("bit_depth_m", np.nan)
        depth_str = f"{depth_val:.1f} m" if pd.notna(depth_val) else "—"
        rop_hr = latest.get("rop_m_s", 0.0) * 3600.0
        wob_kn = float(latest.get("wob_n", 0.0)) * 1e-3 if pd.notna(latest.get("wob_n", np.nan)) else 0.0
        rpm_val = float(latest.get("rpm_rev_min", 0.0)) if pd.notna(latest.get("rpm_rev_min", np.nan)) else 0.0
        mse_num = float(mse_val) if pd.notna(mse_val) else 0.0

        st.space("small")
        live_kpis = [
            (tr(lang, "replay_depth"), depth_str, st_name),
            (tr(lang, "replay_rop"), f"{rop_hr:.1f}", tr(lang, "replay_rop_sub")),
            (tr(lang, "replay_mse"), mse_str, tr(lang, "replay_mse_sub")),
            (tr(lang, "replay_score"), f"{latest['anomaly_score']:.3f}", tr(lang, "replay_anom") if is_anom else tr(lang, "replay_norm")),
        ]
        with st.grid(4, gap="medium"):
            for lbl, val, delta in live_kpis:
                st.metric(label=lbl, value=val, delta=delta, delta_color="off", border=True, height="stretch")

        st.space("small")
        with st.container(border=True, gap="small"):
            g1, g2, g3 = st.columns(3, gap="medium")
            with g1:
                st.plotly_chart(
                    _build_scada_gauge(tr(lang, "gauge_wob"), wob_kn, 400.0, 220.0, 320.0, "kN", font_color),
                    width="stretch",
                    alt=tr(lang, "gauge_wob"),
                )
            with g2:
                st.plotly_chart(
                    _build_scada_gauge(tr(lang, "gauge_rpm"), rpm_val, 200.0, 140.0, 175.0, "rpm", font_color),
                    width="stretch",
                    alt=tr(lang, "gauge_rpm"),
                )
            with g3:
                st.plotly_chart(
                    _build_scada_gauge(tr(lang, "gauge_mse"), min(mse_num, 5000.0), 5000.0, 1200.0, 3000.0, "MPa", font_color),
                    width="stretch",
                    alt=tr(lang, "gauge_mse"),
                )

        st.space("small")
        body_msg = tr(lang, "banner_body", ts=latest.get("timestamp", cursor), state=st_name, mse=mse_str, score=latest["anomaly_score"])
        if is_anom:
            st.error(body_msg, title=tr(lang, "banner_anom_title"), icon=":material/warning:")
        else:
            st.success(body_msg, title=tr(lang, "banner_norm_title"), icon=":material/check_circle:")

        st.space("small")
        st.caption(tr(lang, "replay_win_cap", s=start_idx, e=cursor))
        _render_telemetry_cards(win_df, lang, font_color, grid_color, max_points=1200)

    _replay_fragment()


def _render_explain_and_export_view(
    bundle: PipelineBundle,
    lang: str,
    explained_events: pd.DataFrame | None = None,
    theme_mode: str = "dark",
) -> None:
    st.subheader(tr(lang, "alerts_hdr"), icon=":material/fact_check:")
    st.space("small")
    explained = explained_events if explained_events is not None else bundle.explained_events_df
    state_map = STATE_LABELS_BY_LANG.get(lang, {})

    c1, c2 = st.columns(2, gap="medium")
    with c1:
        flagged_only = bundle.scored_df[bundle.scored_df["anomaly_kept"]].copy()
        flagged_csv = flagged_only.to_csv(index=False).encode("utf-8")
        st.download_button(
            tr(lang, "dl_rows", n=len(flagged_only)),
            data=flagged_csv,
            file_name=f"drillsense_{bundle.model_key}_{lang}_flagged_rows.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )
    with c2:
        events_csv = explained.to_csv(index=False).encode("utf-8")
        st.download_button(
            tr(lang, "dl_events", n=len(explained)),
            data=events_csv,
            file_name=f"drillsense_{bundle.model_key}_{lang}_explained_events.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )

    st.space("medium")
    if len(explained) == 0:
        st.info(tr(lang, "no_events"), title=tr(lang, "no_events_title"))
        return

    avail_states = sorted(explained["operational_state"].astype(str).unique().tolist())
    selected_states = st.pills(
        tr(lang, "filter_states"),
        options=avail_states,
        default=avail_states,
        selection_mode="multi",
        format_func=lambda s: state_map.get(s, s),
        key="alerts_state_pills",
    )
    filtered = explained[explained["operational_state"].astype(str).isin(selected_states or avail_states)].copy()

    st.space("small")
    col_evt = tr(lang, "col_evt_id")
    col_st = tr(lang, "col_state")
    col_cnt = tr(lang, "col_count")
    col_dur = tr(lang, "col_dur_s")
    col_pk = tr(lang, "col_peak")
    col_evid = tr(lang, "col_evid")
    col_int = tr(lang, "col_interp")

    table_df = filtered[
        ["event_id", "operational_state", "n_samples", "duration_sec", "peak_score", "evidence", "interpretation"]
    ].copy()
    table_df["operational_state"] = table_df["operational_state"].map(lambda s: state_map.get(str(s), s))
    table_df = table_df.rename(
        columns={
            "event_id": col_evt,
            "operational_state": col_st,
            "n_samples": col_cnt,
            "duration_sec": col_dur,
            "peak_score": col_pk,
            "evidence": col_evid,
            "interpretation": col_int,
        }
    )
    st.dataframe(
        table_df,
        width="stretch",
        hide_index=True,
        column_config={
            col_cnt: st.column_config.NumberColumn(format="%d"),
            col_dur: st.column_config.NumberColumn(format="%.0f s"),
            col_pk: st.column_config.NumberColumn(format="%.4f"),
        },
        alt=tr(lang, "alerts_hdr"),
    )

    st.space("medium")
    st.subheader(tr(lang, "cards_hdr"), icon=":material/assignment_late:")
    st.space("small")
    for _, evt in filtered.head(5).iterrows():
        st_lbl = state_map.get(str(evt["operational_state"]), str(evt["operational_state"]))
        with st.container(border=True, gap="small"):
            st.markdown(f"#### {evt['event_id']} — {evt['time_window']}")
            _render_semantic_badges(
                [
                    (tr(lang, "badge_review"), "red", "warning"),
                    (st_lbl, "blue", "engineering"),
                    (tr(lang, "badge_peak", score=evt["peak_score"]), "orange", "pulse"),
                ],
                theme_mode,
            )
            st.markdown(f"**{tr(lang, 'lbl_evidence')}:** {evt['evidence']}")
            st.markdown(f"**{tr(lang, 'lbl_interp')}:** {evt['interpretation']}")
            st.markdown(f"**{tr(lang, 'lbl_context')}:** {evt['inspection_context']}")
        st.space("small")


def _render_experiments_and_audit_view(bundle: PipelineBundle, lang: str) -> None:
    st.subheader(tr(lang, "exp_hdr"), icon=":material/science:")
    st.space("small")
    comp_path = WEEK2_TABLES_DIR / "week2_experiment_comparison.csv"
    pre_td_path = WEEK2_TABLES_DIR / "week2_pre_td_active_drilling_comparison.csv"
    rob_path = WEEK2_TABLES_DIR / "week2_synthetic_robustness.csv"

    if comp_path.exists():
        with st.container(border=True, gap="small"):
            st.markdown(f"#### {tr(lang, 'exp_full_hdr')}")
            st.caption(tr(lang, "exp_full_cap"))
            st.dataframe(pd.read_csv(comp_path), width="stretch", hide_index=True, alt=tr(lang, "exp_full_hdr"))
        st.space("small")

    if pre_td_path.exists():
        with st.container(border=True, gap="small"):
            st.markdown(f"#### {tr(lang, 'exp_pre_hdr')}")
            st.caption(tr(lang, "exp_pre_cap"))
            st.dataframe(pd.read_csv(pre_td_path), width="stretch", hide_index=True, alt=tr(lang, "exp_pre_hdr"))
        st.space("small")

    if rob_path.exists():
        with st.container(border=True, gap="small"):
            st.markdown(f"#### :material/biotech: {tr(lang, 'exp_rob_hdr')}")
            st.dataframe(pd.read_csv(rob_path), width="stretch", hide_index=True, alt=tr(lang, "exp_rob_hdr"))
        st.space("small")

    with st.container(border=True, gap="small"):
        st.markdown(f"#### :material/verified: {tr(lang, 'audit_hdr')}")
        a = bundle.audit
        st.caption(
            f"{a.n_rows:,} × {a.n_cols}  |  RAM: {a.memory_mb:.2f} MB  |  "
            f"UTC: {a.is_monotonic_time}  |  Dup: {a.duplicate_timestamps}  |  "
            f"dt: {a.median_dt_sec} s  |  Gaps (> 60 s): {a.gaps_over_60s}"
        )
        st.dataframe(a.column_summary, width="stretch", hide_index=True, alt=tr(lang, "audit_hdr"))


def main() -> None:
    _init_session_state()
    lang, theme_mode = _render_top_right_controls()
    font_color, grid_color = _apply_theme_override(theme_mode, lang)
    cfg = _render_sidebar(lang, theme_mode)

    df_si, source_key = cached_load_data(
        uploaded_bytes=cfg["uploaded_bytes"],
        bit_diameter_in=cfg["bit_diam_in"],
        max_rows=cfg["max_rows"],
    )
    source_label = tr(lang, source_key)

    sig_raw = f"{cfg['uploaded_name']}:{source_key}:{len(df_si)}:{cfg['max_rows']}:{cfg['bit_diam_in']}"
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
    explained_events = cached_explain_events(
        data_sig=data_sig,
        model_key=cfg["model_key"],
        val_alert_rate=cfg["val_alert_rate"],
        min_consecutive=cfg["min_consecutive"],
        eval_partition=cfg["eval_partition"],
        lang=lang,
        _bundle=bundle,
    )
    model_label = MODEL_LABELS_BY_LANG.get(lang, MODEL_LABELS_BY_LANG["en"]).get(
        cfg["model_key"], bundle.model_label
    )

    is_custom_csv = source_key == "src_uploaded"
    well_display_name = Path(cfg["uploaded_name"]).stem if is_custom_csv else "Utah FORGE 16B(78)-32"
    dt_val = bundle.audit.median_dt_sec
    dt_str = f"{dt_val:g}" if dt_val is not None and np.isfinite(dt_val) else "—"
    with cfg["meta_slot"].container(border=True, gap="small"):
        if is_custom_csv:
            st.caption(tr(lang, "sb_well_meta_custom_1", name=well_display_name))
            st.caption(tr(lang, "sb_well_meta_custom_2", dt=dt_str, rows=len(df_si)))
        else:
            st.caption(tr(lang, "sb_well_meta_1"))
            st.caption(tr(lang, "sb_well_meta_2"))

    max_depth = float(df_si["hole_depth_m"].max()) if "hole_depth_m" in df_si.columns else 0.0
    drill_mse_med = (
        float(df_si.loc[df_si.get("operational_state") == "drilling", "mse_surface_proxy_mpa"].median())
        if "mse_surface_proxy_mpa" in df_si.columns and "operational_state" in df_si.columns
        else np.nan
    )
    drill_mse_str = f"{drill_mse_med:.1f} MPa" if pd.notna(drill_mse_med) else tr(lang, "calculating")

    with st.container(border=True, gap="medium", key="ds_hero_banner"):
        hero_left, hero_right = st.columns([2.2, 1.0], gap="large", vertical_alignment="center")
        with hero_left:
            st.html(
                '<div class="ds-eyebrow"><span class="ds-live-dot"></span>'
                f'<span>DRILLSENSE • {html.escape(well_display_name.upper())} • PHYSICS-INFORMED AI</span></div>'
            )
            st.title(tr(lang, "hero_title"))
            st.caption(tr(lang, "hero_caption"))
            _render_semantic_badges(
                [
                    (f"{source_label} ({len(df_si):,})", "blue", "database"),
                    (model_label, "green", "model"),
                    (tr(lang, "badge_si"), "gray", "ruler"),
                    (tr(lang, "badge_proto"), "orange", "science"),
                ],
                cfg["theme_mode"],
            )
        with hero_right:
            with st.container(border=True, gap="small", key="ds_hero_summary"):
                st.markdown(f"**{tr(lang, 'well_summary_title')}**")
                st.metric(tr(lang, "max_depth_lbl"), f"{max_depth:,.1f} m", well_display_name, delta_color="off")
                st.metric(tr(lang, "med_mse_lbl"), drill_mse_str, tr(lang, "med_mse_sub"), delta_color="off")

    st.space("small")
    view_key = st.segmented_control(
        "Panel",
        options=["overview", "replay", "alerts", "experiments"],
        format_func=lambda k: tr(lang, f"nav_{k}"),
        default="overview",
        label_visibility="collapsed",
        key="main_nav_view",
    ) or "overview"
    st.space("medium")

    if view_key == "overview":
        _render_overview_view(bundle, lang, font_color, grid_color)
    elif view_key == "replay":
        _render_replay_view(bundle, lang, font_color, grid_color)
    elif view_key == "alerts":
        _render_explain_and_export_view(
            bundle,
            lang,
            explained_events=explained_events,
            theme_mode=cfg["theme_mode"],
        )
    else:
        _render_experiments_and_audit_view(bundle, lang)


if __name__ == "__main__":
    main()
