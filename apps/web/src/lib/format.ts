import type { TelemetryData, TelemetryPoint } from "@/types/drillsense";

export function formatTemplate(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)(?::[^}]*)?\}/g, (_, key: string) => {
    const val = vars[key];
    return val !== undefined && val !== null ? String(val) : `{${key}}`;
  });
}

export function formatShortTimestamp(ts: string | null | undefined, idx: number): string {
  if (!ts) return `#${idx}`;
  // Handle ISO strings like "2023-07-10T14:23:10+00:00" or "2023-07-10 14:23:10"
  const match = ts.match(/(\d{2}-\d{2})[T ](\d{2}:\d{2})/);
  if (match) return `${match[1]} ${match[2]}`;
  return ts.slice(0, 16);
}

export function telemetryToPoints(telemetry: TelemetryData | undefined): TelemetryPoint[] {
  if (!telemetry || !Array.isArray(telemetry.timestamp)) return [];
  const len = telemetry.timestamp.length;
  const pts: TelemetryPoint[] = new Array(len);

  for (let i = 0; i < len; i++) {
    const ts = telemetry.timestamp[i] ?? "";
    const isAnom = Boolean(telemetry.anomaly_kept?.[i]);
    const mse = telemetry.mse_mpa?.[i] ?? null;
    pts[i] = {
      idx: i,
      timestamp: ts,
      shortTime: formatShortTimestamp(ts, i),
      hole_depth_m: telemetry.hole_depth_m?.[i] ?? null,
      bit_depth_m: telemetry.bit_depth_m?.[i] ?? null,
      wob_kn: telemetry.wob_kn?.[i] ?? null,
      rpm: telemetry.rpm?.[i] ?? null,
      torque_knm: telemetry.torque_knm?.[i] ?? null,
      torque_expected_knm: telemetry.torque_expected_knm?.[i] ?? null,
      rop_m_h: telemetry.rop_m_h?.[i] ?? null,
      rop_expected_m_h: telemetry.rop_expected_m_h?.[i] ?? null,
      mse_mpa: mse,
      mse_anomaly_mpa: isAnom && mse !== null && mse > 0 ? mse : null,
      anomaly_score: telemetry.anomaly_score?.[i] ?? null,
      anomaly_kept: isAnom,
      operational_state: telemetry.operational_state?.[i] ?? "unknown",
    };
  }
  return pts;
}

export function downsampleArray<T>(arr: T[], maxPts: number): T[] {
  if (arr.length <= maxPts) return arr;
  const step = Math.max(1, Math.floor(arr.length / maxPts));
  const out: T[] = [];
  for (let i = 0; i < arr.length; i += step) {
    out.push(arr[i]);
  }
  return out;
}

export function buildSparkline(values: (number | null | undefined)[], targetPts = 36): number[] {
  const clean = values.filter((v): v is number => typeof v === "number" && Number.isFinite(v));
  if (clean.length === 0) return [];
  if (clean.length <= targetPts) return clean;
  const step = Math.max(1, Math.floor(clean.length / targetPts));
  const out: number[] = [];
  for (let i = 0; i < clean.length; i += step) {
    out.push(clean[i]);
  }
  return out;
}
