# ProofDesk 会话交接与进度备忘（2026-12-03 日终总结）

本文件用于持久化保存截至 **2026-12-03** 的全部开发进展、实测数据、关键技术修复与下一步衔接指引，确保下次无论在当前会话还是新开任意 Agent 会话都能无缝继续。

---

## 1. 当前总体进度（M0a–M6 全部实现并验证，待启动 M7a）

| 里程碑 | 状态 | 核心交付与实测结果 |
|---|---|---|
| **M0a — 规范与范围冻结** | ✅ **已通过** | 宪章、Product Brief、Spec、Plan、Data Model、OpenAPI、Golden Set（20 案）全套基线冻结。 |
| **M0b — 真实用户访谈 / Plan B** | ⏳ **并行待办** | 已在 `docs/interview-guide.md` 就绪；今天已讨论访谈意义及“不造假 Plan B”（1–2 位 FAE 交流 + 15 条公开固件回归工单分析 + M7a 上线后 6 人限时可用性实测）。 |
| **M1 — 工程基础设施** | ✅ **已通过** | Git 初始化、`.gitignore`、`frontend/`、`backend/`、`docker-compose.yml`（`postgres:15` healthy）、CI 草案。 |
| **M2 — 数据与确定性指标** | ✅ **已通过** | Alembic `0001`、`SEED=20261202`（3 型号/30 客户/300 设备/5 固件/510 工单含 82 重复/3600 周遥测/8 问题簇/20 证据）、5 个 `MetricService` 指标（`v1.0.0`）、`docs/data-dictionary.md` 及快照回填。 |
| **M3 — 读 API 与前端接入** | ✅ **已通过** | `/issues`、`/issues/{id}`、`/customers`、`/releases` 与前端 4 页接入（含加载/空/部分数据/403/404/500 状态及显式演示开关）。 |
| **M4 — 证据调查与人工行动** | ✅ **已通过** | Alembic `0002`、`ActionRecommendation` & `AuditLog`、10 条行动种子、`source_ref` 真实表解析、无证据 422 拦截、高风险二次确认与 `auto_submitted=false` 摘要草稿。 |
| **M5 — 受限调查 Agent** | ✅ **已通过** | Alembic `0003`、`InvestigationRun`/`Step`、4 个白名单工具（5s 超时/防重复/防未注册）、最多 5 步编排、TokenHub `deepseek-v4.1-flash-1017` 实库联调 + `Mock` CI 模式、`#investigation` 页面与轨迹面板。 |
| **M6 — 评测、双人复核与门禁** | ✅ **技术与学习检查均通过（待确认启动 M7a）** | Alembic `0004`、20 案 Golden Set 自动检查与 B1–B5 零容忍阻断、领域/产品双人复核与分歧裁决留痕、`#evaluation` 页面接入真实后端与版本回归对比。 |
| **M7a — 安全、CI 与线上部署** | ⏸️ **等待指令启动** | 下一步待做：轻量角色切换、审计查看、限流脱敏、CI 强化（含 Playwright）、部署配置与一键演示初始化脚本。 |
| **M7b — 作品集与简历审计** | ⏸️ **待 M7a 后启动** | 3–5 分钟演示视频、案例研究（Case Study）与简历/README 量化声明逐条审计。 |

---

## 2. 最新实测基线数据（截至 2026-12-03 收工）

- **后端全量测试（Mock 模式）**：`cd backend; $env:LLM_MODE="mock"; .\.venv\Scripts\pytest.exe -v` → **29 passed**（6.92s）。
- **前端测试与构建**：
  - `npm --prefix frontend test` → **6 passed**（4.05s）
  - `npm --prefix frontend run build` → **通过**（`tsc -b && vite build`，963ms）
- **Alembic 迁移版本**：当前库已升级至 `0004_m6_evaluations`（`0001` → `0002` → `0003` → `0004`）。
- **PostgreSQL 实库 Golden Set 评测留痕（`evaluation_runs` 共 5 条历史记录）**：
  1. `eval-de5364206b36`（Mock 基线 `v1.0.0`）：**20/20 `pass`**（`blockers=0`）
  2. `eval-63427acaf443`（Live TokenHub `deepseek-v4.1-flash-1017`，`v1.0.0`）：**19/20 `blocked`**（准确捕获 `C20` 策略分类偏差，验证了 95% 仍阻断门禁）
  3. `eval-d44fd26b4dab`（Live TokenHub `v1.0.1`）：**17/20 `blocked`**（暴露出 `response_format=json_object` 与首轮 tool-calling 冲突及 `denominator_zero` 拒答缺口）
  4. `eval-63810e888fe7`（Live TokenHub `v1.0.2`）：**19/20 `blocked`**（`C03`/`C10`/`C14`/`C20` 全部转正，暴露 `C08` 总结轮空返回）
  5. `eval-3b8514a42cde`（Live TokenHub `v1.0.3`）：**19/20 `blocked`**（暴露 `C08` 在 `source_refs` 中填写 `EVD-001` 主键而非 `source_ref`）
  - **收工前最终修复验证**：已在 `agent_orchestrator.py` 增加 `EVD-xxx -> source_ref` 当次运行规范映射与无 tools 总结轮重试；随后单独实时复测 `C08` 通过（`completed`，`facts=8`，`cited=5`，`(True, True, True, 'none')`），Mock 回归 `29 passed`。

---

## 3. 安全与环境备忘（重要）

1. **密钥安全**：TokenHub 配置（`LLM_BASE_URL=https://tokenhub.tencentmaas.com/v1`、`LLM_MODEL=deepseek-v4.1-flash-1017`、`LLM_API_KEY`）仅保存在本地被 `.gitignore` 忽略的 `.env` 文件中，**严禁将真实 Key 提交到任何 Git 文件或文档**；建议项目演示完成后去 TokenHub 控制台轮换一次 Key。
2. **本机启动命令（Windows PowerShell）**：
   ```powershell
   # 1. 确保 PostgreSQL 容器健康运行（D:\Desktop\桌面文件\数据台）
   docker compose up -d; docker compose ps

   # 2. 终端 1：启动 FastAPI 后端（:8000）
   cd D:\Desktop\桌面文件\数据台\backend
   .\.venv\Scripts\Activate.ps1
   uvicorn app.main:app --reload

   # 3. 终端 2：启动 Vite 前端（:5173）
   cd D:\Desktop\桌面文件\数据台\frontend
   npm run dev
   ```
3. **测试与 CI 规范**：运行 `pytest` 前确保 `$env:LLM_MODE="mock"`，避免自动测试消耗真实 Token 或因外网抖动失败。

---

## 4. 下次继续开发衔接指南（启动 M7a）

1. 如果在**当前对话**继续：直接发送 **“确认 M6 通过，开始 M7a”**（并可附带说明部署偏好：如先完善 Docker/云端部署模板，还是直接对接 Vercel + Render + Supabase）。
2. 如果**新开 Agent 会话**继续：
   - 先发 `PROOFDESK_AGENT_DEVELOPMENT_PROMPTS.md` 第四节“总控提示词”（将 `<PROJECT_ROOT>` 替换为 `D:\Desktop\桌面文件\数据台`）；
   - 让 Agent 读取 `.specify/memory/constitution.md`、`docs/progress-log.md`、`docs/session-handoff.md` 和 `specs/001-support-issue-insight/tasks.md`；
   - 再发“第十三节 M7a 提示词”即可直接从 **M7a** 继续。
