from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_action_decision_role, require_read_role, resolve_demo_actor
from app.core.db import get_db
from app.core.exceptions import ResourceNotFoundError
from app.schemas.insights import (
    ActionDecisionRequest,
    ActionListResponse,
    ActionRecommendationSchema,
    EvidenceListResponse,
    EvidenceType,
    IssueDetailResponse,
    IssueListResponse,
    IssueStatusType,
    SeverityType,
    SummaryDraftResponse,
)
from app.services.evidence_actions import EvidenceActionService
from app.services.read_insights import ReadInsightsService

router = APIRouter(prefix="/issues", tags=["Issues"])


@router.get("", response_model=IssueListResponse, summary="获取问题列表与确定性影响指标")
def list_issues(
    search: str | None = Query(default=None, max_length=200),
    status_filter: IssueStatusType | None = Query(default=None, alias="status"),
    severity: SeverityType | None = Query(default=None),
    firmware_version: str | None = Query(default=None, max_length=32),
    hardware_model: str | None = Query(default=None, max_length=32),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> IssueListResponse:
    try:
        return ReadInsightsService.list_issues(
            db,
            search=search,
            status=status_filter,
            severity=severity,
            firmware_version=firmware_version,
            hardware_model=hardware_model,
            start_date=start_date,
            end_date=end_date,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "BAD_REQUEST", "message": str(exc)},
        ) from exc


@router.get("/{issue_id}", response_model=IssueDetailResponse, summary="获取单个问题详情与证据摘要")
def get_issue_detail(
    issue_id: str,
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> IssueDetailResponse:
    try:
        return ReadInsightsService.get_issue_detail(
            db,
            issue_id=issue_id,
            start_date=start_date,
            end_date=end_date,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "BAD_REQUEST", "message": str(exc)},
        ) from exc


@router.get(
    "/{issue_id}/evidence",
    response_model=EvidenceListResponse,
    tags=["EvidenceAndActions"],
    summary="获取问题的可解析证据列表与覆盖率（M4）",
)
def list_issue_evidence(
    issue_id: str,
    evidence_type: EvidenceType | None = Query(default=None),
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> EvidenceListResponse:
    try:
        return EvidenceActionService.list_issue_evidence(
            db,
            issue_id=issue_id,
            evidence_type=evidence_type,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc


@router.get(
    "/{issue_id}/actions",
    response_model=ActionListResponse,
    tags=["EvidenceAndActions"],
    summary="获取问题的行动建议列表与风险等级（M4）",
)
def list_issue_actions(
    issue_id: str,
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> ActionListResponse:
    try:
        return EvidenceActionService.list_issue_actions(db, issue_id=issue_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc


@router.post(
    "/{issue_id}/actions/{action_id}/decision",
    response_model=ActionRecommendationSchema,
    tags=["EvidenceAndActions"],
    summary="提交行动建议的人工决定（高风险行动强制二次确认，M4）",
)
def decide_issue_action(
    issue_id: str,
    action_id: str,
    payload: ActionDecisionRequest,
    role: str = Depends(require_action_decision_role),
    db: Session = Depends(get_db),
) -> ActionRecommendationSchema:
    try:
        return EvidenceActionService.decide_action(
            db,
            issue_id=issue_id,
            action_id=action_id,
            req=payload,
            actor_role=role,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc


@router.post(
    "/{issue_id}/summary-draft",
    response_model=SummaryDraftResponse,
    tags=["EvidenceAndActions"],
    summary="生成调查摘要草稿（仅保存草稿，禁止自动外发，M4）",
)
def create_issue_summary_draft(
    issue_id: str,
    role: str = Depends(require_action_decision_role),
    actor: str = Depends(resolve_demo_actor),
    db: Session = Depends(get_db),
) -> SummaryDraftResponse:
    try:
        return EvidenceActionService.create_summary_draft(
            db,
            issue_id=issue_id,
            actor=actor,
            actor_role=role,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc
