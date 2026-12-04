# ProofDesk 项目宪章（Constitution）

版本：1.0.0  
生效日期：2026-12-02  
适用范围：ProofDesk 所有规范文档、前后端代码、数据脚本、Agent 工具、评测集与交付材料

---

## 1. 项目使命与定位

ProofDesk 是面向硬件技术支持团队的问题洞察与调查工作台。其核心价值在于将**客户工单（Tickets）**、**设备遥测（Telemetry）**、**固件版本（Firmware Releases）**与**知识库证据（Evidence）**关联起来，帮助技术支持工程师在面对诸如“固件升级后多客户设备随机断连”等复杂问题时，快速且可验证地回答三个核心问题：

1. **影响了谁**（哪些客户、多少台设备、哪些固件与硬件型号）；
2. **证据是否充分**（每一条判断依据哪些原始记录，缺少什么证据）；
3. **下一步应该做什么**（升级研发、安排实验室复现、补采日志，或在人工二次确认后准备客户通知/回滚预案）。

## 2. 六条不可违反的 SDD 铁律

### 条款 C1：产品优先于 AI（Deterministic First）
- 核心业务指标（`affected_customers`、`affected_devices`、`reconnect_rate`、`firmware_issue_rate`、`evidence_coverage`）必须由确定性后端代码或 SQL 计算，并带有显式 `metric_version`。
- 严禁让大语言模型自行计算、汇总或估算任何客户数、设备数、版本比例或证据覆盖率。
- 产品必须支持用户在完全不信任模型解释时，直接查看底层确定性看板与原始证据。

### 条款 C2：证据优先于表达（Evidence Over Fluency）
- 每条可执行结论或“已确认”状态必须至少关联一条可解析的 `IssueEvidence.source_ref`。
- 所有智能调查输出必须结构化区分 **事实（facts）**、**推断（inference）** 与 **建议（recommendation）**。
- 当证据缺失、分母为零或未命中记录时，必须明确拒答或转为 `needs_more_evidence` 并给出补采建议，严禁用流畅语言掩盖数据缺失或编造客户/设备/版本。

### 条款 C3：Agent 必须严格受限（Constrained Agent）
- Agent 仅允许调用白名单中已登记的 4 个只读/建议工具：`get_issue_impact`、`compare_release_risk`、`retrieve_issue_evidence`、`suggest_next_checks`。
- 单次调查循环最多 **5 步（max_steps = 5）**；必须阻止重复、无关及未注册工具调用。
- 满足以下任一条件时必须立即停止并记录 `stop_reason`：达到证据门槛、缺少关键输入、工具超时/报错、触发安全策略或达到 5 步上限。
- 严禁自由执行 SQL；严禁自动执行设备控制、固件回滚、外部客户通知或外部工单系统写入。

### 条款 C4：人工负责最终决策与质量裁决（Human-in-the-Loop）
- 所有 `high` 风险行动（如对外通知客户、建议批量回滚预案）必须经过前端与后端双重校验的**人工二次确认**，并持久化记录 `decided_by`、`decided_at` 与 `decision_reason`。
- 模型不得自我认证。自动评测仅负责数字核对、引用校验和规则阻断；领域正确性与产品风险必须保留**领域复核（Domain Review）**与**产品复核（Product Review）**双人机制，且复核分歧必须完整留痕，不得只保留平均分。

### 条款 C5：纵向切片与真实交付（Vertical Slices & Honesty）
- 每个里程碑必须交付用户可感知的端到端能力，不得用“代码已写完”替代“用户任务与门禁通过”。
- 严禁伪造用户访谈、准确率、效率提升、客户数量或商业收入。任何未经过真实外部访谈或实测的假设必须显式标注为“待验证假设”。

### 条款 C6：规范变更必须留痕（Spec-Driven Traceability）
- 凡涉及用户可见行为、指标口径、数据来源、Agent 工具、高风险边界或发布门禁的变更，必须先更新对应 Spec / Data Model / OpenAPI / Golden Set，再修改实现代码。
- 严禁为了掩盖实现缺陷或提升通过率而降低评测集难度或篡改标准答案；确需修订评测集时，必须在变更记录中写明原因与影响范围。

## 3. 固定技术边界（非冲突不得替换）

- **前端**：React + TypeScript + Vite（测试：Vitest + Playwright）
- **后端**：FastAPI + SQLAlchemy + Alembic（测试：pytest，契约：OpenAPI 3.1）
- **数据库**：PostgreSQL（本地 Docker Compose 优先，Windows 本地按需支持云端开发 PostgreSQL）
- **模型接入（M5）**：通过 `LLMClient` 抽象层对接 TokenHub 供应商（环境变量注入），并内置 `Mock / Record-Replay` 模式供单元测试与 CI 使用。

## 4. 工程协作与学习门禁

- 每个里程碑开始前先输出不超过 300 字的执行计划，获用户确认后再动手。
- 每个里程碑完成后必须更新 `docs/progress-log.md` 并停止等待用户验收（含用户亲自运行命令、查看核心文件与回答 3 个定位问题）。
