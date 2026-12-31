"""Session-based authentication and authorization helpers backed by `auth_sessions`."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Literal, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from server.app.db.session import get_db
from server.app.models.admin import Admin
from server.app.models.auth_session import AuthSession
from server.app.models.user import User

ActorType = Literal["admin", "user"]

ADMIN_SESSION_TTL = timedelta(hours=8)
USER_SESSION_TTL = timedelta(days=7)
_LAST_SEEN_UPDATE_INTERVAL = timedelta(minutes=5)

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthPrincipal:
    """Authenticated actor resolved from a validated bearer session."""

    session_id: int
    actor_type: ActorType
    actor_id: int
    email: str
    full_name: Optional[str]
    expires_at: datetime


def hash_session_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest of a raw bearer session token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def create_auth_session(
    db: Session,
    actor_type: ActorType,
    actor_id: int,
    ttl: Optional[timedelta] = None,
) -> str:
    """Create and persist a new authentication session and return the raw bearer token."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_session_token(raw_token)
    now = datetime.now(timezone.utc)
    effective_ttl = ttl if ttl is not None else (
        ADMIN_SESSION_TTL if actor_type == "admin" else USER_SESSION_TTL
    )
    session_row = AuthSession(
        token_hash=token_hash,
        user_id=actor_id if actor_type == "user" else None,
        admin_id=actor_id if actor_type == "admin" else None,
        expires_at=now + effective_ttl,
        created_at=now,
        last_seen_at=now,
    )
    db.add(session_row)
    db.commit()
    return raw_token


def revoke_session_by_token(db: Session, raw_token: str) -> bool:
    """Revoke a single active session identified by its raw bearer token."""
    cleaned = (raw_token or "").strip()
    if not cleaned:
        return False
    token_hash = hash_session_token(cleaned)
    now = datetime.now(timezone.utc)
    result = db.execute(
        update(AuthSession)
        .where(
            AuthSession.token_hash == token_hash,
            AuthSession.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    db.commit()
    return bool(result.rowcount)


def revoke_actor_sessions(
    db: Session,
    actor_type: ActorType,
    actor_id: int,
    exclude_session_id: Optional[int] = None,
) -> int:
    """Revoke all active sessions belonging to a specific admin or user.

    Args:
        db: Active database session.
        actor_type: 'admin' or 'user'.
        actor_id: Owner primary key.
        exclude_session_id: Optional session ID to keep active (used on password change).
    """
    now = datetime.now(timezone.utc)
    owner_col = AuthSession.admin_id if actor_type == "admin" else AuthSession.user_id
    stmt = (
        update(AuthSession)
        .where(owner_col == actor_id, AuthSession.revoked_at.is_(None))
    )
    if exclude_session_id is not None:
        stmt = stmt.where(AuthSession.id != exclude_session_id)
    result = db.execute(stmt.values(revoked_at=now))
    db.commit()
    return int(result.rowcount or 0)


def purge_expired_sessions(db: Session) -> int:
    """Delete expired or long-revoked session rows."""
    now = datetime.now(timezone.utc)
    revoked_cutoff = now - timedelta(days=7)
    result = db.execute(
        delete(AuthSession).where(
            (AuthSession.expires_at <= now)
            | (AuthSession.revoked_at.is_not(None) & (AuthSession.revoked_at <= revoked_cutoff))
        )
    )
    db.commit()
    return int(result.rowcount or 0)


def _unauthorized(detail: str = "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _resolve_principal_from_token(db: Session, raw_token: str) -> AuthPrincipal:
    """Validate a raw bearer token against `auth_sessions` and the owning user/admin."""
    token_hash = hash_session_token(raw_token)
    session_row = db.scalar(
        select(AuthSession).where(AuthSession.token_hash == token_hash)
    )
    if session_row is None or session_row.revoked_at is not None:
        raise _unauthorized("Phiên đăng nhập không hợp lệ hoặc đã đăng xuất.")

    now = datetime.now(timezone.utc)
    expires_at = _ensure_utc(session_row.expires_at)
    if expires_at <= now:
        raise _unauthorized("Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.")

    if session_row.admin_id is not None:
        admin = db.get(Admin, session_row.admin_id)
        if admin is None or not admin.is_active:
            raise _unauthorized("Tài khoản quản trị không tồn tại hoặc đã bị vô hiệu hóa.")
        actor_type: ActorType = "admin"
        actor_id = int(admin.id or session_row.admin_id)
        email = admin.email
        full_name = admin.full_name
    elif session_row.user_id is not None:
        user = db.get(User, session_row.user_id)
        if user is None:
            raise _unauthorized("Tài khoản người dùng không tồn tại.")
        user_status = (user.status or "ACTIVE").upper()
        if user_status in ("BANNED", "INACTIVE"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tài khoản của bạn đã bị khóa hoặc tạm ngừng hoạt động.",
            )
        actor_type = "user"
        actor_id = int(user.id or session_row.user_id)
        email = user.email
        full_name = user.full_name
    else:
        raise _unauthorized("Loại phiên đăng nhập không hợp lệ.")

    last_seen = _ensure_utc(session_row.last_seen_at) if session_row.last_seen_at else None
    if last_seen is None or (now - last_seen) >= _LAST_SEEN_UPDATE_INTERVAL:
        session_row.last_seen_at = now
        db.commit()

    return AuthPrincipal(
        session_id=int(session_row.id or 0),
        actor_type=actor_type,
        actor_id=actor_id,
        email=email,
        full_name=full_name,
        expires_at=expires_at,
    )


def get_optional_principal(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[AuthPrincipal]:
    """Resolve current principal if Authorization header is supplied, else return None.

    Raises 401 when an Authorization header is present but expired/revoked/malformed
    so the client never silently falls back to guest mode (Table 3.66).
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.strip():
        return None
    if creds is None or creds.scheme.lower() != "bearer" or not creds.credentials.strip():
        raise _unauthorized("Header Authorization phải theo chuẩn Bearer <session_id>.")
    return _resolve_principal_from_token(db, creds.credentials.strip())


def require_authenticated(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthPrincipal:
    """FastAPI dependency requiring a valid active Admin or User session."""
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.strip():
        raise _unauthorized("Vui lòng đăng nhập và gửi kèm Authorization: Bearer <session_id>.")
    if creds is None or creds.scheme.lower() != "bearer" or not creds.credentials.strip():
        raise _unauthorized("Header Authorization phải theo chuẩn Bearer <session_id>.")
    return _resolve_principal_from_token(db, creds.credentials.strip())


def require_admin(
    principal: AuthPrincipal = Depends(require_authenticated),
) -> AuthPrincipal:
    """FastAPI dependency restricting access exclusively to active Admin sessions."""
    if principal.actor_type != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Chỉ quản trị viên mới có quyền thực hiện thao tác này.",
        )
    return principal


def require_user(
    principal: AuthPrincipal = Depends(require_authenticated),
) -> AuthPrincipal:
    """FastAPI dependency restricting access exclusively to active User sessions."""
    if principal.actor_type != "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Thao tác này chỉ dành cho tài khoản thực khách (User).",
        )
    return principal


def ensure_owner_or_admin(principal: AuthPrincipal, target_user_id: int) -> None:
    """Enforce that the caller is either an Admin or the User matching `target_user_id`."""
    if principal.actor_type == "admin":
        return
    if principal.actor_type == "user" and principal.actor_id == target_user_id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Bạn không có quyền truy cập hoặc chỉnh sửa dữ liệu của người dùng khác.",
    )
