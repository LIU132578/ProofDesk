export type PageKey =
  | "overview"
  | "investigation"
  | "issues"
  | "customers"
  | "releases"
  | "evaluation";

export interface NavPageMeta {
  key: PageKey;
  hash: `#${PageKey}`;
  label: string;
  milestone: string;
  description: string;
  plannedCapabilities: string[];
}

export const PAGES: NavPageMeta[] = [
  {
    key: "overview",
    hash: "#overview",
    label: "问题概览",
    milestone: "M3 接入真实 API",
    description: "汇聚高优先级故障、去重后的影响指标（客户数、设备数、重连率）与数据新鲜度口径。",
    plannedCapabilities: [
      "GET /api/v1/issues 确定性汇总指标（metric_version=v1.0.0）",
      "显式展示 time_window 与 data_freshness",
      "快速进入问题详情与证据核查",
    ],
  },
  {
    key: "investigation",
    hash: "#investigation",
    label: "AI 调查",
    milestone: "M5 接入受限 Agent",
    description: "基于 4 个白名单工具与最多 5 步循环的受限智能调查工作台，严格区分事实、推断与建议。",
    plannedCapabilities: [
      "POST /api/v1/investigations（TokenHub + Mock/Replay 模式）",
      "展开查看每一步工具调用轨迹、耗时与停止原因",
      "证据不足拒答与越权指令拦截",
    ],
  },
  {
    key: "issues",
    hash: "#issues",
    label: "问题队列",
    milestone: "M3/M4 接入真实 API",
    description: "按严重度、状态、固件版本与硬件型号筛选问题，查看可解析证据链并执行人工行动决策。",
    plannedCapabilities: [
      "多维筛选、搜索与空/错误状态处理",
      "可解析 IssueEvidence 列表与 evidence_coverage 覆盖率",
      "高风险行动人工二次确认与摘要草稿生成",
    ],
  },
  {
    key: "customers",
    hash: "#customers",
    label: "客户影响",
    milestone: "M3 接入真实 API",
    description: "按企业客户分层（Enterprise / Mid-Market / SMB）追踪去重后的受影响设备数与重连成功率。",
    plannedCapabilities: [
      "GET /api/v1/customers 去重口径影响表",
      "区分大客户与中小客户风险优先级",
      "分母为零时显式展示“样本不足”而非 0%",
    ],
  },
  {
    key: "releases",
    hash: "#releases",
    label: "版本追踪",
    milestone: "M3 接入真实 API",
    description: "对比不同固件版本（如 fw-2.4.0 vs fw-2.3.1）的故障率与重连表现，标识灰度小样本警告。",
    plannedCapabilities: [
      "GET /api/v1/releases 固件风险对比视图",
      "明确展示 deployed_device_count 分母与小样本提醒",
      "关联固件变更差异证据（firmware_diff）",
    ],
  },
  {
    key: "evaluation",
    hash: "#evaluation",
    label: "评测复核",
    milestone: "M6 接入 Golden Set",
    description: "运行 20 条 Golden Set 自动检查，记录领域/产品双人复核分歧与发布阻断门禁。",
    plannedCapabilities: [
      "POST /api/v1/evaluations/runs 批量评测与版本回归对比",
      "领域复核 + 产品复核双人意见与分歧裁决留痕",
      "强制展示“本次评测能证明什么”与“不能证明什么”",
    ],
  },
];

export function parseHashToPage(hash: string): PageKey {
  const cleaned = hash.replace(/^#\/?/, "").trim().toLowerCase();
  const matched = PAGES.find((p) => p.key === cleaned);
  return matched ? matched.key : "overview";
}
