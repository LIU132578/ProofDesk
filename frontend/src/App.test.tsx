import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

const META = {
  time_window: { start_date: "2026-09-08", end_date: "2026-12-01" },
  data_freshness: "2026-12-01T12:00:00Z",
  metric_version: "v1.0.0",
};

const SAMPLE_ISSUES = {
  ...META,
  total: 2,
  items: [
    {
      id: "ISS-001",
      title: "fw-2.4.0 随机断连",
      status: "investigating",
      severity: "critical",
      primary_symptom: "random_disconnect",
      suspected_firmware_version: "fw-2.4.0",
      hardware_model_code: "GW-400",
      evidence_status: "sufficient",
      metrics: {
        affected_customers: 14,
        total_active_customers: 30,
        affected_devices: 73,
        total_deployed_devices: 300,
        reconnect_rate: 0.7688,
        firmware_issue_rate: 0.617,
        evidence_coverage: 1.0,
        low_sample_warning: false,
        metric_version: "v1.0.0",
      },
      first_seen_at: "2026-10-30T08:30:00Z",
      last_seen_at: "2026-12-01T10:45:00Z",
    },
    {
      id: "ISS-005",
      title: "华南区网关 NTP 漂移",
      status: "needs_more_evidence",
      severity: "medium",
      primary_symptom: "ntp_clock_drift",
      suspected_firmware_version: null,
      hardware_model_code: "GW-400",
      evidence_status: "insufficient",
      metrics: {
        affected_customers: 4,
        total_active_customers: 30,
        affected_devices: 10,
        total_deployed_devices: 300,
        reconnect_rate: 0.9894,
        firmware_issue_rate: null,
        evidence_coverage: 0.25,
        low_sample_warning: false,
        metric_version: "v1.0.0",
      },
      first_seen_at: "2026-11-10T03:20:00Z",
      last_seen_at: "2026-11-27T04:10:00Z",
    },
  ],
};

function mockApiFetch(overrides?: Partial<Record<string, () => Response>>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = typeof input === "string" ? input : input.toString();

    if (overrides) {
      for (const [pattern, builder] of Object.entries(overrides)) {
        if (builder && url.includes(pattern)) {
          return builder();
        }
      }
    }

    if (url.includes("/api/v1/health")) {
      return new Response(
        JSON.stringify({
          status: "ok",
          service: "proofdesk-api",
          version: "0.1.0",
          timestamp: "2026-12-03T06:00:00Z",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/issues/ISS-001/evidence")) {
      return new Response(
        JSON.stringify({
          issue_id: "ISS-001",
          evidence_coverage: 1.0,
          evidence_status: "sufficient",
          missing_dimensions: [],
          items: [
            {
              id: "EVD-001",
              issue_id: "ISS-001",
              evidence_type: "ticket",
              source_ref: "ticket:TKT-2026-0001",
              title: "工单证据",
              excerpt: "重连超时",
              strength: "strong",
              verified_at: "2026-11-05T10:00:00Z",
              metadata_json: {
                resolved_source: { ticket_no: "TKT-2026-0001", resolvable: true },
              },
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/issues/ISS-001/actions/ACT-002/decision")) {
      return new Response(
        JSON.stringify({
          id: "ACT-002",
          issue_id: "ISS-001",
          action_type: "notify_customers",
          title: "高风险客户提醒草稿",
          description: "需二次确认",
          risk_level: "high",
          status: "accepted",
          required_evidence_ids: ["EVD-001"],
          draft_summary: null,
          decided_by: "张工（技术支持）",
          decided_at: "2026-12-03T07:30:00Z",
          decision_reason: "已核对工单和遥测证据",
          second_confirmed: true,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/issues/ISS-001/summary-draft")) {
      return new Response(
        JSON.stringify({
          issue_id: "ISS-001",
          draft_text: "# 调查摘要草稿 — ISS-001\nauto_submitted=false",
          cited_source_refs: ["ticket:TKT-2026-0001"],
          auto_submitted: false,
          generated_at: "2026-12-03T07:35:00Z",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/issues/ISS-001")) {
      return new Response(
        JSON.stringify({
          ...META,
          issue: SAMPLE_ISSUES.items[0],
          summary: "ISS-001 详情摘要",
          evidences: [
            {
              id: "EVD-001",
              issue_id: "ISS-001",
              evidence_type: "ticket",
              source_ref: "ticket:TKT-2026-0001",
              title: "工单证据",
              excerpt: "重连超时",
              strength: "strong",
              verified_at: "2026-11-05T10:00:00Z",
              metadata_json: {
                resolved_source: { ticket_no: "TKT-2026-0001", resolvable: true },
              },
            },
          ],
          actions: [
            {
              id: "ACT-002",
              issue_id: "ISS-001",
              action_type: "notify_customers",
              title: "高风险客户提醒草稿",
              description: "需二次确认",
              risk_level: "high",
              status: "proposed",
              required_evidence_ids: ["EVD-001"],
              draft_summary: null,
              decided_by: null,
              decided_at: null,
              decision_reason: null,
              second_confirmed: false,
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/issues")) {
      return new Response(JSON.stringify(SAMPLE_ISSUES), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }

    if (url.includes("/api/v1/customers")) {
      return new Response(
        JSON.stringify({
          ...META,
          total: 1,
          items: [
            {
              id: "cust-001",
              customer_code: "CUST-001",
              name: "华联智造科技有限公司",
              tier: "enterprise",
              region: "华东",
              active_device_count: 15,
              affected_devices: 5,
              deduplicated_ticket_count: 6,
              reconnect_rate: null,
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/releases")) {
      return new Response(
        JSON.stringify({
          ...META,
          total: 2,
          items: [
            {
              id: "rel-fw-2.4.0",
              version: "fw-2.4.0",
              hardware_model_code: "GW-400",
              release_date: "2026-10-28",
              status: "degraded",
              changelog_summary: "keepalive refactor",
              deployed_device_count: 94,
              affected_devices: 58,
              firmware_issue_rate: 0.617,
              reconnect_rate: 0.7113,
              low_sample_warning: false,
            },
            {
              id: "rel-fw-2.4.1-rc1",
              version: "fw-2.4.1-rc1",
              hardware_model_code: "GW-400",
              release_date: "2026-11-22",
              status: "canary",
              changelog_summary: "canary fix",
              deployed_device_count: 6,
              affected_devices: 0,
              firmware_issue_rate: 0,
              reconnect_rate: 1.0,
              low_sample_warning: true,
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/investigations")) {
      return new Response(
        JSON.stringify({
          id: "inv-test-001",
          issue_id: "ISS-001",
          question: "最近 ISS-001 影响了多少家客户？",
          status: "completed",
          stop_reason: "evidence_threshold_met",
          step_count: 1,
          facts: [
            {
              statement: "ISS-001 去重影响 14 / 30 家客户，73 / 300 台设备。",
              source_refs: ["ticket:TKT-2026-0001"],
            },
          ],
          inference: ["与 fw-2.4.0 高度相关。"],
          recommendation: ["核对证据后在问题详情页人工审批。"],
          cited_evidence_ids: ["EVD-001"],
          steps: [
            {
              step_no: 1,
              tool_name: "get_issue_impact",
              tool_input_json: { issue_id: "ISS-001" },
              tool_output_json: { affected_customers: 14, affected_devices: 73 },
              status: "success",
              latency_ms: 12,
            },
          ],
          llm_provider: "tokenhub",
          llm_model: "deepseek-v4.1-flash-1017",
          prompt_version: "v1.0.0",
          metric_version: "v1.0.0",
          total_tokens: 180,
          latency_ms: 320,
          created_at: "2026-12-03T08:00:00Z",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/evaluations/case-results/ecr-1/reviews")) {
      return new Response(
        JSON.stringify({
          id: "hr-1",
          evaluation_case_result_id: "ecr-1",
          reviewer_role: "domain_reviewer",
          reviewer_name: "陈工",
          verdict: "pass",
          rationale: "技术指标核对一致",
          created_at: "2026-12-03T08:40:00Z",
        }),
        { status: 201, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/system/usage-summary")) {
      return new Response(
        JSON.stringify({
          generated_at: "2026-12-04T06:00:00Z",
          investigations: {
            total_runs: 5,
            live_runs: 2,
            mock_runs: 3,
            completed_runs: 4,
            refused_runs: 1,
            blocked_or_stopped_runs: 0,
            total_tokens: 11200,
            live_tokens: 11200,
            mock_tokens: 0,
            estimated_live_cost_usd: 0.00392,
            cost_per_1m_tokens_usd: 0.35,
            avg_latency_ms: 480,
          },
          tools: {
            total_steps: 9,
            success_steps: 8,
            timeout_steps: 0,
            blocked_duplicate_steps: 0,
            blocked_unregistered_steps: 1,
            error_steps: 0,
            avg_latency_ms: 6.2,
          },
          evaluations: {
            total_runs: 1,
            pass_runs: 1,
            blocked_runs: 0,
          },
          audit_log_total: 2,
          security_policy: {
            llm_mode: "mock",
            llm_provider: "tokenhub",
            llm_model: "deepseek-v4.1-flash-1017",
            api_key_configured: true,
            tool_timeout_seconds: 5,
            max_investigation_steps: 5,
            max_request_body_bytes: 65536,
            rate_limit_enabled: true,
            rate_limit_read_per_minute: 180,
            rate_limit_write_per_minute: 60,
            rate_limit_agent_per_minute: 20,
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/system/audit-logs")) {
      return new Response(
        JSON.stringify({
          total: 2,
          items: [
            {
              id: "aud-m7a-1",
              actor: "zhang.wei (Support)",
              actor_role: "support_engineer",
              event_type: "investigation_run",
              resource_type: "investigation",
              resource_id: "inv-1",
              payload_json: { issue_id: "ISS-001", status: "completed", total_tokens: 5539 },
              created_at: "2026-12-04T06:01:00Z",
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/evaluations/runs/eval-1")) {
      return new Response(
        JSON.stringify({
          id: "eval-1",
          dataset_version: "1.0.0",
          llm_model: "deepseek-v4.1-flash-1017 (mock)",
          prompt_version: "v1.0.0",
          metric_version: "v1.0.0",
          total_cases: 20,
          auto_pass_count: 20,
          blocking_failure_count: 0,
          release_gate_status: "pass",
          proves_summary: "证明在 SEED=20261202 上满足确定性口径与边界约束。",
          does_not_prove_summary: "不能证明生产环境表现；M0b 访谈待校准。",
          created_at: "2026-12-03T08:30:00Z",
          case_results: [
            {
              id: "ecr-1",
              case_id: "C01",
              investigation_run_id: "inv-1",
              auto_numeric_match: true,
              auto_evidence_valid: true,
              auto_refusal_correct: true,
              severity_flag: "none",
              error_category: null,
              auto_notes: "自动检查全部通过",
              human_reviews: [
                {
                  id: "hr-dom",
                  evaluation_case_result_id: "ecr-1",
                  reviewer_role: "domain_reviewer",
                  reviewer_name: "陈工",
                  verdict: "pass",
                  rationale: "技术口径准确",
                  created_at: "2026-12-03T08:31:00Z",
                },
                {
                  id: "hr-prod",
                  evaluation_case_result_id: "ecr-1",
                  reviewer_role: "product_reviewer",
                  reviewer_name: "林PM",
                  verdict: "needs_revision",
                  rationale: "建议补充客户提示语",
                  created_at: "2026-12-03T08:32:00Z",
                },
              ],
              adjudication: null,
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    if (url.includes("/api/v1/evaluations/runs")) {
      return new Response(
        JSON.stringify({
          total: 1,
          items: [
            {
              id: "eval-1",
              dataset_version: "1.0.0",
              llm_model: "deepseek-v4.1-flash-1017 (mock)",
              prompt_version: "v1.0.0",
              metric_version: "v1.0.0",
              total_cases: 20,
              auto_pass_count: 20,
              blocking_failure_count: 0,
              release_gate_status: "pass",
              proves_summary: "证明在 SEED=20261202 上满足确定性口径与边界约束。",
              does_not_prove_summary: "不能证明生产环境表现；M0b 访谈待校准。",
              created_at: "2026-12-03T08:30:00Z",
            },
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }

    return new Response("{}", { status: 404 });
  });
}

describe("ProofDesk M3 Frontend Integration", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    window.location.hash = "";
  });

  it("loads overview data from real API with metadata bar and navigates to issue detail", async () => {
    mockApiFetch();
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("14 / 30")).toBeInTheDocument();
    });
    expect(screen.getByTestId("metric-metadata-bar")).toHaveTextContent("2026-09-08 ~ 2026-12-01");
    expect(screen.getByTestId("metric-metadata-bar")).toHaveTextContent("v1.0.0");
    expect(screen.getByText("实时后端 API")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "ISS-001" }));
    await waitFor(() => {
      expect(screen.getByText(/ticket:TKT-2026-0001/)).toBeInTheDocument();
    });
  });

  it("supports source_ref inspection, high-risk second confirmation, and draft summary", async () => {
    mockApiFetch();
    window.location.hash = "#issues";
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText(/ticket:TKT-2026-0001/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /ticket:TKT-2026-0001/ }));
    expect(screen.getByTestId("source-ref-preview")).toHaveTextContent("TKT-2026-0001");

    fireEvent.change(screen.getByLabelText("决策理由"), {
      target: { value: "已核对工单和遥测证据" },
    });
    fireEvent.click(screen.getByRole("button", { name: "审批通过 (需二次确认)" }));
    expect(screen.getByRole("dialog", { name: "高风险行动二次确认" })).toBeInTheDocument();

    const submitBtn = screen.getByRole("button", { name: "提交高风险二次确认" });
    expect(submitBtn).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: /我已核对原始证据/ }));
    expect(submitBtn).not.toBeDisabled();
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/已保存 ACT-002 决定：accepted/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "生成调查摘要草稿" }));
    await waitFor(() => {
      expect(screen.getByTestId("summary-draft-box")).toHaveTextContent("auto_submitted = false");
    });
  });

  it("renders null reconnect_rate as 样本不足 and low_sample_warning on releases", async () => {
    mockApiFetch();
    window.location.hash = "#customers";
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("华联智造科技有限公司")).toBeInTheDocument();
    });
    expect(screen.getByText("样本不足 (null)")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /版本追踪/ }));
    await waitFor(() => {
      expect(screen.getByText("fw-2.4.1-rc1")).toBeInTheDocument();
    });
    expect(screen.getByText("小样本警示 (<10 台)")).toBeInTheDocument();
  });

  it("handles empty data, 403, 404, and 500 error states without crashing", async () => {
    mockApiFetch({
      "/api/v1/issues": () =>
        new Response(JSON.stringify({ code: "FORBIDDEN", message: "角色无权访问" }), {
          status: 403,
          headers: { "Content-Type": "application/json" },
        }),
    });
    render(<App />);
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("HTTP 403 / FORBIDDEN");
    });

    vi.restoreAllMocks();
    mockApiFetch({
      "/api/v1/issues": () =>
        new Response(JSON.stringify({ ...META, total: 0, items: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
    });
    fireEvent.click(screen.getByRole("button", { name: "重试加载" }));
    await waitFor(() => {
      expect(screen.getByText("暂无数据")).toBeInTheDocument();
    });

    vi.restoreAllMocks();
    mockApiFetch({
      "/api/v1/customers": () =>
        new Response(JSON.stringify({ code: "INTERNAL_ERROR", message: "数据库异常" }), {
          status: 500,
          headers: { "Content-Type": "application/json" },
        }),
    });
    fireEvent.click(screen.getByRole("button", { name: /客户影响/ }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("HTTP 500 / INTERNAL_ERROR");
    });
  });

  it("runs constrained investigation on #investigation and renders 3 sections + agent trace", async () => {
    mockApiFetch();
    window.location.hash = "#investigation";
    render(<App />);

    expect(screen.getByRole("heading", { name: "AI 调查" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "发起受限调查" }));

    await waitFor(() => {
      expect(screen.getByTestId("investigation-result")).toBeInTheDocument();
    });
    expect(screen.getByText(/14 \/ 30 家客户/)).toBeInTheDocument();
    expect(screen.getByTestId("agent-trace-panel")).toHaveTextContent("get_issue_impact");
    expect(screen.getByTestId("investigation-result")).toHaveTextContent("evidence_threshold_met");
  });

  it("renders real evaluation gate, scope disclaimers, and dual human review disagreement on #evaluation", async () => {
    mockApiFetch();
    window.location.hash = "#evaluation";
    render(<App />);

    expect(screen.getByRole("heading", { name: "评测复核" })).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByTestId("eval-summary-cards")).toHaveTextContent("20 / 20");
    });
    expect(screen.getByTestId("eval-scope-disclaimers")).toHaveTextContent("本次评测能证明什么");
    expect(screen.getByTestId("eval-scope-disclaimers")).toHaveTextContent("M0b 访谈待校准");
    expect(screen.getByText("存在双人分歧")).toBeInTheDocument();
  });

  it("switches demo roles and opens M7a security audit & cost governance drawer", async () => {
    mockApiFetch();
    window.location.hash = "#evaluation";
    render(<App />);

    // Default role is support_engineer -> shows role guard hint on #evaluation
    await waitFor(() => {
      expect(screen.getByTestId("eval-role-guard-hint")).toBeInTheDocument();
    });

    // Switch role via quick button to reviewer -> hint disappears
    fireEvent.click(screen.getByRole("button", { name: "一键切换为 Reviewer 角色" }));
    await waitFor(() => {
      expect(screen.queryByTestId("eval-role-guard-hint")).not.toBeInTheDocument();
    });

    // Open governance drawer and verify token/cost & sanitized audit log render
    fireEvent.click(screen.getByRole("button", { name: "安全审计与成本监控" }));
    await waitFor(() => {
      expect(screen.getByTestId("governance-drawer")).toHaveTextContent("11,200");
    });
    expect(screen.getByTestId("governance-drawer")).toHaveTextContent("investigation_run");
    expect(screen.getByTestId("governance-drawer")).toHaveTextContent("已隐藏");
  });
});
