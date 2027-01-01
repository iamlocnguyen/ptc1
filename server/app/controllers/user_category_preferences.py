"""Controller for `user_category_preferences` (Table 3.49 & FR-U06)."""
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from server.app.cores.auth import (
    AuthPrincipal,
    ensure_owner_or_admin,
    require_authenticated,
)
from server.app.dbs.session import get_db
from server.app.dtos.user_category_preference import (
    UserCategoryPreferenceIncrementRequest,
    UserCategoryPreferenceResponse,
    UserCategoryPreferenceUpsert,
)
from server.app.services.auth.user_category_preference_service import (
    UserCategoryPreferenceService,
)

router = APIRouter()


@router.get(
    "/{user_id}/category-preferences",
    response_model=List[UserCategoryPreferenceResponse],
    status_code=status.HTTP_200_OK,
)
def get_user_category_preferences(
    user_id: int,
    is_favourite: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> List[UserCategoryPreferenceResponse]:
    """List a user's category interest scores and favourite flags."""
    ensure_owner_or_admin(principal, user_id)
    return UserCategoryPreferenceService.list_preferences(
        db=db, user_id=user_id, is_favourite=is_favourite
    )  # type: ignore[return-value]


@router.post(
    "/{user_id}/category-preferences",
    response_model=UserCategoryPreferenceResponse,
    status_code=status.HTTP_201_CREATED,
)
def upsert_user_category_preference(
    user_id: int,
    data: UserCategoryPreferenceUpsert,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserCategoryPreferenceResponse:
    """Create or update a user's favourite category preference (±30 points)."""
    ensure_owner_or_admin(principal, user_id)
    return UserCategoryPreferenceService.upsert_preference(
        db=db, user_id=user_id, data=data
    )  # type: ignore[return-value]


@router.post(
    "/{user_id}/category-preferences/increment",
    response_model=UserCategoryPreferenceResponse,
    status_code=status.HTTP_200_OK,
)
def increment_user_category_preference(
    user_id: int,
    data: UserCategoryPreferenceIncrementRequest,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserCategoryPreferenceResponse:
    """Increment a user's interest score for a category (clamped to 0..100)."""
    ensure_owner_or_admin(principal, user_id)
    return UserCategoryPreferenceService.increment_score(
        db=db,
        user_id=user_id,
        category_id=data.category_id,
        delta=data.delta,
    )  # type: ignore[return-value]


@router.delete(
    "/{user_id}/category-preferences/{preference_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_user_category_preference(
    user_id: int,
    preference_id: int,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> None:
    """Delete a category preference entry belonging to `user_id`."""
    ensure_owner_or_admin(principal, user_id)
    UserCategoryPreferenceService.delete_preference(
        db=db, user_id=user_id, preference_id=preference_id
    )
