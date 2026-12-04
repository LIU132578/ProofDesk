# ProofDesk 部署与故障定位指南（M7a Runbook）

本指南覆盖 **一键演示初始化**、**全栈 Docker 生产编排** 与 **云端公网部署（Render / Vercel + PostgreSQL）**，并提供从日志独立定位部署故障的标准排障手册。

> **安全红线**：严禁将真实 `LLM_API_KEY`（TokenHub 密钥）或生产数据库密码提交到 Git 仓库、写入 `Dockerfile` 或放入以 `VITE_` 开头的前端环境变量中。

---

## 1. 一键初始化/重建演示数据（支持反复幂等执行）

无论本地还是云端数据库，只需一条命令即可自动完成 **Alembic 迁移到最新版本 + 重置并导入固定种子（`SEED=20261202`）+ 生成 20 条 Golden Set Mock 基线报告**：

### Windows PowerShell
```powershell
.\scripts\init-demo.ps1
```

### Linux / macOS / 云端容器 Shell
```bash
sh ./scripts/init-demo.sh
```

验证预期输出：
- `customers: 30`, `devices: 300`, `tickets: 510`（含 82 条重复工单）, `issues: 8`
- `baseline_evaluation`: `auto_pass_count: 20`, `release_gate_status: 'pass'`

---

## 2. 方案 A：全栈 Docker 生产容器一键部署（VPS / 云主机 / 本地生产验证）

仓库根目录提供了完整的 [docker-compose.prod.yml](../docker-compose.prod.yml)（包含 `postgres:15`、非 root 运行的 `backend` 与 Nginx 静态托管 `frontend`）：

```bash
# 在项目根目录准备环境变量（按需填入真实 LLM_API_KEY）
cp .env.example .env

# 构建并后台启动全栈服务（backend 容器首次启动会自动迁移并初始化演示数据）
docker compose -f docker-compose.prod.yml up -d --build

# 验证健康检查
curl http://localhost:8000/health
curl http://localhost:8080/
```

---

## 3. 方案 B：免运维公网云部署（Render Blueprint 或 Vercel + Render + Supabase）

### 3.1 Render 一键 Blueprint 部署（前后端 + PostgreSQL 同平台）
1. 将代码推送到你的 GitHub 仓库（推送前运行 `git status` 确认 `.env` 未被追踪）；
2. 登录 Render → **New +** → **Blueprint** → 选择该仓库，Render 会自动识别根目录 [render.yaml](../render.yaml)；
3. 在弹出的未同步环境变量（`sync: false`）中填入：
   - `proofdesk-api` 的 `LLM_API_KEY`：填入你的 TokenHub API Key（如暂不启用实时模型，可将 `LLM_MODE` 设为 `mock`）；
   - `proofdesk-api` 的 `CORS_ORIGINS`：填入前端域名（例如 `https://proofdesk-web.onrender.com`）；
   - `proofdesk-web` 的 `VITE_API_BASE_URL`：填入后端域名（例如 `https://proofdesk-api.onrender.com`）；
4. 部署完成后访问 `https://<your-api>.onrender.com/health` 返回 `{"status":"ok",...}` 即代表公网就绪。

### 3.2 前端单独部署到 Vercel（可选）
- 导入仓库并将 Root Directory 设为 `frontend`（自动识别 [vercel.json](../frontend/vercel.json)）；
- 在 Vercel Environment Variables 中配置 `VITE_API_BASE_URL=https://<your-api-domain>`、`VITE_ENABLE_MOCK=false`；
- 将 Vercel 生成的域名追加到后端 `CORS_ORIGINS` 环境变量并重启后端服务。

---

## 4. 部署故障定位速查表（按日志分层诊断）

当线上环境异常时，严格按 **“浏览器 Network → 前端构建变量 → 后端容器启动日志 → 数据库迁移状态”** 顺序定位：

| 故障现象 | 第一时间查看的位置 | 典型日志特征与根因 | 最小修复动作 |
|---|---|---|---|
| **前端页面打开 404** | Vercel / Render Static 构建日志与路由规则 | 构建产物目录填错（非 `dist`）或缺少 SPA rewrite | 确认输出目录为 `frontend/dist`，并保留 `/* -> /index.html` 重写 |
| **前端能打开（200），但右上角显示“后端状态：未连接”** | 浏览器 F12 → Console & Network 面板 | ① 请求发往了 `localhost:8000`（`VITE_API_BASE_URL` 未在构建时注入）；② Console 报 `CORS policy: No 'Access-Control-Allow-Origin'` | ① 修正前端 `VITE_API_BASE_URL` 并**重新触发前端构建**（Vite 在构建期静态替换该变量）；② 将前端真实域名加入后端 `CORS_ORIGINS` |
| **后端 `/health` 200，但业务接口 `/api/v1/issues` 返回 500** | 后端服务 stdout 日志（`proofdesk.security`） | `OperationalError: connection refused` 或 `UndefinedTable: relation "issues" does not exist` | 检查 `DATABASE_URL` 连通性与 SSL 参数，确认 `AUTO_INIT_DEMO=true` 或执行 `python -m app.scripts.init_demo` 完成迁移与种子入库 |
| **数据库连接串协议报错 `NoSuchModuleError: postgres`** | 后端启动 traceback | 云平台默认注入 `postgres://...` 而 SQLAlchemy 2.x 需要 `postgresql+psycopg://` | 已在 `app/core/config.py` 内置 `normalize_database_url()` 自动转换，确认部署提交包含最新代码 |
| **在线数据与本地数字不一致** | 对比 `/api/v1/issues` 返回的 `metric_version` 与后端日志 | 数据库残留旧手工测试脏数据或未用 `SEED=20261202` 重置 | 重新执行 `python -m app.scripts.init_demo --seed 20261202` 幂等重建标准基线 |
