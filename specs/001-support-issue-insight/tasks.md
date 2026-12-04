# 里程碑任务清单（Tasks）— 001-support-issue-insight

版本：1.0.0  
日期：2026-12-02

---

## M0a：规范与范围冻结（阻塞 M1）
- [x] 建立 `.specify/memory/constitution.md`
- [x] 建立 `docs/product-brief.md`、`docs/sdd-workflow.md`、`docs/evaluation.md`、`docs/interview-guide.md`
- [x] 建立 `specs/001-support-issue-insight/{spec.md, plan.md, data-model.md, openapi.yaml, tasks.md}`
- [x] 建立 `evals/golden-set.json`（20 条案例含标准答案、必要证据与失败条件）
- [x] 执行跨文件一致性校验并写入 `docs/progress-log.md`
- [x] 用户验收确认 M0a 门禁通过

## M0b：真实用户访谈 / Plan B 实证替代（与 M1–M6 并行，严禁伪造一手访谈）
- [ ] 约访真实硬件技术支持工程师 / FAE / 硬件 PM（若条件允许，按 `docs/interview-guide.md` 沉淀至 `docs/interviews/`）
- [x] **Plan B 第一支柱（行业痛点与证据链实证）**：完成 15 条跨生态真实公开固件升级断连工单归因分析与结构化台账（`docs/research/public-issue-analysis.md`、`docs/research/public-issues.csv`，严格 `7/5/3` 三分与 `D1–D4` 门槛）
- [x] 将公开工单实证发现反哺映射回 `spec.md` 与 `evals/golden-set.json`（见 `public-issue-analysis.md` 第 7 节）
- [ ] **Plan B 第二支柱（交互防误判可用性实测）**：待 M7a 演示环境就绪后，完成 5–6 人限时任务卡可用性测试并记录至 `docs/research/usability-test.md`

## M1：工程基础设施（需先确认本机 Python 3.11+ 与 PostgreSQL 方式）
- [x] 初始化 Git 仓库与 `.gitignore`
- [x] 从零搭建 `frontend/`（React + TypeScript + Vite + Vitest）与 6 页哈希路由导航框架
- [x] 创建 `backend/`（FastAPI + pytest）与 `/health`、`/api/v1/health`、CORS 配置
- [x] 添加 `docker-compose.yml`（PostgreSQL `postgres:15`）与 `.env.example`（容器已启动且 `healthy`）
- [x] 添加基础 CI 工作流草案并完成前后端联合启动验证

## M2：数据模型、种子数据与确定性指标
- [x] 依据 `data-model.md` 创建 SQLAlchemy 模型与 Alembic 迁移（含 `issue_evidences` 表以支撑 `evidence_coverage` 实库复算）
- [x] 实现固定随机种子（`SEED=20261202`）合成数据生成器（3 型号 / 30 客户 / 300 设备 / 5 固件 / 510 工单 / 12 周遥测 3600 条 / 8 问题簇）
- [x] 实现工单去重规则 `incident_key` 与 `is_duplicate`（82 条重复工单验证）
- [x] 实现 5 个确定性指标服务（`metric_version=v1.0.0`）及正常/边界单元测试（12 项 pytest 通过）
- [x] 验证空库迁移、同 seed 两次生成 100% 一致，并输出 `docs/data-dictionary.md` 与回填评测快照

## M3：读取 API 与前端接入
- [x] 按 `openapi.yaml` 实现 `GET /api/v1/issues`、`GET /api/v1/issues/{issue_id}`、`GET /api/v1/customers`、`GET /api/v1/releases`
- [x] 确保列表接口均返回 `time_window`、`data_freshness`、`metric_version`
- [x] 编写 API 契约测试与异常测试（17 项 pytest 通过）
- [x] 实现前端类型安全 API Client，并将问题概览、问题队列、客户影响、版本追踪切换到真实 API（保留显式 mock 开关；AI 调查与评测复核保留演示标记）
- [x] 补齐加载、空数据、部分数据、403/404/500 UI 状态（4 项 Vitest + build 通过）

## M4：证据调查与人工行动
- [x] 实现 `issue_evidences`、`action_recommendations`、`audit_logs` 模型与迁移（Alembic `0002_m4_actions_and_audit`）
- [x] 实现证据列表、证据强度、`evidence_coverage` 与 `source_ref` 可解析视图
- [x] 实现“无证据禁止可执行/已确认结论”后端强校验与测试（HTTP 422）
- [x] 实现高风险行动二次确认（前端弹窗 + 后端强校验 + 持久化 actor/timestamp/reason + AuditLog）
- [x] 实现“需要更多证据”状态与仅存草稿的调查摘要生成（`auto_submitted=false`）

## M5：受限调查 Agent（TokenHub 模型接入）
- [x] 抽象 `LLMClient`（环境变量接入 TokenHub `deepseek-v4.1-flash-1017` + `Mock` 测试模式）
- [x] 实现 4 个白名单工具（严格输入 schema、5 秒超时、大小截断、结构化错误）
- [x] 实现 `max_steps=5` 循环、重复/未注册工具拦截与停止原因判定
- [x] 持久化 `InvestigationRun` 与 `InvestigationStep`（Alembic `0003_m5_investigations`）
- [x] 强制结构化三分输出（`facts`、`inference`、`recommendation`）与无证据拒答
- [x] 前端 `#investigation` 接入真实 Agent 与“Agent 调查轨迹”组件
- [x] 编写工具选择、循环、超时、提示注入与拒答自动化测试（25 项 pytest + 6 项 Vitest 通过）

## M6：评测、双人复核与质量门禁
- [x] 实现 `evals/golden-set.json` 20 条案例自动运行与自动检查器（`EvaluationService`）
- [x] 实现 5 类发布阻断条件判定（B1–B5）与 `EvaluationRun` / `EvaluationCaseResult` 持久化（Alembic `0004_m6_evaluations`）
- [x] 实现领域复核、产品复核、分歧检测与最终裁决接口（保留分歧原貌，不取平均分）
- [x] 前端 `#evaluation` 接入真实评测数据、版本回归对比与“能证明/不能证明”说明（29 项 pytest + 6 项 Vitest + build 通过）

## M7a：安全、CI 与线上部署
- [x] 实现轻量演示角色登录/切换（`support_engineer` / `product_manager` / `reviewer`）与后端强制角色校验
- [x] 完善审计日志、输入长度限制、敏感字段脱敏、基础限流与 Token 成本统计
- [x] 配置 GitHub Actions（lint、build、pytest Mock/Replay、Vitest、关键 Playwright）
- [x] 提供全栈生产容器编排、Render/Vercel 部署蓝图与一键初始化演示数据脚本（本地 PostgreSQL + Playwright E2E 实测通过）

## M7b：作品集与简历声明审计
- [x] 完成 3–5 分钟端到端演示录制脚本与口播指南（`docs/demo-script.md`，待用户按脚本实录视频）
- [x] 撰写完整项目案例研究（`docs/case-study.md`，含真实样本量、TokenHub 回归排障实录与局限性）
- [x] 完成简历草案与 README/案例研究量化声明逐条审计（`docs/resume-claim-audit.md`）
