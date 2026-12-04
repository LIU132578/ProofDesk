from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_read_role, resolve_demo_actor
from app.core.db import get_db
from app.core.exceptions import ResourceNotFoundError
from app.schemas.investigations import InvestigationCreateRequest, InvestigationRunResponse
from app.services.agent_orchestrator import AgentOrchestrator

router = APIRouter(prefix="/investigations", tags=["Investigations"])


@router.post(
    "",
    response_model=InvestigationRunResponse,
    summary="发起一次受限 Agent 调查（最多 5 步、白名单工具、三分结构化输出）",
)
def create_investigation(
    payload: InvestigationCreateRequest,
    role: str = Depends(require_read_role),
    actor: str = Depends(resolve_demo_actor),
    db: Session = Depends(get_db),
) -> InvestigationRunResponse:
    return AgentOrchestrator.run_investigation(
        db,
        req=payload,
        actor_role=role,
        actor=actor,
    )


@router.get(
    "/{run_id}",
    response_model=InvestigationRunResponse,
    summary="获取单次调查记录与工具轨迹",
)
def get_investigation(
    run_id: str,
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> InvestigationRunResponse:
    try:
        return AgentOrchestrator.get_investigation_run(db, run_id=run_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc
