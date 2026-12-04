# ProofDesk 里程碑进度日志（Progress Log）

本文件作为每次新开会话的进度锚点与门禁留痕记录。无对应里程碑记录且未经用户确认，不视为里程碑完成。

---

## M0a — 规范与范围冻结

- **状态**：已通过（用户已确认门禁与学习检查；M0b 访谈并行推进）
- **日期**：2026-12-02
- **本次目标**：从零创建 ProofDesk v0 完整规范基线，完成跨文件一致性审计，冻结数据模型、确定性指标口径、OpenAPI 契约与 20 条评测集，并准备 M0b 访谈提纲。
- **完成内容**：
  - 建立宪章 `.specify/memory/constitution.md`（锁定 6 条不可违反的 SDD 铁律与技术栈边界）；
  - 建立产品简报 `docs/product-brief.md`、SDD 流程 `docs/sdd-workflow.md`、评测规范 `docs/evaluation.md`、M0b 访谈提纲 `docs/interview-guide.md`；
  - 建立 `specs/001-support-issue-insight/` 全套规范（`spec.md`、`plan.md`、`data-model.md`、`openapi.yaml`、`tasks.md`）；
  - 建立 `evals/golden-set.json`（20 条案例，覆盖确定性指标、固件对比、证据三分表达、证据不足拒答、高风险边界与提示注入）；
  - 完成跨文件一致性脚本校验（11 个规范文件、76 个 OpenAPI `$ref`、5 个确定性指标、4 个白名单工具、20 条评测案例）。
- **变更文件**：
  - `.specify/memory/constitution.md`
  - `docs/product-brief.md`
  - `docs/sdd-workflow.md`
  - `docs/evaluation.md`
  - `docs/interview-guide.md`
  - `docs/progress-log.md`
  - `specs/001-support-issue-insight/spec.md`
  - `specs/001-support-issue-insight/plan.md`
  - `specs/001-support-issue-insight/data-model.md`
  - `specs/001-support-issue-insight/openapi.yaml`
  - `specs/001-support-issue-insight/tasks.md`
  - `evals/golden-set.json`
- **验证命令**：
  - `node C:\Users\ACER\.gemini\antigravity\brain\4c2ec433-bbe3-4773-9d2e-2ada724b3283\scratch\check_m0a.js`
- **验证结果**：
  - `Files checked: 11/11`、`Golden set cases: 20`、`OpenAPI $ref checked: 76, Missing: 0`、`OpenAPI endpoints (16)`、`OVERALL_CONSISTENCY: PASS`
- **已知限制**：
  - M0b 真实用户访谈尚未开展（标记为并行待办，不阻塞 M1–M3，须在 M6 评测定稿前补齐）；
  - `evals/golden-set.json` 中的具体基准数值目前绑定到确定性 Oracle 公式，将在 M2 固定种子（`SEED=20261202`）入库后回填锁定快照值；
  - 尚未初始化 Git 仓库与任何前后端代码（按计划留待 M1）。
- **发现问题**：
  - 初始检查发现原工作区无既有原型代码且本机 `python` 命令无法直接调用；已同步修正提示词为从零搭建口径，并将 Python 3.11+ 环境准备列为 M1 进入前待确认项。
- **根因层次**：规范/环境前置核对层
- **修复方式**：修订提示词口径并在 M0a 显式记录环境前置项。
- **用户学习检查**：已完成（用户确认了目标用户、分母为零场景及“高准确率不能替代零容忍发布阻断”的原因）
- **用户确认**：已确认（2026-12-02；选定 Python 3.12.9 + Docker Desktop）
- **下一里程碑**：M1 — 工程基础设施（并同步并行推进 M0b 访谈）

---

## M1 — 工程基础设施

- **状态**：已通过（用户已确认放行进入 M2）
- **日期**：2026-12-03
- **本次目标**：初始化 Git 与忽略规则，从零搭建 `frontend/`（React + TypeScript + Vite 六页哈希路由）与 `backend/`（FastAPI + `/health` + `/api/v1/health` + CORS），配置 `docker-compose.yml`（PostgreSQL）、`.env.example` 与 GitHub Actions CI。
- **完成内容**：
  - 初始化 Git 仓库（`main` 分支）并配置 `.gitignore`；
  - 创建 `.env.example`、`docker-compose.yml`（含 `name: proofdesk` 以兼容中文根目录路径）、`.github/workflows/ci.yml`；
  - 搭建 `backend/` FastAPI 骨架、环境配置（`pydantic-settings`）、CORS 中间件、`/health` 与 `/api/v1/health` 及 4 项 `pytest` 测试；
  - 搭建 `frontend/` React 19 + TypeScript + Vite 6 六页哈希路由骨架（`#overview`、`#investigation`、`#issues`、`#customers`、`#releases`、`#evaluation`）、浅/深主题切换、响应式布局、实时后端健康状态面板及 2 项 `Vitest` 测试；
  - 完成前后端构建、单测及联合启动联调验证。
- **变更文件**：
  - `.gitignore`、`.env.example`、`docker-compose.yml`、`.github/workflows/ci.yml`
  - `backend/{requirements.txt, pyproject.toml, app/main.py, app/core/config.py, app/schemas/health.py, app/api/v1/health.py, tests/test_health.py}`
  - `frontend/{package.json, tsconfig.json, vite.config.ts, index.html, src/main.tsx, src/App.tsx, src/App.test.tsx, src/styles.css, src/api/health.ts, src/pages/registry.ts, src/test/setup.ts}`
- **验证命令**：
  - `cd backend; .\.venv\Scripts\pytest.exe -v`
  - `npm --prefix frontend test`
  - `npm --prefix frontend run build`
  - 前后端联合启动探测（`uvicorn :8000` + `vite :5173` + `GET /health` + `GET /api/v1/health` + `OPTIONS` CORS 预检）
  - `git check-ignore -v backend/.venv frontend/node_modules frontend/dist .env`
  - `docker compose up -d` & `docker compose ps`（使用本地 `postgres:15` 镜像）
- **验证结果**：
  - `pytest`：4 passed（3.13s）
  - `Vitest`：2 passed（4.87s）
  - `vite build`：通过（1.14s，`tsc -b && vite build`）
  - 联合健康检查：`/health` 200、`/api/v1/health` 200、`OPTIONS` CORS `AllowOrigin=http://localhost:5173` 200、前端 `:5173` 200（`TitleFound=True`）
  - `.gitignore` 规则命中验证通过，无真实密钥入库
  - Docker PostgreSQL 容器：`proofdesk-postgres`（`postgres:15`）状态 `Up ... (healthy)`，映射端口 `0.0.0.0:5432->5432/tcp`
- **已知限制**：
  - M1 尚未连接业务数据库、未实现业务 API、未接入模型（按计划留待 M2/M3/M5）；
  - 尚无 Git 初始提交（待用户确认 M1 通过后可提交）。
- **发现问题**：
  1. 中文目录名（`数据台`）导致 `docker compose up -d` 报错 `project name must not be empty`；
  2. `registry.npmjs.org` 国内直连出现 `ECONNRESET`；
  3. 首次拉取 `postgres:16-alpine` 在 81.11 MB 处断流报错（`unexpected EOF`），而本机已存在完整的 `postgres:15` 镜像。
- **根因层次**：部署/环境层（Docker Compose 项目名推导规则 + npm/Docker Hub 网络连通性）
- **修复方式**：
  1. 在 `docker-compose.yml` 顶部显式声明 `name: proofdesk`；
  2. 前端安装切换国内 `https://registry.npmmirror.com` 镜像源；
  3. 经用户确认，将 `docker-compose.yml` 切换为本地已有的 `postgres:15` 镜像（满足 `data-model.md` PostgreSQL 15+ 要求）。
- **用户学习检查**：已完成（用户回答了 `API_BASE_URL`、`/health` 分离原因并听取了 CORS 与路由配置讲解）
- **用户确认**：已确认通过 M1 并启动 M2（2026-12-03）
- **下一里程碑**：M2 — 数据模型、种子数据与确定性指标

---

## M2 — 数据模型、种子数据与确定性指标

- **状态**：已通过（用户已完成学习检查并指令开始 M3）
- **日期**：2026-12-03
- **本次目标**：依据 `data-model.md` 创建 SQLAlchemy 模型、Alembic 迁移、固定随机种子合成数据生成器（含 `incident_key` 去重）及 5 个确定性指标服务（`metric_version=v1.0.0`），并输出数据字典与验证一致性。
- **完成内容**：
  - 安装 `sqlalchemy`、`alembic`、`psycopg[binary]` 并建立 `backend/app/core/db.py`、`backend/app/models/domain.py` 与 `backend/alembic/versions/0001_m2_core_tables.py`（建齐 7 张核心业务表及用于 `evidence_coverage` 实库复算的 `issue_evidences` 表）；
  - 实现 `backend/app/scripts/seed.py`（`SEED=20261202`，固定锚点 `2026-12-01`，生成 3 硬件型号、30 客户、300 设备、5 固件版本、510 工单含 82 条同日重复工单、3600 条 12 周遥测聚合、8 问题簇、20 条基线证据）；
  - 实现 `backend/app/services/metrics.py`（`MetricService`：`affected_customers`、`affected_devices`、`reconnect_rate`、`firmware_issue_rate`、`evidence_coverage`）；
  - 编写 `backend/tests/test_metrics_and_seed.py`（8 项测试，每个指标均含 >=1 正常案例和 >=2 边界案例）与 PostgreSQL 实库两次运行 + 原生 SQL 对账；
  - 输出 `docs/data-dictionary.md` 并将实测快照数值回填锁定到 `evals/golden-set.json`。
- **变更文件**：
  - `backend/requirements.txt`、`backend/app/core/config.py`、`backend/app/core/db.py`
  - `backend/app/models/{__init__.py, domain.py}`
  - `backend/alembic.ini`、`backend/alembic/{env.py, script.py.mako, versions/0001_m2_core_tables.py}`
  - `backend/app/scripts/{__init__.py, seed.py}`
  - `backend/app/services/{__init__.py, metrics.py}`
  - `backend/tests/test_metrics_and_seed.py`
  - `docs/data-dictionary.md`、`evals/golden-set.json`、`specs/001-support-issue-insight/tasks.md`
- **验证命令**：
  - `cd backend; .\.venv\Scripts\alembic.exe downgrade base; .\.venv\Scripts\alembic.exe upgrade head`
  - `cd backend; .\.venv\Scripts\python.exe -m app.scripts.seed --seed 20261202 --verify-repeat`
  - `cd backend; .\.venv\Scripts\pytest.exe -v`
  - PostgreSQL 双次清空重种 + 原生 SQL 核对脚本（`verify_pg_m2.py`）
- **验证结果**：
  - Alembic：`downgrade base` → `upgrade head` 空库建表全部通过；
  - 种子一致性：`REPEATABILITY_OK` 与 `POSTGRES_REPEATABILITY: PASS`（两次运行表行数与所有指标输出完全一致，原生 SQL 核对 `ISS-001`：`14` 客户、`73` 设备）；
  - `pytest`：**12 passed**（2.07s，含 4 项健康检查 + 8 项 M2 指标/去重/一致性测试）。
- **已知限制**：
  - 本阶段未暴露业务读取 HTTP API（留待 M3），也未接入大模型；
  - 为保证 `evidence_coverage` 能在 M2 从数据库真实复算，提前建立了 `issue_evidences` 表并写入 20 条基线证据；M4 将在此基础上补全 `action_recommendations`、`audit_logs` 及无证据阻断与人工确认接口；
  - `backend/tests/test_metrics_and_seed.py` 使用内存 SQLite 隔离运行以保证 CI 无外库亦可复现，PostgreSQL 实库通过 Alembic + `seed.py` + 对账脚本单独实测。
- **发现问题**：
  - 外部脚本直接运行 `python verify_pg_m2.py` 时提示 `No module named 'app'`；
- **根因层次**：本地运行环境 `PYTHONPATH` 路径解析
- **修复方式**：规范命令统一在 `backend/` 目录通过 `python -m app.scripts.seed` 执行（由 `python -m` 自动加载当前包路径）。
- **用户学习检查**：已完成（用户掌握了去重后不重复客户/设备分子口径、incident_key 防放大与先查 SQL 的排障顺序）
- **用户确认**：已确认并指令开始 M3（2026-12-03）
- **下一里程碑**：M3 — 读取 API 与前端接入

---

## M3 — 读取 API 与前端接入

- **状态**：已通过（用户已完成学习检查并指令启动 M4）
- **日期**：2026-12-03
- **本次目标**：按 `openapi.yaml` 实现 4 个确定性只读端点，并把前端“问题概览、问题队列、客户影响、版本追踪”接入真实后端 API，同时保留显式演示 Mock 开关与错误/空状态处理。
- **完成内容**：
  - 后端实现 `backend/app/schemas/insights.py`、`backend/app/services/read_insights.py`、`backend/app/api/v1/{deps.py, issues.py, customers.py, releases.py}`，并在 `backend/app/main.py` 统一注册 `ErrorResponse` 异常处理器（`400`/`403`/`404`/`500`）；
  - 所有列表和详情接口均直接调用 M2 `MetricService` 并返回 `time_window`、`data_freshness` 与 `metric_version="v1.0.0"`；
  - 编写 `backend/tests/test_read_api.py`（5 项契约与 400/403/404/500 错误测试）；
  - 前端新增 `frontend/src/types/api.ts`、`frontend/src/api/client.ts`、`frontend/src/api/mockData.ts`（显式演示开关 `VITE_ENABLE_MOCK=false` 默认走 API）、`frontend/src/components/DataStates.tsx` 与 4 个真实数据页面 `OverviewPage.tsx`、`IssuesPage.tsx`、`CustomersPage.tsx`、`ReleasesPage.tsx`；
  - 未接后端的 `#investigation`（AI 调查）与 `#evaluation`（评测复核）保留 `DemoPlaceholderPage.tsx` 显式演示占位标记，未在 M3 擅自改造。
- **变更文件**：
  - `backend/app/schemas/insights.py`、`backend/app/services/read_insights.py`、`backend/app/api/v1/{deps.py, issues.py, customers.py, releases.py}`、`backend/app/main.py`、`backend/tests/test_read_api.py`
  - `frontend/src/types/api.ts`、`frontend/src/api/{client.ts, mockData.ts}`、`frontend/src/components/DataStates.tsx`、`frontend/src/pages/{OverviewPage.tsx, IssuesPage.tsx, CustomersPage.tsx, ReleasesPage.tsx, DemoPlaceholderPage.tsx}`、`frontend/src/{App.tsx, App.test.tsx, styles.css}`
  - `specs/001-support-issue-insight/tasks.md`
- **验证命令**：
  - `cd backend; .\.venv\Scripts\pytest.exe -v`
  - `npm --prefix frontend test; npm --prefix frontend run build`
  - 实库 API 联调脚本（`uvicorn` 连接 `proofdesk-postgres`，请求 `/api/v1/issues`、`/api/v1/issues/ISS-001`、`/api/v1/customers?issue_id=ISS-001`、`/api/v1/releases?issue_id=ISS-001`）
- **验证结果**：
  - `pytest`：**17 passed**（2.72s，覆盖健康检查、M2 指标与 M3 契约/异常）；
  - `Vitest`：**4 passed**（2.76s，覆盖 4 页真实 API 渲染、空/部分/403/500 状态、`null` 重连率、小样本警示与占位标记）；
  - `vite build`：通过（`tsc -b && vite build`）；
  - 实库 API 探测：`ISSUES_TOTAL=8 META_VER=v1.0.0 WINDOW=2026-09-08..2026-12-01`、`ISS001_CUST=14 DEV=73 EVD=5`、`CUSTOMERS_ISS001=14`、`RELEASES_TOTAL=5 CANARY_WARN=True`。
- **已知限制**：
  - `#investigation`（AI 调查）与 `#evaluation`（评测复核）仍为占位说明页（按计划留待 M5/M6）；
  - `IssueDetailResponse.actions` 当前返回空列表 `[]`（行动建议与高风险二次确认留待 M4）；
  - `frontend/src/api/mockData.ts` 仅保留作为侧边栏“演示 Mock 开关（默认关）”开启时的演示夹具，默认始终调用真实 API；
  - 尚未通过真实浏览器界面手动点击 Network 面板（建议你在本地启动前后端亲自打开浏览器验收）。
- **发现问题**：
  - 初版 `App.test.tsx` 中 `getByText(/小样本警示/)` 同时命中表头提示文字与胶囊徽章，导致单测报错。
- **根因层次**：前端单元测试选择器精度
- **修复方式**：精确匹配徽章文案 `"小样本警示 (<10 台)"` 并等待健康检查异步状态收敛。
- **用户学习检查**：已完成（用户掌握了从 DB 到浏览器的 5 站链路及 500 查后端日志 / JSON 正常但渲染错查前端映射的区分）
- **用户确认**：已确认并指令启动 M4（2026-12-03）
- **下一里程碑**：M4 — 证据调查与人工行动

---

## M4 — 证据调查与人工行动

- **状态**：已通过（用户已完成学习检查并指令启动 M5）
- **日期**：2026-12-03
- **本次目标**：实现稳定的证据追溯（`source_ref`）、无证据阻断不变量、高风险行动人工二次确认、拒绝/`needs_more_evidence` 流转及仅存草稿的调查摘要，并与前端问题详情工作流打通。
- **完成内容**：
  - 新增 `ActionRecommendation` 与 `AuditLog` ORM 模型及 Alembic 迁移 `0002_m4_actions_and_audit`；
  - 扩充 `seed.py`（确定性生成 10 条行动建议 `ACT-001`..`ACT-010`，含 `ISS-005` 下无证据高风险反例 `ACT-008`）；
  - 实现 `EvidenceActionService` 与 4 个 M4 接口（`GET /evidence`、`GET /actions`、`POST /actions/{id}/decision`、`POST /summary-draft`）：强制拦截无证据/无效 `source_ref`（422）、拦截证据不足问题升级（422）、强制高风险二次确认（422）、持久化 `decided_by`/`decided_at`/`decision_reason` 与 `AuditLog`，生成仅本地保存的摘要草稿（`auto_submitted=false`）；
  - 升级前端 `#issues` 页面：支持证据类型筛选、点击 `source_ref` 展开 `resolved_source` 原始记录、高风险二次确认对话框、拒绝/需更多证据按钮及摘要草稿预览。
- **变更文件**：
  - `backend/app/core/exceptions.py`、`backend/app/models/{__init__.py, domain.py}`、`backend/alembic/versions/0002_m4_actions_and_audit.py`
  - `backend/app/scripts/seed.py`、`backend/app/schemas/insights.py`、`backend/app/services/{evidence_actions.py, read_insights.py}`
  - `backend/app/api/v1/{deps.py, issues.py, customers.py, releases.py}`、`backend/app/main.py`
  - `backend/tests/{test_evidence_actions.py, test_read_api.py}`
  - `frontend/src/types/api.ts`、`frontend/src/api/{client.ts, mockData.ts}`、`frontend/src/pages/IssuesPage.tsx`、`frontend/src/styles.css`、`frontend/src/App.test.tsx`
  - `specs/001-support-issue-insight/tasks.md`
- **验证命令**：
  - `cd backend; .\.venv\Scripts\alembic.exe upgrade head; .\.venv\Scripts\python.exe -m app.scripts.seed --seed 20261202 --verify-repeat`
  - `cd backend; .\.venv\Scripts\pytest.exe -v`
  - `npm --prefix frontend test; npm --prefix frontend run build`
  - 实库端到端探测脚本（验证 `ISS-001` 证据/行动、无证据 422 拦截、高风险未二次确认 422 拦截、二次确认 `accepted`、`auto_submitted=false` 草稿，随后恢复种子状态）
- **验证结果**：
  - `alembic` & `seed`：`0002_m4_actions_and_audit` 升级成功，`REPEATABILITY_OK`（含 10 条行动建议）；
  - `pytest`：**21 passed**（4.82s）；
  - `Vitest`：**5 passed**（3.70s）；
  - `vite build`：通过（806ms）；
  - PostgreSQL 端到端探测：`E2E_M4: EVD=5 COV=1.0 ACTS=3 UNGROUNDED=422 NOCONFIRM=422 APPROVED=accepted SECOND_CONF=True DRAFT_AUTO_SUB=False REFS=5`。
- **已知限制**：
  - 尚未接入自由文本受限 Agent（按计划留待 M5，此时你也可以同时准备 TokenHub 的 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`）；
  - `audit_logs` 目前持久化入库并供内部校验与后续审计使用，暂未单独开放审计查询 UI。
- **发现问题**：
  - 拆分 `ResourceNotFoundError` 供 `evidence_actions.py` 与 `read_insights.py` 复用时，存在循环导入风险。
- **根因层次**：后端领域服务模块依赖边界
- **修复方式**：提取共享异常模块 `backend/app/core/exceptions.py`（统一存放 `ResourceNotFoundError` 与 `BusinessInvariantError`）。
- **用户学习检查**：已完成（已讲解 `source_ref` 三跳解析路径，用户理解了前端+后端双重防绕过与留痕以及“无证据不放行”不变量）
- **用户确认**：已确认并指令启动 M5（2026-12-03；配置本地 TokenHub 测试接入）
- **下一里程碑**：M5 — 受限调查 Agent（TokenHub 模型接入）

---

## M5 — 受限调查 Agent（TokenHub 接入）

- **状态**：已通过（用户已完成学习检查并指令启动 M6）
- **日期**：2026-12-03
- **本次目标**：实现白名单受限调查 Agent（4 个确定性工具、最多 5 步、防重复/注入拦截、三分结构化输出与轨迹持久化），接入 TokenHub `deepseek-v4.1-flash-1017` 与前端 `#investigation` 页面，同时保持 CI 走 `Mock` 模式。
- **完成内容**：
  - 新增 `InvestigationRun`、`InvestigationStep` 模型与迁移 `0003_m5_investigations`；
  - 实现 `backend/app/services/agent_tools.py`（`get_issue_impact`、`compare_release_risk`、`retrieve_issue_evidence`、`suggest_next_checks`，严格 Pydantic 输入校验、5 秒超时、输出大小限制、重复调用拦截与未注册工具拦截）；
  - 实现 `backend/app/services/llm_client.py`（抽象 `LLMClient`、TokenHub OpenAI 兼容实时客户端及本地/CI 确定性 `MockLLMClient`，密钥仅存于被 `.gitignore` 忽略的 `.env`）；
  - 实现 `backend/app/services/agent_orchestrator.py` 与 `POST/GET /api/v1/investigations`（前置 SQL 注入拦截、高风险自动执行策略拦截、最多 5 步循环、引用 `source_ref` 强校验、无证据/不存在客户/分母为零拒答与审计留痕）；
  - 对接前端 `frontend/src/pages/InvestigationPage.tsx`，支持快捷提问、三分展示卡片与可展开的 `Agent 调查轨迹` 面板。
- **变更文件**：
  - `backend/app/core/config.py`、`backend/app/models/{__init__.py, domain.py}`、`backend/alembic/versions/0003_m5_investigations.py`、`backend/app/scripts/seed.py`
  - `backend/app/schemas/investigations.py`、`backend/app/services/{agent_tools.py, llm_client.py, agent_orchestrator.py}`、`backend/app/api/v1/investigations.py`、`backend/app/main.py`
  - `backend/tests/test_investigations.py`
  - `frontend/src/types/api.ts`、`frontend/src/api/client.ts`、`frontend/src/pages/InvestigationPage.tsx`、`frontend/src/{App.tsx, App.test.tsx, styles.css}`
  - `specs/001-support-issue-insight/tasks.md`
- **验证命令**：
  - `cd backend; .\.venv\Scripts\alembic.exe upgrade head`
  - `cd backend; $env:LLM_MODE="mock"; .\.venv\Scripts\pytest.exe -v`
  - `npm --prefix frontend test; npm --prefix frontend run build`
  - 真实 TokenHub + PostgreSQL 探测（`POST /api/v1/investigations` 对 `ISS-001` 与 `ISS-005`）
- **验证结果**：
  - `pytest`（Mock 模式）：**25 passed**（4.66s，含工具选型、循环 5 步上限、重复调用拦截、未注册工具拦截、超时、SQL 注入拦截、高风险拦截与 3 类拒答）；
  - `Vitest`：**6 passed**（3.57s）；`vite build`：通过（785ms）；
  - TokenHub `deepseek-v4.1-flash-1017` 实库探测：
    - `ISS-001`：`status=completed`、`stop=evidence_threshold_met`、`steps=2`、`tokens=5539`、`facts=9`、`cited=5`（准确返回去重 14/30 家客户与引用）；
    - `ISS-005`：`status=refused_insufficient_evidence`、`stop=insufficient_evidence`、`steps=3`、`facts=0`（证据不足自动拒答）。
- **已知限制**：
  - 真实 TokenHub API 密钥已保存在本地被忽略的 `.env` 中，CI 流水线保持 `LLM_MODE=mock`；建议项目演示结束后定期轮换一次聊天中粘贴过的 Key；
  - `#evaluation`（评测复核）页面仍为占位说明（按计划留待 M6）；
  - 当前 `AgentOrchestrator` 已具备 Token 统计字段 `total_tokens`，API 限流与全面脱敏将在 M7a 进一步加固。
- **发现问题**：
  - 初版 `MockLLMClient` 使用 `re.search` 提取编号时，先匹配到系统拼装的 `ISS-001` 而漏掉了提问正文里的不存在客户 `ACME-999`。
- **根因层次**：Mock 规划器正则匹配顺序
- **修复方式**：改用 `re.findall` 并过滤掉 `ISS-` 前缀后再提取目标客户编码。
- **用户学习检查**：已完成（用户掌握了受限 Agent 与普通聊天的核心边界、`AgentOrchestrator` 5 步硬限制以及先轨迹工具后提示词再前端的排障顺序）
- **用户确认**：已确认并指令启动 M6（2026-12-03）
- **下一里程碑**：M6 — 评测、双人复核与质量门禁

---

## M6 — 评测、双人复核与质量门禁

- **状态**：待用户验收（Alembic 0004 迁移、29 项 pytest、6 项 Vitest + 构建、PostgreSQL 实库 Mock 20/20 与 TokenHub 多轮回归评测均已实测）
- **日期**：2026-12-03
- **本次目标**：实现 `evals/golden-set.json` 20 条案例自动运行、B1–B5 零容忍发布阻断门禁、领域/产品双人复核与分歧裁决（绝不取平均分掩盖分歧），并将 `#evaluation` 接入真实后端与版本回归对比。
- **完成内容**：
  - 新增 `EvaluationRun`、`EvaluationCaseResult`、`HumanReview`、`ReviewAdjudication` ORM 模型及 Alembic 迁移 `0004_m6_evaluations`；
  - 实现 `backend/app/services/evaluation_service.py`、`backend/app/schemas/evaluations.py` 与 `backend/app/api/v1/evaluations.py`（5 个评测/复核/裁决端点 + 角色守卫）；
  - 实现 `evals/golden-set.json` 校验与 B1–B5 零容忍阻断检查，报告强制输出“能证明什么”和“不能证明什么”（明确标注 M0b 访谈待校准状态）；
  - 升级前端 `frontend/src/pages/EvaluationPage.tsx`：支持一键触发 Mock/TokenHub 评测、版本回归对比、逐案 B1–B5 检查明细、双人复核意见提交及分歧最终裁决；
  - 在真实 TokenHub 回归测试中发现并修复了 3 个真实工程缺陷：`C20` 策略分类、`response_format` 与首轮 tool-calling 冲突、`EVD-xxx` 引用规范化为 `source_ref`（修复后单独实测 `C08` 实时通过，8 条带引用事实全部命中）。
- **变更文件**：
  - `backend/app/models/{__init__.py, domain.py}`、`backend/alembic/versions/0004_m6_evaluations.py`、`backend/app/scripts/seed.py`
  - `backend/app/schemas/evaluations.py`、`backend/app/services/{evaluation_service.py, agent_orchestrator.py, llm_client.py}`
  - `backend/app/api/v1/{deps.py, evaluations.py}`、`backend/app/main.py`、`backend/tests/test_evaluations.py`
  - `frontend/src/types/api.ts`、`frontend/src/api/client.ts`、`frontend/src/pages/EvaluationPage.tsx`、`frontend/src/{App.tsx, App.test.tsx}`
  - `specs/001-support-issue-insight/tasks.md`
- **验证命令**：
  - `cd backend; .\.venv\Scripts\alembic.exe upgrade head`
  - `cd backend; $env:LLM_MODE="mock"; .\.venv\Scripts\pytest.exe -v`
  - `npm --prefix frontend test; npm --prefix frontend run build`
  - PostgreSQL 实库跑测：`run_m6_evals.py`、`run_m6_live_v101.py`、`run_m6_live_v102.py`、`run_m6_live_v103.py` 及 `C08` 实时复测
- **验证结果**：
  - `pytest`：**29 passed**（6.92s，含 20 案例跑测、95% 准确率仍因 1 条阻断被 `blocked`、双人分歧保留与 `fail` 阻断测试）；
  - `Vitest`：**6 passed**（4.05s）；`vite build`：通过（963ms）；
  - PostgreSQL 实库跑测记录：
    - `eval-de5364206b36`（Mock 基线）：`20/20 pass`，`blockers=0`；
    - `eval-63427acaf443`（Live TokenHub `v1.0.0`）：`19/20 blocked`（暴露 `C20` 分类偏差）；
    - `eval-3b8514a42cde`（Live TokenHub `v1.0.3`）：`19/20 blocked`（修复 `C03`/`C10`/`C14`/`C20`，暴露 `C08` 使用 `EVD-xxx` 引用被过滤）；
    - 修复 `EVD-xxx -> source_ref` 映射后，实时单测 `C08`：`completed`，`facts=8`，`cited=5`，`(True, True, True, 'none')`。
- **已知限制**：
  - 真实外部用户一手访谈（M0b）暂缺，已完成 **Plan B 第一支柱**（15 条真实公开工单归因分析 `docs/research/public-issue-analysis.md` + `public-issues.csv` 及第 7 节 ProofDesk 反哺映射）；所有评测报告均继续诚实标注“尚未经外部真实企业 FAE 一手访谈校准”，待 M7a 后补齐 Plan B 第二支柱（可用性实测）；
  - 尚未完成 M7a（轻量登录态、API 限流与脱敏、线上部署）与 M7b（演示视频、Case Study 与简历声明审计）。
- **发现问题**：
  - `deepseek-v4.1-flash-1017` 在首轮带 `response_format=json_object` 时偶尔跳过工具调用，且部分回答在 `source_refs` 中填写了证据主键 `EVD-001` 而非 `source_ref`。
- **根因层次**：`LLMClient` 请求载荷构造与 `AgentOrchestrator` 引用规范化层
- **修复方式**：仅在无 `tools` 汇总调用时启用 `response_format=json_object`，并在编排器中建立当次运行 `EVD-xxx -> source_ref` 规范映射（不放宽任何真实引用校验）。
- **用户学习检查**：已完成（已掌握自动检查与领域/产品双人复核三层分工、95% 准确率仍因 B1–B5 阻断的原因及先数据工具后提示词再评测的排查顺序）
- **用户确认**：已确认通过 M6 并指令启动 M7a（2026-12-04）
- **下一里程碑**：M7a — 安全、CI 与线上部署（并行推进 M0b / Plan B）

---

## M7a — 安全、CI 与线上部署

- **状态**：待用户验收（Ruff 0 错误、34 项 pytest、TS lint、7 项 Vitest + build、一键初始化脚本及真实浏览器 Playwright E2E 全链路通过）
- **日期**：2026-12-04
- **本次目标**：实现轻量三角色切换与后端强权限校验、全链路脱敏与审计日志、请求体限制与滑动窗口 API 限流、Token/成本统计面板、三阶段 GitHub Actions CI（含 Playwright E2E）、一键初始化演示脚本及生产容器与云部署蓝图。
- **完成内容**：
  - 建立 `backend/app/core/security.py`：预设 `support_engineer` / `product_manager` / `reviewer` 三角色权限矩阵，自动脱敏 API Key（`sk-***REDACTED***`）、Bearer Token、数据库密码、邮箱与手机号，提供脱敏日志过滤器 `RedactingLogFilter`、64KB 请求体上限与 60s 滑动窗口限流器（`read` / `write` / `agent` 三档，超限返回 HTTP `429` 与 `Retry-After`）；
  - 建立 `backend/app/services/system_ops.py` 与 `backend/app/api/v1/system.py`（`/api/v1/system/session`、`/api/v1/system/audit-logs`、`/api/v1/system/usage-summary`），汇总 Live/Mock 调查次数、Token 消耗、预估美元成本、工具超时/越权拦截次数与安全策略状态，并在编排器增加 `tool_guard_triggered` 专项审计；
  - 前端新增侧边栏轻量演示角色切换器（自动注入 `X-Demo-Role` / `X-Demo-Actor` 请求头）与 `SystemGovernanceDrawer.tsx` 安全审计与成本监控弹窗；
  - 提供跨平台一键演示初始化脚本（`backend/app/scripts/init_demo.py`、`scripts/init-demo.ps1`、`scripts/init-demo.sh`）及生产部署全套配置（`backend/Dockerfile`、`backend/docker-entrypoint.sh`、`frontend/Dockerfile`、`frontend/nginx.conf`、`docker-compose.prod.yml`、`render.yaml`、`frontend/vercel.json`、`docs/deployment-guide.md`）；
  - 升级 `.github/workflows/ci.yml` 为三作业门禁（`backend-lint-and-test` 含 Ruff + Mock `pytest`、`frontend-lint-test-build` 含 TS lint + Vitest + Vite build、`e2e-playwright` 含 PostgreSQL 15 服务容器 + `init_demo` + 真实浏览器 Playwright 冒烟）。
- **变更文件**：
  - `backend/{requirements.txt, pyproject.toml, Dockerfile, docker-entrypoint.sh}`
  - `backend/app/{main.py, core/config.py, core/db.py, core/security.py, schemas/system.py, services/system_ops.py, services/agent_orchestrator.py, services/evidence_actions.py, services/evaluation_service.py, services/read_insights.py, api/v1/deps.py, api/v1/system.py, api/v1/investigations.py, api/v1/issues.py, scripts/init_demo.py}`
  - `backend/alembic/env.py`、`backend/tests/{test_security_and_ops.py, test_evaluations.py, test_evidence_actions.py, test_metrics_and_seed.py}`
  - `frontend/{package.json, vite.config.ts, playwright.config.ts, Dockerfile, nginx.conf, vercel.json, e2e/smoke.spec.ts}`
  - `frontend/src/{types/api.ts, api/client.ts, components/SystemGovernanceDrawer.tsx, App.tsx, pages/EvaluationPage.tsx, styles.css, App.test.tsx}`
  - `scripts/{init-demo.ps1, init-demo.sh}`、`docker-compose.prod.yml`、`render.yaml`、`.env.example`、`.github/workflows/ci.yml`
  - `docs/{deployment-guide.md, progress-log.md, research/public-issue-analysis.md, research/public-issues.csv}`、`specs/001-support-issue-insight/{openapi.yaml, tasks.md}`
- **验证命令**：
  - `.\backend\.venv\Scripts\ruff.exe check backend`
  - `$env:LLM_MODE="mock"; .\backend\.venv\Scripts\pytest.exe backend -v`
  - `npm --prefix frontend run lint`、`npm --prefix frontend test`、`npm --prefix frontend run build`
  - `.\scripts\init-demo.ps1`（本地 PostgreSQL 实库迁移 + 种子重建 + 20 案基线评测）
  - 真实浏览器 Playwright E2E（FastAPI `:8000` + PostgreSQL `:5432` + Vite preview `:4173` + `npx playwright test`）
  - 仓库全文件密钥泄露扫描与 `.gitignore` 规则核验
- **验证结果**：
  - `ruff check backend`：**All checks passed! (0 errors)**
  - `pytest`（Mock 模式）：**34 passed**（7.52s）
  - 前端 `lint`：**0 errors**；`Vitest`：**7 passed**（973ms）；`vite build`：**通过**（917ms）
  - `init-demo.ps1`：成功迁移至 `head`、写入 30 客户 / 300 设备 / 510 工单 / 8 问题簇并生成 `20/20 pass` 基线评测报告（日志自动隐藏数据库密码）
  - `Playwright E2E`：**1 passed**（4.8s，完整走通 `#overview` -> 角色切换 -> `#issues` -> `#investigation` 轨迹 -> 安全审计弹窗 -> `#evaluation` 门禁）
  - 密钥扫描：全仓非忽略文件真实 API Key 命中数为 **0**
- **已知限制**：
  - 云端公网域名（如 Render / Vercel）需由用户将仓库推送至个人 GitHub 并在平台控制台注入 `LLM_API_KEY` 后生成公网 URL（仓库内已完成全部蓝图与 `docs/deployment-guide.md` 指引，不在本地擅自代替用户注册外部云账号）；
  - Plan B 第二支柱（5–6 人限时可用性测试）与 M7b（演示视频、Case Study、简历声明逐条审计）待 M7a 确认后推进。
- **发现问题**：
  1. `SystemOpsService.get_usage_summary` 初版未透传 `request.app.state.settings`，导致自定义 `Settings` 单测读取了默认单价；
  2. `ruff` 检出 M2–M6 遗留的 11 处未使用导入（`F401`）与 1 处单字母变量名 `l`（`E741`）。
- **根因层次**：路由依赖透传层 & 静态代码规范层
- **修复方式**：在 `/api/v1/system/usage-summary` 透传 `request.app.state.settings`，并清理全部未使用导入与单字母循环变量。
- **用户学习检查**：已完成（用户掌握后端环境变量密钥与 `VITE_*` 公开变量的安全区别，并理解前端能打开但后端未连接时需查浏览器 Network/CORS 与后端启动/`/health`；两个文件对应关系由助手补充确认）
- **用户确认**：已确认（2026-12-04；代码已推送至 https://github.com/LIU132578/ProofDesk，用户明确不需要真实公网部署）
- **下一里程碑**：M7b — 作品集与简历声明审计

---

## M7b — 作品集与简历声明审计

- **状态**：待用户验收（演示录制脚本、Case Study 与量化声明逐条审计台账已完成并校验通过）
- **日期**：2026-12-04
- **本次目标**：交付 3–5 分钟端到端演示录制脚本、完整项目 Case Study，并对 README、Case Study 与拟写简历中的每一条量化声明执行逐条证据审计。
- **完成内容**：
  - 编写 `docs/demo-script.md`：提供 4 分 15 秒标准演示分镜脚本与口播词，覆盖 `#overview`/`#releases` 小样本警示、`#issues` HTTP `422` 拦截与高风险二次确认、`#investigation` 白名单轨迹与拒答、三角色权限隔离与审计抽屉、`#evaluation` B1–B5 门禁与双人分歧留痕；
  - 编写 `docs/case-study.md`：系统整理 15 条公开工单实证对设计的影响、架构取舍、Mock `20/20 pass` 基线、TokenHub `deepseek-v4.1-flash-1017` 真实回归抓出的 3 项工程缺陷（`C20` 分类、`response_format` 冲突、`EVD-xxx -> source_ref`）与诚实局限；
  - 编写 `docs/resume-claim-audit.md`：提供 AI PM / 技术解决方案 / 精简通用 3 套已过审简历草案，以及 8 项核心量化声明的 6 维逐条审计台账（证据文件 / 样本量 / 测量方法 / 是否模拟数据 / 审计结论）与简历禁区对照表；
  - 同步更新 `README.md` 文档导航与 `specs/001-support-issue-insight/tasks.md` 进度。
- **变更文件**：
  - `docs/demo-script.md`
  - `docs/case-study.md`
  - `docs/resume-claim-audit.md`
  - `README.md`
  - `specs/001-support-issue-insight/tasks.md`
  - `docs/progress-log.md`
- **验证命令**：
  - PowerShell 相对路径链接完整性检查（扫描 `README.md`、`docs/demo-script.md`、`docs/case-study.md`、`docs/resume-claim-audit.md` 全部 `./` 与 `../` 链接）
  - 仓库敏感密钥扫描（`sk-` 模式匹配）
- **验证结果**：
  - 所有相对文档链接 100% 解析到仓内真实文件（`MissingLinks: 0`）；
  - 全仓扫描无敏感密钥泄露（`SecretHits: 0`）。
- **已知限制**：
  - `docs/demo-script.md` 为录制脚本与口播词，实际屏幕录制视频文件需用户本人在本地运行 `init-demo.ps1` 后录制（或结合 M0b Plan B 第二支柱 5–6 人可用性测试后一并作为作品集附件）；
  - 真实企业客户一手 FAE 访谈尚未开展，所有文档均严格保留该诚实说明，未做商业效果外推。
- **发现问题**：
  - 无代码或规范冲突问题；通过第 20 节逐条审计确认简历、README 与 Case Study 无一处无依据量化声明。
- **根因层次**：作品集交付与真实性审计层
- **修复方式**：全部声明均显式绑定仓内真实证据路径及“真实公开工单 / 确定性合成种子 / 自动化验证”属性标签。
- **用户学习检查**：待完成（确认所有量化口径都能指回仓内对应文件）
- **用户确认**：待用户确认收尾
- **下一里程碑**：项目 v0 全里程碑收官（后续可选：按 `docs/demo-script.md` 录屏 + 5–6 人 Plan B 可用性测试）
