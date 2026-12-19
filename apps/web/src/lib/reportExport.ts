import { triggerTextDownload } from "@/lib/api";
import type { AnalyzeResponse, ExplainedEventRecord, LanguageCode } from "@/types/drillsense";

function esc(val: unknown): string {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function safeFileStem(name: string): string {
  return (
    name
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, "_")
      .replace(/^_+|_+$/g, "")
      .slice(0, 48) || "drillsense_well"
  );
}

export function generateEngineeringReportHtml(
  data: AnalyzeResponse,
  stateLabels: Record<string, string>,
  events: ExplainedEventRecord[],
  lang: LanguageCode,
  t: (key: string) => string
): string {
  const generatedAt = new Date().toISOString().replace("T", " ").slice(0, 19) + " UTC";
  const m = data.metrics;
  const mseStr =
    data.drill_median_mse_mpa !== null && Number.isFinite(data.drill_median_mse_mpa)
      ? `${data.drill_median_mse_mpa.toFixed(1)} MPa`
      : t("none_val");
  const cols = data.ingestion?.detected_columns ?? [];

  const mappingRows = cols
    .map(
      (c) =>
        `<tr><td>${esc(c.raw_column)}</td><td><code>${esc(c.target_si)}</code></td><td>${esc(c.source_unit)}</td></tr>`
    )
    .join("");

  const stateRows = (data.state_summary ?? [])
    .map(
      (s) =>
        `<tr>
          <td>${esc(stateLabels[s.operational_state] ?? s.operational_state)}</td>
          <td class="num">${s.sample_count.toLocaleString("en-US")}</td>
          <td class="num">${s.duration_sec.toFixed(0)} s</td>
          <td class="num">${s.share_pct.toFixed(1)}%</td>
          <td class="num">${s.duration_hours.toFixed(2)} h</td>
        </tr>`
    )
    .join("");

  const eventCards =
    events.length === 0
      ? `<p class="muted">${esc(t("no_events"))}</p>`
      : events
          .slice(0, 20)
          .map(
            (evt) => `
        <div class="card">
          <div class="card-head">
            <strong>${esc(evt.event_id)} — ${esc(evt.time_window)}</strong>
            <span class="pill">${esc(stateLabels[String(evt.operational_state)] ?? evt.operational_state)} · ${Number(evt.peak_score).toFixed(4)}</span>
          </div>
          <p><strong>${esc(t("lbl_evidence"))}:</strong> ${esc(evt.evidence)}</p>
          <p><strong>${esc(t("lbl_interp"))}:</strong> ${esc(evt.interpretation)}</p>
          <p><strong>${esc(t("lbl_context"))}:</strong> ${esc(evt.inspection_context)}</p>
        </div>`
          )
          .join("");

  return `<!doctype html>
<html lang="${esc(lang)}">
<head>
  <meta charset="utf-8" />
  <title>DrillSense Report — ${esc(data.well_name)}</title>
  <style>
    @page { size: A4; margin: 14mm; }
    * { box-sizing: border-box; }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #16181d; background: #fff; margin: 0; padding: 24px; line-height: 1.45; font-size: 12px; }
    h1 { margin: 0 0 4px; font-size: 20px; }
    h2 { margin: 22px 0 8px; font-size: 14px; border-bottom: 1.5px solid #e5e7eb; padding-bottom: 4px; }
    .meta { color: #525866; font-size: 11px; margin-bottom: 16px; }
    .brand { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #16a34a; padding-bottom: 10px; margin-bottom: 16px; }
    .badge { display: inline-block; background: #ecfdf5; color: #15803d; border: 1px solid #bbf7d0; border-radius: 999px; padding: 2px 10px; font-size: 10px; font-weight: 700; }
    .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 12px 0; }
    .kpi { border: 1px solid #e5e7eb; border-radius: 8px; padding: 10px 12px; background: #fafafa; }
    .kpi-label { font-size: 10px; color: #525866; text-transform: uppercase; letter-spacing: .04em; }
    .kpi-val { font-size: 18px; font-weight: 800; margin-top: 2px; }
    table { width: 100%; border-collapse: collapse; margin-top: 6px; font-size: 11px; }
    th, td { border: 1px solid #e5e7eb; padding: 6px 8px; text-align: left; }
    th { background: #f3f4f6; font-weight: 700; }
    td.num { text-align: right; font-variant-numeric: tabular-nums; }
    code { background: #f3f4f6; padding: 1px 4px; border-radius: 3px; font-size: 10.5px; }
    .card { border: 1px solid #e5e7eb; border-left: 3px solid #e11d48; border-radius: 6px; padding: 10px 12px; margin-bottom: 10px; break-inside: avoid; }
    .card-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 4px; }
    .pill { background: #fff1f2; color: #be123c; border: 1px solid #fecdd3; border-radius: 999px; padding: 1px 8px; font-size: 10px; font-weight: 700; }
    .card p { margin: 3px 0; }
    .muted { color: #6b7280; }
    @media print { body { padding: 0; } }
  </style>
</head>
<body>
  <div class="brand">
    <div>
      <h1>DrillSense — ${esc(data.well_name)}</h1>
      <div class="meta">
        ${esc(data.model_label)} · Profile: <code>${esc(data.profile_key ?? "standard")}</code> · Format: <code>${esc((data.ingestion?.file_format ?? "csv").toUpperCase())}</code> · Generated: ${esc(generatedAt)}
      </div>
    </div>
    <span class="badge">SI / UTC</span>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="kpi-label">${esc(t("max_depth_lbl"))}</div><div class="kpi-val">${Number(data.max_depth_m ?? 0).toLocaleString("en-US", { maximumFractionDigits: 1 })} m</div></div>
    <div class="kpi"><div class="kpi-label">${esc(t("med_mse_lbl"))}</div><div class="kpi-val">${esc(mseStr)}</div></div>
    <div class="kpi"><div class="kpi-label">${esc(t("kpi_alerts"))}</div><div class="kpi-val">${Number(m.n_alerts ?? 0).toLocaleString("en-US")} (${Number(m.alert_rate_pct ?? 0).toFixed(1)}%)</div></div>
    <div class="kpi"><div class="kpi-label">${esc(t("kpi_events"))}</div><div class="kpi-val">${events.length.toLocaleString("en-US")}</div></div>
  </div>

  <h2>${esc(t("states_hdr"))}</h2>
  <table>
    <thead><tr><th>${esc(t("col_state"))}</th><th>${esc(t("col_count"))}</th><th>${esc(t("col_dur_s"))}</th><th>${esc(t("col_share"))}</th><th>${esc(t("col_dur_h"))}</th></tr></thead>
    <tbody>${stateRows}</tbody>
  </table>

  ${
    mappingRows
      ? `<h2>${esc(t("mapping_hdr"))}</h2>
         <table>
           <thead><tr><th>Raw Column</th><th>SI Channel</th><th>Source Unit</th></tr></thead>
           <tbody>${mappingRows}</tbody>
         </table>`
      : ""
  }

  <h2>${esc(t("cards_hdr"))}</h2>
  ${eventCards}
</body>
</html>`;
}

export function downloadHtmlReport(
  data: AnalyzeResponse,
  stateLabels: Record<string, string>,
  events: ExplainedEventRecord[],
  lang: LanguageCode,
  t: (key: string) => string
): void {
  const html = generateEngineeringReportHtml(data, stateLabels, events, lang, t);
  const filename = `drillsense_report_${safeFileStem(data.well_name)}_${lang}.html`;
  triggerTextDownload(html, filename, "text/html;charset=utf-8;");
}

export function printPdfReport(
  data: AnalyzeResponse,
  stateLabels: Record<string, string>,
  events: ExplainedEventRecord[],
  lang: LanguageCode,
  t: (key: string) => string
): void {
  const html = generateEngineeringReportHtml(data, stateLabels, events, lang, t);
  const win = window.open("", "_blank", "width=980,height=760");
  if (win) {
    win.document.open();
    win.document.write(html);
    win.document.close();
    win.focus();
    setTimeout(() => {
      win.print();
    }, 250);
    return;
  }
  // Hidden iframe fallback when popups are blocked
  const iframe = document.createElement("iframe");
  iframe.style.position = "fixed";
  iframe.style.right = "0";
  iframe.style.bottom = "0";
  iframe.style.width = "0";
  iframe.style.height = "0";
  iframe.style.border = "0";
  document.body.appendChild(iframe);
  const doc = iframe.contentWindow?.document;
  if (doc) {
    doc.open();
    doc.write(html);
    doc.close();
    setTimeout(() => {
      iframe.contentWindow?.focus();
      iframe.contentWindow?.print();
      setTimeout(() => document.body.removeChild(iframe), 1000);
    }, 250);
  }
}
