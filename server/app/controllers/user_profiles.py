"""User profile, avatar upload/deletion, and sensitive health-data erasure endpoints."""
from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from sqlalchemy.orm import Session

from server.app.core.auth import AuthPrincipal, ensure_owner_or_admin, require_authenticated
from server.app.db.session import get_db
from server.app.schemas.user_profile import UserProfileResponse, UserProfileUpdate
from server.app.services.auth.user_profile_service import UserProfileService
from server.app.services.media.image_upload_service import ImageUploadService

router = APIRouter()


@router.get(
    "/{user_id}/profile",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
)
def get_user_profile(
    user_id: int,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserProfileResponse:
    """Return the user's health profile, preferences, allergies, and BMI."""
    ensure_owner_or_admin(principal, user_id)
    return UserProfileService.get_or_create_profile(db=db, user_id=user_id)  # type: ignore[return-value]


@router.put(
    "/{user_id}/profile",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
)
def update_user_profile(
    user_id: int,
    data: UserProfileUpdate,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserProfileResponse:
    """Update user profile, body metrics, dietary regimes, allergies, and favourite categories."""
    ensure_owner_or_admin(principal, user_id)
    return UserProfileService.update_profile(db=db, user_id=user_id, data=data)  # type: ignore[return-value]


@router.delete(
    "/{user_id}/health-data",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
)
def clear_user_health_data(
    user_id: int,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserProfileResponse:
    """Erase sensitive health metrics, allergies, and withdraw health consent (FR-U04)."""
    ensure_owner_or_admin(principal, user_id)
    return UserProfileService.clear_health_data(db=db, user_id=user_id)  # type: ignore[return-value]


@router.post(
    "/{user_id}/avatar",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
)
async def upload_user_avatar(
    user_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserProfileResponse:
    """Upload a JPG/PNG avatar (<= 2 MB) to local Backend storage and update `users.avatar_url`."""
    ensure_owner_or_admin(principal, user_id)
    UserProfileService.get_user_profile(db=db, user_id=user_id)
    upload_result = await ImageUploadService.upload_avatar(file=file, request=request, user_id=user_id)
    try:
        return UserProfileService.set_avatar_url(
            db=db,
            user_id=user_id,
            avatar_url=upload_result["url"],
        )  # type: ignore[return-value]
    except Exception:
        ImageUploadService.cleanup_uploaded_image(upload_result)
        raise


@router.delete(
    "/{user_id}/avatar",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
)
def delete_user_avatar(
    user_id: int,
    db: Session = Depends(get_db),
    principal: AuthPrincipal = Depends(require_authenticated),
) -> UserProfileResponse:
    """Remove the user's avatar file and clear `users.avatar_url` (FR-U04)."""
    ensure_owner_or_admin(principal, user_id)
    return UserProfileService.set_avatar_url(db=db, user_id=user_id, avatar_url=None)  # type: ignore[return-value]
