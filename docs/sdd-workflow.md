# ProofDesk 规范驱动开发流程（SDD Workflow）

版本：1.0.0  
日期：2026-12-02

---

## 1. 为什么采用 SDD（Spec-Driven Development）

在 AI 辅助开发中，最大的风险不是“写不出代码”，而是：
- 需求与口径未冻结，导致前端、后端、数据库与 Agent 各自一套字段和指标；
- 模型输出看起来合理，但开发者缺乏客观标准来验证对错；
- 每次报错都把整块代码交给 AI 重写，最终演变成无法定位根因的黑盒。

SDD 要求：**规范（Spec / Data Model / OpenAPI / Golden Set）先于实现，验证先于放行，人始终掌控最终判断。**

## 2. 文档层级与单一事实来源（SSOT）

| 层级 | 文件路径 | 职责与权威性 |
|---|---|---|
| 原则层 | `.specify/memory/constitution.md` | 最高约束，所有规范与代码不得违反 |
| 产品层 | `docs/product-brief.md` | 用户、核心场景、范围边界与待验证假设 |
| 需求层 | `specs/001-support-issue-insight/spec.md` | P0/P1 用户故事、功能需求、非功能需求、验收标准 |
| 设计层 | `specs/001-support-issue-insight/plan.md` | 系统架构、分层数据流、技术路线、关键风险缓解 |
| 数据层 | `specs/001-support-issue-insight/data-model.md` | 实体表结构、约束、去重规则与确定性指标公式 |
| 契约层 | `specs/001-support-issue-insight/openapi.yaml` | HTTP 接口路径、请求参数、响应 Schema 与错误码 |
| 评测层 | `docs/evaluation.md` + `evals/golden-set.json` | 评测方法、20 条基线案例、双人复核规则与发布门禁 |
| 执行层 | `specs/001-support-issue-insight/tasks.md` + `docs/progress-log.md` | 里程碑拆分、任务跟踪与真实门禁记录 |

**冲突仲裁顺序**：`constitution.md` > `spec.md` > `data-model.md` > `openapi.yaml` > 代码实现。发现冲突时必须停止编码并走规范变更流程。

## 3. 里程碑推进协议

```text
M0a（规范冻结）──▶ M1（工程基建）──▶ M2（数据与指标）──▶ M3（读 API 与前端）
      │                                                           │
      └──▶ M0b（并行：真实用户访谈）─────────反哺修正──────────────▼
                                                    M4（证据调查与人工行动）
                                                                  │
                                                                  ▼
M7b（作品集与简历审计）◀── M7a（安全、CI 与部署）◀── M6（评测与复核）◀── M5（受限 Agent）
```

每个里程碑严格执行五步循环：
1. **A. 计划（Plan）**：<= 300 字说明目标、涉及文件、风险与验证方法，等待用户确认；
2. **B. 实施（Implement）**：按纵向切片做最小必要改动，不顺手重构无关模块；
3. **C. 验证（Verify）**：运行真实构建、测试、健康检查或固定数据复算，给出命令与真实输出；
4. **D. 教学与记录（Teach & Log）**：更新 `docs/progress-log.md`，给出本次最关键的 2–3 个排查点、用户实操命令与 3 个自检问题；
5. **E. 停止与门禁（Gate）**：明确宣布门禁“通过”或“未通过”，等待用户确认后方可进入下一里程碑。

## 4. 规范变更与评测保护规则

1. **变更触发条件**：凡改动用户可见行为、指标定义、表结构、API 字段、Agent 工具签名、高风险边界或门禁条件，必须同步更新对应规范文档。
2. **禁止反向篡改评测**：当实现未通过 Golden Set 时，优先排查数据 → 指标服务 → 工具 → 提示词/模型，**严禁降低评测标准或修改标准答案来“刷绿”**。
3. **决策留痕**：所有规范变更与跑偏恢复均需记录在 `docs/progress-log.md` 的对应里程碑或决策日志中，说明变更原因、受影响文件与回归验证结果。

## 5. 统一错误定位层级（从现象到根因）

遇到缺陷时，严禁直接让 Agent 大面积重写，必须按自上而下或自底向上分层定位：

`浏览器 UI` → `前端 API Client` → `FastAPI 路由` → `领域服务 / 确定性指标` → `PostgreSQL / Alembic 迁移` → `Agent 工具层` → `LLMClient / 提示词` → `评测 Runner` → `CI / 部署环境`
