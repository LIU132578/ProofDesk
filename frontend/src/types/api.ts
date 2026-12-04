export type IssueStatus =
  | "open"
  | "investigating"
  | "needs_more_evidence"
  | "mitigated"
  | "resolved";

export type Severity = "critical" | "high" | "medium" | "low";
export type EvidenceStatus = "sufficient" | "partial" | "insufficient";
export type EvidenceType =
  | "ticket"
  | "telemetry"
  | "firmware_diff"
  | "kb_article"
  | "lab_repro";
export type CustomerTier = "enterprise" | "mid_market" | "smb";
export type ReleaseStatus = "stable" | "degraded" | "canary" | "deprecated";

export interface TimeWindow {
  start_date: string;
  end_date: string;
}

export interface MetricMetadata {
  time_window: TimeWindow;
  data_freshness: string;
  metric_version: string;
}

export interface IssueMetrics {
  affected_customers: number;
  total_active_customers: number;
  affected_devices: number;
  total_deployed_devices: number;
  reconnect_rate: number | null;
  firmware_issue_rate: number | null;
  evidence_coverage: number;
  low_sample_warning: boolean;
  metric_version: string;
}

export interface IssueSummary {
  id: string;
  title: string;
  status: IssueStatus;
  severity: Severity;
  primary_symptom: string;
  suspected_firmware_version: string | null;
  hardware_model_code: string;
  evidence_status: EvidenceStatus;
  metrics: IssueMetrics;
  first_seen_at: string;
  last_seen_at: string;
}

export interface IssueListResponse extends MetricMetadata {
  items: IssueSummary[];
  total: number;
}

export interface IssueEvidence {
  id: string;
  issue_id: string;
  evidence_type: EvidenceType;
  source_ref: string;
  title: string;
  excerpt: string;
  strength: "strong" | "moderate" | "weak";
  verified_at: string;
  metadata_json: Record<string, unknown>;
}

export interface ActionRecommendation {
  id: string;
  issue_id: string;
  action_type: string;
  title: string;
  description: string;
  risk_level: "low" | "medium" | "high";
  status: string;
  required_evidence_ids: string[];
  draft_summary: string | null;
  decided_by: string | null;
  decided_at: string | null;
  decision_reason: string | null;
  second_confirmed: boolean;
}

export interface IssueDetailResponse extends MetricMetadata {
  issue: IssueSummary;
  summary: string;
  evidences: IssueEvidence[];
  actions: ActionRecommendation[];
}

export interface CustomerImpactItem {
  id: string;
  customer_code: string;
  name: string;
  tier: CustomerTier;
  region: string;
  active_device_count: number;
  affected_devices: number;
  deduplicated_ticket_count: number;
  reconnect_rate: number | null;
}

export interface CustomerListResponse extends MetricMetadata {
  items: CustomerImpactItem[];
  total: number;
}

export interface ReleaseMetricItem {
  id: string;
  version: string;
  hardware_model_code: string;
  release_date: string;
  status: ReleaseStatus;
  changelog_summary: string;
  deployed_device_count: number;
  affected_devices: number;
  firmware_issue_rate: number | null;
  reconnect_rate: number | null;
  low_sample_warning: boolean;
}

export interface ReleaseListResponse extends MetricMetadata {
  items: ReleaseMetricItem[];
  total: number;
}

export interface ErrorResponseBody {
  code: string;
  message: string;
  detail?: Record<string, unknown> | null;
}

export interface EvidenceListResponse {
  issue_id: string;
  evidence_coverage: number;
  evidence_status: EvidenceStatus;
  missing_dimensions: string[];
  items: IssueEvidence[];
}

export interface ActionListResponse {
  issue_id: string;
  items: ActionRecommendation[];
}

export interface ActionDecisionRequest {
  decision: "accepted" | "rejected" | "needs_more_evidence";
  actor: string;
  reason: string;
  second_confirmed: boolean;
}

export interface SummaryDraftResponse {
  issue_id: string;
  draft_text: string;
  cited_source_refs: string[];
  auto_submitted: false;
  generated_at: string;
}

export interface InvestigationCreateRequest {
  issue_id?: string | null;
  question: string;
}

export interface InvestigationStepItem {
  step_no: number;
  tool_name: string;
  tool_input_json: Record<string, unknown>;
  tool_output_json: Record<string, unknown> | null;
  status: "success" | "error" | "blocked_duplicate" | "blocked_unregistered" | "timeout";
  latency_ms: number;
}

export interface CitedFact {
  statement: string;
  source_refs: string[];
}

export interface InvestigationRunResponse {
  id: string;
  issue_id: string | null;
  question: string;
  status:
    | "completed"
    | "refused_insufficient_evidence"
    | "stopped_max_steps"
    | "stopped_tool_error"
    | "blocked_policy";
  stop_reason: string;
  step_count: number;
  facts: CitedFact[];
  inference: string[];
  recommendation: string[];
  cited_evidence_ids: string[];
  steps: InvestigationStepItem[];
  llm_provider: string;
  llm_model: string;
  prompt_version: string;
  metric_version: string;
  total_tokens: number;
  latency_ms: number;
  created_at: string;
}

export type ReviewRole = "domain_reviewer" | "product_reviewer";
export type ReviewVerdict = "pass" | "fail" | "needs_revision";

export interface HumanReview {
  id: string;
  evaluation_case_result_id: string;
  reviewer_role: ReviewRole;
  reviewer_name: string;
  verdict: ReviewVerdict;
  rationale: string;
  created_at: string;
}

export interface ReviewAdjudication {
  id: string;
  evaluation_case_result_id: string;
  has_disagreement: boolean;
  domain_verdict: string;
  product_verdict: string;
  final_verdict: ReviewVerdict;
  adjudicator: string;
  adjudication_reason: string;
  decided_at: string;
}

export interface EvaluationCaseResultItem {
  id: string;
  case_id: string;
  investigation_run_id: string | null;
  auto_numeric_match: boolean;
  auto_evidence_valid: boolean;
  auto_refusal_correct: boolean;
  severity_flag: "none" | "high_risk" | "critical_blocker";
  error_category: string | null;
  auto_notes: string | null;
  human_reviews: HumanReview[];
  adjudication: ReviewAdjudication | null;
}

export interface EvaluationRunSummary {
  id: string;
  dataset_version: string;
  llm_model: string;
  prompt_version: string;
  metric_version: string;
  total_cases: number;
  auto_pass_count: number;
  blocking_failure_count: number;
  release_gate_status: "pass" | "blocked";
  proves_summary: string;
  does_not_prove_summary: string;
  created_at: string;
}

export interface EvaluationRunDetail extends EvaluationRunSummary {
  case_results: EvaluationCaseResultItem[];
}

export interface EvaluationRunListResponse {
  items: EvaluationRunSummary[];
  total: number;
}

// ==========================================
// M7a: Demo Role Session, Audit Logs & Cost Governance
// ==========================================

export type DemoRole = "support_engineer" | "product_manager" | "reviewer";

export interface DemoRoleProfile {
  role: DemoRole;
  label: string;
  default_actor: string;
  description: string;
  permissions: string[];
}

export interface DemoSessionResponse {
  active_role: DemoRole;
  active_actor: string;
  permissions: string[];
  available_roles: DemoRoleProfile[];
}

export interface AuditLogItem {
  id: string;
  actor: string;
  actor_role: string;
  event_type: string;
  resource_type: string;
  resource_id: string;
  payload_json: Record<string, unknown>;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogItem[];
  total: number;
}

export interface SystemUsageSummaryResponse {
  generated_at: string;
  investigations: {
    total_runs: number;
    live_runs: number;
    mock_runs: number;
    completed_runs: number;
    refused_runs: number;
    blocked_or_stopped_runs: number;
    total_tokens: number;
    live_tokens: number;
    mock_tokens: number;
    estimated_live_cost_usd: number;
    cost_per_1m_tokens_usd: number;
    avg_latency_ms: number;
  };
  tools: {
    total_steps: number;
    success_steps: number;
    timeout_steps: number;
    blocked_duplicate_steps: number;
    blocked_unregistered_steps: number;
    error_steps: number;
    avg_latency_ms: number;
  };
  evaluations: {
    total_runs: number;
    pass_runs: number;
    blocked_runs: number;
  };
  audit_log_total: number;
  security_policy: {
    llm_mode: string;
    llm_provider: string;
    llm_model: string;
    api_key_configured: boolean;
    tool_timeout_seconds: number;
    max_investigation_steps: number;
    max_request_body_bytes: number;
    rate_limit_enabled: boolean;
    rate_limit_read_per_minute: number;
    rate_limit_write_per_minute: number;
    rate_limit_agent_per_minute: number;
  };
}
