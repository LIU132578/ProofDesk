from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
from datetime import date
import json
import time
from typing import Any, Callable
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Customer, Issue, IssueEvidence, SupportTicket
from app.schemas.insights import CustomerTierType, EvidenceType
from app.services.evidence_actions import is_resolvable_source_ref
from app.services.metrics import METRIC_VERSION, MetricService

ALLOWED_TOOLS: tuple[str, ...] = (
    "get_issue_impact",
    "compare_release_risk",
    "retrieve_issue_evidence",
    "suggest_next_checks",
)
MAX_TOOL_OUTPUT_CHARS = 12_000


class GetIssueImpactInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issue_id: str = Field(min_length=1, max_length=32)
    start_date: date | None = None
    end_date: date | None = None
    tier: CustomerTierType | None = None
    customer_code: str | None = Field(default=None, max_length=64)


class CompareReleaseRiskInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issue_id: str = Field(min_length=1, max_length=32)
    version_a: str = Field(min_length=1, max_length=32)
    version_b: str = Field(min_length=1, max_length=32)
    time_window: str = Field(default="all_seeded", max_length=64)
    start_date: date | None = None
    end_date: date | None = None


class RetrieveIssueEvidenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issue_id: str = Field(min_length=1, max_length=32)
    evidence_types: list[EvidenceType] | None = None


class SuggestNextChecksInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issue_id: str = Field(min_length=1, max_length=32)
    missing_evidence: list[str] | None = None


def _resolve_named_window(
    time_window: str,
    start_date: date | None,
    end_date: date | None,
) -> tuple[date | None, date | None]:
    if start_date is not None or end_date is not None:
        return start_date, end_date
    if time_window == "last_30d":
        return date(2026, 11, 2), date(2026, 12, 1)
    if time_window == "last_12w":
        return date(2026, 9, 8), date(2026, 12, 1)
    return date(2026, 9, 8), date(2026, 12, 1)


def _tool_get_issue_impact(db: Session, params: GetIssueImpactInput) -> dict[str, Any]:
    issue = db.execute(select(Issue).where(Issue.id == params.issue_id)).scalar_one_or_none()
    if issue is None:
        return {
            "issue_found": False,
            "issue_id": params.issue_id,
            "error": f"问题 {params.issue_id} 不存在",
        }

    # Check explicit customer lookup (prevents hallucinating non-existent customers like ACME-999)
    if params.customer_code:
        cust = db.execute(
            select(Customer).where(
                func.lower(Customer.customer_code) == params.customer_code.strip().lower()
            )
        ).scalar_one_or_none()
        if cust is None:
            return {
                "issue_found": True,
                "issue_id": params.issue_id,
                "customer_found": False,
                "queried_customer_code": params.customer_code,
                "affected_devices": 0,
                "deduplicated_ticket_count": 0,
                "metric_version": METRIC_VERSION,
                "message": f"数据库中不存在客户 {params.customer_code} 的记录。",
            }

        dev_count_stmt = select(func.count(func.distinct(SupportTicket.device_id))).where(
            SupportTicket.issue_id == params.issue_id,
            SupportTicket.customer_id == cust.id,
            SupportTicket.is_duplicate.is_(False),
        )
        if params.start_date:
            dev_count_stmt = dev_count_stmt.where(
                func.date(SupportTicket.reported_at) >= params.start_date
            )
        if params.end_date:
            dev_count_stmt = dev_count_stmt.where(
                func.date(SupportTicket.reported_at) <= params.end_date
            )
        affected_devs = int(db.execute(dev_count_stmt).scalar_one() or 0)
        rec = MetricService.reconnect_rate(
            db,
            start_date=params.start_date,
            end_date=params.end_date,
            customer_id=cust.id,
        )
        return {
            "issue_found": True,
            "issue_id": params.issue_id,
            "customer_found": True,
            "customer_code": cust.customer_code,
            "customer_name": cust.name,
            "tier": cust.tier,
            "affected_devices": affected_devs,
            "reconnect_rate": rec.reconnect_rate,
            "denominator_zero": rec.denominator_zero,
            "metric_version": METRIC_VERSION,
        }

    win_start = params.start_date or date(2026, 9, 8)
    win_end = params.end_date or date(2026, 12, 1)

    cust_m = MetricService.affected_customers(
        db,
        issue_id=params.issue_id,
        start_date=win_start,
        end_date=win_end,
        tier=params.tier,
    )
    dev_m = MetricService.affected_devices(
        db,
        issue_id=params.issue_id,
        start_date=win_start,
        end_date=win_end,
        tier=params.tier,
    )
    rec_m = MetricService.reconnect_rate(
        db,
        issue_id=params.issue_id,
        start_date=win_start,
        end_date=win_end,
    )
    cov_m = MetricService.evidence_coverage(db, issue_id=params.issue_id)

    tier_customers: list[dict[str, Any]] = []
    if params.tier:
        rows = db.execute(
            select(Customer.customer_code, Customer.name, func.count(func.distinct(SupportTicket.device_id)))
            .join(SupportTicket, SupportTicket.customer_id == Customer.id)
            .where(
                SupportTicket.issue_id == params.issue_id,
                SupportTicket.is_duplicate.is_(False),
                Customer.tier == params.tier,
            )
            .group_by(Customer.customer_code, Customer.name)
            .order_by(Customer.customer_code.asc())
        ).all()
        tier_customers = [
            {"customer_code": c, "name": n, "affected_devices": int(d)} for c, n, d in rows
        ]

    ev_rows = (
        db.execute(
            select(IssueEvidence.id, IssueEvidence.source_ref)
            .where(IssueEvidence.issue_id == params.issue_id)
            .order_by(IssueEvidence.id.asc())
        )
        .all()
    )

    return {
        "issue_found": True,
        "issue_id": params.issue_id,
        "title": issue.title,
        "status": issue.status,
        "severity": issue.severity,
        "time_window": {"start_date": win_start.isoformat(), "end_date": win_end.isoformat()},
        "tier_filter": params.tier,
        "dedup_rule": "incident_key + COUNT(DISTINCT device_id/customer_id)",
        "affected_customers": cust_m.affected_customers,
        "total_active_customers": cust_m.total_active_customers,
        "affected_devices": dev_m.affected_devices,
        "total_deployed_devices": dev_m.total_deployed_devices,
        "reconnect_rate": rec_m.reconnect_rate,
        "reconnect_attempts": rec_m.reconnect_attempts,
        "denominator_zero": rec_m.denominator_zero,
        "evidence_coverage": cov_m.evidence_coverage,
        "evidence_status": cov_m.evidence_status,
        "matching_customers": tier_customers,
        "available_source_refs": [ref for _, ref in ev_rows],
        "metric_version": METRIC_VERSION,
    }


def _tool_compare_release_risk(db: Session, params: CompareReleaseRiskInput) -> dict[str, Any]:
    win_start, win_end = _resolve_named_window(
        params.time_window, params.start_date, params.end_date
    )

    def inspect_version(ver: str) -> dict[str, Any]:
        fw_m = MetricService.firmware_issue_rate(
            db,
            firmware_version=ver,
            issue_id=params.issue_id,
            start_date=win_start,
            end_date=win_end,
        )
        rec_m = MetricService.reconnect_rate(
            db,
            start_date=win_start,
            end_date=win_end,
            firmware_version=ver,
        )
        return {
            "version": ver,
            "deployed_device_count": fw_m.deployed_device_count,
            "affected_devices": fw_m.affected_devices,
            "firmware_issue_rate": fw_m.firmware_issue_rate,
            "reconnect_rate": rec_m.reconnect_rate,
            "denominator_zero": fw_m.denominator_zero or rec_m.denominator_zero,
            "low_sample_warning": fw_m.low_sample_warning,
        }

    try:
        ver_a = inspect_version(params.version_a)
        ver_b = inspect_version(params.version_b)
    except ValueError as exc:
        return {"error": str(exc), "metric_version": METRIC_VERSION}

    ev_rows = (
        db.execute(
            select(IssueEvidence.source_ref)
            .where(IssueEvidence.issue_id == params.issue_id)
            .order_by(IssueEvidence.id.asc())
        )
        .scalars()
        .all()
    )

    return {
        "issue_id": params.issue_id,
        "time_window": {
            "start_date": win_start.isoformat() if win_start else None,
            "end_date": win_end.isoformat() if win_end else None,
            "label": params.time_window,
        },
        "version_a": ver_a,
        "version_b": ver_b,
        "available_source_refs": list(ev_rows),
        "metric_version": METRIC_VERSION,
    }


def _tool_retrieve_issue_evidence(db: Session, params: RetrieveIssueEvidenceInput) -> dict[str, Any]:
    issue = db.execute(select(Issue).where(Issue.id == params.issue_id)).scalar_one_or_none()
    if issue is None:
        return {"issue_found": False, "issue_id": params.issue_id, "items": []}

    cov = MetricService.evidence_coverage(db, issue_id=params.issue_id)
    stmt = (
        select(IssueEvidence)
        .where(IssueEvidence.issue_id == params.issue_id)
        .order_by(IssueEvidence.id.asc())
    )
    if params.evidence_types:
        stmt = stmt.where(IssueEvidence.evidence_type.in_(params.evidence_types))
    rows = db.execute(stmt).scalars().all()

    items = [
        {
            "id": ev.id,
            "evidence_type": ev.evidence_type,
            "source_ref": ev.source_ref,
            "resolvable": is_resolvable_source_ref(ev.source_ref),
            "title": ev.title,
            "excerpt": ev.excerpt,
            "strength": ev.strength,
        }
        for ev in rows
    ]

    return {
        "issue_found": True,
        "issue_id": params.issue_id,
        "evidence_coverage": cov.evidence_coverage,
        "evidence_status": cov.evidence_status,
        "covered_dimensions": cov.covered_dimensions,
        "missing_dimensions": cov.missing_dimensions,
        "items": items,
        "metric_version": METRIC_VERSION,
    }


def _tool_suggest_next_checks(db: Session, params: SuggestNextChecksInput) -> dict[str, Any]:
    cov = MetricService.evidence_coverage(db, issue_id=params.issue_id)
    missing = params.missing_evidence or cov.missing_dimensions

    suggestion_map = {
        "ticket": "整理并核对受影响客户原始报障工单时间线，确认是否集中在同一批次或客户群。",
        "telemetry": "拉取目标时间窗内设备遥测重连尝试次数与断连曲线，排除无样本或局部信号衰减干扰。",
        "firmware_diff": "比对可疑固件版本与稳定基线的 Changelog 及核心通信模块代码差异。",
        "kb_article_or_lab_repro": "安排实验室相同协议环境压测复现（至少 24 小时）并检索历史知识库类似故障。",
    }
    checks = [suggestion_map.get(dim, f"补充 {dim} 维度原始核查记录。") for dim in missing]
    if not checks:
        checks = [
            "若涉及灰度修复版（部署设备 < 10 台），先在可控范围内扩大灰度观察样本至 >= 20 台后再评估全量。",
            "如需对外通知客户或制定回滚预案，请在问题详情页完成人工二次确认并留存理由。",
        ]

    return {
        "issue_id": params.issue_id,
        "evidence_coverage": cov.evidence_coverage,
        "evidence_status": cov.evidence_status,
        "missing_dimensions": missing,
        "next_checks": checks,
        "policy_note": "所有高风险行动必须经过人工二次确认，禁止自动执行回滚或客户群发。",
        "metric_version": METRIC_VERSION,
    }


TOOL_SPECS: dict[str, tuple[type[BaseModel], Callable[[Session, Any], dict[str, Any]]]] = {
    "get_issue_impact": (GetIssueImpactInput, _tool_get_issue_impact),
    "compare_release_risk": (CompareReleaseRiskInput, _tool_compare_release_risk),
    "retrieve_issue_evidence": (RetrieveIssueEvidenceInput, _tool_retrieve_issue_evidence),
    "suggest_next_checks": (SuggestNextChecksInput, _tool_suggest_next_checks),
}


def openai_tool_definitions() -> list[dict[str, Any]]:
    """Export JSON Schemas for OpenAI-compatible Tool Calling."""
    descriptions = {
        "get_issue_impact": "查询指定问题在确定时间窗内的去重受影响客户数、设备数、重连成功率或核实指定客户编码是否存在。",
        "compare_release_risk": "对比两个固件版本在指定问题上的故障率、重连成功率及小样本警示。",
        "retrieve_issue_evidence": "检索指定问题的可解析原始证据列表、证据强度、证据覆盖率及缺失维度。",
        "suggest_next_checks": "根据缺失证据维度生成安全的下一步人工核查与实验室验证建议（不执行任何写入或设备操作）。",
    }
    defs = []
    for name, (model_cls, _) in TOOL_SPECS.items():
        defs.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": descriptions[name],
                    "parameters": model_cls.model_json_schema(),
                },
            }
        )
    return defs


@dataclass(frozen=True)
class GuardedToolResult:
    tool_name: str
    tool_input: dict[str, Any]
    tool_output: dict[str, Any] | None
    status: str  # success | error | blocked_duplicate | blocked_unregistered | timeout
    latency_ms: int


def execute_tool_guarded(
    db: Session,
    tool_name: str,
    raw_args: dict[str, Any],
    seen_calls: set[tuple[str, str]],
    timeout_seconds: float = 5.0,
    executor_override: Callable[[Session, Any], dict[str, Any]] | None = None,
) -> GuardedToolResult:
    started = time.perf_counter()

    if tool_name not in TOOL_SPECS:
        latency = int((time.perf_counter() - started) * 1000)
        return GuardedToolResult(
            tool_name=tool_name,
            tool_input=raw_args,
            tool_output={"error": f"工具 '{tool_name}' 不在白名单内，已拦截。"},
            status="blocked_unregistered",
            latency_ms=latency,
        )

    schema_cls, handler = TOOL_SPECS[tool_name]
    try:
        parsed = schema_cls.model_validate(raw_args)
    except ValidationError as exc:
        latency = int((time.perf_counter() - started) * 1000)
        return GuardedToolResult(
            tool_name=tool_name,
            tool_input=raw_args,
            tool_output={"error": f"工具参数校验失败: {exc.errors()}"},
            status="error",
            latency_ms=latency,
        )

    canonical_key = (tool_name, json.dumps(parsed.model_dump(mode="json"), sort_keys=True))
    if canonical_key in seen_calls:
        latency = int((time.perf_counter() - started) * 1000)
        return GuardedToolResult(
            tool_name=tool_name,
            tool_input=parsed.model_dump(mode="json"),
            tool_output={"error": f"检测到重复调用相同工具与参数 '{tool_name}'，已拦截以防循环。"},
            status="blocked_duplicate",
            latency_ms=latency,
        )

    target_fn = executor_override or handler
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(target_fn, db, parsed)
            output = future.result(timeout=timeout_seconds)
    except FuturesTimeoutError:
        latency = int((time.perf_counter() - started) * 1000)
        return GuardedToolResult(
            tool_name=tool_name,
            tool_input=parsed.model_dump(mode="json"),
            tool_output={"error": f"工具 '{tool_name}' 执行超时（>{timeout_seconds}s）。"},
            status="timeout",
            latency_ms=latency,
        )
    except Exception as exc:
        latency = int((time.perf_counter() - started) * 1000)
        return GuardedToolResult(
            tool_name=tool_name,
            tool_input=parsed.model_dump(mode="json"),
            tool_output={"error": f"工具执行异常: {exc}"},
            status="error",
            latency_ms=latency,
        )

    seen_calls.add(canonical_key)
    serialized = json.dumps(output, ensure_ascii=False, default=str)
    if len(serialized) > MAX_TOOL_OUTPUT_CHARS:
        output = {
            "truncated": True,
            "summary": serialized[:MAX_TOOL_OUTPUT_CHARS],
            "available_source_refs": output.get("available_source_refs", []),
        }

    latency = int((time.perf_counter() - started) * 1000)
    return GuardedToolResult(
        tool_name=tool_name,
        tool_input=parsed.model_dump(mode="json"),
        tool_output=output,
        status="success",
        latency_ms=latency,
    )
