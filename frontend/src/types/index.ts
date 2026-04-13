export interface DataSource {
  id: string;
  tenant_id: string;
  name: string;
  source_type: string;
  file_path: string | null;
  original_filename: string | null;
  file_size_bytes: number | null;
  sheet_id: string | null;
  row_count: number | null;
  status: string;
  error_message: string | null;
  created_at: string;
}

export interface ColumnInfo {
  name: string;
  detected_type: string;
  sample_values: string[];
  null_count: number;
  unique_count: number;
  total_count: number;
}

export interface ColumnMapping {
  id: string;
  data_source_id: string;
  source_column: string;
  mapped_field: string;
  data_type: string;
  module: string;
  confidence?: number;
  is_required: boolean;
}

export interface ReportConfig {
  id: string;
  tenant_id: string;
  name: string;
  modules: string[];
  data_source_ids: string[];
  language: string;
  verbosity: string;
  tone: string;
  thresholds: Record<string, unknown>;
  comparison_period: string;
  is_active: boolean;
  created_at: string;
}

export interface GeneratedReport {
  id: string;
  tenant_id: string;
  report_config_id: string;
  report_date: string;
  raw_analysis: Record<string, unknown>;
  narrative: string;
  executive_summary: string | null;
  alerts: Alert[];
  status: string;
  generation_time_ms: number | null;
  created_at: string;
}

export interface Alert {
  alert_type: string;
  severity: "critical" | "warning" | "info";
  title: string;
  description: string;
  data?: Record<string, unknown>;
  id?: string;
  is_acknowledged?: boolean;
  created_at?: string;
}

export interface DeliveryConfig {
  id: string;
  report_config_id: string;
  channel: string;
  is_enabled: boolean;
  config: Record<string, unknown>;
  created_at: string;
}

export interface Schedule {
  id: string;
  report_config_id: string;
  name: string;
  cron_expression: string;
  timezone: string;
  is_enabled: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  last_status: string | null;
  error_message: string | null;
  created_at: string;
}

export interface AlertSummary {
  critical: number;
  warning: number;
  info: number;
  total_unacknowledged: number;
}
