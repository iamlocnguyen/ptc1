"""User account authentication, brute-force lockout, password change, and account deletion service."""
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.cores.auth import revoke_actor_sessions
from server.app.cores.recommendation_config import (
    ACCOUNT_LOCKOUT_MINUTES,
    MAX_FAILED_LOGIN_ATTEMPTS,
)
from server.app.cores.security import hash_password, verify_password
from server.app.models.user import User
from server.app.dtos.user import UserRegister
from server.app.repositories.user_repository import UserRepository
from server.app.services.media.image_upload_service import ImageUploadService


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


class UserService:
    """Handles user registration, authentication with lockout, password change, and account deletion."""

    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        """Look up a user by normalized lowercase email."""
        return UserRepository(db).find_by_email(email.strip().lower())

    @staticmethod
    def create_user(db: Session, user_in: UserRegister) -> User:
        """Create a new user account with hashed password and consent timestamp."""
        now = datetime.now(timezone.utc)
        db_user = User(
            email=user_in.email.strip().lower(),
            hashed_password=hash_password(user_in.password),
            full_name=user_in.full_name,
            phone=user_in.phone.strip() if user_in.phone else None,
            status="ACTIVE",
            consent_at=now,
            created_at=now,
            updated_at=now,
        )
        return UserRepository(db).save(db_user, commit=True)

    @staticmethod
    def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
        """Authenticate a user and enforce 15-minute lockout after 5 consecutive failed attempts (NFR-02).

        Raises:
            HTTPException(423): If the account is currently locked due to too many failed logins.
        """
        clean_email = email.strip().lower()
        user = UserService.get_user_by_email(db, clean_email)
        if not user:
            return None

        now = datetime.now(timezone.utc)
        if user.locked_until is not None and _as_utc(user.locked_until) > now:
            remaining_mins = max(1, int((_as_utc(user.locked_until) - now).total_seconds() // 60) + 1)
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Tài khoản đang bị tạm khóa do nhập sai mật khẩu quá {MAX_FAILED_LOGIN_ATTEMPTS} lần. Vui lòng thử lại sau khoảng {remaining_mins} phút.",
            )

        repo = UserRepository(db)
        if not verify_password(password, user.hashed_password):
            user.failed_login_count = int(user.failed_login_count or 0) + 1
            if user.failed_login_count >= MAX_FAILED_LOGIN_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=ACCOUNT_LOCKOUT_MINUTES)
            user.updated_at = now
            repo.commit()
            if user.locked_until is not None and _as_utc(user.locked_until) > now:
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail=f"Bạn đã nhập sai mật khẩu {MAX_FAILED_LOGIN_ATTEMPTS} lần liên tiếp. Tài khoản bị tạm khóa {ACCOUNT_LOCKOUT_MINUTES} phút.",
                )
            return None

        if user.failed_login_count or user.locked_until is not None:
            user.failed_login_count = 0
            user.locked_until = None
            user.updated_at = now
            repo.commit()
        return user

    @staticmethod
    def change_password(
        db: Session,
        user_id: int,
        current_password: str,
        new_password: str,
        keep_session_id: Optional[int] = None,
    ) -> int:
        """Change user password after verifying current password and revoke all other sessions (FR-U04).

        Returns:
            Number of other sessions revoked.
        """
        repo = UserRepository(db)
        user = repo.find_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")
        if not verify_password(current_password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mật khẩu hiện tại không đúng.")
        user.hashed_password = hash_password(new_password)
        user.updated_at = datetime.now(timezone.utc)
        repo.commit()
        return revoke_actor_sessions(db, "user", user_id, exclude_session_id=keep_session_id)

    @staticmethod
    def delete_account(db: Session, user_id: int, password: str) -> None:
        """Permanently delete a user account after password confirmation (FR-U04).

        Cascade deletes sessions, preferences, allergies, favourites, history, and reviews;
        preserves submitted restaurant_reports with `user_id = NULL`.
        """
        repo = UserRepository(db)
        user = repo.find_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy người dùng.")
        if not verify_password(password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Mật khẩu xác nhận không đúng.")
        old_avatar = user.avatar_url
        repo.delete(user)
        repo.commit()
        if old_avatar:
            ImageUploadService.delete_local_file_by_url(old_avatar)

    @staticmethod
    def seed_default_user(db: Session) -> User:
        """Ensure the default demo user account exists."""
        default_email = "user@example.com"
        repo = UserRepository(db)
        user = repo.find_by_email(default_email)
        if not user:
            now = datetime.now(timezone.utc)
            user = User(
                email=default_email,
                hashed_password=hash_password("User1234"),
                full_name="Nguyễn Văn Thực Khách",
                phone="0912345678",
                status="ACTIVE",
                consent_at=now,
                created_at=now,
                updated_at=now,
            )
            user = repo.save(user, commit=True)
        return user
