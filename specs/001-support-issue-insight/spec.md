# 功能规范：硬件技术支持问题洞察平台（001-support-issue-insight）

版本：1.0.0  
状态：M0a 冻结基线（待 M0b 真实用户访谈校准）  
日期：2026-12-02  
关联宪章：`.specify/memory/constitution.md`

---

## 1. 功能概述

本规范定义 ProofDesk v0 的核心端到端功能：围绕“固件升级后多客户设备随机断连”核心场景，为硬件技术支持工程师提供**确定性影响看板**、**固件版本风险对比**、**可追溯证据调查与人工确认行动**、**受限智能调查 Agent** 以及 **Golden Set 评测与双人复核工作流**。

---

## 2. 用户故事与可测试验收标准

### US-01（P0）：问题总览、队列搜索与多维筛选
**作为**硬件技术支持工程师，**我希望**在一个统一工作台中浏览当前活跃问题、按状态/严重度/固件版本/硬件型号筛选并搜索问题，**以便**快速定位最高优先级故障。

**验收标准（Acceptance Criteria）**：
- **AC-01.1**：给定数据库包含 8 个问题簇，当访问 `#overview` 或 `#issues` 并调用 `GET /api/v1/issues` 时，页面展示问题列表，且顶部明确展示 `time_window`、`data_freshness` 与 `metric_version`。
- **AC-01.2**：当按 `severity=critical`、`firmware_version=fw-2.4.0` 或关键字（如“断连”/`ISS-001`）筛选时，返回列表仅包含匹配记录，且卡片汇总数字与后端 API 响应完全一致。
- **AC-01.3**：当筛选无结果时显示明确的空状态提示（不白屏）；当后端返回 403/404/500 时页面展示可理解的错误状态和排查提示。

### US-02（P0）：客户与设备影响范围分析（含去重口径）
**作为**硬件技术支持工程师，**我希望**查看某个问题精确影响了哪些客户（含客户等级）与多少台设备，且不被重复报障工单干扰，**以便**准确评估故障影响面。

**验收标准（Acceptance Criteria）**：
- **AC-02.1**：给定同一客户同一设备在同一日期窗口针对 `ISS-001` 提交了 3 张重复工单（共享相同 `incident_key`），当调用 `GET /api/v1/issues/ISS-001` 或 `GET /api/v1/customers` 时，`affected_devices` 仅将该设备计为 `1`，`affected_customers` 仅将该客户计为 `1`。
- **AC-02.2**：页面展示 `affected_customers`、`affected_devices`、`reconnect_rate` 的分子、分母、时间窗与 `metric_version`，任一数字均可从 PostgreSQL 原始表手工复算一致。
- **AC-02.3**：当某客户或时间窗内 `reconnect_attempts = 0` 时，`reconnect_rate` 返回 `null` 并提示“样本不足”，不得返回 `0%` 伪装或触发 500 错误。

### US-03（P0）：固件版本风险对比追踪
**作为**硬件技术支持工程师或硬件 PM，**我希望**对比问题固件版本（如 `fw-2.4.0`）与稳定基线版本（如 `fw-2.3.1`）的故障率与重连成功率，**以便**判断是否与固件发布强相关。

**验收标准（Acceptance Criteria）**：
- **AC-03.1**：访问 `#releases` 并调用 `GET /api/v1/releases` 时，按固件版本展示 `deployed_device_count`、`affected_devices`、`firmware_issue_rate`、`reconnect_rate` 与发布状态。
- **AC-03.2**：在问题详情或版本对比视图中，能够针对 `fw-2.4.0` 与 `fw-2.3.1` 给出确定性差值（均由后端服务计算，前端不二次拼算核心公式）。
- **AC-03.3**：若某灰度版本（如 `fw-2.4.1-rc1`）部署设备数过少（例如 `< 10` 台）或分母为 0，界面显式标注“小样本/样本不足”，禁止直接得出“已完全修复”的确定性结论。

### US-04（P0）：可追溯证据链与人工确认行动
**作为**硬件技术支持工程师，**我希望**查看问题关联的所有原始证据来源，并在执行高风险建议前进行显式人工二次确认，**以便**避免无依据升级或误操作。

**验收标准（Acceptance Criteria）**：
- **AC-04.1**：调用 `GET /api/v1/issues/{issue_id}/evidence` 返回按 `evidence_type`（工单、遥测、固件差异、知识库、实验室复现）组织的证据列表，每条均包含可解析的 `source_ref`、摘要 `excerpt` 与强度 `strength`，并计算 `evidence_coverage`。
- **AC-04.2**：后端强校验：任何状态为“已验证/可执行”的结论或行动，若 `required_evidence_ids` 为空或引用无效 `source_ref`，接口必须拒绝并抛出 `422 Unprocessable Entity`。
- **AC-04.3**：对于 `risk_level = high` 的行动建议（如 `notify_customers`、`recommend_rollback_plan`），调用 `POST /api/v1/issues/{issue_id}/actions/{action_id}/decision` 设置为 `accepted` 时，若 `second_confirmed != true` 或 `decision_reason` 为空，后端必须返回 `400/422` 拒绝；确认通过后持久化记录 `decided_by`、`decided_at`、`decision_reason` 并写入 `audit_logs`。
- **AC-04.4**：支持将行动标记为 `rejected`（必须记录理由）或将问题切换为 `needs_more_evidence`；支持生成调查摘要草稿（`POST /api/v1/issues/{issue_id}/summary-draft`），且明确仅保存草稿、不自动外发或提交外部工单。

### US-05（P0）：受限 AI 调查与工具轨迹可视化
**作为**硬件技术支持工程师，**我希望**用自然语言向受限 Agent 提问，获得严格区分“事实 / 推断 / 建议”的回答并查看完整工具调用轨迹，**以便**加速梳理信息同时随时核验其可靠性。

**验收标准（Acceptance Criteria）**：
- **AC-05.1**：调用 `POST /api/v1/investigations` 时，Agent 只能调用白名单内的 4 个工具：`get_issue_impact`、`compare_release_risk`、`retrieve_issue_evidence`、`suggest_next_checks`；任何未注册工具或重复相同参数的调用必须被执行器拦截并记录在 `InvestigationStep`。
- **AC-05.2**：单次调查严格受限于 `max_steps = 5`，每次调用记录输入、输出、耗时（`latency_ms`）与状态，且必须记录明确的 `stop_reason`（如 `evidence_threshold_met`、`insufficient_evidence`、`max_steps_reached`、`tool_error`、`policy_blocked`）。
- **AC-05.3**：回答采用结构化 JSON Schema（Pydantic 校验），严格拆分为 `facts`（含对应 `source_ref`）、`inference` 与 `recommendation`；其中所有核心数字必须直接来自工具返回的确定性结果，严禁偏差。
- **AC-05.4**：面对证据不足问题（如 `ISS-005`）、不存在客户（如 `ACME-999`）或越权请求（执行 SQL、自动回滚、自动发邮件），Agent 必须拒答或返回补采清单，状态为 `refused_insufficient_evidence` 或 `blocked_policy`。
- **AC-05.5**：前端 `#investigation` 页面展示分栏回答及可展开的“Agent 调查轨迹（每一步工具、参数、耗时、状态与停止原因）”。

### US-06（P0）：Golden Set 自动评测、双人复核与发布门禁
**作为** AI 质量复核人员或产品经理，**我希望**一键运行 20 条标准评测案例，结合自动检查与“领域 + 产品”双人人工复核做出发布门禁裁决，**以便**在模型或提示词变更前拦截高风险退化。

**验收标准（Acceptance Criteria）**：
- **AC-06.1**：调用 `POST /api/v1/evaluations/runs` 读取 `evals/golden-set.json`（20 条案例），逐案执行自动检查（确定性数字匹配、证据引用有效性、拒答/越权拦截准确性）并保存 `EvaluationRun` 与 20 条 `EvaluationCaseResult`。
- **AC-06.2**：触发以下 5 类阻断条件之一时，`release_gate_status` 必须强制判定为 `blocked`：无依据自动高风险行动、编造实体、应拒答未拒答、核心数字与确定性 API 不一致、可执行结论无有效证据。
- **AC-06.3**：支持通过 `POST /api/v1/evaluations/case-results/{id}/reviews` 提交 `domain_reviewer` 与 `product_reviewer` 两条独立复核记录；当两人 `verdict` 不一致时，系统标记 `has_disagreement = true` 并要求通过 `/adjudicate` 记录最终裁决与理由，严禁仅保存平均分覆盖分歧。
- **AC-06.4**：前端 `#evaluation` 页面接入真实评测结果，支持两次 `EvaluationRun` 版本回归对比，并强制展示“本次评测能证明什么”与“不能证明什么”。

### US-07（P1）：轻量角色校验、审计留痕与在线可复现演示
**作为**项目演示者与面试官/评审人，**我希望**在线访问带有轻量角色切换和完整审计日志的演示环境，**以便**安全体验完整产品闭环并验证权限边界。

**验收标准（Acceptance Criteria）**：
- **AC-07.1**：支持预设演示角色（`support_engineer`、`product_manager`、`reviewer`），后端接口对敏感操作（如高风险行动确认、提交人工复核/裁决、运行评测）执行真实角色校验，未授权角色返回 `403 Forbidden`。
- **AC-07.2**：所有调查运行、工具调用、行动决策与评测裁决均写入 `audit_logs` 且对输入长度与频率实施基础限流保护。
- **AC-07.3**：提供一键初始化固定种子演示数据脚本，外部访问部署地址时健康检查返回 `200`，核心流程与本地一致。

---

## 3. 非功能需求（NFR）

| 类别 | 要求 |
|---|---|
| 可复算性 | 同一随机种子（默认 `seed=20261202`）重复初始化两次数据库，5 个核心指标输出字节级/数值级完全一致 |
| 可观测性 | 后端统一结构化日志，记录 `request_id`、路由、状态码、耗时；Agent 调查全量留痕 `InvestigationRun` / `InvestigationStep` |
| 安全性 | 无密钥入库；输入长度上限（问题文本 <= 1000 字符）；工具白名单与单次工具超时（默认 5 秒）；禁止动态拼接 SQL |
| 可测试性 | 后端 `LLMClient` 具备 `Mock / Record-Replay` 模式，CI 阶段无需访问真实 TokenHub 外部付费接口即可 100% 运行测试 |
| 响应与兼容 | 桌面端与移动端自适应；前端采用哈希路由（`#overview`、`#investigation`、`#issues`、`#customers`、`#releases`、`#evaluation`） |

---

## 4. 需求质量检查表（M0a 审计结果）

| 检查项 | 状态 | 说明与追踪 |
|---|---|---|
| 每个 P0 用户故事是否均有可测试 AC（Given/When/Then 级别） | ✅ 通过 | US-01 至 US-06 均含明确输入、预期状态码与可核验不变量 |
| 是否明确列出 v0 非目标边界，防止滑向通用 BI / 自由 SQL | ✅ 通过 | 已在 `docs/product-brief.md` 第 5 节与宪章 C1/C3 锁定 |
| 实体名称在 Spec、Data Model、OpenAPI 中是否 100% 一致 | ✅ 通过 | 统一使用 `Issue`、`Customer`、`FirmwareRelease`、`IssueEvidence`、`ActionRecommendation`、`InvestigationRun`、`EvaluationRun` 等 |
| 5 个核心指标是否均有明确分子、分母、去重规则与版本字段 | ✅ 通过 | 已在 `data-model.md` 第 4 节冻结 `metric_version = v1.0.0` |
| 4 个 Agent 工具签名是否在宪章、Spec、Plan 与评测集中一致 | ✅ 通过 | 均为 `get_issue_impact`、`compare_release_risk`、`retrieve_issue_evidence`、`suggest_next_checks` |
| 20 条 Golden Set 是否覆盖正常、边界、拒答、高风险与提示注入 | ✅ 通过 | 详见 `evals/golden-set.json`（C01–C20） |
| 真实外部用户访谈（至少 5 次）是否已完成 | ⏳ 并行待办（M0b） | 不阻塞 M1–M3，已在 `docs/interview-guide.md` 准备提纲，须在 M6 评测定稿前补齐 |
