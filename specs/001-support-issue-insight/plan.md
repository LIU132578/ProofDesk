# 架构与实施计划（Plan）— 001-support-issue-insight

版本：1.0.0  
日期：2026-12-02  
关联规范：`specs/001-support-issue-insight/spec.md`

---

## 1. 系统分层架构

ProofDesk 采用严格分层的单体全栈架构（前后端分离，后端内部按领域分层），确保每一层职责单一、可独立测试、出问题可快速定位：

```text
[Browser / React + TypeScript + Vite]
   │  Hash Router (#overview, #investigation, #issues, #customers, #releases, #evaluation)
   │  Typed API Client (支持显式 MOCK 演示开关，M3 起默认走真实 API)
   ▼  HTTP / JSON (OpenAPI 3.1)
[FastAPI Router Layer]  (/health, /api/v1/*, CORS, Role Check, Rate Limit)
   │
   ├──► [Deterministic Domain & Metric Services]  (M2/M3/M4 核心事实层)
   │       ├── MetricService (5 个确定性指标 + metric_version=v1.0.0)
   │       ├── Issue & EvidenceService (source_ref 解析、覆盖率、无证据阻断)
   │       └── ActionService (高风险二次确认、草稿生成、AuditLog)
   │
   ├──► [Constrained Agent Orchestrator]  (M5，仅消费确定性服务，禁止直写 SQL)
   │       ├── ToolRegistry Allowlist (4 个严格 Schema 工具 + 超时 + 结果截断)
   │       ├── Loop Guard (max_steps=5、重复参数拦截、停止原因判定)
   │       ├── Output Validator (Pydantic 校验 facts/inference/recommendation + 引用校验)
   │       └── LLMClient Adapter (TokenHub OpenAI-compatible 接入 + Mock/Replay 测试模式)
   │
   └──► [Evaluation & Review Runner]  (M6)
           ├── GoldenSetRunner (加载 evals/golden-set.json，执行自动检查与阻断判定)
           └── ReviewService (Domain/Product 双人复核、分歧识别与最终裁决)
   │
   ▼  SQLAlchemy 2.x + Alembic
[PostgreSQL]  (Docker Compose 本地开发，或经确认连接 Supabase/Neon 开发库)
```

---

## 2. 仓库目标目录结构（自 M1 起建立）

```text
D:\Desktop\桌面文件\数据台\
├── .specify/
│   └── memory/
│       └── constitution.md
├── docs/
│   ├── product-brief.md
│   ├── sdd-workflow.md
│   ├── evaluation.md
│   ├── interview-guide.md
│   └── progress-log.md
├── specs/
│   └── 001-support-issue-insight/
│       ├── spec.md
│       ├── plan.md
│       ├── data-model.md
│       ├── openapi.yaml
│       └── tasks.md
├── evals/
│   └── golden-set.json
├── frontend/                     # M1 创建：React + TypeScript + Vite + Vitest + Playwright
│   ├── src/
│   │   ├── api/                  # M3：类型安全 API Client + 显式 mock 开关
│   │   ├── pages/                # 6 个核心页面
│   │   ├── components/
│   │   └── types/
│   └── package.json
├── backend/                      # M1 创建：FastAPI + SQLAlchemy + Alembic + pytest
│   ├── app/
│   │   ├── main.py               # FastAPI 入口、CORS、健康检查、中间件
│   │   ├── core/                 # config, db, security(M7a), logging
│   │   ├── models/               # M2：SQLAlchemy ORM 模型
│   │   ├── schemas/              # Pydantic 请求/响应 Schema（与 OpenAPI 对齐）
│   │   ├── services/             # M2–M6：metrics, issues, evidence, actions, agent, evals
│   │   ├── api/v1/               # 路由模块
│   │   └── scripts/              # M2：固定种子 seed 生成器
│   ├── alembic/                  # M2：数据库迁移脚本
│   ├── tests/                    # pytest（单元测试、契约测试、Agent Mock/Replay 测试）
│   └── requirements.txt
├── docker-compose.yml            # M1：PostgreSQL 本地开发依赖
├── .env.example                  # M1：环境变量模板（不含真实密钥）
└── .github/workflows/ci.yml      # M1 规划 / M7a 完善：CI 自动化门禁
```

---

## 3. 关键技术决策与原理

### 3.1 为什么核心指标全部放在后端 `MetricService`？
- **单一口径**：看板卡片、列表、详情页与 Agent 工具均调用同一个 `MetricService`，彻底消除“看板显示 12 家客户、AI 回答说 15 家客户”的口径漂移。
- **可审计**：所有查询返回 `time_window`、`data_freshness` 与 `metric_version`（当前 `v1.0.0`），便于回归测试与排障。

### 3.2 `LLMClient` 抽象层与 TokenHub 接入策略（M5）
- 通过环境变量注入配置：`LLM_PROVIDER=tokenhub`、`LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`、`LLM_MODE=live|mock|replay`。
- `live` 模式对接用户提供的 TokenHub OpenAI 兼容接口，使用标准 Function/Tool Calling 与结构化输出校验；
- `mock` / `replay` 模式读取本地确定性录制夹具，保证 `pytest` 与 GitHub Actions CI 在无网络、零费用下 100% 稳定可复现。

### 3.3 高风险行动双重校验（M4 + M7a）
- 前端：点击高风险行动（`risk_level == "high"`）弹出二次确认框，强制输入理由并勾选风险知情确认；
- 后端：即便绕过前端直接请求 API，只要 `risk_level == "high"` 且 `status == "accepted"`，必须同时校验 `second_confirmed is True`、`len(decision_reason.strip()) >= 5`、关联证据非空且当前角色具备权限，否则拒绝并记录失败审计日志。

### 3.4 前端分阶段接入策略（防止 M3 越界）
- **M1**：搭建 6 页导航骨架（哈希路由 `#overview`、`#investigation`、`#issues`、`#customers`、`#releases`、`#evaluation`）与健康检查联调；
- **M3**：将 `#overview`、`#issues`、`#customers`、`#releases` 切换到真实后端只读 API；`#investigation` 与 `#evaluation` 保留显式的“演示模式 / 待接入”横幅，不在 M3 擅自改造；
- **M4**：补齐问题详情的证据链、证据强度/覆盖率、行动建议与高风险二次确认 UI；
- **M5**：将 `#investigation` 接入真实受限 Agent API 并渲染工具调用轨迹；
- **M6**：将 `#evaluation` 接入真实评测运行、双人复核与版本回归对比 API。

---

## 4. 主要风险与缓解措施

| 风险 | 影响层级 | 缓解策略 |
|---|---|---|
| Windows 本地未装 Python 或 Docker Desktop 导致 M1 阻塞 | 环境层 | M1 前确认安装 Python 3.11+；Docker 不可用时经用户确认允许 `.env` 直连云端开发 PostgreSQL（Supabase/Neon） |
| 无真实访谈导致需求停留在内部假设 | 产品层 | M0a 冻结工程规范，M0b 并行开展 5 次硬件技术支持访谈，并在 M4/M6 节点回填修正 |
| LLM 幻觉或输出格式漂移 | Agent 层 | 禁止模型算指标；工具白名单 + Pydantic Schema 强校验 + 无引用自动拦截 + Golden Set 阻断门禁 |
| CI 依赖真实 LLM 造成不稳定与费用 | 测试/CI 层 | 强制 `LLM_MODE=mock` 运行 CI，真实 TokenHub 仅用于 M6 评测与在线演示 |
