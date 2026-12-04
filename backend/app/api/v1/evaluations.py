from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_eval_role, require_read_role
from app.core.db import get_db
from app.core.exceptions import ResourceNotFoundError
from app.schemas.evaluations import (
    EvaluationRunCreateRequest,
    EvaluationRunDetailSchema,
    EvaluationRunListResponse,
    HumanReviewCreateRequest,
    HumanReviewSchema,
    ReviewAdjudicationRequest,
    ReviewAdjudicationSchema,
)
from app.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/evaluations", tags=["Evaluations"])


@router.post(
    "/runs",
    response_model=EvaluationRunDetailSchema,
    status_code=status.HTTP_201_CREATED,
    summary="触发一次 20 条 Golden Set 自动评测运行",
)
def create_evaluation_run(
    payload: EvaluationRunCreateRequest | None = None,
    role: str = Depends(require_eval_role),
    db: Session = Depends(get_db),
) -> EvaluationRunDetailSchema:
    req = payload or EvaluationRunCreateRequest()
    return EvaluationService.run_golden_set(db, req=req, actor_role=role)


@router.get(
    "/runs",
    response_model=EvaluationRunListResponse,
    summary="获取历史评测运行列表（用于版本回归对比）",
)
def list_evaluation_runs(
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> EvaluationRunListResponse:
    return EvaluationService.list_runs(db)


@router.get(
    "/runs/{eval_run_id}",
    response_model=EvaluationRunDetailSchema,
    summary="获取单次评测详情与逐案结果",
)
def get_evaluation_run_detail(
    eval_run_id: str,
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> EvaluationRunDetailSchema:
    try:
        return EvaluationService.get_run_detail(db, eval_run_id=eval_run_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc


@router.post(
    "/case-results/{case_result_id}/reviews",
    response_model=HumanReviewSchema,
    status_code=status.HTTP_201_CREATED,
    summary="提交领域复核或产品复核记录",
)
def submit_human_review(
    case_result_id: str,
    payload: HumanReviewCreateRequest,
    role: str = Depends(require_eval_role),
    db: Session = Depends(get_db),
) -> HumanReviewSchema:
    try:
        return EvaluationService.submit_human_review(
            db, case_result_id=case_result_id, req=payload, actor_role=role
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc


@router.post(
    "/case-results/{case_result_id}/adjudicate",
    response_model=ReviewAdjudicationSchema,
    summary="记录双人复核分歧的最终裁决（保留分歧原貌）",
)
def adjudicate_case_review(
    case_result_id: str,
    payload: ReviewAdjudicationRequest,
    role: str = Depends(require_eval_role),
    db: Session = Depends(get_db),
) -> ReviewAdjudicationSchema:
    try:
        return EvaluationService.adjudicate_case_review(
            db, case_result_id=case_result_id, req=payload, actor_role=role
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "NOT_FOUND", "message": str(exc)},
        ) from exc
