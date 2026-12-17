from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from server.app.core.auth import (
    AuthPrincipal,
    ensure_owner_or_admin,
    require_authenticated,
)
from server.app.db.session import get_db
from server.app.schemas.user_history import (
    UserHistoryCreate,
    UserHistoryItem,
    UserHistoryListResponse,
)
from server.app.services.user_history_service import UserHistoryService

router = APIRouter()


@router.post(
    "/history",
    response_model=UserHistoryItem,
    status_code=status.HTTP_201_CREATED,
    summary="Ghi nhận lịch sử tương tác của người dùng (view, click_route, check_in)",
)
def record_user_history(
    data: UserHistoryCreate,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserHistoryItem:
    ensure_owner_or_admin(principal, data.user_id)
    return UserHistoryService.record_history(db=db, data=data)


@router.get(
    "/users/me/history",
    response_model=UserHistoryListResponse,
    summary="Lấy lịch sử tương tác của người dùng hiện tại",
)
def get_my_history(
    user_id: int = Query(..., ge=1, description="ID người dùng hiện tại"),
    action_type: Optional[Literal["view", "click_route", "check_in"]] = Query(
        default=None, description="Lọc theo loại tương tác"
    ),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserHistoryListResponse:
    ensure_owner_or_admin(principal, user_id)
    result = UserHistoryService.list_user_history(
        db=db,
        user_id=user_id,
        action_type=action_type,
        skip=skip,
        limit=limit,
    )
    return UserHistoryListResponse(**result)
