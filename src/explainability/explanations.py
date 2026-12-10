"""Engineering explainability for DrillSense anomaly events (Spec Section 11)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.i18n.translations import STATE_LABELS_BY_LANG


def compute_state_reference_stats(
    train_df: pd.DataFrame,
    state_col: str = "operational_state",
) -> dict[str, dict[str, float]]:
    """Compute per-state training medians used as transparent physical reference baselines."""
    channels = [
        "rop_m_s",
        "torque_nm",
        "mse_surface_proxy_mpa",
        "wob_n",
        "rpm_rev_min",
        "spp_pa",
        "torque_residual_nm",
        "rop_residual_m_s",
    ]
    refs: dict[str, dict[str, float]] = {}
    if state_col not in train_df.columns:
        refs["_all"] = {
            c: float(train_df[c].median())
            for c in channels
            if c in train_df.columns and train_df[c].notna().any()
        }
        return refs

    for st, group in train_df.groupby(state_col, dropna=False):
        refs[str(st)] = {
            c: float(group[c].median())
            for c in channels
            if c in group.columns and group[c].notna().any()
        }
    return refs


def explain_anomaly_events(
    df: pd.DataFrame,
    events_df: pd.DataFrame,
    reference_stats: dict[str, dict[str, float]] | None = None,
    top_k: int = 20,
    lang: str = "en",
) -> pd.DataFrame:
    """Attach structured 6-field engineering explanations (Spec Section 11) to anomaly events.

    Supports `lang` in `{"en", "az", "ru", "tr"}`.
    """
    if len(events_df) == 0:
        return events_df.copy()

    lang_code = lang if lang in {"en", "az", "ru", "tr"} else "en"
    work = df.reset_index(drop=True)
    refs = reference_stats or compute_state_reference_stats(work)
    state_map = STATE_LABELS_BY_LANG.get(lang_code, {})

    ordered = events_df.sort_values(["peak_score", "n_samples"], ascending=[False, False]).head(top_k).copy()
    records: list[dict[str, Any]] = []

    for _, evt in ordered.iterrows():
        s_idx = int(evt["start_idx"])
        e_idx = int(evt["end_idx"])
        seg = work.iloc[s_idx : e_idx + 1]
        st = str(evt["operational_state"])
        st_display = state_map.get(st, st)
        st_ref = refs.get(st, refs.get("_all", {}))

        evidences: list[str] = []
        interpretations: list[str] = []

        # 1. Surface MSE proxy deviation
        if "mse_surface_proxy_mpa" in seg.columns and seg["mse_surface_proxy_mpa"].notna().any():
            seg_mse = float(seg["mse_surface_proxy_mpa"].median())
            ref_mse = st_ref.get("mse_surface_proxy_mpa")
            if ref_mse and ref_mse > 0:
                ratio = seg_mse / ref_mse
                if lang_code == "az":
                    evidences.append(f"Səth MSE proksisi {seg_mse:.1f} MPa (vəziyyət medianının {ratio:.2f}x-i, baza {ref_mse:.1f} MPa)")
                    if ratio >= 1.5:
                        interpretations.append("yüksək xüsusi enerji sərfi / süxur dağılma səmərəliliyinin azalması")
                elif lang_code == "ru":
                    evidences.append(f"Прокси MSE {seg_mse:.1f} МПа ({ratio:.2f}x от медианы режима {ref_mse:.1f} МПа)")
                    if ratio >= 1.5:
                        interpretations.append("повышенные удельные энергозатраты / снижение эффективности разрушения породы")
                elif lang_code == "tr":
                    evidences.append(f"Yüzey MSE vekili {seg_mse:.1f} MPa (durum medyanının {ratio:.2f}x'i, baz {ref_mse:.1f} MPa)")
                    if ratio >= 1.5:
                        interpretations.append("yüksek özgül enerji harcaması / kayaç kırma verimliliğinde düşüş")
                else:
                    evidences.append(f"Surface MSE proxy {seg_mse:.1f} MPa ({ratio:.2f}x state median {ref_mse:.1f} MPa)")
                    if ratio >= 1.5:
                        interpretations.append("elevated specific energy expenditure / reduced rock-breaking efficiency")
            else:
                evidences.append(
                    {
                        "az": f"Səth MSE proksisi medianı {seg_mse:.1f} MPa",
                        "ru": f"Медиана прокси MSE {seg_mse:.1f} МПа",
                        "tr": f"Yüzey MSE vekili medyanı {seg_mse:.1f} MPa",
                        "en": f"Surface MSE proxy median {seg_mse:.1f} MPa",
                    }[lang_code]
                )

        # 2. Torque & torque residual
        if "torque_residual_nm" in seg.columns and seg["torque_residual_nm"].notna().any():
            t_res = float(seg["torque_residual_nm"].median())
            if abs(t_res) > 1500.0:
                val_knm = abs(t_res) * 1e-3
                if lang_code == "az":
                    direction = "yuxarı" if t_res > 0 else "aşağı"
                    evidences.append(f"Burucu moment fizika gözləntisindən {val_knm:.2f} kN·m {direction}")
                    if t_res > 0:
                        interpretations.append("artmış burulma müqaviməti (mümkün stick-slip, sürtünmə və ya tıxanma meyli)")
                elif lang_code == "ru":
                    direction = "выше" if t_res > 0 else "ниже"
                    evidences.append(f"Крутящий момент на {val_knm:.2f} кН·м {direction} физического ожидания")
                    if t_res > 0:
                        interpretations.append("повышенное сопротивление вращению (возможен stick-slip, трение или сальник)")
                elif lang_code == "tr":
                    direction = "yukarı" if t_res > 0 else "aşağı"
                    evidences.append(f"Tork fizik beklentisinden {val_knm:.2f} kN·m {direction}")
                    if t_res > 0:
                        interpretations.append("artan burulma direnci (olası stick-slip, sürtünme veya sıkışma eğilimi)")
                else:
                    direction = "above" if t_res > 0 else "below"
                    evidences.append(f"Torque {val_knm:.2f} kN·m {direction} physics expectation")
                    if t_res > 0:
                        interpretations.append("excessive torsional resistance (possible stick-slip, drag, or pack-off)")
        elif "torque_nm" in seg.columns and seg["torque_nm"].notna().any():
            seg_t = float(seg["torque_nm"].median())
            ref_t = st_ref.get("torque_nm")
            if ref_t is not None and abs(seg_t - ref_t) > 1000.0:
                if lang_code == "az":
                    direction = "yuxarı" if seg_t > ref_t else "aşağı"
                    evidences.append(f"Səth momenti {seg_t * 1e-3:.2f} kN·m (mediandan {direction}: {ref_t * 1e-3:.2f} kN·m)")
                elif lang_code == "ru":
                    direction = "выше" if seg_t > ref_t else "ниже"
                    evidences.append(f"Поверхн. момент {seg_t * 1e-3:.2f} кН·м ({direction} медианы {ref_t * 1e-3:.2f} кН·м)")
                elif lang_code == "tr":
                    direction = "üzerinde" if seg_t > ref_t else "altında"
                    evidences.append(f"Yüzey torku {seg_t * 1e-3:.2f} kN·m (medyanın {direction}: {ref_t * 1e-3:.2f} kN·m)")
                else:
                    direction = "above" if seg_t > ref_t else "below"
                    evidences.append(f"Surface torque {seg_t * 1e-3:.2f} kN·m ({direction} median {ref_t * 1e-3:.2f} kN·m)")

        # 3. ROP & ROP residual
        if "rop_residual_m_s" in seg.columns and seg["rop_residual_m_s"].notna().any():
            r_res = float(seg["rop_residual_m_s"].median())
            if r_res < -5e-4:
                rop_diff = abs(r_res) * 3600.0
                if lang_code == "az":
                    evidences.append(f"ROP fizika gözləntisindən {rop_diff:.2f} m/saat aşağı")
                    interpretations.append("qazma irəliləmə səmərəliliyinin zəifləməsi (mümkün balta yeyilməsi, palçıqlanma və ya sərt lay)")
                elif lang_code == "ru":
                    evidences.append(f"ROP на {rop_diff:.2f} м/ч ниже физического ожидания")
                    interpretations.append("снижение скорости проходки (возможен износ долота, сальник или крепкая порода)")
                elif lang_code == "tr":
                    evidences.append(f"ROP fizik beklentisinden {rop_diff:.2f} m/saat düşük")
                    interpretations.append("ilerleme verimliliğinde düşüş (olası matkap aşınması, topaklanma veya sert formasyon)")
                else:
                    evidences.append(f"ROP {rop_diff:.2f} m/hr below physics expectation")
                    interpretations.append("impaired penetration efficiency (possible bit wear, balling, or harder rock)")
        elif "rop_m_s" in seg.columns and seg["rop_m_s"].notna().any():
            seg_r = float(seg["rop_m_s"].median())
            ref_r = st_ref.get("rop_m_s")
            if ref_r and ref_r > 1e-4 and seg_r < 0.7 * ref_r:
                evidences.append(
                    {
                        "az": f"ROP {seg_r * 3600.0:.2f} m/saat (vəziyyət medianı {ref_r * 3600.0:.2f} m/saat)",
                        "ru": f"ROP {seg_r * 3600.0:.2f} м/ч (медиана режима {ref_r * 3600.0:.2f} м/ч)",
                        "tr": f"ROP {seg_r * 3600.0:.2f} m/saat (durum medyanı {ref_r * 3600.0:.2f} m/saat)",
                        "en": f"ROP {seg_r * 3600.0:.2f} m/hr vs. state median {ref_r * 3600.0:.2f} m/hr",
                    }[lang_code]
                )

        # 4. SPP context
        if "spp_pa" in seg.columns and seg["spp_pa"].notna().any():
            seg_spp = float(seg["spp_pa"].median())
            ref_spp = st_ref.get("spp_pa")
            if ref_spp and abs(seg_spp - ref_spp) > 1.0e6:
                evidences.append(
                    {
                        "az": f"Boru təzyiqi (SPP) {seg_spp * 1e-6:.2f} MPa (median {ref_spp * 1e-6:.2f} MPa)",
                        "ru": f"Давление на стояке (SPP) {seg_spp * 1e-6:.2f} МПа (медиана {ref_spp * 1e-6:.2f} МПа)",
                        "tr": f"Standpipe basıncı (SPP) {seg_spp * 1e-6:.2f} MPa (medyan {ref_spp * 1e-6:.2f} MPa)",
                        "en": f"SPP {seg_spp * 1e-6:.2f} MPa (state median {ref_spp * 1e-6:.2f} MPa)",
                    }[lang_code]
                )

        if not evidences:
            evidences.append(
                {
                    "az": f"Çoxdəyişənli anomaliya balı ({float(evt['peak_score']):.3f}) kalibrlənmiş həddi keçib",
                    "ru": f"Многомерный балл аномалии ({float(evt['peak_score']):.3f}) превысил порог",
                    "tr": f"Çok değişkenli anomali skoru ({float(evt['peak_score']):.3f}) kalibre eşiği aştı",
                    "en": f"Multivariate score {float(evt['peak_score']):.3f} exceeded state-calibrated threshold",
                }[lang_code]
            )
        if not interpretations:
            interpretations.append(
                {
                    "az": "təlim baza rejimindən fərqli çoxdəyişənli parametr kombinasiyası",
                    "ru": "необычное сочетание параметров относительно базового режима обучения",
                    "tr": "eğitim taban rejiminden farklı çok değişkenli parametre kombinasyonu",
                    "en": "unusual multivariate parameter combination relative to training baseline",
                }[lang_code]
            )

        status_text = {
            "az": "Qeyri-adi nümunə — mühəndis yoxlaması tövsiyə olunur",
            "ru": "Аномальный интервал — рекомендуется проверка инженера",
            "tr": "Anormal aralık — mühendislik incelemesi önerilir",
            "en": "Anomalous interval — engineering review recommended",
        }[lang_code]

        context_text = {
            "az": f"Lay və balta şəraitini, WOB–RPM–SPP əlaqəsini, sensor keyfiyyətini və '{st_display}' rejiminin sabitliyini yoxlayın",
            "ru": f"Проверьте литологию/износ долота, связь WOB–RPM–SPP, качество датчиков и стабильность режима «{st_display}»",
            "tr": f"Formasyon/matkap koşullarını, WOB–RPM–SPP ilişkisini, sensör kalitesini ve '{st_display}' rejimi kararlılığını inceleyin",
            "en": f"Review lithology/bit-wear logs, WOB-RPM-SPP coupling, sensor QA, and '{st}' regime stability",
        }[lang_code]

        row_dict = evt.to_dict()
        row_dict.update(
            {
                "status": status_text,
                "time_window": f"{evt['start_time']} -> {evt['end_time']} ({float(evt['duration_sec']):.0f} s)",
                "evidence": "; ".join(evidences),
                "interpretation": "; ".join(dict.fromkeys(interpretations)),
                "inspection_context": context_text,
            }
        )
        records.append(row_dict)

    return pd.DataFrame(records)
