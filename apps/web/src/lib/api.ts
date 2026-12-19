import type {
  AnalyzeResponse,
  EvalPartition,
  ExperimentsResponse,
  LanguageCode,
  ModelKey,
  TranslationsResponse,
  WellProfileKey,
} from "@/types/drillsense";

export interface AnalyzeParams {
  modelKey: ModelKey;
  valAlertRate: number;
  minConsecutive: number;
  evalPartition: EvalPartition;
  lang: LanguageCode;
  maxPoints?: number;
  profileKey?: WellProfileKey;
}

export async function fetchTranslations(lang: LanguageCode): Promise<TranslationsResponse> {
  const res = await fetch(`/api/translations?lang=${encodeURIComponent(lang)}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to load translations (${res.status})`);
  }
  return res.json();
}

async function extractErrorDetail(res: Response): Promise<string> {
  const raw = await res.text().catch(() => "");
  if (!raw) return res.statusText;
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    if (typeof parsed.detail === "string" && parsed.detail.trim().length > 0) {
      return parsed.detail;
    }
  } catch {
    // Plain text error body
  }
  return raw;
}

export async function fetchAnalyze(params: AnalyzeParams): Promise<AnalyzeResponse> {
  const qs = new URLSearchParams({
    model_key: params.modelKey,
    val_alert_rate: String(params.valAlertRate),
    min_consecutive: String(params.minConsecutive),
    eval_partition: params.evalPartition,
    lang: params.lang,
    max_points: String(params.maxPoints ?? 1200),
    profile_key: params.profileKey ?? "standard",
  });
  const res = await fetch(`/api/analyze?${qs.toString()}`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const detail = await extractErrorDetail(res);
    throw new Error(`Analysis request failed (${res.status}): ${detail}`);
  }
  return res.json();
}

export async function analyzeCsv(
  file: File,
  bitDiamIn: number,
  params: AnalyzeParams
): Promise<AnalyzeResponse> {
  const form = new FormData();
  form.append("file", file);

  const qs = new URLSearchParams({
    bit_diam_in: String(bitDiamIn),
    model_key: params.modelKey,
    val_alert_rate: String(params.valAlertRate),
    min_consecutive: String(params.minConsecutive),
    eval_partition: params.evalPartition,
    lang: params.lang,
    max_points: String(params.maxPoints ?? 1200),
    profile_key: params.profileKey ?? "standard",
  });

  const res = await fetch(`/api/analyze/csv?${qs.toString()}`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const detail = await extractErrorDetail(res);
    throw new Error(`Upload failed (${res.status}): ${detail}`);
  }
  return res.json();
}

export async function fetchExperiments(): Promise<ExperimentsResponse> {
  const res = await fetch("/api/experiments", {
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Failed to load experiments (${res.status})`);
  }
  return res.json();
}

export function triggerTextDownload(
  content: string,
  filename: string,
  mimeType: string
): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export function triggerCsvDownload(csvContent: string, filename: string): void {
  triggerTextDownload(csvContent, filename, "text/csv;charset=utf-8;");
}
