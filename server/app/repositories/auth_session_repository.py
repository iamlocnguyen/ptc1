"""Repository for `auth_sessions` persistence, revocation, and cleanup."""
from datetime import datetime
from typing import Optional

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from server.app.models.auth_session import AuthSession
from server.app.repositories.base_repository import BaseRepository


class AuthSessionRepository(BaseRepository[AuthSession]):
    """Data-access layer for persistent bearer sessions in `auth_sessions`."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, AuthSession)

    def find_by_token_hash(self, token_hash: str) -> Optional[AuthSession]:
        """Look up a session row by its SHA-256 token hash."""
        return self.db.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash))

    def revoke_by_token_hash(self, token_hash: str, revoked_at: datetime) -> bool:
        """Mark an active session revoked by token hash; returns `True` if a row changed."""
        result = self.db.execute(
            update(AuthSession)
            .where(AuthSession.token_hash == token_hash, AuthSession.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
        self.db.commit()
        return bool(result.rowcount)

    def revoke_by_actor(
        self,
        actor_type: str,
        actor_id: int,
        revoked_at: datetime,
        exclude_session_id: Optional[int] = None,
    ) -> int:
        """Revoke all active sessions for a user or admin, optionally preserving one session."""
        owner_col = AuthSession.admin_id if actor_type == "admin" else AuthSession.user_id
        stmt = update(AuthSession).where(owner_col == actor_id, AuthSession.revoked_at.is_(None))
        if exclude_session_id is not None:
            stmt = stmt.where(AuthSession.id != exclude_session_id)
        result = self.db.execute(stmt.values(revoked_at=revoked_at))
        self.db.commit()
        return int(result.rowcount or 0)

    def purge_expired(self, now: datetime, revoked_cutoff: datetime) -> int:
        """Delete expired sessions and sessions revoked before `revoked_cutoff`."""
        result = self.db.execute(
            delete(AuthSession).where(
                (AuthSession.expires_at <= now)
                | (AuthSession.revoked_at.is_not(None) & (AuthSession.revoked_at <= revoked_cutoff))
            )
        )
        self.db.commit()
        return int(result.rowcount or 0)

    def touch_last_seen(self, session_row: AuthSession, now: datetime) -> None:
        """Update `last_seen_at` and commit."""
        session_row.last_seen_at = now
        self.db.commit()
