from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from server.app.db.session import get_db
from server.app.schemas.opinion import OpinionCreate, OpinionResponse
from server.app.services.opinion_service import OpinionService

router = APIRouter()


@router.get(
    "/{user_id}/options",
    response_model=List[OpinionResponse],
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Deprecated] Lấy danh sách tùy chọn danh mục (dùng /opinions)",
)
def get_user_options(
    user_id: int,
    hide: Optional[bool] = Query(None, description="Lọc theo trạng thái ẩn (true/false)"),
    db: Session = Depends(get_db),
) -> List[OpinionResponse]:
    return OpinionService.get_user_opinions(db=db, user_id=user_id, hide=hide)


@router.post(
    "/{user_id}/options",
    response_model=OpinionResponse,
    status_code=status.HTTP_201_CREATED,
    deprecated=True,
    summary="[Deprecated] Tạo hoặc cập nhật tùy chọn danh mục (dùng /opinions)",
)
def create_user_option(
    user_id: int,
    data: OpinionCreate,
    db: Session = Depends(get_db),
) -> OpinionResponse:
    return OpinionService.create_or_update_opinion(db=db, user_id=user_id, data=data)


@router.delete(
    "/{user_id}/options/{option_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    deprecated=True,
    summary="[Deprecated] Xóa tùy chọn danh mục (dùng /opinions)",
)
def delete_user_option(
    user_id: int,
    option_id: int,
    db: Session = Depends(get_db),
) -> None:
    OpinionService.delete_user_opinion(db=db, user_id=user_id, opinion_id=option_id)
