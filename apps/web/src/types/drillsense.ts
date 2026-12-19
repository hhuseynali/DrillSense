export type LanguageCode = "az" | "en" | "ru" | "tr";
export type ThemeMode = "dark" | "light";
export type ModelKey = "exp_c" | "exp_d1" | "exp_d0" | "exp_a";
export type EvalPartition = "val_and_test" | "test_only";
export type NavView = "overview" | "replay" | "alerts" | "experiments";
export type WellProfileKey = "standard" | "caspian_offshore" | "onshore_az";

export interface ColumnMappingItem {
  raw_column: string;
  matched_field: string;
  target_si: string;
  source_unit: string;
}

export interface IngestionMetadata {
  file_format: string;
  well_name_from_file: string | null;
  delimiter: string | null;
  decimal: string;
  detected_columns: ColumnMappingItem[];
  unmapped_columns: string[];
}

export interface TranslationsResponse {
  lang: LanguageCode;
  supported_languages: LanguageCode[];
  language_labels: Record<string, string>;
  ui: Record<string, string>;
  model_labels: Record<string, string>;
  state_labels: Record<string, string>;
}

export interface AnalyzeMetrics {
  n_rows: number;
  n_alerts: number;
  alert_rate_pct: number;
  drilling_alerts: number;
  drilling_alert_rate_pct: number;
  n_events: number;
  median_event_dur_sec: number;
  [key: string]: number | string | null | undefined;
}

export interface AuditColumnSummary {
  column?: string;
  name?: string;
  dtype?: string;
  non_null?: number;
  missing_pct?: number;
  min?: number | string | null;
  median?: number | string | null;
  max?: number | string | null;
  [key: string]: string | number | boolean | null | undefined;
}

export interface AuditSummary {
  n_rows: number;
  n_cols: number;
  memory_mb: number;
  is_monotonic_time: boolean;
  duplicate_timestamps: number;
  median_dt_sec: number | null;
  gaps_over_60s: number;
  column_summary: AuditColumnSummary[];
}

export interface StateSummaryRecord {
  operational_state: string;
  sample_count: number;
  duration_sec: number;
  share_pct: number;
  duration_hours: number;
}

export interface ExplainedEventRecord {
  event_id: string | number;
  operational_state: string;
  time_window: string;
  n_samples: number;
  duration_sec: number;
  peak_score: number;
  evidence: string;
  interpretation: string;
  inspection_context: string;
  [key: string]: string | number | boolean | null | undefined;
}

export interface TelemetryData {
  timestamp: (string | null)[];
  hole_depth_m: (number | null)[];
  bit_depth_m: (number | null)[];
  wob_kn: (number | null)[];
  rpm: (number | null)[];
  torque_knm: (number | null)[];
  torque_expected_knm: (number | null)[];
  rop_m_h: (number | null)[];
  rop_expected_m_h: (number | null)[];
  mse_mpa: (number | null)[];
  anomaly_score: (number | null)[];
  anomaly_kept: boolean[];
  operational_state: string[];
}

export interface AnalyzeResponse {
  source_key: string;
  well_name: string;
  profile_key?: WellProfileKey;
  ingestion?: IngestionMetadata;
  max_depth_m: number;
  drill_median_mse_mpa: number | null;
  model_key: ModelKey;
  model_label: string;
  metrics: AnalyzeMetrics;
  audit: AuditSummary;
  state_summary: StateSummaryRecord[];
  explained_events: ExplainedEventRecord[];
  telemetry: TelemetryData;
  flagged_rows_csv?: string;
  explained_events_csv?: string;
}

export interface ExperimentsResponse {
  experiment_comparison?: Record<string, string | number | null>[];
  pre_td_comparison?: Record<string, string | number | null>[];
  synthetic_robustness?: Record<string, string | number | null>[];
  week2_experiment_comparison?: Record<string, string | number | null>[];
  week2_pre_td_active_drilling_comparison?: Record<string, string | number | null>[];
  week2_synthetic_robustness?: Record<string, string | number | null>[];
  [key: string]: Record<string, string | number | null>[] | undefined;
}

export interface TelemetryPoint {
  idx: number;
  timestamp: string;
  shortTime: string;
  hole_depth_m: number | null;
  bit_depth_m: number | null;
  wob_kn: number | null;
  rpm: number | null;
  torque_knm: number | null;
  torque_expected_knm: number | null;
  rop_m_h: number | null;
  rop_expected_m_h: number | null;
  mse_mpa: number | null;
  mse_anomaly_mpa: number | null;
  anomaly_score: number | null;
  anomaly_kept: boolean;
  operational_state: string;
}
