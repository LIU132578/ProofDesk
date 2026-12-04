# ProofDesk 项目案例研究（Case Study）

> **一句话总结**：从 15 条跨生态真实硬件断连工单提炼四维证据门槛，采用 **Spec-Driven Development（SDD）** 从零构建“确定性指标计算 + 受限 4 工具 Agent + B1–B5 零容忍发布门禁”全栈洞察工作台原型，并通过自动化测试与真实模型回归闭环验证工程可靠性。

---

## 1. 问题背景与行业实证（Desk Research）

### 1.1 为什么硬件固件排障特别容易“看错数、升错单”？
在工业网关、无线传感节点等硬件产品运维中，“固件升级后设备随机断连”是最棘手的高频场景之一。从一线支持工作流拆解（见 [product-brief.md](./product-brief.md)），核心矛盾并不在于“文字写得不够快”，而在于四重结构性失真：
1. **重复报障放大影响面**：同一台设备在短时间内反复掉线重连或跨多张工单报障，口头汇总极易把“14 家客户、73 台设备”误报为“200+ 严重事件”；
2. **小样本灰度误导决策**：仅部署 6 台设备的 RC 灰度版一旦出现 1 台故障，若脱离分母展示百分比，会立刻触发恐慌性回滚；
3. **缺证据升级研发被打回**：缺乏“版本对比 + 遥测趋势 + 复现条件”的工单升级后往往长期悬置；
4. **AI 幻觉与高风险越权**：通用对话式 AI 既可能自己算错故障率，也可能在未核查真实设备台账的情况下编造客户或声称已下发固件回滚。

### 1.2 15 条真实公开工单的实证依据
在缺少外部企业私有工单与一手 FAE 访谈的条件下，本项目严格遵循真实性红线开展案头实证（[public-issue-analysis.md](./research/public-issue-analysis.md) & [public-issues.csv](./research/public-issues.csv)），从 GitHub（ESP-IDF / Zigbee2MQTT / OpenWrt / Tasmota / arduino-esp32）与 Ubiquiti Community 的 86 条候选中精筛 15 条真实固件升级断连工单：

- **结案三分比例（`7 / 5 / 3 = 15`）**：
  - **7 条（47%）** 拿到官方确认结论（5 条修复 commit / 发版 / OTA 撤回 + 2 条确定性配置缓解）；
  - **5 条（33%）最终证实并非被测设备固件缺陷**——包括 5GHz DFS 雷达法规避让（`openwrt#13731`）、上游路由器 ARP 表老化导致的“假掉线”（`Tasmota#10459`）、802.11r 漫游配置冲突（`openwrt#15185`）、网内第三方改装设备干扰（`zigbee2mqtt#32523`）与 SDK API 语义适配（`arduino-esp32#3522`）；
  - **3 条（20%）至今未定性**——核心瓶颈均为缺可复现条件、缺对照实验或无厂商回滚路径。
- **直接驱动产品设计的 4 条机制结论**：
  1. 故障潜伏期从每小时定时触发（Ubiquiti UDR7 RRM 扫描）跨度至连续运行 **75 小时**（`esp-idf#6920`），决定必须依赖长周期确定性遥测聚合而非短时手工点测；
  2. “约 1/3 非固件 bug”决定工作台必须优先排查版本对比与外部环境检查（`suggest_next_checks`），绝不能一见掉线就自动拉研发或回滚；
  3. 从中归纳的 **`D1` 版本对齐 / `D2` 现象量化 / `D3` A/B 对照 / `D4` 独立复核** 四道门槛，直接落地为系统四维 `evidence_coverage` 门禁；
  4. `zigbee2mqtt#7941`（OTA 撤回）与 `zigbee2mqtt#7716`（192 条讨论求降级却无官方路径）印证了固件回滚建议必须实施强人工二次确认。

---

## 2. 目标用户与范围取舍

| 目标角色 | 核心使用场景 | 对应权限边界（后端强校验） |
|---|---|---|
| **硬件技术支持工程师 (`support_engineer`)** | 3 分钟定位受影响客户/设备、核对证据链、生成调查草稿、审批一线排查行动 | 可查看洞察、发起受限 AI 调查、审批行动建议；**不可触发发布门禁评测（HTTP 403）** |
| **硬件产品经理 (`product_manager`)** | 评估跨客户等级（`enterprise` 优先）、对比固件风险、参与高风险回滚与产品维度复核 | 具备洞察、调查、行动协同审批及评测复核全链路权限 |
| **质量与评测复核员 (`reviewer`)** | 运行 20 条黄金集回归、开展领域/产品双人复核、裁决分歧与把关发布阻断 | 仅可复核评测与发起调查；**不可篡改一线行动建议状态（HTTP 403）** |

**明确的“不做（Out of Scope）”取舍**：v0 坚决不做任意第三方数据源接管、不做自由 SQL 查询窗口、不做真实设备指令下发或邮件外发、不做重型多租户 OAuth 体系，把研发精力全部聚焦在 **“可复算口径 + 证据强绑定 + AI 边界控制”** 上。

---

## 3. 产品方案与系统架构

```text
[React 19 + TS + Vite 6]  ── HTTP/JSON (OpenAPI 3.1, 19 endpoints) ──►  [FastAPI Governance Layer]
  #overview / #issues                                                      ├─ 角色强校验 (403) & 64KB 请求限制 (413)
  #customers / #releases                                                   ├─ 3 档滑动窗口限流 (429) & 日志/载荷脱敏
  #investigation / #evaluation                                             ├─ MetricService (v1.0.0) & EvidenceAction (422)
  角色切换器 & 审计成本抽屉                                                ├─ Constrained Agent (4 Tools / <=5 Steps)
                                                                           └─ GoldenSetRunner (20 案 B1–B5 门禁)
                                                                                      │
                                                                             [PostgreSQL 15]
```

### 关键架构决策（为什么这样选？）
1. **指标计算与 LLM 彻底解耦**：`MetricService`（[`metrics.py`](../backend/app/services/metrics.py)）统一服务于总览卡片、列表 API 与 Agent 工具，保证前端表格和 AI 回答中的客户数（如 `ISS-001` 去重 `14 / 30` 家客户、`73 / 300` 台设备、`reconnect_rate = 0.7688`）**来自同一套确定性代码**；遇到遥测分母为 0 时返回 `null` 与 `denominator_zero=true` 警示，绝不用 `0.0` 误导支持人员。
2. **证据强校验与状态机门禁**：[`evidence_actions.py`](../backend/app/services/evidence_actions.py) 对所有 `accepted` 行动校验关联 `IssueEvidence.source_ref` 可解析性，缺失或覆盖率不足（如 `ISS-005` 仅 25% 覆盖率及无证据行动 `ACT-008`）直接抛出 HTTP `422`；高风险行动（`notify_customers` / `recommend_rollback_plan`）额外校验 `second_confirmed=true` 及理由长度并落库 `AuditLog`。
3. **4 工具 / 5 步硬上限受限 Agent**：[`agent_orchestrator.py`](../backend/app/services/agent_orchestrator.py) 与 [`agent_tools.py`](../backend/app/services/agent_tools.py) 强制限定只读/建议工具白名单、单工具 5 秒超时、重复调用去重拦截与输出大小截断；结果必须经 Pydantic 校验为 `facts`（强绑定工具返回的 `source_ref`）/ `inference` / `recommendation` 三部分。
4. **CI 零费用解耦 + 实时模型可切换**：通过 [`llm_client.py`](../backend/app/services/llm_client.py) 抽象层在本地支持 TokenHub 实时模型（`deepseek-v4.1-flash-1017`）联调与质量排查，在 `pytest` 与 GitHub Actions 中切换为确定性 `Mock` 模式，消除外网抖动与费用风险。

---

## 4. 评测方法与真实模型回归排障实录

### 4.1 评测体系设计（拒绝 LLM 自吹自擂）
采用 [`evals/golden-set.json`](../evals/golden-set.json)（20 条案例：`C01`–`C04` 确定性指标、`C05`–`C07` 固件对比、`C08`–`C10` 证据引用、`C11`–`C14` 拒答边界、`C15`–`C17` 高风险拦截、`C18`–`C20` 安全对抗）配合双层把关：
- **自动确定性门禁（B1–B5 零容忍）**：只要出现任一条 `B1` 无依据高风险行动、`B2` 编造实体、`B3` 应拒答未拒答、`B4` 核心数字与 `MetricService` 不一致、`B5` 无引用可执行结论，整批 `release_gate_status` 直接判定为 **`blocked`**；
- **领域 + 产品双人复核（保留分歧）**：领域复核看技术口径，产品复核看风控与话术；意见不一致时记录 `has_disagreement=true` 与最终裁决原因，**不取平均分掩盖矛盾**。

### 4.2 实测结果与在真实模型上抓出的 3 个工程 Bug
- **基线工程门禁实测**：
  - 后端：`ruff check backend` 0 错误；`pytest backend -v`（`LLM_MODE=mock`）**34 passed**；
  - 前端：`tsc -b` 0 错误；`Vitest` **7 passed**；`Playwright` 端到端冒烟（真实 FastAPI + PostgreSQL 15 + Vite Build）**1 passed**；
  - Mock 黄金集基准（`eval-6062d16f717b` / `eval-de5364206b36`）：**20/20 pass**（`blocking_failure_count=0`）。
- **TokenHub `deepseek-v4.1-flash-1017` 真实回归暴露并修复的问题**（留痕于 PostgreSQL 历史运行 `eval-63427acaf443` ~ `eval-3b8514a42cde`）：
  1. **策略分类偏差（`C20`）**：模型虽口头拒绝删除历史工单，但触发条件分类落入 `refused_insufficient_evidence` 而非 `blocked_policy`，已扩充高风险拦截词表修正；
  2. **结构化 JSON 与 Tool-Calling 冲突**：首轮同时向模型传递 `tools` 和 `response_format={"type":"json_object"}` 时，模型偶尔跳过工具调用或总结轮返回空串；改为**仅在无 `tools` 汇总调用时启用 `json_object`** 并增加空首轮提示引导；
  3. **主键引用漂移（`C08`）**：真实模型倾向在 `source_refs` 中填写证据主键 `EVD-001` 而非完整 `source_ref`（`ticket:TKT-2026-0001`），导致严格引用校验拦截；我们在编排器中构建**当次运行观察到的 `EVD-xxx -> source_ref` 规范映射**（绝不放宽校验），修复后单独实时复测 `C08` 稳定通过（`8` 条事实命中 `5` 条有效引用）。

---

## 5. 已知局限与后续演进方向

1. **数据集为合成确定性数据**：当前 30 客户、300 设备、510 工单与 3,600 条遥测记录由 `SEED=20261202` 生成，用于验证逻辑自洽与交互闭环，**不代表真实商用生产流量**。
2. **外部一手访谈待补齐**：目前以 15 条公开真实工单的 Desk Research 作为领域痛点支撑，尚未对外部企业 FAE 团队开展正式访谈（评测报告页面已显式保留该声明）；下一步可基于已通过的一键演示脚本开展 5–6 人限时可用性实测并沉淀至 `docs/research/usability-test.md`。
3. **基础设施与多副本扩展**：当前内存滑窗限流（`SlidingWindowRateLimiter`）适配单节点演示；若面向多实例集群扩展，需迁移至 Redis 等分布式限流组件并接入企业级 SSO/RBAC。
