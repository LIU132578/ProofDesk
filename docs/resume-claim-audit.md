# ProofDesk 简历表述草案与量化声明逐条审计（M7b）

> **审计准则（严格遵守 [constitution.md](../.specify/memory/constitution.md) 与开发规范第 20 节）**：
> 1. 简历、README 与案例研究中的**每一条数字**必须直接对应仓库内可查证的文件、测试输出或实证台账；
> 2. 必须如实区分**确定性合成数据（`SEED=20261202`）**、**公开工单实证（15 条）**与**自动化实测结果**；
> 3. **严禁**任何虚构的客户采用量、商业收入、生产环境降本百分比或外部一手访谈数据。

---

## 1. 简历表述草案（可直接选用，均已通过量化审计）

### 版本 A：AI 产品经理 / 硬件平台产品经理向（推荐，突出产品定义 + AI 评测门禁）
> **ProofDesk — 硬件技术支持问题洞察与受限 AI 调查工作台（个人独立设计并全栈实现）** · [GitHub](https://github.com/LIU132578/ProofDesk)
> - **行业实证与产品定义**：针对硬件固件升级断连排障中影响面失真与误判痛点，调研 ESP-IDF / OpenWrt / Zigbee2MQTT / Ubiquiti 等生态 **15 条真实公开工单**，验证其中 **33%（5/15）最终并非被测固件缺陷**，提炼 4 维证据门槛并转化为确定性指标口径与状态机规范（[public-issue-analysis.md](./research/public-issue-analysis.md)）。
> - **核心系统与安全边界**：基于 React + TypeScript + FastAPI + PostgreSQL 实现 6 模块工作台，所有核心指标由确定性服务计算（支持 `incident_key` 去重及 `<10 台` 灰度小样本警示）；对无证据结论实施 HTTP `422` 强阻断，高风险行动强制人工二次确认且仅生成草稿（`auto_submitted=false`）；受限调查 Agent 严格限定 4 个白名单只读工具与最多 5 步轨迹追溯。
> - **评测门禁与回归质量**：构建 **20 条黄金评测集**与 **B1–B5 零容忍发布阻断机制**，配套领域/产品双人复核分歧留痕流程；在 `SEED=20261202` 合成基线（30 客户/300 设备/510 工单）上实现 Mock 模式 **20/20 自动通过**及 34 项后端、7 项前端与 Playwright 全链路端到端验证通过，并在接入 `deepseek-v4.1-flash-1017` 实时回归中定位修复 tool-calling 与 `source_ref` 引用规范化等 3 项工程缺陷。

### 版本 B：技术解决方案 / 售前 / FAE 工具研发向（突出工程可靠性与排查体系）
> **ProofDesk — 硬件固件排障洞察与受限智能体工作台（0-to-1 全栈架构实现）** · [GitHub](https://github.com/LIU132578/ProofDesk)
> - **排障数据防失真设计**：基于 **15 条跨生态公开固件回归工单**建立“版本对齐 / 现象量化 / A/B 对照 / 独立复核”证据链模型；在 300 台设备、510 条工单（含 82 条同日重复工单）与 3,600 条周遥测模拟基线上实现严格去重、`null` 分母显式提示及 `<10 台` 灰度小样本警示，消除口头汇报与 LLM 心算导致的指标漂移。
> - **可审计工程护栏**：设计 4 个只读工具白名单、5 秒超时与 5 步硬上限编排器，结合 3 角色后端强制鉴权（`403`）、64KB 载荷限制（`413`）、滑动窗口限流（`429`）及日志/载荷敏感字段自动脱敏；提供一键环境初始化脚本、Docker 生产编排及 Ruff + Pytest（34 项）+ Vitest（7 项）+ Playwright 三阶段 CI。

### 版本 C：精简 3 句话通用版（适合简历篇幅紧张时直接粘贴）
> **ProofDesk（硬件技术支持问题洞察与受限 AI 工作台）** · [GitHub](https://github.com/LIU132578/ProofDesk)
> - 基于 15 条跨生态真实公开断连工单分析（33% 非固件缺陷），完成从需求规范到全栈代码落地的 Spec 驱动开发，涵盖去重影响指标、`<10 台` 小样本警示及 4 维证据覆盖率门槛。
> - 实现 4 个只读白名单工具 + 最多 5 步受限调查 Agent，强制输出“事实（附 `source_ref`）/ 推断 / 建议”并在无证据或高风险越权场景下触发 HTTP 422 / 策略拒答与人工二次确认。
> - 建立 20 条黄金评测集与 B1–B5 零容忍门禁及双人分歧留痕流程，通过 34 项后端测试、7 项前端测试及 Playwright 端到端冒烟，并在实时大模型回归测试中定位修复 3 项工程缺陷。

---

## 2. 量化声明逐条审计台账（覆盖 README / Case Study / 简历草案）

| # | 声明内容 | 对应证据文件 | 样本量 | 测量 / 计算方法 | 是否为模拟数据 | 审计结论（是否成立） |
|---|---|---|---|---|---|---|
| 1 | 15 条真实公开工单中，**33%（5/15）非被测固件缺陷**（7 条官方定性 / 5 条非固件缺陷 / 3 条未定性） | [public-issue-analysis.md](./research/public-issue-analysis.md)、[public-issues.csv](./research/public-issues.csv) | 15 条主样本（86 候选精筛） | 人工核验原帖结案记录，CSV `bucket` 列按 `Import-Csv` 分组计数 | **否（真实公开工单）** | **成立**：须定位为 Desk Research 实证分析，非个人现场处理经历 |
| 2 | 合成基线规模：**3 型号 / 30 客户 / 300 设备 / 5 固件版本 / 510 工单（含 82 重复）/ 3,600 周遥测 / 8 问题簇 / 20 证据 / 10 行动** | [seed.py](../backend/app/scripts/seed.py)、[data-dictionary.md](./data-dictionary.md) | 见左列固定行数 | 固定种子 `SEED=20261202` 写入 PostgreSQL 后两次重跑对比及 SQL 核对 | **是（确定性合成数据）** | **成立**：必须明确注明为 `SEED=20261202` 合成基线，不可称真实企业客户数 |
| 3 | `ISS-001` 影响 **14/30 家客户、73/300 台设备**、`reconnect_rate=0.7688`、`fw-2.4.0` 问题率 `0.617`；灰度版 `fw-2.4.1-rc1` 部署 **6 台**触发 `<10 台` 警示 | [metrics.py](../backend/app/services/metrics.py)、[data-dictionary.md](./data-dictionary.md#L48-L60) | 30 客户 / 300 设备 / 510 工单 | `MetricService` (`v1.0.0`) SQL 去重聚合与测试脚本校验 | **是（合成库复算）** | **成立**：用于证明确定性口径与小样本警示逻辑有效 |
| 4 | 受限 Agent 硬限制：**4 个白名单工具、最多 5 步、5 秒工具超时** | [agent_tools.py](../backend/app/services/agent_tools.py)、[agent_orchestrator.py](../backend/app/services/agent_orchestrator.py) | 代码硬约束 + 4 项单测 | 代码静态定义与 `test_investigations.py` 强制超时/步数测试 | **代码机制（实测验证）** | **成立** |
| 5 | 黄金评测集：**20 条标准案例**、`B1–B5` 零容忍阻断，Mock 基线 **20/20 pass**（`blockers=0`） | [golden-set.json](../evals/golden-set.json)、[evaluation_service.py](../backend/app/services/evaluation_service.py)、[progress-log.md](./progress-log.md#L285-L290) | 20 条案例 | `EvaluationService` 自动检查 + PostgreSQL `init_demo` 运行记录（`eval-6062d16f717b`） | **是（合成库 + Mock 模型）** | **成立**：不可简写为“AI 准确率 100%”，须注明“20 条固定基线 Mock 门禁通过” |
| 6 | 真实模型 `deepseek-v4.1-flash-1017` 回归暴露并修复 **3 项缺陷**（`C20` 分类、`response_format` 冲突、`EVD-xxx -> source_ref`） | [progress-log.md](./progress-log.md#L270-L297)、[session-handoff.md](./session-handoff.md#L31-L38) | 多轮实时运行（`eval-63427acaf443` 至 `eval-3b8514a42cde`）及 `C08` 复测 | PostgreSQL 实库调用 TokenHub 接口记录报错并回归验证 | **混合（真实 LLM API + 合成业务库）** | **成立**：体现极强的工程排障细节与诚实度 |
| 7 | 工程质量门禁：后端 **`ruff` 0 错误、`pytest` 34 passed**；前端 **`tsc` 0 错误、`Vitest` 7 passed、`Playwright` 1 passed**；全仓零真实密钥泄露 | [ci.yml](../.github/workflows/ci.yml)、[progress-log.md](./progress-log.md#L330-L335) | 34 后端单测 + 7 前端单测 + 1 浏览器 E2E | M7a 阶段实测命令全量通过输出 | **工程自动化验证** | **成立** |
| 8 | API 安全限流边界：**64KB 请求体上限（413）**、3 档滑窗限流（`180 / 60 / 20` 次/分钟，`429`）与 **3 角色隔离（403）** | [config.py](../backend/app/core/config.py)、[security.py](../backend/app/core/security.py)、[test_security_and_ops.py](../backend/tests/test_security_and_ops.py) | 5 项专项单测 + OpenAPI 19 端点 | `pytest` 模拟大包与高频请求实测断言 | **工程自动化验证** | **成立** |

---

## 3. 禁止踩坑对照表（面试与投递自查）

| 危险/禁止表述（严禁出现在简历或口播中） | 为什么违规 | 审计后安全替代写法 |
|---|---|---|
| “已在多家物联网企业上线，降低 80% 运维成本” | 没有任何企业上线或商业财务核算证据 | “独立完成面向硬件技术支持场景的全栈原型与可复现验证环境” |
| “AI 根因诊断准确率达到 100% / 95%” | 把 20 条 Mock 门禁通过混同为真实生产准确率 | “建立 20 条黄金评测集与 B1–B5 零容忍阻断门禁，Mock 回归 20/20 通过，并在实时模型回归中修复 3 项结构化与引用缺陷” |
| “在项目中完成 5 位一线客户面对面深度访谈” | M0b 一手企业访谈暂未执行，严禁造假 | “通过 15 条跨生态真实公开工单开展 Desk Research 实证（验证 33% 非固件缺陷），并据此反哺证据门槛设计” |
