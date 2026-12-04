import type {
  CustomerListResponse,
  IssueDetailResponse,
  IssueListResponse,
  ReleaseListResponse,
} from "../types/api";

const DEMO_META = {
  time_window: { start_date: "2026-09-08", end_date: "2026-12-01" },
  data_freshness: "2026-12-01T12:00:00Z",
  metric_version: "v1.0.0-demo-mock",
};

export const DEMO_ISSUES_RESPONSE: IssueListResponse = {
  ...DEMO_META,
  total: 2,
  items: [
    {
      id: "ISS-001",
      title: "[演示 Mock] fw-2.4.0 固件升级后随机断连",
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
        metric_version: "v1.0.0-demo-mock",
      },
      first_seen_at: "2026-10-30T08:30:00Z",
      last_seen_at: "2026-12-01T10:45:00Z",
    },
    {
      id: "ISS-005",
      title: "[演示 Mock] 华南区网关夜间 NTP 漂移（证据不足样本）",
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
        metric_version: "v1.0.0-demo-mock",
      },
      first_seen_at: "2026-11-10T03:20:00Z",
      last_seen_at: "2026-11-27T04:10:00Z",
    },
  ],
};

export const DEMO_ISSUE_DETAIL_RESPONSE: IssueDetailResponse = {
  ...DEMO_META,
  issue: DEMO_ISSUES_RESPONSE.items[0],
  summary: "[演示 Mock] 仅在显式开启 Mock 演示开关时使用，默认关闭且数据全部来自后端 PostgreSQL。",
  evidences: [
    {
      id: "EVD-DEMO-1",
      issue_id: "ISS-001",
      evidence_type: "ticket",
      source_ref: "ticket:TKT-DEMO-0001",
      title: "[演示 Mock] 示例工单证据",
      excerpt: "演示模式样本摘录。",
      strength: "strong",
      verified_at: "2026-11-05T10:00:00Z",
      metadata_json: {
        resolved_source: { prefix: "ticket", target: "TKT-DEMO-0001", resolvable: true },
      },
    },
  ],
  actions: [
    {
      id: "ACT-DEMO-1",
      issue_id: "ISS-001",
      action_type: "notify_customers",
      title: "[演示 Mock] 高风险客户提醒草稿",
      description: "高风险行动需二次确认。",
      risk_level: "high",
      status: "proposed",
      required_evidence_ids: ["EVD-DEMO-1"],
      draft_summary: null,
      decided_by: null,
      decided_at: null,
      decision_reason: null,
      second_confirmed: false,
    },
  ],
};

export const DEMO_CUSTOMERS_RESPONSE: CustomerListResponse = {
  ...DEMO_META,
  total: 1,
  items: [
    {
      id: "cust-001",
      customer_code: "CUST-001",
      name: "[演示 Mock] 华联智造科技有限公司",
      tier: "enterprise",
      region: "华东",
      active_device_count: 15,
      affected_devices: 4,
      deduplicated_ticket_count: 5,
      reconnect_rate: 0.812,
    },
  ],
};

export const DEMO_RELEASES_RESPONSE: ReleaseListResponse = {
  ...DEMO_META,
  total: 2,
  items: [
    {
      id: "rel-fw-2.4.0",
      version: "fw-2.4.0",
      hardware_model_code: "GW-400",
      release_date: "2026-10-28",
      status: "degraded",
      changelog_summary: "[演示 Mock] 引入新 MQTT KeepAlive 心跳逻辑。",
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
      changelog_summary: "[演示 Mock] 小样本灰度候选版本。",
      deployed_device_count: 6,
      affected_devices: 0,
      firmware_issue_rate: 0,
      reconnect_rate: 1.0,
      low_sample_warning: true,
    },
  ],
};
