from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.v1.deps import require_read_role
from app.core.db import get_db
from app.core.exceptions import ResourceNotFoundError
from app.schemas.insights import CustomerListResponse, CustomerTierType
from app.services.read_insights import ReadInsightsService

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("", response_model=CustomerListResponse, summary="获取受影响客户列表")
def list_customers(
    issue_id: str | None = Query(default=None, max_length=32),
    tier: CustomerTierType | None = Query(default=None),
    region: str | None = Query(default=None, max_length=64),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    _role: str = Depends(require_read_role),
    db: Session = Depends(get_db),
) -> CustomerListResponse:
    try:
        return ReadInsightsService.list_customers(
            db,
            issue_id=issue_id,
            tier=tier,
            region=region,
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
