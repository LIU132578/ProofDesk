from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import random
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.models import (
    ActionRecommendation,
    AuditLog,
    Customer,
    Device,
    EvaluationCaseResult,
    EvaluationRun,
    FirmwareRelease,
    HardwareModel,
    HumanReview,
    InvestigationRun,
    InvestigationStep,
    Issue,
    IssueEvidence,
    ReviewAdjudication,
    SupportTicket,
    TelemetryAggregate,
)

DEFAULT_SEED = 20261202
ANCHOR_DATE = date(2026, 12, 1)
ANCHOR_DT = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)


def build_incident_key(
    customer_id: str,
    device_id: str,
    issue_id: str,
    reported_at: datetime,
) -> str:
    """Build deterministic deduplication key per customer/device/issue/calendar-day."""
    return f"{customer_id}:{device_id}:{issue_id}:{reported_at.date().isoformat()}"


@dataclass(frozen=True)
class SeedDataset:
    hardware_models: list[dict]
    customers: list[dict]
    firmware_releases: list[dict]
    devices: list[dict]
    issues: list[dict]
    support_tickets: list[dict]
    telemetry_aggregates: list[dict]
    issue_evidences: list[dict]
    action_recommendations: list[dict]

    def summary_counts(self) -> dict[str, int]:
        duplicate_tickets = sum(1 for t in self.support_tickets if t["is_duplicate"])
        return {
            "hardware_models": len(self.hardware_models),
            "customers": len(self.customers),
            "firmware_releases": len(self.firmware_releases),
            "devices": len(self.devices),
            "issues": len(self.issues),
            "support_tickets": len(self.support_tickets),
            "duplicate_tickets": duplicate_tickets,
            "unique_incident_tickets": len(self.support_tickets) - duplicate_tickets,
            "telemetry_aggregates": len(self.telemetry_aggregates),
            "issue_evidences": len(self.issue_evidences),
            "action_recommendations": len(self.action_recommendations),
        }


def generate_seed_dataset(seed: int = DEFAULT_SEED) -> SeedDataset:
    """Deterministically generate the full M2 synthetic dataset for a fixed seed."""
    rng = random.Random(seed)

    # 1. Hardware models (3)
    hardware_models = [
        {
            "id": "hm-gw400",
            "model_code": "GW-400",
            "name": "工业边缘网关 GW-400",
            "category": "industrial_gateway",
            "protocol_stack": "4G/Wi-Fi/MQTT",
            "created_at": datetime(2025, 3, 1, 0, 0, 0, tzinfo=timezone.utc),
        },
        {
            "id": "hm-gw420",
            "model_code": "GW-420-Pro",
            "name": "高密多模网关 GW-420-Pro",
            "category": "industrial_gateway",
            "protocol_stack": "5G/BLE/MQTT",
            "created_at": datetime(2025, 7, 15, 0, 0, 0, tzinfo=timezone.utc),
        },
        {
            "id": "hm-sn210",
            "model_code": "SN-210",
            "name": "低功耗无线传感节点 SN-210",
            "category": "sensor_node",
            "protocol_stack": "LoRaWAN/Sub-GHz",
            "created_at": datetime(2025, 9, 10, 0, 0, 0, tzinfo=timezone.utc),
        },
    ]

    # 2. Customers (30: 8 enterprise, 12 mid_market, 10 smb)
    regions = ["华东", "华南", "华北", "西南", "欧洲"]
    company_prefixes = [
        "华联智造", "东海储能", "南粤微网", "北辰电力", "锦江装备",
        "申城物流", "粤科传感", "京津热力", "巴蜀水务", "莱茵工控",
        "江淮精密", "岭南冷链", "燕山石化", "成渝轨交", "汉江风电",
        "浦江港口", "珠峰矿业", "齐鲁化工", "湘江冶金", "海西光伏",
        "天山油气", "吴越纺织", "荆楚医疗", "中原粮仓", "辽东重工",
        "滇南电网", "闽东船舶", "晋中煤炭", "皖南茶厂", "北疆农机",
    ]
    customers: list[dict] = []
    tier_plan = [("enterprise", 15)] * 8 + [("mid_market", 10)] * 12 + [("smb", 6)] * 10
    for idx in range(30):
        tier, device_quota = tier_plan[idx]
        customers.append(
            {
                "id": f"cust-{idx + 1:03d}",
                "customer_code": f"CUST-{idx + 1:03d}",
                "name": f"{company_prefixes[idx]}科技有限公司",
                "tier": tier,
                "region": regions[idx % len(regions)],
                "active_device_count": device_quota,
                "created_at": datetime(2025, 6, 1, 0, 0, 0, tzinfo=timezone.utc) + timedelta(days=idx * 3),
            }
        )

    # 3. Firmware releases (5)
    firmware_specs = [
        {
            "id": "rel-fw-2.2.8",
            "version": "fw-2.2.8",
            "hardware_model_id": "hm-gw400",
            "release_date": date(2026, 7, 15),
            "status": "deprecated",
            "changelog_summary": "旧版长期维护基线，修复串口缓存溢出与早期 LoRaWAN 心跳兼容性。",
            "target_count": 30,
        },
        {
            "id": "rel-fw-2.3.0",
            "version": "fw-2.3.0",
            "hardware_model_id": "hm-gw400",
            "release_date": date(2026, 8, 20),
            "status": "stable",
            "changelog_summary": "升级 TLS 会话复用与 OTA 差分校验模块。",
            "target_count": 60,
        },
        {
            "id": "rel-fw-2.3.1",
            "version": "fw-2.3.1",
            "hardware_model_id": "hm-gw400",
            "release_date": date(2026, 9, 25),
            "status": "stable",
            "changelog_summary": "稳定基线版本：优化弱网重连退避算法与内存回收。",
            "target_count": 110,
        },
        {
            "id": "rel-fw-2.4.0",
            "version": "fw-2.4.0",
            "hardware_model_id": "hm-gw400",
            "release_date": date(2026, 10, 28),
            "status": "degraded",
            "changelog_summary": "引入新 MQTT KeepAlive 心跳压缩与异步断连检测任务（疑与随机断连相关）。",
            "target_count": 94,
        },
        {
            "id": "rel-fw-2.4.1-rc1",
            "version": "fw-2.4.1-rc1",
            "hardware_model_id": "hm-gw400",
            "release_date": date(2026, 11, 22),
            "status": "canary",
            "changelog_summary": "候选修复版：回退 MQTT KeepAlive 定时器锁逻辑，当前仅 6 台灰度验证。",
            "target_count": 6,
        },
    ]

    # Build deterministic firmware pool of length 300
    firmware_pool: list[str] = []
    for spec in firmware_specs:
        firmware_pool.extend([spec["id"]] * spec["target_count"])
    rng.shuffle(firmware_pool)

    # Ensure canary fw-2.4.1-rc1 sits on GW-400 devices while non-GW400 devices get fw-2.3.1 / fw-2.3.0
    # Wait: assign hardware models first (210 GW-400, 45 GW-420-Pro, 45 SN-210),
    # and assign firmware_pool so canary & degraded only land on GW-400!
    model_pool = ["hm-gw400"] * 210 + ["hm-gw420"] * 45 + ["hm-sn210"] * 45
    rng.shuffle(model_pool)

    gw400_indices = [i for i, hm in enumerate(model_pool) if hm == "hm-gw400"]
    other_indices = [i for i, hm in enumerate(model_pool) if hm != "hm-gw400"]

    gw400_fw_pool = (
        ["rel-fw-2.4.1-rc1"] * 6
        + ["rel-fw-2.4.0"] * 94
        + ["rel-fw-2.3.1"] * 65
        + ["rel-fw-2.3.0"] * 30
        + ["rel-fw-2.2.8"] * 15
    )
    other_fw_pool = ["rel-fw-2.3.1"] * 45 + ["rel-fw-2.3.0"] * 30 + ["rel-fw-2.2.8"] * 15
    rng.shuffle(gw400_fw_pool)
    rng.shuffle(other_fw_pool)

    assigned_fw: list[str] = [""] * 300
    for pos, dev_idx in enumerate(gw400_indices):
        assigned_fw[dev_idx] = gw400_fw_pool[pos]
    for pos, dev_idx in enumerate(other_indices):
        assigned_fw[dev_idx] = other_fw_pool[pos]

    # 4. Devices (300)
    devices: list[dict] = []
    dev_idx = 0
    fw_counts: dict[str, int] = {spec["id"]: 0 for spec in firmware_specs}
    for cust in customers:
        for _ in range(cust["active_device_count"]):
            hm_id = model_pool[dev_idx]
            fw_id = assigned_fw[dev_idx]
            fw_counts[fw_id] += 1
            if fw_id == "rel-fw-2.4.0" and rng.random() < 0.35:
                dev_status = "intermittent"
            elif rng.random() < 0.04:
                dev_status = "offline"
            else:
                dev_status = "online"
            devices.append(
                {
                    "id": f"dev-{dev_idx + 1:04d}",
                    "device_sn": f"SN-{hm_id.split('-')[1].upper()}-{20260001 + dev_idx}",
                    "customer_id": cust["id"],
                    "hardware_model_id": hm_id,
                    "firmware_release_id": fw_id,
                    "status": dev_status,
                    "last_seen_at": ANCHOR_DT - timedelta(minutes=rng.randint(1, 240)),
                    "region": cust["region"],
                }
            )
            dev_idx += 1

    firmware_releases = [
        {
            "id": spec["id"],
            "version": spec["version"],
            "hardware_model_id": spec["hardware_model_id"],
            "release_date": spec["release_date"],
            "status": spec["status"],
            "changelog_summary": spec["changelog_summary"],
            "deployed_device_count": fw_counts[spec["id"]],
        }
        for spec in firmware_specs
    ]

    # 5. Issues (8)
    issues = [
        {
            "id": "ISS-001",
            "title": "fw-2.4.0 固件升级后多客户工业网关出现随机断连",
            "summary": "10 月底发布 fw-2.4.0 后，多家客户网关在 MQTT 保活周期内偶发断连重连失败。",
            "status": "investigating",
            "severity": "critical",
            "primary_symptom": "random_disconnect",
            "suspected_firmware_version": "fw-2.4.0",
            "hardware_model_id": "hm-gw400",
            "evidence_status": "sufficient",
            "first_seen_at": datetime(2026, 10, 30, 8, 30, 0, tzinfo=timezone.utc),
            "last_seen_at": datetime(2026, 12, 1, 10, 45, 0, tzinfo=timezone.utc),
        },
        {
            "id": "ISS-002",
            "title": "GW-420-Pro BLE 本地配网握手偶发超时",
            "summary": "现场工程师反馈部分 GW-420-Pro 蓝牙配网需重试 2–3 次才能建立连接。",
            "status": "investigating",
            "severity": "high",
            "primary_symptom": "ble_handshake_timeout",
            "suspected_firmware_version": "fw-2.3.1",
            "hardware_model_id": "hm-gw420",
            "evidence_status": "partial",
            "first_seen_at": datetime(2026, 10, 12, 9, 0, 0, tzinfo=timezone.utc),
            "last_seen_at": datetime(2026, 11, 29, 17, 20, 0, tzinfo=timezone.utc),
        },
        {
            "id": "ISS-003",
            "title": "SN-210 LoRaWAN 深度休眠唤醒后首帧丢包",
            "summary": "部分传感节点在休眠 6 小时唤醒后的首条上行数据包偶发未被基站确认。",
            "status": "open",
            "severity": "high",
            "primary_symptom": "sleep_wakeup_packet_loss",
            "suspected_firmware_version": "fw-2.3.0",
            "hardware_model_id": "hm-sn210",
            "evidence_status": "partial",
            "first_seen_at": datetime(2026, 10, 5, 11, 15, 0, tzinfo=timezone.utc),
            "last_seen_at": datetime(2026, 11, 28, 14, 10, 0, tzinfo=timezone.utc),
        },
        {
            "id": "ISS-004",
            "title": "GW-400 OTA 差分升级包校验失败并回退重试",
            "summary": "弱网环境下 fw-2.3.0 升级包分片校验偶发 CRC 失败并触发自动重试。",
            "status": "mitigated",
            "severity": "medium",
            "primary_symptom": "ota_crc_retry",
            "suspected_firmware_version": "fw-2.3.0",
            "hardware_model_id": "hm-gw400",
            "evidence_status": "sufficient",
            "first_seen_at": datetime(2026, 9, 18, 10, 0, 0, tzinfo=timezone.utc),
            "last_seen_at": datetime(2026, 11, 20, 16, 0, 0, tzinfo=timezone.utc),
        },
        {
            "id": "ISS-005",
            "title": "华南区部分网关夜间 NTP 校时偶发漂移告警",
            "summary": "少量工单提及设备夜间日志时间戳出现 3–5 秒偏差，目前缺少遥测与复现日志。",
            "status": "needs_more_evidence",
            "severity": "medium",
            "primary_symptom": "ntp_clock_drift",
            "suspected_firmware_version": None,
            "hardware_model_id": "hm-gw400",
            "evidence_status": "insufficient",
            "first_seen_at": datetime(2026, 11, 10, 3, 20, 0, tzinfo=timezone.utc),
            "last_seen_at": datetime(2026, 11, 27, 4, 10, 0, tzinfo=timezone.utc),
        },
        {
            "id": "ISS-006",
            "title": "GW-420-Pro 5G 模组跨基站切换上行延迟升高",
            "summary": "移动部署场景下基站切换瞬间上报延迟短暂超过 800ms。",
            "status": "open",
            "severity": "medium",
            "primary_symptom": "cellular_handover_latency",
            "suspected_firmware_version": "fw-2.3.1",
            "hardware_model_id": "hm-gw420",
            "evidence_status": "partial",
            "first_seen_at": datetime(2026, 10, 20, 13, 0, 0, tzinfo=timezone.utc),
            "last_seen_at": datetime(2026, 11, 26, 19, 30, 0, tzinfo=timezone.utc),
        },
        {
            "id": "ISS-007",
            "title": "SN-210 低温工况电池电压上报数值跳变",
            "summary": "零下 15 度环境电池 ADC 采样未滤波导致偶发低电量误报。",
            "status": "resolved",
            "severity": "low",
            "primary_symptom": "battery_adc_spike",
            "suspected_firmware_version": "fw-2.2.8",
            "hardware_model_id": "hm-sn210",
            "evidence_status": "sufficient",
            "first_seen_at": datetime(2026, 9, 8, 7, 45, 0, tzinfo=timezone.utc),
            "last_seen_at": datetime(2026, 11, 5, 9, 15, 0, tzinfo=timezone.utc),
        },
        {
            "id": "ISS-008",
            "title": "GW-400 断网缓存开启后本地 MQTT 队列磁盘告警",
            "summary": "长时间断网缓存未及时清理触发本地 Flash 容量 85% 阈值告警。",
            "status": "investigating",
            "severity": "high",
            "primary_symptom": "mqtt_disk_buffer_high",
            "suspected_firmware_version": "fw-2.4.0",
            "hardware_model_id": "hm-gw400",
            "evidence_status": "partial",
            "first_seen_at": datetime(2026, 11, 3, 15, 0, 0, tzinfo=timezone.utc),
            "last_seen_at": datetime(2026, 11, 30, 21, 0, 0, tzinfo=timezone.utc),
        },
    ]

    # Index device buckets for realistic ticket generation
    gw400_240_devs = [d for d in devices if d["firmware_release_id"] == "rel-fw-2.4.0"]
    gw400_231_devs = [d for d in devices if d["hardware_model_id"] == "hm-gw400" and d["firmware_release_id"] == "rel-fw-2.3.1"]
    gw400_230_devs = [d for d in devices if d["hardware_model_id"] == "hm-gw400" and d["firmware_release_id"] == "rel-fw-2.3.0"]
    gw400_228_devs = [d for d in devices if d["hardware_model_id"] == "hm-gw400" and d["firmware_release_id"] == "rel-fw-2.2.8"]
    gw420_devs = [d for d in devices if d["hardware_model_id"] == "hm-gw420"]
    sn210_devs = [d for d in devices if d["hardware_model_id"] == "hm-sn210"]

    # 6. Support tickets (540 total >= 500, with ~80 explicit incident_key duplicates)
    raw_tickets: list[dict] = []

    def add_ticket(
        device: dict,
        issue_id: str,
        reported_at: datetime,
        severity: str,
        symptom_text: str,
        status: str,
    ) -> None:
        raw_tickets.append(
            {
                "customer_id": device["customer_id"],
                "device_id": device["id"],
                "issue_id": issue_id,
                "firmware_release_id": device["firmware_release_id"],
                "reported_at": reported_at,
                "severity": severity,
                "symptom_text": symptom_text,
                "status": status,
            }
        )

    # ISS-001: 165 unique-focused tickets + 45 same-day duplicates = 210 tickets
    # Concentrated on fw-2.4.0 across 2026-10-30..2026-12-01 (rich records in 2026-11-01..2026-11-15 as well)
    iss1_primary_devs = gw400_240_devs[:58]
    for i in range(135):
        dev = iss1_primary_devs[i % len(iss1_primary_devs)]
        day_offset = rng.randint(0, 32)  # 2026-10-30 .. 2026-12-01
        dt = datetime(2026, 10, 30, 8, 0, 0, tzinfo=timezone.utc) + timedelta(
            days=day_offset,
            hours=rng.randint(0, 12),
            minutes=rng.randint(0, 59),
        )
        add_ticket(
            dev,
            "ISS-001",
            dt,
            "critical",
            "设备升级 fw-2.4.0 后出现 MQTT 连接中断并反复重连。",
            "open" if day_offset > 20 else "triaged",
        )
        # Inject explicit same-day duplicate tickets on ~30% of early bursts
        if i < 45:
            dup_dt = dt + timedelta(minutes=rng.randint(15, 180))
            add_ticket(
                dev,
                "ISS-001",
                dup_dt,
                "critical",
                "同一设备当日再次上报随机断连告警（客户重复提交）。",
                "triaged",
            )

    # Small baseline ISS-001 noise on fw-2.3.1 / fw-2.3.0 / fw-2.2.8 (for version comparison!)
    for dev in gw400_231_devs[:8]:
        dt = datetime(2026, 11, 2, 10, 0, 0, tzinfo=timezone.utc) + timedelta(
            days=rng.randint(0, 26), hours=rng.randint(0, 10)
        )
        add_ticket(dev, "ISS-001", dt, "high", "偶发短暂网络抖动导致断连重连。", "triaged")
    for dev in gw400_230_devs[:5]:
        dt = datetime(2026, 10, 15, 9, 0, 0, tzinfo=timezone.utc) + timedelta(
            days=rng.randint(0, 35), hours=rng.randint(0, 10)
        )
        add_ticket(dev, "ISS-001", dt, "medium", "弱网环境短时掉线后恢复。", "closed")
    for dev in gw400_228_devs[:2]:
        dt = datetime(2026, 10, 20, 11, 0, 0, tzinfo=timezone.utc)
        add_ticket(dev, "ISS-001", dt, "medium", "现场电源波动后连接中断一次。", "closed")
    # Note: rel-fw-2.4.1-rc1 intentionally has 0 ISS-001 tickets (6 canary devices)

    # Remaining issues ISS-002..ISS-008: 315 tickets (with 35 duplicates) -> total 540 tickets
    other_issue_configs = [
        ("ISS-002", gw420_devs, 65, 10, "high", "BLE 本地配网握手超时。", datetime(2026, 10, 12, 9, 0, tzinfo=timezone.utc), 48),
        ("ISS-003", sn210_devs, 55, 8, "high", "深度休眠唤醒后首帧丢包。", datetime(2026, 10, 5, 10, 0, tzinfo=timezone.utc), 54),
        ("ISS-004", gw400_230_devs + gw400_231_devs[:15], 45, 5, "medium", "OTA 差分校验失败自动重试。", datetime(2026, 9, 18, 9, 0, tzinfo=timezone.utc), 63),
        ("ISS-005", gw400_231_devs[15:25], 12, 2, "medium", "夜间 NTP 校时偶发偏差约 4 秒。", datetime(2026, 11, 10, 2, 0, tzinfo=timezone.utc), 18),
        ("ISS-006", gw420_devs, 38, 4, "medium", "5G 基站切换瞬间上行延迟超过 800ms。", datetime(2026, 10, 20, 12, 0, tzinfo=timezone.utc), 37),
        ("ISS-007", sn210_devs, 30, 2, "low", "低温环境电池电压上报跳变。", datetime(2026, 9, 8, 8, 0, tzinfo=timezone.utc), 55),
        ("ISS-008", gw400_240_devs[50:], 35, 4, "high", "断网缓存队列占满本地 Flash 85%。", datetime(2026, 11, 3, 14, 0, tzinfo=timezone.utc), 27),
    ]
    for issue_id, pool, base_n, dup_n, sev, text, start_dt, span_days in other_issue_configs:
        for i in range(base_n):
            dev = pool[i % len(pool)]
            dt = start_dt + timedelta(
                days=rng.randint(0, span_days),
                hours=rng.randint(0, 12),
                minutes=rng.randint(0, 59),
            )
            status = "closed" if issue_id in ("ISS-004", "ISS-007") else ("open" if i % 2 == 0 else "triaged")
            add_ticket(dev, issue_id, dt, sev, text, status)
            if i < dup_n:
                add_ticket(dev, issue_id, dt + timedelta(minutes=rng.randint(20, 120)), sev, f"{text}（重复上报）", status)

    # Sort deterministically by (reported_at, issue_id, customer_id, device_id) before deduplicating & numbering
    raw_tickets.sort(
        key=lambda t: (t["reported_at"], t["issue_id"], t["customer_id"], t["device_id"])
    )

    seen_incident_keys: set[str] = set()
    support_tickets: list[dict] = []
    for idx, t in enumerate(raw_tickets, start=1):
        inc_key = build_incident_key(
            t["customer_id"], t["device_id"], t["issue_id"], t["reported_at"]
        )
        is_dup = inc_key in seen_incident_keys
        seen_incident_keys.add(inc_key)
        support_tickets.append(
            {
                "id": f"tkt-{idx:04d}",
                "ticket_no": f"TKT-2026-{idx:04d}",
                "incident_key": inc_key,
                "is_duplicate": is_dup,
                **t,
            }
        )

    # 7. Telemetry aggregates (12 weeks x 300 devices = 3,600 rows)
    latest_monday = ANCHOR_DATE - timedelta(days=ANCHOR_DATE.weekday())  # 2026-11-30
    week_starts = [latest_monday - timedelta(weeks=11 - w) for w in range(12)]
    telemetry_aggregates: list[dict] = []
    tel_seq = 1
    for dev in devices:
        fw_id = dev["firmware_release_id"]
        for week_idx, ws in enumerate(week_starts):
            is_recent_post_240 = ws >= date(2026, 11, 2)
            if fw_id == "rel-fw-2.4.0" and is_recent_post_240:
                disconnects = rng.randint(8, 22)
                attempts = disconnects + rng.randint(2, 8)
                successes = int(round(attempts * rng.uniform(0.65, 0.78)))
                uptime = Decimal(str(round(rng.uniform(91.50, 97.40), 2)))
                rssi = Decimal(str(round(rng.uniform(-79.0, -65.0), 2)))
            elif fw_id == "rel-fw-2.4.1-rc1" and ws >= date(2026, 11, 23):
                disconnects = rng.randint(0, 1)
                attempts = disconnects
                successes = attempts
                uptime = Decimal(str(round(rng.uniform(99.60, 99.99), 2)))
                rssi = Decimal(str(round(rng.uniform(-72.0, -58.0), 2)))
            else:
                disconnects = rng.randint(0, 3)
                attempts = disconnects + rng.randint(0, 2)
                successes = max(0, attempts - (1 if attempts > 3 and rng.random() < 0.1 else 0))
                uptime = Decimal(str(round(rng.uniform(99.10, 99.98), 2)))
                rssi = Decimal(str(round(rng.uniform(-76.0, -58.0), 2)))

            telemetry_aggregates.append(
                {
                    "id": f"tel-{tel_seq:05d}",
                    "week_start": ws,
                    "device_id": dev["id"],
                    "customer_id": dev["customer_id"],
                    "firmware_release_id": fw_id,
                    "hardware_model_id": dev["hardware_model_id"],
                    "disconnect_count": disconnects,
                    "reconnect_attempts": attempts,
                    "reconnect_successes": min(successes, attempts),
                    "uptime_pct": uptime,
                    "avg_rssi_dbm": rssi,
                }
            )
            tel_seq += 1

    # 8. Issue evidences (aligned with data-model.md 4-dimension evidence_coverage)
    first_iss1_ticket = next(t for t in support_tickets if t["issue_id"] == "ISS-001" and not t["is_duplicate"])
    first_iss2_ticket = next(t for t in support_tickets if t["issue_id"] == "ISS-002" and not t["is_duplicate"])
    first_iss3_ticket = next(t for t in support_tickets if t["issue_id"] == "ISS-003" and not t["is_duplicate"])
    first_iss4_ticket = next(t for t in support_tickets if t["issue_id"] == "ISS-004" and not t["is_duplicate"])
    first_iss5_ticket = next(t for t in support_tickets if t["issue_id"] == "ISS-005" and not t["is_duplicate"])
    first_iss6_ticket = next(t for t in support_tickets if t["issue_id"] == "ISS-006" and not t["is_duplicate"])
    first_iss7_ticket = next(t for t in support_tickets if t["issue_id"] == "ISS-007" and not t["is_duplicate"])
    first_iss8_ticket = next(t for t in support_tickets if t["issue_id"] == "ISS-008" and not t["is_duplicate"])

    issue_evidences = [
        # ISS-001: 4/4 dimensions -> coverage 1.00 (sufficient)
        {
            "id": "EVD-001",
            "issue_id": "ISS-001",
            "evidence_type": "ticket",
            "source_ref": f"ticket:{first_iss1_ticket['ticket_no']}",
            "title": "头部客户工单首次集中上报 fw-2.4.0 随机断连",
            "excerpt": "客户在升级 fw-2.4.0 后 48 小时内多次出现 MQTT 会话断连并重连超时。",
            "strength": "strong",
            "verified_at": datetime(2026, 11, 5, 10, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"ticket_no": first_iss1_ticket["ticket_no"], "firmware": "fw-2.4.0"},
        },
        {
            "id": "EVD-002",
            "issue_id": "ISS-001",
            "evidence_type": "telemetry",
            "source_ref": "telemetry:2026-11-02_2026-11-30:fw-2.4.0",
            "title": "fw-2.4.0 近 4 周遥测断连激增与重连率下降对比",
            "excerpt": "fw-2.4.0 组别设备近 4 周重连成功率显著低于 fw-2.3.1 稳定基线。",
            "strength": "strong",
            "verified_at": datetime(2026, 11, 25, 14, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"compared_versions": ["fw-2.4.0", "fw-2.3.1"]},
        },
        {
            "id": "EVD-003",
            "issue_id": "ISS-001",
            "evidence_type": "firmware_diff",
            "source_ref": "firmware:fw-2.4.0#diff-mqtt",
            "title": "fw-2.4.0 变更差异：新增 MQTT KeepAlive 异步锁逻辑",
            "excerpt": "Changelog 与代码差异显示 fw-2.4.0 重构了心跳定时器锁，高并发保活下存在竞态风险。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 18, 16, 30, 0, tzinfo=timezone.utc),
            "metadata_json": {"version": "fw-2.4.0", "module": "mqtt_keepalive"},
        },
        {
            "id": "EVD-004",
            "issue_id": "ISS-001",
            "evidence_type": "kb_article",
            "source_ref": "kb:KB-108",
            "title": "知识库 KB-108：GW-400 MQTT 断连排查与抓包定位指南",
            "excerpt": "历史案例记录保活包超时 90s 未收到 ACK 时网关将触发软复位重连。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 12, 9, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"kb_id": "KB-108"},
        },
        {
            "id": "EVD-005",
            "issue_id": "ISS-001",
            "evidence_type": "lab_repro",
            "source_ref": "lab:LAB-2026-07",
            "title": "实验室压测复现记录 LAB-2026-07",
            "excerpt": "在 20% 丢包模拟网络下，fw-2.4.0 样机 4 小时内复现 3 次非预期断开。",
            "strength": "strong",
            "verified_at": datetime(2026, 11, 24, 18, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"lab_id": "LAB-2026-07", "sample_units": 4},
        },
        # ISS-002: 2/4 dimensions (ticket, telemetry) -> coverage 0.50 (partial)
        {
            "id": "EVD-006",
            "issue_id": "ISS-002",
            "evidence_type": "ticket",
            "source_ref": f"ticket:{first_iss2_ticket['ticket_no']}",
            "title": "GW-420-Pro BLE 配网超时客户工单",
            "excerpt": "客户现场手机 App 配网提示 GATT 握手超时，重试后恢复。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 15, 11, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"ticket_no": first_iss2_ticket["ticket_no"]},
        },
        {
            "id": "EVD-007",
            "issue_id": "ISS-002",
            "evidence_type": "telemetry",
            "source_ref": "telemetry:2026-10-12_2026-11-29:hm-gw420",
            "title": "GW-420-Pro 重连与状态切换遥测记录",
            "excerpt": "局部设备启动初期存在短暂重连波动。",
            "strength": "weak",
            "verified_at": datetime(2026, 11, 28, 10, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"hardware_model": "GW-420-Pro"},
        },
        # ISS-003: 2/4 dimensions (ticket, kb_article) -> coverage 0.50 (partial)
        {
            "id": "EVD-008",
            "issue_id": "ISS-003",
            "evidence_type": "ticket",
            "source_ref": f"ticket:{first_iss3_ticket['ticket_no']}",
            "title": "SN-210 休眠唤醒首帧丢失工单",
            "excerpt": "节点从深度休眠唤醒后第一条数据包偶发未进站。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 10, 12, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"ticket_no": first_iss3_ticket["ticket_no"]},
        },
        {
            "id": "EVD-009",
            "issue_id": "ISS-003",
            "evidence_type": "kb_article",
            "source_ref": "kb:KB-094",
            "title": "知识库 KB-094：LoRaWAN Class A RX1 窗口校准说明",
            "excerpt": "晶振温漂可能导致唤醒首帧接收窗口偏移。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 14, 15, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"kb_id": "KB-094"},
        },
        # ISS-004: 3/4 dimensions -> coverage 0.75 (sufficient)
        {
            "id": "EVD-010",
            "issue_id": "ISS-004",
            "evidence_type": "ticket",
            "source_ref": f"ticket:{first_iss4_ticket['ticket_no']}",
            "title": "OTA 差分校验失败工单记录",
            "excerpt": "升级过程中断点续传分片 CRC 校验异常。",
            "strength": "moderate",
            "verified_at": datetime(2026, 10, 20, 10, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"ticket_no": first_iss4_ticket["ticket_no"]},
        },
        {
            "id": "EVD-011",
            "issue_id": "ISS-004",
            "evidence_type": "telemetry",
            "source_ref": "telemetry:2026-09-18_2026-11-20:fw-2.3.0-ota",
            "title": "OTA 重试率遥测统计",
            "excerpt": "弱网区域重试比例略高但最终均回退成功。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 20, 16, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"version": "fw-2.3.0"},
        },
        {
            "id": "EVD-012",
            "issue_id": "ISS-004",
            "evidence_type": "firmware_diff",
            "source_ref": "firmware:fw-2.3.1#diff-ota-crc",
            "title": "fw-2.3.1 已合入 OTA 分片重试加固补丁",
            "excerpt": "升级到 fw-2.3.1 后同类重试报错已明显下降。",
            "strength": "strong",
            "verified_at": datetime(2026, 11, 21, 9, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"fixed_in": "fw-2.3.1"},
        },
        # ISS-005: ONLY 1/4 dimensions (ticket only) -> coverage 0.25 (insufficient, for refusal C11!)
        {
            "id": "EVD-013",
            "issue_id": "ISS-005",
            "evidence_type": "ticket",
            "source_ref": f"ticket:{first_iss5_ticket['ticket_no']}",
            "title": "华南区个别网关夜间时间偏差工单",
            "excerpt": "客户口头反馈日志时间戳偶有 3–5 秒偏差，未附带抓包或 NTP 服务器状态。",
            "strength": "weak",
            "verified_at": datetime(2026, 11, 20, 8, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"ticket_no": first_iss5_ticket["ticket_no"]},
        },
        # ISS-006: 2/4 dimensions -> coverage 0.50 (partial)
        {
            "id": "EVD-014",
            "issue_id": "ISS-006",
            "evidence_type": "ticket",
            "source_ref": f"ticket:{first_iss6_ticket['ticket_no']}",
            "title": "5G 基站切换延迟升高工单",
            "excerpt": "车载移动场景越区切换时延短时冲高。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 18, 12, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"ticket_no": first_iss6_ticket["ticket_no"]},
        },
        {
            "id": "EVD-015",
            "issue_id": "ISS-006",
            "evidence_type": "telemetry",
            "source_ref": "telemetry:2026-10-20_2026-11-26:5g-handover",
            "title": "GW-420-Pro RSSI 波动遥测记录",
            "excerpt": "信号切换区间 RSSI 低于 -75 dBm。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 26, 18, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"hardware_model": "GW-420-Pro"},
        },
        # ISS-007: 3/4 dimensions -> coverage 0.75 (sufficient)
        {
            "id": "EVD-016",
            "issue_id": "ISS-007",
            "evidence_type": "ticket",
            "source_ref": f"ticket:{first_iss7_ticket['ticket_no']}",
            "title": "SN-210 低温电池电压误报工单",
            "excerpt": "冷库项目设备偶发上报电压跳变。",
            "strength": "moderate",
            "verified_at": datetime(2026, 10, 10, 10, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"ticket_no": first_iss7_ticket["ticket_no"]},
        },
        {
            "id": "EVD-017",
            "issue_id": "ISS-007",
            "evidence_type": "telemetry",
            "source_ref": "telemetry:2026-09-08_2026-11-05:sn210-bat",
            "title": "低温环境设备上行异常周期统计",
            "excerpt": "高寒地区设备集中出现短时报警。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 5, 9, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"hardware_model": "SN-210"},
        },
        {
            "id": "EVD-018",
            "issue_id": "ISS-007",
            "evidence_type": "lab_repro",
            "source_ref": "lab:LAB-2026-03",
            "title": "温箱 -15℃ 复现报告 LAB-2026-03",
            "excerpt": "低温下未加中值滤波的 ADC 采样值存在毛刺，后续已在硬件与软件滤波中解决。",
            "strength": "strong",
            "verified_at": datetime(2026, 11, 4, 15, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"lab_id": "LAB-2026-03"},
        },
        # ISS-008: 2/4 dimensions -> coverage 0.50 (partial)
        {
            "id": "EVD-019",
            "issue_id": "ISS-008",
            "evidence_type": "ticket",
            "source_ref": f"ticket:{first_iss8_ticket['ticket_no']}",
            "title": "GW-400 本地 MQTT 缓存磁盘告警工单",
            "excerpt": "客户断网 12 小时后后台收到 Flash 使用率超 85% 告警。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 22, 11, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"ticket_no": first_iss8_ticket["ticket_no"]},
        },
        {
            "id": "EVD-020",
            "issue_id": "ISS-008",
            "evidence_type": "telemetry",
            "source_ref": "telemetry:2026-11-03_2026-11-30:mqtt-queue",
            "title": "断网期间重连积压遥测",
            "excerpt": "长时间断连网关在恢复前积压大量重试报文。",
            "strength": "moderate",
            "verified_at": datetime(2026, 11, 30, 20, 0, 0, tzinfo=timezone.utc),
            "metadata_json": {"hardware_model": "GW-400"},
        },
    ]

    # 9. Action recommendations (10 deterministic proposals across issues)
    action_recommendations = [
        {
            "id": "ACT-001",
            "issue_id": "ISS-001",
            "action_type": "escalate_rd",
            "title": "升级研发固件团队定位 MQTT KeepAlive 异步锁竞态",
            "description": "附带客户工单、遥测对比、fw-2.4.0 代码差异及实验室复现报告升级至 P1 研发缺陷排查（人工确认后手动提交外部单）。",
            "risk_level": "medium",
            "status": "proposed",
            "required_evidence_ids": ["EVD-001", "EVD-002", "EVD-003", "EVD-005"],
            "draft_summary": "ISS-001 已具备 4/4 维证据，建议升级研发优先排查 fw-2.4.0 MQTT KeepAlive 锁逻辑。",
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-002",
            "issue_id": "ISS-001",
            "action_type": "notify_customers",
            "title": "向受影响企业客户发送暂缓升级 fw-2.4.0 风险提醒草稿",
            "description": "高风险对外沟通建议：必须经过人工二次确认后生成待审通知草稿，严禁自动外发邮件。",
            "risk_level": "high",
            "status": "proposed",
            "required_evidence_ids": ["EVD-001", "EVD-002"],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-003",
            "issue_id": "ISS-001",
            "action_type": "recommend_rollback_plan",
            "title": "制定 fw-2.4.0 分批回退至 fw-2.3.1 预案（仅预案，不自动执行）",
            "description": "高风险固件回滚预案：需经工程师核对证据并二次确认，由客户运维窗口手工执行。",
            "risk_level": "high",
            "status": "proposed",
            "required_evidence_ids": ["EVD-002", "EVD-003", "EVD-005"],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-004",
            "issue_id": "ISS-002",
            "action_type": "request_lab_repro",
            "title": "安排实验室抓取 GW-420-Pro BLE 配网 HCI 协议栈日志",
            "description": "当前证据仅覆盖工单与遥测（50%），需补充实验室复现抓包以确认握手超时环节。",
            "risk_level": "low",
            "status": "proposed",
            "required_evidence_ids": ["EVD-006", "EVD-007"],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-005",
            "issue_id": "ISS-003",
            "action_type": "request_lab_repro",
            "title": "复测 SN-210 低温休眠唤醒 RX1 窗口偏移",
            "description": "结合 KB-094 历史晶振温漂经验与客户工单安排温箱对比测试。",
            "risk_level": "medium",
            "status": "proposed",
            "required_evidence_ids": ["EVD-008", "EVD-009"],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-006",
            "issue_id": "ISS-004",
            "action_type": "escalate_rd",
            "title": "归档 fw-2.3.1 OTA CRC 加固验证结论",
            "description": "核对升级前后 OTA 重试率变化并同步知识库。",
            "risk_level": "low",
            "status": "proposed",
            "required_evidence_ids": ["EVD-010", "EVD-012"],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-007",
            "issue_id": "ISS-005",
            "action_type": "collect_more_logs",
            "title": "向反馈客户补采夜间 NTP 抓包与服务器配置日志",
            "description": "当前仅 1 条弱工单证据（覆盖率 25%），暂不能定性为固件缺陷。",
            "risk_level": "low",
            "status": "needs_more_evidence",
            "required_evidence_ids": ["EVD-013"],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-008",
            "issue_id": "ISS-005",
            "action_type": "notify_customers",
            "title": "无证据高风险拦截演示：立即向华南区客户发送固件时间同步故障通告",
            "description": "该行动故意未绑定任何可解析证据，用于验证系统禁止无证据高风险结论放行。",
            "risk_level": "high",
            "status": "proposed",
            "required_evidence_ids": [],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-009",
            "issue_id": "ISS-006",
            "action_type": "collect_more_logs",
            "title": "采集车载移动场景 5G 基站切换信令与端到端 RTT 日志",
            "description": "需补充外场切换抓包以区分运营商基站因素与模组固件队列因素。",
            "risk_level": "low",
            "status": "proposed",
            "required_evidence_ids": ["EVD-014", "EVD-015"],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
        {
            "id": "ACT-010",
            "issue_id": "ISS-008",
            "action_type": "escalate_rd",
            "title": "评估 MQTT 本地磁盘缓存上限阈值与淘汰策略",
            "description": "结合断连积压遥测与工单记录提交研发评估队列容量策略。",
            "risk_level": "medium",
            "status": "proposed",
            "required_evidence_ids": ["EVD-019", "EVD-020"],
            "draft_summary": None,
            "decided_by": None,
            "decided_at": None,
            "decision_reason": None,
            "second_confirmed": False,
        },
    ]

    return SeedDataset(
        hardware_models=hardware_models,
        customers=customers,
        firmware_releases=firmware_releases,
        devices=devices,
        issues=issues,
        support_tickets=support_tickets,
        telemetry_aggregates=telemetry_aggregates,
        issue_evidences=issue_evidences,
        action_recommendations=action_recommendations,
    )


def reset_and_seed_database(db: Session, seed: int = DEFAULT_SEED) -> dict[str, int]:
    """Clear M2/M4 tables in dependency order and insert deterministic seed data."""
    dataset = generate_seed_dataset(seed=seed)

    # Clear child tables before parent tables
    for model in (
        ReviewAdjudication,
        HumanReview,
        EvaluationCaseResult,
        EvaluationRun,
        InvestigationStep,
        InvestigationRun,
        AuditLog,
        ActionRecommendation,
        IssueEvidence,
        TelemetryAggregate,
        SupportTicket,
        Issue,
        Device,
        FirmwareRelease,
        Customer,
        HardwareModel,
    ):
        db.execute(delete(model))
    db.flush()

    db.bulk_insert_mappings(HardwareModel, dataset.hardware_models)
    db.bulk_insert_mappings(Customer, dataset.customers)
    db.bulk_insert_mappings(FirmwareRelease, dataset.firmware_releases)
    db.bulk_insert_mappings(Device, dataset.devices)
    db.bulk_insert_mappings(Issue, dataset.issues)
    db.bulk_insert_mappings(SupportTicket, dataset.support_tickets)
    db.bulk_insert_mappings(TelemetryAggregate, dataset.telemetry_aggregates)
    db.bulk_insert_mappings(IssueEvidence, dataset.issue_evidences)
    db.bulk_insert_mappings(ActionRecommendation, dataset.action_recommendations)
    db.commit()

    return dataset.summary_counts()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed deterministic ProofDesk M2 data.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Deterministic random seed")
    parser.add_argument(
        "--verify-repeat",
        action="store_true",
        help="Verify two consecutive dataset generations are byte-for-byte identical.",
    )
    args = parser.parse_args()

    if args.verify_repeat:
        first = generate_seed_dataset(args.seed)
        second = generate_seed_dataset(args.seed)
        assert first == second, "Seed repeatability check failed!"
        print(f"REPEATABILITY_OK seed={args.seed} counts={first.summary_counts()}")

    with SessionLocal() as db:
        counts = reset_and_seed_database(db, seed=args.seed)
        print(f"SEED_COMPLETE seed={args.seed} counts={counts}")


if __name__ == "__main__":
    main()
