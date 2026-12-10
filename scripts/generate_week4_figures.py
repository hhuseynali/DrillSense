"""Generate publication-ready Week 4 figures for the DrillSense technical report.

Usage:
    python scripts/generate_week4_figures.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_processing import load_drillsense_parquet
from src.operational_states import summarize_operational_states


def main() -> None:
    parquet_path = PROJECT_ROOT / "data" / "processed" / "utah_forge_16B_week1_enriched.parquet"
    comp_csv = PROJECT_ROOT / "reports" / "tables" / "week2_experiment_comparison.csv"
    figures_dir = PROJECT_ROOT / "reports" / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    df = load_drillsense_parquet(parquet_path)
    comp_df = pd.read_csv(comp_csv)

    # Figure 1: Operational States & Wellbore Depth Progression
    state_summary = summarize_operational_states(df)
    palette = {
        "drilling": "#1b9e77",
        "circulating": "#377eb8",
        "tripping": "#e6ab02",
        "connection": "#984ea3",
        "idle": "#7f7f7f",
        "unknown": "#d95f02",
    }

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))
    bar_colors = [palette.get(s, "#333333") for s in state_summary["operational_state"]]
    axes[0].barh(
        state_summary["operational_state"],
        state_summary["duration_hours"],
        color=bar_colors,
        edgecolor="black",
        alpha=0.88,
    )
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Cumulative Rig Duration (hours)")
    axes[0].set_ylabel("Operational State")
    axes[0].set_title("Utah FORGE 16B(78)-32 — Rig Time by Operational State")
    axes[0].grid(axis="x", linestyle="--", alpha=0.4)

    traj = df.iloc[::30]
    axes[1].plot(traj["timestamp"], traj["hole_depth_m"], color="#111111", lw=1.7, label="Total Hole Depth (m)")
    axes[1].plot(traj["timestamp"], traj["bit_depth_m"], color="#e41a1c", lw=0.9, alpha=0.75, label="Bit Depth (m)")
    axes[1].invert_yaxis()
    axes[1].set_xlabel("UTC Date (2023)")
    axes[1].set_ylabel("Measured Depth (m)")
    axes[1].set_title("Wellbore Progression & Tripping Cycles (35.7 m -> 3,339 m TD)")
    axes[1].legend(loc="lower left")
    axes[1].grid(True, linestyle="--", alpha=0.4)
    fig.autofmt_xdate()
    plt.tight_layout()
    fig.savefig(figures_dir / "fig1_operational_states_and_depth.png", dpi=180)
    plt.close(fig)

    # Figure 2: Active-Drilling Surface MSE Proxy by Hole Section + WOB vs ROP
    active_drill = df[df["operational_state"] == "drilling"].dropna(subset=["mse_surface_proxy_mpa"]).copy()
    active_drill["hole_section_in"] = (active_drill["bit_diameter_m"] / 0.0254).round(2)
    sections_ordered = sorted(active_drill["hole_section_in"].unique(), reverse=True)

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))
    box_data = [
        active_drill.loc[active_drill["hole_section_in"] == sec, "mse_surface_proxy_mpa"].values
        for sec in sections_ordered
    ]
    bp = axes[0].boxplot(
        box_data,
        tick_labels=[f'{sec:.2f}"' for sec in sections_ordered],
        patch_artist=True,
        showfliers=False,
    )
    sec_colors = ["#4daf4a", "#377eb8", "#984ea3", "#ff7f00"]
    for patch, c in zip(bp["boxes"], sec_colors):
        patch.set_facecolor(c)
        patch.set_alpha(0.78)
    axes[0].set_yscale("log")
    axes[0].set_xlabel("Wellbore Section Diameter (in)")
    axes[0].set_ylabel("Surface MSE Proxy [MPa, log scale]")
    axes[0].set_title("Active-Drilling Surface MSE Proxy by Hole Section")
    axes[0].grid(True, which="both", linestyle="--", alpha=0.4)

    samp = active_drill.iloc[::5]
    sc = axes[1].scatter(
        samp["wob_n"] * 1e-3,
        samp["rop_m_s"] * 3600.0,
        c=np.log10(samp["mse_surface_proxy_mpa"].clip(lower=1.0)),
        cmap="viridis",
        s=10,
        alpha=0.65,
    )
    cbar = fig.colorbar(sc, ax=axes[1])
    cbar.set_label("log10(Surface MSE Proxy [MPa])")
    axes[1].set_xlabel("Weight on Bit — WOB (kN)")
    axes[1].set_ylabel("Rate of Penetration — ROP (m/hr)")
    axes[1].set_title("WOB vs. ROP Colored by Surface MSE Intensity")
    axes[1].grid(True, linestyle="--", alpha=0.4)
    plt.tight_layout()
    fig.savefig(figures_dir / "fig2_surface_mse_by_section.png", dpi=180)
    plt.close(fig)

    # Figure 3: Week 2 Experiments A-D Comparison
    short_names = [
        "Exp D0\n(MAD Base)",
        "Exp A\n(Raw IF)",
        "Exp B\n(Phys IF)",
        "Exp C\n(State IF)",
        "Exp D1\n(State LOF)",
    ]
    x = np.arange(len(comp_df))
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0))
    w = 0.38
    axes[0].bar(x - w / 2, comp_df["alert_rate_pct"], width=w, color="#1f78b4", label="Test Alert Rate (%)")
    axes[0].bar(x + w / 2, comp_df["transition_alert_share_pct"], width=w, color="#ff7f00", label="State-Transition Share (%)")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(short_names)
    axes[0].set_ylabel("Percentage (%)")
    axes[0].set_title("Test Alert Rate vs. State-Transition Alert Share (Post-TD Test)")
    axes[0].legend()
    axes[0].grid(axis="y", linestyle="--", alpha=0.4)

    axes[1].bar(x, comp_df["n_events"], color="#33a02c", edgecolor="black", alpha=0.85)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(short_names)
    axes[1].set_ylabel("Grouped Sustained Events (>= 30 s)")
    axes[1].set_title("Grouped Persistence-Filtered Events by Experiment")
    axes[1].grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    fig.savefig(figures_dir / "fig3_experiments_comparison.png", dpi=180)
    plt.close(fig)

    # Figure 4: Engineering Case Study — EVT-0006 (2023-07-03 14:20:20 -> 14:21:50 UTC)
    t_start = pd.Timestamp("2023-07-03T14:20:20Z")
    t_end = pd.Timestamp("2023-07-03T14:21:50Z")
    win_start = t_start - pd.Timedelta(minutes=10)
    win_end = t_end + pd.Timedelta(minutes=10)
    case_df = df[(df["timestamp"] >= win_start) & (df["timestamp"] <= win_end)].copy().reset_index(drop=True)

    fig, axes = plt.subplots(3, 1, figsize=(13.0, 8.5), sharex=True)
    axes[0].plot(case_df["timestamp"], case_df["torque_nm"] * 1e-3, color="#1f78b4", lw=1.4, label="Actual Torque (kN·m)")
    axes[0].plot(case_df["timestamp"], case_df["torque_expected_nm"] * 1e-3, color="#33a02c", lw=1.4, ls="--", label="Expected Torque (kN·m)")
    axes[0].set_ylabel("Torque (kN·m)")
    axes[0].set_title("Case Study EVT-0006 (2023-07-03 14:20:20–14:21:50 UTC) — High-MSE Torsional & ROP Dysfunction")
    axes[0].legend(loc="upper right")
    axes[0].grid(True, linestyle="--", alpha=0.4)

    axes[1].plot(case_df["timestamp"], case_df["rop_m_s"] * 3600.0, color="#6a3d9a", lw=1.4, label="Actual ROP (m/hr)")
    axes[1].plot(case_df["timestamp"], case_df["rop_expected_m_s"] * 3600.0, color="#ff7f00", lw=1.4, ls="--", label="Expected ROP (m/hr)")
    axes[1].set_ylabel("ROP (m/hr)")
    axes[1].legend(loc="upper right")
    axes[1].grid(True, linestyle="--", alpha=0.4)

    axes[2].plot(case_df["timestamp"], case_df["mse_surface_proxy_mpa"], color="#111111", lw=1.4, label="Surface MSE Proxy (MPa)")
    axes[2].set_yscale("log")
    axes[2].set_ylabel("Surface MSE [MPa, log]")
    axes[2].set_xlabel("Timestamp (UTC)")
    axes[2].legend(loc="upper right")
    axes[2].grid(True, which="both", linestyle="--", alpha=0.4)

    for ax in axes:
        ax.axvspan(t_start, t_end, color="#e31a1c", alpha=0.18, label="EVT-0006 (100 s)")

    fig.autofmt_xdate()
    plt.tight_layout()
    fig.savefig(figures_dir / "fig4_event_case_study.png", dpi=180)
    plt.close(fig)

    for png in sorted(figures_dir.glob("*.png")):
        print(f"Generated {png.name} ({png.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
