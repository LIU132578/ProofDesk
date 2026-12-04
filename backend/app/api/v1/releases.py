from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_read_role
from app.core.db import get_db
from app.core.exceptions import ResourceNotFoundError
from app.schemas.insights import ReleaseListResponse
from app.services.read_insights import ReadInsightsService

router = APIRouter(prefix="/releases", tags=["Releases"])


@router.get("", response_model=ReleaseListResponse, summary="获取固件版本列表与故障率对比数据")
def list_releases(
    issue_id: str | None = Query(default=None, max_length=32),
    hardware_model: str | None = Query(default=None, max_length=32),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> ReleaseListResponse:
    try:
        return ReadInsightsService.list_releases(
            db,
            issue_id=issue_id,
            hardware_model=hardware_model,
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
