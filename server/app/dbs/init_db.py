"""Database initialization entrypoint: runs the 36-table schema migration and default account seeding."""
import logging

from sqlalchemy.orm import Session

from server.app.dbs.schema_v36_migration import run_v36_migration_if_needed
from server.app.dbs.session import SessionLocal, engine
from server.app.services.auth.admin_service import AdminService
from server.app.services.auth.user_service import UserService

logger = logging.getLogger(__name__)


def init_database(db_session: Session = None) -> None:  # type: ignore[assignment]
    """Initialize PostgreSQL/PostGIS schema to the 36-table Word specification and seed default accounts."""
    with engine.begin() as conn:
        migrated = run_v36_migration_if_needed(conn)
        if migrated:
            logger.info("Successfully migrated ptc1_db to 36-table schema.")

    own_session = db_session is None
    db = SessionLocal() if own_session else db_session
    try:
        AdminService.seed_default_admin(db)
        UserService.seed_default_user(db)
    finally:
        if own_session:
            db.close()
