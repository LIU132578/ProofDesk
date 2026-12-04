# ProofDesk 数据字典与确定性指标说明（M2）

版本：`1.0.0`  
指标版本：`metric_version = "v1.0.0"`  
固定种子：`SEED = 20261202`（锚点日期：`2026-12-01`）

---

## 1. 数据表清单与字段口径

> 完整 DDL 定义见 `backend/alembic/versions/0001_m2_core_tables.py` 与 `backend/app/models/domain.py`。

| 表名 | 业务含义 | 主键 | 关键外键 / 索引 | M2 固定种子行数 |
|---|---|---|---|---|
| `hardware_models` | 硬件型号主数据（`GW-400`、`GW-420-Pro`、`SN-210`） | `id` | `UNIQUE(model_code)` | 3 |
| `customers` | 客户主数据（含 `enterprise` / `mid_market` / `smb` 分层） | `id` | `UNIQUE(customer_code)` | 30 |
| `firmware_releases` | 固件版本与部署基数（含灰度 `fw-2.4.1-rc1`） | `id` | `FK(hardware_model_id)`, `UNIQUE(version)` | 5 |
| `devices` | 终端设备台账（300 台设备） | `id` | `IX(customer_id)`, `IX(firmware_release_id)` | 300 |
| `issues` | 问题簇定义（`ISS-001`..`ISS-008`） | `id` | `FK(hardware_model_id)` | 8 |
| `support_tickets` | 客户工单及 `incident_key` 去重标记 | `id` | `IX(incident_key)`, `IX(issue_id)`, `IX(reported_at)` | 510（含 82 条重复工单，428 条唯一事件） |
| `telemetry_aggregates` | 12 周设备级周遥测聚合（`2026-09-14` 至 `2026-11-30`） | `id` | `IX(week_start)`, `IX(device_id)`, `IX(firmware_release_id)` | 3,600（12 × 300） |
| `issue_evidences` | 可解析证据记录（用于确定性计算 `evidence_coverage`） | `id` | `IX(issue_id)`, `UNIQUE(source_ref)` | 20 |

---

## 2. 工单去重规则（`incident_key`）

- **格式**：`{customer_id}:{device_id}:{issue_id}:{YYYY-MM-DD}`（其中日期取 `reported_at` 的 UTC 日历日）。
- **判定顺序**：工单按 `(reported_at, issue_id, customer_id, device_id)` 确定性排序；每个 `incident_key` 首次出现时 `is_duplicate = false`，同一日同一客户同一设备同一问题再次提交的工单标记 `is_duplicate = true`。
- **指标约束**：`affected_customers`、`affected_devices` 与 `firmware_issue_rate` 的分子均强制过滤 `is_duplicate = false`，并使用 `COUNT(DISTINCT ...)`，确保重复工单及跨日同一设备多次报障均不会被重复计入影响设备数或客户数。

---

## 3. 五个确定性指标定义（`metric_version = "v1.0.0"`）

实现位置：[metrics.py](file:///d:/Desktop/桌面文件/数据台/backend/app/services/metrics.py)

| 指标 | 分子 | 分母 / 范围 | 边界与异常处理 |
|---|---|---|---|
| `affected_customers` | `COUNT(DISTINCT support_tickets.customer_id)`（条件：`issue_id`、`is_duplicate = false`、可选时间窗与 `tier`） | 同期活跃客户总数（`COUNT(customers.id)`，按可选 `tier` 过滤） | 无匹配返回 `0`；`start_date > end_date` 抛 `ValueError` |
| `affected_devices` | `COUNT(DISTINCT support_tickets.device_id)`（条件：`issue_id`、`is_duplicate = false`、可选时间窗/`firmware_version`/`tier`） | 目标范围部署设备总数（`COUNT(devices.id)`） | 未知 `issue_id` 返回 `0`；不因重复工单放大 |
| `reconnect_rate` | `SUM(telemetry_aggregates.reconnect_successes)` | `SUM(telemetry_aggregates.reconnect_attempts)` | 保留 4 位小数；**分母为 `0` 时返回 `null` 与 `denominator_zero=true`**（绝不返回 `0.0`） |
| `firmware_issue_rate` | 该固件版本下 `is_duplicate = false` 工单的 `COUNT(DISTINCT device_id)` | `firmware_releases.deployed_device_count` | 分母为 `0` 返回 `null`；**`deployed_device_count < 10` 触发 `low_sample_warning=true`** |
| `evidence_coverage` | 目标问题已覆盖的标准维度数（4 维：`ticket`、`telemetry`、`firmware_diff`、`kb_article_or_lab_repro`） | 固定 `4` | `< 0.50` → `insufficient`；`0.50–0.74` → `partial`；`>= 0.75` → `sufficient` |

---

## 4. `SEED = 20261202` 基准快照与一致性校验结果

在 PostgreSQL（`proofdesk-postgres`）执行两次 `reset_and_seed_database(seed=20261202)` 实测完全一致（`POSTGRES_REPEATABILITY: PASS`），关键复算基线如下：

| 维度 / 案例 | 实测数值（`metric_version = v1.0.0`） | 可核对原始 SQL 口径 |
|---|---|---|
| `ISS-001` 全量影响 | `affected_customers = 14 / 30`，`affected_devices = 73 / 300`，`reconnect_rate = 0.7688`，`firmware_issue_rate (fw-2.4.0) = 0.617`（58/94），`evidence_coverage = 1.0`（`sufficient`） | `SELECT COUNT(DISTINCT customer_id), COUNT(DISTINCT device_id) FROM support_tickets WHERE issue_id='ISS-001' AND NOT is_duplicate` |
| `ISS-001`（`2026-11-01` ~ `2026-11-15`） | `affected_customers = 13`，`affected_devices = 44`，`reconnect_rate = 0.7138`，`firmware_issue_rate = 0.4043` | 按 `reported_at` 与 `week_start` 日期区间复算 |
| `ISS-001`（`tier = enterprise`） | `affected_customers = 8 / 8` | `JOIN customers` 过滤 `tier = 'enterprise'` |
| `ISS-001`：`fw-2.4.0` vs `fw-2.3.1`（11 月重连率 & 固件问题率） | `fw-2.4.0`：`firmware_issue_rate = 0.617`（58/94），11 月 `reconnect_rate = 0.7113`（6681/9393）；`fw-2.3.1`：`firmware_issue_rate = 0.0727`（8/110），11 月 `reconnect_rate = 0.9904`（1346/1359） | 对比 `telemetry_aggregates` 11 月聚合与 `support_tickets` 去重设备数 |
| `ISS-001` 灰度版 `fw-2.4.1-rc1` | `affected_devices = 0 / 6`，`firmware_issue_rate = 0.0`，**`low_sample_warning = true`** | 部署总数 `< 10` 触发小样本警示 |
| `ISS-002`（部分证据） | `affected_customers = 27`，`affected_devices = 45`，`evidence_coverage = 0.5`（`partial`，缺 `firmware_diff` 与 `kb_article_or_lab_repro`） | `issue_evidences` 覆盖 `ticket`、`telemetry` |
| `ISS-005`（证据不足拒答样本） | `affected_customers = 4`，`affected_devices = 10`，`evidence_coverage = 0.25`（`insufficient`，仅 `ticket`） | `issue_evidences` 仅 `EVD-013` |
