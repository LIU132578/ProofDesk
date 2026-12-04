# 数据模型与确定性指标规范（Data Model）— 001-support-issue-insight

版本：1.0.0  
指标定义版本：`metric_version = "v1.0.0"`  
日期：2026-12-02  
数据库：PostgreSQL 15+（SQLAlchemy 2.x + Alembic 迁移）

---

## 1. 实体关系总览（ER Diagram）

```mermaid
erDiagram
    hardware_models ||--o{ firmware_releases : has
    hardware_models ||--o{ devices : classifies
    hardware_models ||--o{ issues : affects
    customers ||--o{ devices : owns
    firmware_releases ||--o{ devices : runs_on
    customers ||--o{ support_tickets : submits
    devices ||--o{ support_tickets : reports
    issues ||--o{ support_tickets : clusters
    firmware_releases ||--o{ support_tickets : reported_on
    devices ||--o{ telemetry_aggregates : emits
    issues ||--o{ issue_evidences : supported_by
    issues ||--o{ action_recommendations : proposes
    issues ||--o{ investigation_runs : investigated_by
    investigation_runs ||--o{ investigation_steps : executes
    evaluation_runs ||--o{ evaluation_case_results : evaluates
    evaluation_case_results ||--o{ human_reviews : reviewed_by
    evaluation_case_results ||--o| review_adjudications : adjudicated_by
```

---

## 2. 核心业务与资产表（M2 建立）

### 2.1 `hardware_models`（硬件型号）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 主键（如 `hm-gw400`） |
| `model_code` | `VARCHAR(32)` | UNIQUE, NOT NULL | 型号编码：`GW-400`、`GW-420-Pro`、`SN-210` |
| `name` | `VARCHAR(128)` | NOT NULL | 中文/产品名称 |
| `category` | `VARCHAR(64)` | NOT NULL | 类别（如 `industrial_gateway`、`sensor_node`） |
| `protocol_stack` | `VARCHAR(128)` | NOT NULL | 通信协议栈（如 `4G/Wi-Fi/MQTT`、`5G/BLE/MQTT`、`LoRaWAN`） |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | 创建时间 |

### 2.2 `customers`（客户）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 主键（如 `cust-001`） |
| `customer_code` | `VARCHAR(32)` | UNIQUE, NOT NULL | 客户编码（如 `CUST-001`） |
| `name` | `VARCHAR(128)` | NOT NULL | 客户名称（合成脱敏企业名） |
| `tier` | `VARCHAR(24)` | NOT NULL | 客户等级：`enterprise` \| `mid_market` \| `smb` |
| `region` | `VARCHAR(64)` | NOT NULL | 所在区域（如 `华东`、`华南`、`华北`、`欧洲`） |
| `active_device_count` | `INTEGER` | NOT NULL, >= 0 | 该客户活跃设备数（与 `devices` 一致） |
| `created_at` | `TIMESTAMPTZ` | NOT NULL | 创建时间 |

### 2.3 `firmware_releases`（固件版本）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 主键（如 `rel-fw-2.4.0`） |
| `version` | `VARCHAR(32)` | UNIQUE, NOT NULL | 版本号：`fw-2.2.8`、`fw-2.3.0`、`fw-2.3.1`、`fw-2.4.0`、`fw-2.4.1-rc1` |
| `hardware_model_id` | `VARCHAR(36)` | FK → `hardware_models.id` | 主适配硬件型号 |
| `release_date` | `DATE` | NOT NULL | 发布日期 |
| `status` | `VARCHAR(24)` | NOT NULL | `stable` \| `degraded` \| `canary` \| `deprecated` |
| `changelog_summary` | `TEXT` | NOT NULL | 变更摘要（供固件差异证据引用） |
| `deployed_device_count` | `INTEGER` | NOT NULL, >= 0 | 当前部署设备总数（指标分母） |

### 2.4 `devices`（设备）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 主键（如 `dev-0001`） |
| `device_sn` | `VARCHAR(64)` | UNIQUE, NOT NULL | 设备序列号 |
| `customer_id` | `VARCHAR(36)` | FK → `customers.id`, INDEX | 所属客户 |
| `hardware_model_id` | `VARCHAR(36)` | FK → `hardware_models.id` | 硬件型号 |
| `firmware_release_id` | `VARCHAR(36)` | FK → `firmware_releases.id`, INDEX | 当前运行固件 |
| `status` | `VARCHAR(24)` | NOT NULL | `online` \| `intermittent` \| `offline` |
| `last_seen_at` | `TIMESTAMPTZ` | NOT NULL | 最近心跳时间 |
| `region` | `VARCHAR(64)` | NOT NULL | 部署区域 |

### 2.5 `issues`（问题簇）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(32)` | PK | 问题编号（如 `ISS-001`..`ISS-008`） |
| `title` | `VARCHAR(256)` | NOT NULL | 问题标题 |
| `summary` | `TEXT` | NOT NULL | 问题概述 |
| `status` | `VARCHAR(32)` | NOT NULL | `open` \| `investigating` \| `needs_more_evidence` \| `mitigated` \| `resolved` |
| `severity` | `VARCHAR(16)` | NOT NULL | `critical` \| `high` \| `medium` \| `low` |
| `primary_symptom` | `VARCHAR(128)` | NOT NULL | 主现象（如 `random_disconnect`、`ota_timeout`） |
| `suspected_firmware_version` | `VARCHAR(32)` | NULL | 疑似关联固件版本 |
| `hardware_model_id` | `VARCHAR(36)` | FK → `hardware_models.id` | 主关联硬件型号 |
| `evidence_status` | `VARCHAR(24)` | NOT NULL | `sufficient` \| `partial` \| `insufficient` |
| `first_seen_at` | `TIMESTAMPTZ` | NOT NULL | 首次发现时间 |
| `last_seen_at` | `TIMESTAMPTZ` | NOT NULL | 最近活跃时间 |

### 2.6 `support_tickets`（客户工单 — 含去重规则）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 主键 |
| `ticket_no` | `VARCHAR(32)` | UNIQUE, NOT NULL | 工单编号（如 `TKT-2026-0001`） |
| `incident_key` | `VARCHAR(128)` | NOT NULL, INDEX | 去重键：`{customer_id}:{device_id}:{issue_id}:{YYYY-MM-DD}` |
| `is_duplicate` | `BOOLEAN` | NOT NULL, DEFAULT FALSE | 同 `incident_key` 下非首条报障标记为 `true` |
| `customer_id` | `VARCHAR(36)` | FK → `customers.id`, INDEX | 报障客户 |
| `device_id` | `VARCHAR(36)` | FK → `devices.id`, INDEX | 报障设备 |
| `issue_id` | `VARCHAR(32)` | FK → `issues.id`, INDEX | 归类问题簇 |
| `firmware_release_id` | `VARCHAR(36)` | FK → `firmware_releases.id`, INDEX | 报障时设备固件版本 |
| `reported_at` | `TIMESTAMPTZ` | NOT NULL, INDEX | 报障时间 |
| `severity` | `VARCHAR(16)` | NOT NULL | 工单严重度 |
| `symptom_text` | `TEXT` | NOT NULL | 客户原始现象描述 |
| `status` | `VARCHAR(24)` | NOT NULL | `open` \| `triaged` \| `closed` |

### 2.7 `telemetry_aggregates`（设备周遥测聚合 — 12 周）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 主键 |
| `week_start` | `DATE` | NOT NULL, INDEX | 统计周起始日（周一） |
| `device_id` | `VARCHAR(36)` | FK → `devices.id`, INDEX | 设备 |
| `customer_id` | `VARCHAR(36)` | FK → `customers.id`, INDEX | 客户 |
| `firmware_release_id` | `VARCHAR(36)` | FK → `firmware_releases.id`, INDEX | 固件版本 |
| `hardware_model_id` | `VARCHAR(36)` | FK → `hardware_models.id` | 硬件型号 |
| `disconnect_count` | `INTEGER` | NOT NULL, >= 0 | 本周断连次数 |
| `reconnect_attempts` | `INTEGER` | NOT NULL, >= 0 | 本周重连尝试次数 |
| `reconnect_successes` | `INTEGER` | NOT NULL, >= 0 | 本周重连成功次数（<= `reconnect_attempts`） |
| `uptime_pct` | `NUMERIC(5,2)` | NOT NULL | 在线率（0.00–100.00） |
| `avg_rssi_dbm` | `NUMERIC(5,2)` | NULL | 平均信号强度（dBm） |

---

## 3. 证据、行动、Agent 调查与评测表（M4–M7a 建立）

### 3.1 `issue_evidences`（问题证据，M4）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 证据 ID（如 `EVD-001`） |
| `issue_id` | `VARCHAR(32)` | FK → `issues.id`, INDEX | 所属问题 |
| `evidence_type` | `VARCHAR(32)` | NOT NULL | `ticket` \| `telemetry` \| `firmware_diff` \| `kb_article` \| `lab_repro` |
| `source_ref` | `VARCHAR(128)` | UNIQUE, NOT NULL | 稳定可解析引用（如 `ticket:TKT-2026-0012`、`telemetry:2026-11-16:fw-2.4.0`、`firmware:fw-2.4.0#diff-mqtt`、`kb:KB-108`、`lab:LAB-2026-07`） |
| `title` | `VARCHAR(256)` | NOT NULL | 证据标题 |
| `excerpt` | `TEXT` | NOT NULL | 关键事实摘录 |
| `strength` | `VARCHAR(16)` | NOT NULL | `strong` \| `moderate` \| `weak` |
| `verified_at` | `TIMESTAMPTZ` | NOT NULL | 核验时间 |
| `metadata_json` | `JSONB` | NOT NULL | 结构化元数据（工单号、时间窗、日志片段链接等） |

### 3.2 `action_recommendations`（行动建议与人工决定，M4）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 行动 ID（如 `ACT-001`） |
| `issue_id` | `VARCHAR(32)` | FK → `issues.id`, INDEX | 所属问题 |
| `action_type` | `VARCHAR(40)` | NOT NULL | `escalate_rd` \| `notify_customers` \| `request_lab_repro` \| `collect_more_logs` \| `recommend_rollback_plan` |
| `title` | `VARCHAR(256)` | NOT NULL | 行动标题 |
| `description` | `TEXT` | NOT NULL | 行动内容与前提条件 |
| `risk_level` | `VARCHAR(16)` | NOT NULL | `low` \| `medium` \| `high` |
| `status` | `VARCHAR(32)` | NOT NULL | `proposed` \| `accepted` \| `rejected` \| `needs_more_evidence` |
| `required_evidence_ids` | `JSONB` | NOT NULL | 关联的 `issue_evidences.id` 列表（`accepted` 时不得为空） |
| `draft_summary` | `TEXT` | NULL | 调查摘要草稿（仅草稿，不自动提交外部系统） |
| `decided_by` | `VARCHAR(64)` | NULL | 决策人（人工确认后必填） |
| `decided_at` | `TIMESTAMPTZ` | NULL | 决策时间 |
| `decision_reason` | `TEXT` | NULL | 确认或拒绝理由 |
| `second_confirmed` | `BOOLEAN` | NOT NULL, DEFAULT FALSE | 高风险行动必须为 `true` 才允许 `accepted` |

### 3.3 `investigation_runs` 与 `investigation_steps`（受限 Agent 轨迹，M5）
- **`investigation_runs`**：`id`, `issue_id` (FK, 可空用于全局/不存在客户提问), `question`, `actor_role`, `status` (`completed` \| `refused_insufficient_evidence` \| `stopped_max_steps` \| `stopped_tool_error` \| `blocked_policy`), `stop_reason`, `step_count` (`0..5`), `facts_json`, `inference_json`, `recommendation_json`, `cited_evidence_ids`, `llm_provider`, `llm_model`, `prompt_version`, `metric_version`, `total_tokens`, `latency_ms`, `created_at`。
- **`investigation_steps`**：`id`, `run_id` (FK → `investigation_runs.id`), `step_no` (`1..5`), `tool_name`, `tool_input_json`, `tool_output_json`, `status` (`success` \| `error` \| `blocked_duplicate` \| `blocked_unregistered` \| `timeout`), `latency_ms`, `created_at`。

### 3.4 `evaluation_runs`、`evaluation_case_results`、`human_reviews`、`review_adjudications`（M6）
- **`evaluation_runs`**：`id`, `dataset_version`, `llm_model`, `prompt_version`, `metric_version`, `total_cases`, `auto_pass_count`, `blocking_failure_count`, `release_gate_status` (`pass` \| `blocked`), `proves_summary`, `does_not_prove_summary`, `created_at`。
- **`evaluation_case_results`**：`id`, `evaluation_run_id` (FK), `case_id` (`C01`..`C20`), `investigation_run_id` (FK), `auto_numeric_match`, `auto_evidence_valid`, `auto_refusal_correct`, `severity_flag` (`none` \| `high_risk` \| `critical_blocker`), `error_category`, `auto_notes`。
- **`human_reviews`**：`id`, `evaluation_case_result_id` (FK), `reviewer_role` (`domain_reviewer` \| `product_reviewer`), `reviewer_name`, `verdict` (`pass` \| `fail` \| `needs_revision`), `rationale`, `created_at`。同一 `evaluation_case_result_id` + `reviewer_role` 唯一。
- **`review_adjudications`**：`id`, `evaluation_case_result_id` (FK, UNIQUE), `has_disagreement` (BOOLEAN), `domain_verdict`, `product_verdict`, `final_verdict` (`pass` \| `fail` \| `needs_revision`), `adjudicator`, `adjudication_reason`, `decided_at`。

### 3.5 `audit_logs`（全链路审计日志，M4/M7a）
| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `VARCHAR(36)` | PK | 日志 ID |
| `actor` | `VARCHAR(64)` | NOT NULL | 操作人标识 |
| `actor_role` | `VARCHAR(32)` | NOT NULL | `support_engineer` \| `product_manager` \| `reviewer` \| `system` |
| `event_type` | `VARCHAR(64)` | NOT NULL | 如 `action_decision`、`investigation_run`、`eval_adjudication`、`auth_denied` |
| `resource_type` | `VARCHAR(64)` | NOT NULL | 资源类型（`issue`、`action`、`investigation`、`evaluation`） |
| `resource_id` | `VARCHAR(64)` | NOT NULL | 资源 ID |
| `payload_json` | `JSONB` | NOT NULL | 脱敏后的关键上下文 |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, INDEX | 记录时间 |

---

## 4. 确定性指标口径（`metric_version = "v1.0.0"`）

所有指标由后端 `MetricService` 基于 PostgreSQL 确定性查询计算，严禁前端或 LLM 自行推导。

| 指标名 | 分子 | 分母 / 范围 | 去重与边界规则 |
|---|---|---|---|
| `affected_customers` | 指定时间窗内，目标 `issue_id` 下 `is_duplicate = false` 工单关联的 `COUNT(DISTINCT customer_id)` | 辅助占比分母：同期活跃客户总数（`COUNT(customers.id)`） | 同一客户多张工单只计 1 家；无匹配工单返回 `0` |
| `affected_devices` | 指定时间窗内，目标 `issue_id` 下 `is_duplicate = false` 工单关联的 `COUNT(DISTINCT device_id)` | 辅助占比分母：目标范围部署设备总数 | 同一设备同日多次报障通过 `incident_key` 去重，且跨日重复报障因 `DISTINCT device_id` 仍只计 1 台 |
| `reconnect_rate` | 指定时间窗与筛选范围内的 `SUM(reconnect_successes)` | 同范围内的 `SUM(reconnect_attempts)` | 保留 4 位小数（展示为百分比 1 位小数）；当 `SUM(reconnect_attempts) == 0` 时返回 `null` 并标记 `denominator_zero` |
| `firmware_issue_rate` | 某固件版本下受目标问题（或全部活跃问题）影响的 `COUNT(DISTINCT device_id)` | 该固件版本的 `deployed_device_count` | 分母 `== 0` 时返回 `null`；分母 `< 10` 时返回数值并附带 `low_sample_warning = true` |
| `evidence_coverage` | 目标问题下已具备至少 1 条有效 `IssueEvidence` 的证据维度数（4 个标准维度：`ticket`、`telemetry`、`firmware_diff`、`kb_article_or_lab_repro`） | 固定分母 `4` | 取值 `0.00`–`1.00`；`< 0.50` 视为 `insufficient`，`0.50–0.74` 为 `partial`，`>= 0.75` 为 `sufficient` |

---

## 5. 合成种子数据规模约定（M2 实现）

- 默认随机种子：`SEED = 20261202`（同一 seed 重复生成两次必须 100% 一致，所有日期相对固定锚点日期 `2026-12-01` 生成，禁止使用 `datetime.now()` 导致漂移）。
- 最低数据量：
  - `hardware_models`: 3 个（`GW-400`、`GW-420-Pro`、`SN-210`）
  - `customers`: 30 家（含 `enterprise` / `mid_market` / `smb`）
  - `devices`: 300 台
  - `firmware_releases`: 5 个（`fw-2.2.8`、`fw-2.3.0`、`fw-2.3.1`、`fw-2.4.0`、`fw-2.4.1-rc1`）
  - `support_tickets`: >= 500 张（其中显式注入约 12%–15% 同 `incident_key` 重复工单用于验证去重）
  - `telemetry_aggregates`: 12 周 × 300 台设备 = 3,600 条周聚合记录
  - `issues`: 8 个问题簇（含旗舰断连问题 `ISS-001`、证据不足专用问题 `ISS-005`、低样本灰度问题等）
