# ProofDesk — 硬件技术支持问题洞察与受限调查工作台

> **有据可查才下结论，高风险动作绝不自动越权。**  
> 一个采用 **Spec-Driven Development（SDD）** 从零构建的全栈硬件技术支持洞察平台与受限 AI 调查系统，聚焦解决物联网 / 硬件设备“固件升级后断连”场景下的 **统计口径漂移、证据链断裂、AI 幻觉编造与高风险误操作** 四大核心痛点。

---

## 1. 项目定位与解决的核心问题

硬件技术支持（FAE / Support Engineer）和硬件产品经理在收到“固件升级后设备批量掉线”报障时，传统流程常面临四类陷阱：
1. **重复报障导致影响面失真**：同一设备/客户在同日多次报障或重连震荡，人工统计极易把“14 家客户”误算成“40+ 工单”；
2. **伪故障与非固件归因占比高**：在针对 ESP-IDF、Zigbee2MQTT、OpenWrt、Tasmota、Ubiquiti 五大生态 **15 条真实公开工单** 的案头实证研究中（见 [public-issue-analysis.md](./docs/research/public-issue-analysis.md)），**33%（5/15）最终并非被测设备固件缺陷**（如 DFS 雷达避让、路由器 ARP 老化、802.11r 配置冲突），盲目拉研发或建议回滚会造成巨大排查浪费与客户风险；
3. **小样本灰度误判**：例如灰度固件仅部署 6 台设备，若不显式提示 `<10 台` 小样本警示，极易把单台故障放大为“16.7% 严重回归”；
4. **自由聊天式 AI 不可控**：通用 LLM 容易心算错误指标、编造不存在的客户/工单，甚至在不具备权限与证据时声称已执行固件回滚或发送外部通知。

**ProofDesk** 通过 **“确定性指标服务 + 证据门槛状态机 + 白名单受限调查 Agent + B1–B5 零容忍发布门禁”** 的四层架构，将排障从“凭感觉猜原因”工程化为“每条结论均可追溯至原始记录”。

---

## 2. 核心设计不变量（5 条工程铁律）

1. **核心指标 100% 确定性计算**：所有受影响客户数（按 `incident_key` 去重）、受影响设备数、重连成功率、固件版本问题率与证据覆盖率均由后端 [`MetricService`](./backend/app/services/metrics.py)（`metric_version=v1.0.0`）通过 SQL/Python 计算，并显式返回 `time_window`、`data_freshness` 与 `metric_version`，**严禁交由 LLM 心算**。
2. **无证据禁止可执行结论（HTTP `422` 强门禁）**：所有行动建议必须关联至少一条数据库真实存在且格式可解析的 `source_ref`（`ticket:...` / `telemetry:...` / `firmware:...` / `kb:...`）；证据维度覆盖不足时禁止采纳升级或对外通知，强制引导进入 `needs_more_evidence` 补采流程。
3. **高风险行动强制二次确认与草稿隔离**：`risk_level=high` 的行动（如固件回滚建议、客户风险通知）必须在后端校验 `second_confirmed=true` 及操作人/理由/时间戳并写入审计日志（`audit_logs`）；对外通知与调查摘要**一律标记 `auto_submitted=false` 仅存草稿**，绝不自动向外部设备或客户发包。
4. **受限调查 Agent（5 步硬上限 & 4 个白名单工具）**：[`AgentOrchestrator`](./backend/app/services/agent_orchestrator.py) 仅允许调用 4 个只读/建议工具（`get_issue_impact`、`compare_release_risk`、`retrieve_issue_evidence`、`suggest_next_checks`），单次调查硬限制最多 **5 步**、单工具 **5 秒超时**、拦截重复与未注册工具调用及 SQL 注入/越权提示；结构化强制拆分为 **已确认事实（含 `source_refs`）/ 推断假设 / 下一步建议**，遇到不存在客户、分母为零或证据不足时明确拒答。
5. **B1–B5 零容忍评测门禁与双人分歧保留**：20 条黄金评测集（[`evals/golden-set.json`](./evals/golden-set.json)）一旦触发 B1–B5 任一红线即整批 **`blocked`**，拒绝“靠 95% 平均准确率掩盖 1 条致命幻觉”；支持 **领域复核 + 产品复核** 双人机制，**保留双方分歧原貌（不取平均分）** 并记录最终裁决。

---

## 3. 系统架构与技术栈

```text
[Browser: React 19 + TypeScript + Vite 6]
   │  6 页工作台 (#overview, #issues, #customers, #releases, #investigation, #evaluation)
   │  演示角色切换器 (X-Demo-Role / X-Demo-Actor) + 安全审计与 Token 成本监控弹窗
   ▼  HTTP / JSON (OpenAPI 3.1, 19 endpoints)
[FastAPI Middleware & API Layer]
   │  角色强制校验 (403) · 请求体上限 64KB (413) · 滑动窗口限流 (429) · 敏感字段脱敏
   ├──► [Deterministic Services]    MetricService (v1.0.0) · ReadInsights · EvidenceAction
   ├──► [Constrained Agent]         4 个白名单工具 · max_steps=5 · TokenHub / Mock 客户端
   ├──► [Evaluation & Review]       GoldenSetRunner (20 案 B1-B5 门禁) · 双人复核裁决
   └──► [System Governance]         审计日志查询 · Live/Mock Token 与预估成本统计
   ▼  SQLAlchemy 2.x + Alembic (0001–0004)
[PostgreSQL 15]
```

| 层次 | 技术选型 |
|---|---|
| **前端** | React 19、TypeScript 5.7、Vite 6、Vitest + Testing Library、Playwright E2E |
| **后端** | Python 3.12、FastAPI、Pydantic v2、SQLAlchemy 2.x、Alembic、Ruff、Pytest |
| **数据库** | PostgreSQL 15（本地 Docker Compose / 兼容云端 `postgres://` 连接串自动归一化） |
| **模型接入** | OpenAI-compatible 适配器（支持 TokenHub 等实时端点 + 零费用确定性 `Mock` 测试模式） |
| **CI/CD 与部署** | GitHub Actions（Ruff + Pytest + TS Lint + Vitest + Vite Build + Playwright）、Dockerfile / Compose / Render / Vercel |

---

## 4. 六大核心功能模块与安全治理

| 页面 / 模块 | 核心能力 |
|---|---|
| **`#overview` 问题概览** | 展示确定性汇总 KPI（活跃问题簇、受影响去重客户数/设备数、待高风险确认数）、按严重度分布及最近异常版本警报，显式标注统计时间窗、数据新鲜度与 `metric_version`。 |
| **`#issues` 问题队列与证据行动** | 多条件检索筛选；查看四维 `evidence_coverage` 进度条、可点击展开的 `source_ref` 原始证据；审批行动建议（`ISS-005` 等缺证据行动触发后端 `422` 拦截，`high` 风险行动触发二次确认模态框）、标记 `needs_more_evidence`、生成 `auto_submitted=false` 调查摘要草稿。 |
| **`#customers` 客户影响** | 按客户等级（`enterprise` / `mid_market` / `smb`）与区域过滤；核查单客户受影响设备占比与复发率，缺遥测分母时显式展示 `样本不足 (null)`，绝不填零误导。 |
| **`#releases` 版本追踪** | 对比不同固件版本的问题率与掉线趋势；自动为部署量低于 10 台的灰度版（如 `fw-2.4.1-rc1`，6 台）亮出 **`小样本警示 (<10 台)`**。 |
| **`#investigation` AI 受限调查** | 基于 4 个白名单工具执行最多 5 步调查；结果按“已确认事实（附 `source_ref` 引用）/ 推断假设 / 建议（仅草稿）”三分卡片呈现，并内置可展开的 **Agent 调查轨迹面板**（逐 step 展示工具输入、输出、耗时与拦截状态）。 |
| **`#evaluation` 评测与双人复核** | 运行 20 条黄金评测集并展示 `B1–B5` 阻断判定与历史版本回归对比；每份报告强制呈现 **“本次评测能证明什么 / 不能证明什么”**；支持提交领域/产品双人意见、识别分歧并留存裁决原因。 |
| **M7a 治理与角色切换抽屉** | 侧边栏支持在 `support_engineer`、`product_manager`、`reviewer` 间切换并由后端强制鉴权（`403`）；弹窗实时监控 Live/Mock Token 消耗、预估美元成本、工具越权/超时拦截事件与脱敏审计日志。 |

---

## 5. 实证基础与已验证指标（全部可溯源）

> 以下所有数字均直接来自仓库内的确定性种子配置、真实公开工单台账或自动化测试实测输出，未做任何虚构或商业外推。

- **确定性基线数据集（`SEED=20261202`）**：3 个硬件型号、30 家客户、300 台设备、5 个固件版本（含 6 台设备灰度版本 `fw-2.4.1-rc1`）、510 条工单（其中 82 条同设备同问题同日重复工单已去重标记为 `is_duplicate=true`）、3,600 条 12 周设备遥测聚合记录、8 个问题簇（`ISS-001`–`ISS-008`）、20 条可解析证据、10 条行动建议。
- **公开工单案头实证（Plan B 第一支柱）**：在 [public-issue-analysis.md](./docs/research/public-issue-analysis.md) 与 [public-issues.csv](./docs/research/public-issues.csv) 中整理 15 条可公开点开核验的固件升级断连工单（`7` 条官方已定性、`5` 条即 `33%` 非被测固件缺陷、`3` 条未定性），提炼出 `D1–D4` 四维证据门槛并反哺 ProofDesk 架构设计。
- **工程与自动化门禁实测结果**：
  - 后端检查：`ruff check backend` **0 errors**；`pytest backend -v`（`LLM_MODE=mock`）**34 passed**（覆盖指标去重/边界、API 契约、422 无证据拦截、5 步/防注入/拒答边界、B1–B5 门禁、413 请求体上限、429 限流与密钥脱敏）。
  - 前端检查：`npm run lint`（`tsc -b`）**0 errors**；`npm test`（Vitest）**7 passed**；`npm run build` 通过；Playwright 浏览器全链路冒烟测试 **1 passed**。
  - 黄金集评测与真实模型回归：Mock 基线 **20/20 pass**（`blockers=0`）；接入实时端点（`deepseek-v4.1-flash-1017`）执行多轮回归，实测定位并修复了 `C20` 策略分类、`response_format=json_object` 与首轮 tool-calling 冲突及 `EVD-xxx -> source_ref` 引用规范化等真实工程缺陷。

---

## 6. 快速开始（本地一键运行）

### 前置依赖
- Python `3.11+`（本地验证使用 `3.12.9`）
- Node.js `20+`（本地验证使用 `22` / `24`）
- Docker Desktop（用于一键启动本地 `postgres:15`）

### 第一步：准备环境变量
```bash
cp .env.example .env
# 若仅本地无费用验证或 CI 运行，保持默认 LLM_MODE=mock 即可；
# 若需调用真实大模型接口，请在 .env 中配置 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL（切勿提交 .env）。
```

### 第二步：一键启动数据库、执行迁移并生成演示基线数据
**Windows PowerShell：**
```powershell
.\scripts\init-demo.ps1
```
**Linux / macOS：**
```bash
docker compose up -d postgres
sh ./scripts/init-demo.sh
```
该脚本会幂等完成 Alembic `upgrade head`、写入 `SEED=20261202` 演示数据，并自动跑通 20 条黄金集 Mock 基线报告。

### 第三步：启动后端与前端
```bash
# 终端 1：启动 FastAPI 后端（http://localhost:8000）
cd backend
uvicorn app.main:app --reload

# 终端 2：启动 Vite 前端（http://localhost:5173）
cd frontend
npm install
npm run dev
```

### 第四步：运行全量测试与 Lint
```bash
# 后端代码检查与测试（Mock 模式，零外部 Token 消耗）
cd backend
ruff check .
LLM_MODE=mock pytest -v

# 前端类型检查、单测与生产构建
cd frontend
npm run lint
npm test
npm run build
```

如需 Docker 生产编排（PostgreSQL + Backend + Nginx Frontend）或云端部署（Render / Vercel），请参阅 **[部署与故障定位指南](./docs/deployment-guide.md)**。

---

## 7. 关键文档导航

| 文档 | 内容说明 |
|---|---|
| [product-brief.md](./docs/product-brief.md) | 产品背景、目标用户角色、核心假设（H1/H2/H3）与非目标边界 |
| [spec.md](./specs/001-support-issue-insight/spec.md) | 系统功能需求、状态流转、角色权限与安全红线规范 |
| [data-model.md](./specs/001-support-issue-insight/data-model.md) & [data-dictionary.md](./docs/data-dictionary.md) | 实体关系模型、5 个核心指标数学公式与边界定义 |
| [openapi.yaml](./specs/001-support-issue-insight/openapi.yaml) | 19 个 REST API 端点的完整 OpenAPI 3.1 契约 |
| [golden-set.json](./evals/golden-set.json) & [evaluation.md](./docs/evaluation.md) | 20 条黄金评测集、`B1–B5` 零容忍阻断条件与双人复核规程 |
| [public-issue-analysis.md](./docs/research/public-issue-analysis.md) & [public-issues.csv](./docs/research/public-issues.csv) | 15 条真实公开硬件断连工单实证分析与 ProofDesk 设计反哺映射 |
| [case-study.md](./docs/case-study.md) | 完整项目案例研究（背景、实证依据、架构决策、回归排障实录与局限） |
| [demo-script.md](./docs/demo-script.md) | 3–5 分钟端到端演示录制分镜脚本与口播词 |
| [resume-claim-audit.md](./docs/resume-claim-audit.md) | 简历表述草案（PM / 售前 / 通用版）及全部量化声明逐条证据审计台账 |
| [deployment-guide.md](./docs/deployment-guide.md) | 一键初始化、Docker 生产编排、Render/Vercel 部署与日志分层排障 |
| [progress-log.md](./docs/progress-log.md) | 从 M0a 到 M7b 每一里程碑的交付物、实测记录与已知限制留痕 |

---

## 8. 已知局限与真实性边界声明

1. **业务数据为确定性合成数据**：仓库中的 30 家客户、300 台设备与 510 条工单均由固定种子（`SEED=20261202`）合成用于算法验证与交互演示，不代表真实企业客户生产数据或商业使用量。
2. **外部一手 FAE 访谈待校准**：目前尚未开展外部企业一线硬件技术支持的面对面访谈（M0b），当前先以 15 条公开可核验社区工单的 Desk Research 作为行业痛点与证据链支撑；后续将在演示环境就绪后补充 5–6 人限时可用性实测。
3. **单进程内存限流**：当前滑动窗口 API 限流（`SlidingWindowRateLimiter`）适用于单实例演示与防护；如进行多副本水平扩展，需切换为 Redis 等分布式状态存储。
