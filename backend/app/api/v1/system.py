from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.v1.deps import require_read_role, resolve_demo_actor
from app.core.db import get_db
from app.schemas.system import (
    AuditLogListResponse,
    DemoSessionResponse,
    SystemUsageSummaryResponse,
)
from app.services.system_ops import SystemOpsService

router = APIRouter(prefix="/system", tags=["SystemGovernance"])


@router.get(
    "/session",
    response_model=DemoSessionResponse,
    summary="获取当前轻量演示身份、角色权限矩阵与可选预设角色（M7a）",
)
def get_demo_session(
    role: str = Depends(require_read_role),
    actor: str = Depends(resolve_demo_actor),
) -> DemoSessionResponse:
    return SystemOpsService.get_demo_session(active_role=role, active_actor=actor)


@router.get(
    "/audit-logs",
    response_model=AuditLogListResponse,
    summary="查询脱敏后的调查、工具、行动与评测审计日志（M7a）",
)
def list_audit_logs(
    event_type: str | None = Query(default=None, max_length=64),
    resource_type: str | None = Query(default=None, max_length=64),
    actor_role: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=50, ge=1, le=100),
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    return SystemOpsService.list_audit_logs(
        db,
        event_type=event_type,
        resource_type=resource_type,
        actor_role=actor_role,
        limit=limit,
    )


@router.get(
    "/usage-summary",
    response_model=SystemUsageSummaryResponse,
    summary="获取 Token/成本估算、工具超时/拦截统计与安全限流策略摘要（M7a）",
)
def get_usage_summary(
    request: Request,
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> SystemUsageSummaryResponse:
    settings_override = getattr(request.app.state, "settings", None)
    return SystemOpsService.get_usage_summary(db, settings=settings_override)
