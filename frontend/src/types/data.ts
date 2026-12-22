export interface Trend {
  posting_date: string;
  total_postings: number;
  remote_postings_count: number;
  remote_share_pct: number;
  rolling_avg: number;
  unique_companies_count: number;
}
export interface Company {
  company_name: string;
  total_postings: number;
  unique_roles_count: number;
  active_sources: string[] | number | string;
  remote_postings_count: number;
  remote_pct: number;
}
export interface Skill {
  rank: number;
  skill_name: string;
  skill_category: string;
  demand_count: number;
  job_penetration_pct: number;
}
export interface Salary {
  experience_level: string;
  currency: string;
  sample_size: number;
  avg_salary_min: number | null;
  avg_salary_max: number | null;
  median_salary: number | null;
}
export interface Location {
  location: string;
  job_count: number;
  pct_of_total: number;
}
export interface Workplace {
  workplace_type: string;
  job_count: number;
  pct_of_total: number;
}
export interface Seniority {
  experience_level: string;
  job_count: number;
  pct_of_total: number;
}
export interface Source {
  source: string;
  total_runs: number;
  successful_runs: number;
  uptime_pct: number;
  total_records_ingested: number;
  avg_duration_seconds: number;
}
export interface Quality {
  evaluation_date: string;
  source: string;
  quality_score: number;
  missing_salary_pct: number;
  missing_skills_pct: number;
  duplicate_count: number;
  pass_threshold: boolean;
}
export interface Overview {
  total_postings: number;
  unique_companies: number;
  unique_skills: number;
  remote_percentage: number;
  quality_score: number | null;
  quality_status: string;
  top_in_demand_skill: string;
  operational_sources: number;
}
export interface DashboardData {
  generation_id: string;
  data_mode: string;
  generated_at: string;
  freshness_status: string;
  freshness_age_hours: number | null;
  period: { start: string | null; end: string | null };
  overview: Overview;
  trends: Trend[];
  all_trends: Trend[];
  companies: Company[];
  skills: Skill[];
  salaries: Salary[];
  currencies: string[];
  locations: Location[];
  workplaces: Workplace[];
  seniority: Seniority[];
  sources: Source[];
  distribution: {
    source: string;
    total_postings: number;
    share_of_market_pct: number;
  }[];
  quality: Quality[];
  countries: { id: string; count: number }[] | null;
  india: {
    postings: number;
    share_pct: number | null;
    cities: { name: string; count: number }[];
    companies: { name: string; count: number }[];
  } | null;
  validation: {
    is_valid: boolean;
    evaluations: number;
    pass_rate: number | null;
    sources_passed: number;
    missing_salary_pct: number | null;
    missing_skills_pct: number | null;
    records_validated: number | null;
    datasets: Record<
      string,
      { status: string; row_count: number; col_count: number }
    >;
  };
  limitations: string[];
}
export interface Observation {
  check_id: string;
  check_name: string;
  component: string;
  status: string;
  severity: string;
  observed_at: string;
  duration_ms: number | null;
}
export interface Alert {
  alert_id: string;
  rule_id: string;
  component: string;
  severity: string;
  state: string;
  last_seen: string;
  occurrence_count: number;
}
export interface Monitoring {
  available: boolean;
  alerts_available: boolean;
  snapshot: null | {
    snapshot_id: string;
    captured_at: string;
    overall_status: string;
    summary: {
      total_checks: number;
      healthy_count: number;
      active_alerts_count: number;
      component_statuses: Record<string, string>;
    };
    observations: Observation[];
  };
  alerts: Alert[];
  history: {
    snapshot_id: string;
    captured_at: string;
    overall_status: string;
  }[];
  platform_uptime: null | number;
  api_p95_ms: null | number;
}
export interface Preferences {
  theme: "light" | "dark";
  mode: "auto" | "demo" | "local";
  period: number;
  compact: boolean;
  refresh: number;
}

export interface LiveStatus {
  enabled: boolean;
  state: string;
  message: string;
  last_attempt_at?: string | null;
  last_success_at?: string | null;
  next_attempt_at?: string | null;
  interval_seconds?: number;
  generation_id?: string | null;
  records?: number | null;
  coverage?: string;
  sources: {
    source: string;
    endpoint: string;
    status: string;
    http_status: number | null;
    fetched_at: string | null;
    provider_records: number;
    processed_records: number;
    sha256: string | null;
    error: string | null;
    additional_pages?: boolean;
    truncated?: boolean;
  }[];
}
