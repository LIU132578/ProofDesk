import { API_BASE_URL } from "./health";
import {
  DEMO_CUSTOMERS_RESPONSE,
  DEMO_ISSUES_RESPONSE,
  DEMO_ISSUE_DETAIL_RESPONSE,
  DEMO_RELEASES_RESPONSE,
} from "./mockData";
import type {
  ActionDecisionRequest,
  ActionListResponse,
  ActionRecommendation,
  AuditLogListResponse,
  CustomerListResponse,
  CustomerTier,
  DemoRole,
  DemoRoleProfile,
  DemoSessionResponse,
  ErrorResponseBody,
  EvaluationRunDetail,
  EvaluationRunListResponse,
  EvidenceListResponse,
  EvidenceType,
  HumanReview,
  InvestigationCreateRequest,
  InvestigationRunResponse,
  IssueDetailResponse,
  IssueListResponse,
  IssueStatus,
  ReleaseListResponse,
  ReviewAdjudication,
  ReviewRole,
  ReviewVerdict,
  Severity,
  SummaryDraftResponse,
  SystemUsageSummaryResponse,
} from "../types/api";

export const DEFAULT_MOCK_ENABLED = import.meta.env.VITE_ENABLE_MOCK === "true";

export const PRESET_DEMO_ROLES: DemoRoleProfile[] = [
  {
    role: "support_engineer",
    label: "技术支持工程师 (Support)",
    default_actor: "zhang.wei (Support)",
    description: "日常排查、受限调查、证据核验与一线行动审批（无评测门禁运行权限）",
    permissions: [
      "read_insights",
      "run_investigation",
      "decide_actions",
      "generate_draft",
      "view_governance",
    ],
  },
  {
    role: "product_manager",
    label: "硬件产品经理 (PM)",
    default_actor: "li.na (PM)",
    description: "跨客户优先级决策、版本回归追踪、行动协同确认及产品维度复核",
    permissions: [
      "read_insights",
      "run_investigation",
      "decide_actions",
      "generate_draft",
      "run_evaluations",
      "submit_reviews",
      "view_governance",
    ],
  },
  {
    role: "reviewer",
    label: "质量与评测复核员 (Reviewer)",
    default_actor: "wang.fang (QA Reviewer)",
    description: "运行 20 条黄金集评测门禁、双人复核与分歧裁决（无一线行动变更权限）",
    permissions: [
      "read_insights",
      "run_investigation",
      "run_evaluations",
      "submit_reviews",
      "view_governance",
    ],
  },
];

let currentDemoRole: DemoRole = "support_engineer";
let currentDemoActor: string = PRESET_DEMO_ROLES[0].default_actor;

export function setDemoIdentity(role: DemoRole, actor?: string): void {
  currentDemoRole = role;
  const profile = PRESET_DEMO_ROLES.find((r) => r.role === role) ?? PRESET_DEMO_ROLES[0];
  currentDemoActor = actor?.trim() ? actor.trim() : profile.default_actor;
}

export function getDemoIdentity(): { role: DemoRole; actor: string } {
  return { role: currentDemoRole, actor: currentDemoActor };
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
  }
}

export interface RequestOptions {
  useMock?: boolean;
  signal?: AbortSignal;
}

export interface IssueListQuery {
  search?: string;
  status?: IssueStatus | "";
  severity?: Severity | "";
  firmware_version?: string;
  hardware_model?: string;
  start_date?: string;
  end_date?: string;
}

export interface CustomerListQuery {
  issue_id?: string;
  tier?: CustomerTier | "";
  region?: string;
  start_date?: string;
  end_date?: string;
}

export interface ReleaseListQuery {
  issue_id?: string;
  hardware_model?: string;
  start_date?: string;
  end_date?: string;
}

function buildQueryString(params: Record<string, string | undefined>): string {
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value.trim() !== "") {
      sp.set(key, value.trim());
    }
  }
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

async function requestJson<T>(
  path: string,
  options: {
    method?: "GET" | "POST";
    body?: unknown;
    headers?: Record<string, string>;
    signal?: AbortSignal;
  } = {},
): Promise<T> {
  let response: Response;
  try {
    const headers: Record<string, string> = {
      Accept: "application/json",
      "X-Demo-Role": currentDemoRole,
      "X-Demo-Actor": currentDemoActor,
      ...(options.headers ?? {}),
    };
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
    }
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiClientError(0, "NETWORK_ERROR", "无法连接到后端 API，请检查服务端口与 CORS 配置");
  }

  if (!response.ok) {
    let body: Partial<ErrorResponseBody> = {};
    try {
      body = (await response.json()) as Partial<ErrorResponseBody>;
    } catch {
      // Fallback when response is not JSON
    }
    throw new ApiClientError(
      response.status,
      body.code || `HTTP_${response.status}`,
      body.message || `请求失败 (HTTP ${response.status})`,
    );
  }

  return (await response.json()) as T;
}

export async function listIssues(
  query: IssueListQuery = {},
  options: RequestOptions = {},
): Promise<IssueListResponse> {
  if (options.useMock) {
    const search = (query.search || "").trim().toLowerCase();
    const filtered = DEMO_ISSUES_RESPONSE.items.filter((item) => {
      if (search && !`${item.id} ${item.title}`.toLowerCase().includes(search)) return false;
      if (query.status && item.status !== query.status) return false;
      if (query.severity && item.severity !== query.severity) return false;
      if (query.hardware_model && item.hardware_model_code !== query.hardware_model) return false;
      if (query.firmware_version && item.suspected_firmware_version !== query.firmware_version) {
        return false;
      }
      return true;
    });
    return { ...DEMO_ISSUES_RESPONSE, items: filtered, total: filtered.length };
  }

  const qs = buildQueryString({
    search: query.search,
    status: query.status,
    severity: query.severity,
    firmware_version: query.firmware_version,
    hardware_model: query.hardware_model,
    start_date: query.start_date,
    end_date: query.end_date,
  });
  return requestJson<IssueListResponse>(`/api/v1/issues${qs}`, { signal: options.signal });
}

export async function getIssueDetail(
  issueId: string,
  query: { start_date?: string; end_date?: string } = {},
  options: RequestOptions = {},
): Promise<IssueDetailResponse> {
  if (options.useMock) {
    const matched = DEMO_ISSUES_RESPONSE.items.find((i) => i.id === issueId);
    if (!matched) {
      throw new ApiClientError(404, "NOT_FOUND", `演示数据中未找到问题 ${issueId}`);
    }
    return { ...DEMO_ISSUE_DETAIL_RESPONSE, issue: matched };
  }

  const qs = buildQueryString({
    start_date: query.start_date,
    end_date: query.end_date,
  });
  return requestJson<IssueDetailResponse>(
    `/api/v1/issues/${encodeURIComponent(issueId)}${qs}`,
    { signal: options.signal },
  );
}

export async function listCustomers(
  query: CustomerListQuery = {},
  options: RequestOptions = {},
): Promise<CustomerListResponse> {
  if (options.useMock) {
    return DEMO_CUSTOMERS_RESPONSE;
  }

  const qs = buildQueryString({
    issue_id: query.issue_id,
    tier: query.tier,
    region: query.region,
    start_date: query.start_date,
    end_date: query.end_date,
  });
  return requestJson<CustomerListResponse>(`/api/v1/customers${qs}`, { signal: options.signal });
}

export async function listReleases(
  query: ReleaseListQuery = {},
  options: RequestOptions = {},
): Promise<ReleaseListResponse> {
  if (options.useMock) {
    return DEMO_RELEASES_RESPONSE;
  }

  const qs = buildQueryString({
    issue_id: query.issue_id,
    hardware_model: query.hardware_model,
    start_date: query.start_date,
    end_date: query.end_date,
  });
  return requestJson<ReleaseListResponse>(`/api/v1/releases${qs}`, { signal: options.signal });
}

export async function listIssueEvidence(
  issueId: string,
  evidenceType?: EvidenceType | "",
  options: RequestOptions = {},
): Promise<EvidenceListResponse> {
  if (options.useMock) {
    return {
      issue_id: issueId,
      evidence_coverage: 1.0,
      evidence_status: "sufficient",
      missing_dimensions: [],
      items: DEMO_ISSUE_DETAIL_RESPONSE.evidences,
    };
  }
  const qs = buildQueryString({ evidence_type: evidenceType });
  return requestJson<EvidenceListResponse>(
    `/api/v1/issues/${encodeURIComponent(issueId)}/evidence${qs}`,
    { signal: options.signal },
  );
}

export async function listIssueActions(
  issueId: string,
  options: RequestOptions = {},
): Promise<ActionListResponse> {
  if (options.useMock) {
    return { issue_id: issueId, items: DEMO_ISSUE_DETAIL_RESPONSE.actions };
  }
  return requestJson<ActionListResponse>(
    `/api/v1/issues/${encodeURIComponent(issueId)}/actions`,
    { signal: options.signal },
  );
}

export async function decideIssueAction(
  issueId: string,
  actionId: string,
  payload: ActionDecisionRequest,
  options: RequestOptions = {},
): Promise<ActionRecommendation> {
  if (options.useMock) {
    return {
      ...DEMO_ISSUE_DETAIL_RESPONSE.actions[0],
      id: actionId,
      issue_id: issueId,
      status: payload.decision,
      decided_by: payload.actor,
      decided_at: "2026-12-03T07:00:00Z",
      decision_reason: payload.reason,
      second_confirmed: payload.second_confirmed,
    };
  }
  return requestJson<ActionRecommendation>(
    `/api/v1/issues/${encodeURIComponent(issueId)}/actions/${encodeURIComponent(actionId)}/decision`,
    { method: "POST", body: payload, signal: options.signal },
  );
}

export async function createIssueSummaryDraft(
  issueId: string,
  options: RequestOptions = {},
): Promise<SummaryDraftResponse> {
  if (options.useMock) {
    return {
      issue_id: issueId,
      draft_text: `[演示 Mock] ${issueId} 调查摘要草稿（auto_submitted=false）`,
      cited_source_refs: ["ticket:TKT-DEMO-0001"],
      auto_submitted: false,
      generated_at: "2026-12-03T07:00:00Z",
    };
  }
  return requestJson<SummaryDraftResponse>(
    `/api/v1/issues/${encodeURIComponent(issueId)}/summary-draft`,
    { method: "POST", signal: options.signal },
  );
}

export async function runInvestigation(
  payload: InvestigationCreateRequest,
  options: RequestOptions = {},
): Promise<InvestigationRunResponse> {
  if (options.useMock) {
    return {
      id: "inv-demo-mock",
      issue_id: payload.issue_id ?? "ISS-001",
      question: payload.question,
      status: "completed",
      stop_reason: "evidence_threshold_met",
      step_count: 1,
      facts: [
        {
          statement: "[演示 Mock] ISS-001 去重影响 14 家客户、73 台设备。",
          source_refs: ["ticket:TKT-DEMO-0001"],
        },
      ],
      inference: ["[演示 Mock] 数据来自演示夹具。"],
      recommendation: ["[演示 Mock] 请关闭 Mock 开关体验真实受限 Agent。"],
      cited_evidence_ids: ["EVD-DEMO-1"],
      steps: [
        {
          step_no: 1,
          tool_name: "get_issue_impact",
          tool_input_json: { issue_id: payload.issue_id ?? "ISS-001" },
          tool_output_json: { affected_customers: 14, affected_devices: 73 },
          status: "success",
          latency_ms: 4,
        },
      ],
      llm_provider: "mock",
      llm_model: "mock-demo",
      prompt_version: "v1.0.0",
      metric_version: "v1.0.0",
      total_tokens: 0,
      latency_ms: 5,
      created_at: "2026-12-03T08:00:00Z",
    };
  }

  return requestJson<InvestigationRunResponse>("/api/v1/investigations", {
    method: "POST",
    body: payload,
    signal: options.signal,
  });
}

export async function listEvaluationRuns(
  options: RequestOptions = {},
): Promise<EvaluationRunListResponse> {
  if (options.useMock) {
    return { items: [], total: 0 };
  }
  return requestJson<EvaluationRunListResponse>("/api/v1/evaluations/runs", {
    signal: options.signal,
  });
}

export async function createEvaluationRun(
  payload: { mode?: "live" | "mock" | "replay"; prompt_version?: string; llm_model?: string } = {},
  options: RequestOptions = {},
): Promise<EvaluationRunDetail> {
  if (options.useMock) {
    return {
      id: "eval-demo-mock",
      dataset_version: "1.0.0",
      llm_model: "mock-demo",
      prompt_version: payload.prompt_version ?? "v1.0.0",
      metric_version: "v1.0.0",
      total_cases: 20,
      auto_pass_count: 20,
      blocking_failure_count: 0,
      release_gate_status: "pass",
      proves_summary: "[演示 Mock] 模拟评测报告。",
      does_not_prove_summary: "[演示 Mock] 请关闭 Mock 开关运行真实评测。",
      created_at: "2026-12-03T08:30:00Z",
      case_results: [],
    };
  }
  return requestJson<EvaluationRunDetail>("/api/v1/evaluations/runs", {
    method: "POST",
    body: payload,
    signal: options.signal,
  });
}

export async function getEvaluationRunDetail(
  evalRunId: string,
  options: RequestOptions = {},
): Promise<EvaluationRunDetail> {
  return requestJson<EvaluationRunDetail>(
    `/api/v1/evaluations/runs/${encodeURIComponent(evalRunId)}`,
    { signal: options.signal },
  );
}

export async function submitHumanReview(
  caseResultId: string,
  payload: {
    reviewer_role: ReviewRole;
    reviewer_name: string;
    verdict: ReviewVerdict;
    rationale: string;
  },
  options: RequestOptions = {},
): Promise<HumanReview> {
  return requestJson<HumanReview>(
    `/api/v1/evaluations/case-results/${encodeURIComponent(caseResultId)}/reviews`,
    {
      method: "POST",
      body: payload,
      signal: options.signal,
    },
  );
}

export async function adjudicateCaseReview(
  caseResultId: string,
  payload: {
    final_verdict: ReviewVerdict;
    adjudicator: string;
    adjudication_reason: string;
  },
  options: RequestOptions = {},
): Promise<ReviewAdjudication> {
  return requestJson<ReviewAdjudication>(
    `/api/v1/evaluations/case-results/${encodeURIComponent(caseResultId)}/adjudicate`,
    {
      method: "POST",
      body: payload,
      signal: options.signal,
    },
  );
}

export async function getDemoSession(
  options: RequestOptions = {},
): Promise<DemoSessionResponse> {
  if (options.useMock) {
    const profile =
      PRESET_DEMO_ROLES.find((p) => p.role === currentDemoRole) ?? PRESET_DEMO_ROLES[0];
    return {
      active_role: currentDemoRole,
      active_actor: currentDemoActor,
      permissions: profile.permissions,
      available_roles: PRESET_DEMO_ROLES,
    };
  }
  return requestJson<DemoSessionResponse>("/api/v1/system/session", {
    signal: options.signal,
  });
}

export async function listAuditLogs(
  query: {
    event_type?: string;
    resource_type?: string;
    actor_role?: string;
    limit?: number;
  } = {},
  options: RequestOptions = {},
): Promise<AuditLogListResponse> {
  if (options.useMock) {
    return {
      total: 1,
      items: [
        {
          id: "aud-demo-001",
          actor: currentDemoActor,
          actor_role: currentDemoRole,
          event_type: "investigation_run",
          resource_type: "investigation",
          resource_id: "inv-demo-001",
          payload_json: { issue_id: "ISS-001", status: "completed", step_count: 2 },
          created_at: "2026-12-04T06:00:00Z",
        },
      ],
    };
  }
  const qs = buildQueryString({
    event_type: query.event_type,
    resource_type: query.resource_type,
    actor_role: query.actor_role,
    limit: query.limit ? String(query.limit) : undefined,
  });
  return requestJson<AuditLogListResponse>(`/api/v1/system/audit-logs${qs}`, {
    signal: options.signal,
  });
}

export async function getSystemUsageSummary(
  options: RequestOptions = {},
): Promise<SystemUsageSummaryResponse> {
  if (options.useMock) {
    return {
      generated_at: "2026-12-04T06:00:00Z",
      investigations: {
        total_runs: 2,
        live_runs: 0,
        mock_runs: 2,
        completed_runs: 2,
        refused_runs: 0,
        blocked_or_stopped_runs: 0,
        total_tokens: 0,
        live_tokens: 0,
        mock_tokens: 0,
        estimated_live_cost_usd: 0,
        cost_per_1m_tokens_usd: 0.35,
        avg_latency_ms: 12,
      },
      tools: {
        total_steps: 4,
        success_steps: 4,
        timeout_steps: 0,
        blocked_duplicate_steps: 0,
        blocked_unregistered_steps: 0,
        error_steps: 0,
        avg_latency_ms: 5,
      },
      evaluations: {
        total_runs: 1,
        pass_runs: 1,
        blocked_runs: 0,
      },
      audit_log_total: 1,
      security_policy: {
        llm_mode: "mock",
        llm_provider: "tokenhub",
        llm_model: "mock-demo",
        api_key_configured: false,
        tool_timeout_seconds: 5,
        max_investigation_steps: 5,
        max_request_body_bytes: 65536,
        rate_limit_enabled: true,
        rate_limit_read_per_minute: 180,
        rate_limit_write_per_minute: 60,
        rate_limit_agent_per_minute: 20,
      },
    };
  }
  return requestJson<SystemUsageSummaryResponse>("/api/v1/system/usage-summary", {
    signal: options.signal,
  });
}
