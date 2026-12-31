from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from server.app.core.auth import (
    AuthPrincipal,
    ensure_owner_or_admin,
    require_authenticated,
)
from server.app.db.session import get_db
from server.app.schemas.opinion import (
    OpinionCreate,
    OpinionIncrementRequest,
    OpinionResponse,
)
from server.app.services.system.opinion_service import OpinionService

router = APIRouter()


@router.get(
    "/{user_id}/opinions",
    response_model=List[OpinionResponse],
    status_code=status.HTTP_200_OK,
)
def get_user_opinions(
    user_id: int,
    hide: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> List[OpinionResponse]:
    ensure_owner_or_admin(principal, user_id)
    return OpinionService.get_user_opinions(db=db, user_id=user_id, hide=hide)


@router.post(
    "/{user_id}/opinions",
    response_model=OpinionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user_opinion(
    user_id: int,
    data: OpinionCreate,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> OpinionResponse:
    ensure_owner_or_admin(principal, user_id)
    return OpinionService.create_or_update_opinion(db=db, user_id=user_id, data=data)


@router.post(
    "/{user_id}/opinions/increment",
    response_model=OpinionResponse,
    status_code=status.HTTP_200_OK,
)
def increment_user_opinion(
    user_id: int,
    data: OpinionIncrementRequest,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> OpinionResponse:
    ensure_owner_or_admin(principal, user_id)
    return OpinionService.increment_score(
        db=db,
        user_id=user_id,
        category_id=data.category_id,
        delta=data.delta,
        hide=data.hide,
    )


@router.delete(
    "/{user_id}/opinions/{opinion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_user_opinion(
    user_id: int,
    opinion_id: int,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> None:
    ensure_owner_or_admin(principal, user_id)
    OpinionService.delete_user_opinion(db=db, user_id=user_id, opinion_id=opinion_id)
