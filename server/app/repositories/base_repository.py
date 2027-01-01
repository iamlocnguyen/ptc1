"""Generic base repository providing shared SQLAlchemy CRUD/session primitives."""
from typing import Generic, Iterable, Optional, Type, TypeVar

from sqlalchemy.orm import Session

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    """Base data-access class mirroring Spring Data's `JpaRepository` helpers.

    Args:
        db: Active SQLAlchemy session scoped to the current request or task.
        model: SQLModel/SQLAlchemy entity class managed by this repository.
    """

    def __init__(self, db: Session, model: Type[ModelT]) -> None:
        self.db = db
        self.model = model

    def find_by_id(self, entity_id: int) -> Optional[ModelT]:
        """Return an entity by primary key, or `None` if absent."""
        return self.db.get(self.model, entity_id)

    def add(self, entity: ModelT) -> ModelT:
        """Stage a new entity instance in the session without committing."""
        self.db.add(entity)
        return entity

    def add_all(self, entities: Iterable[ModelT]) -> None:
        """Stage multiple entities in the session without committing."""
        self.db.add_all(list(entities))

    def delete(self, entity: ModelT) -> None:
        """Mark an entity for deletion without committing."""
        self.db.delete(entity)

    def flush(self) -> None:
        """Flush staged SQL statements to obtain generated keys."""
        self.db.flush()

    def commit(self) -> None:
        """Commit the current transaction."""
        self.db.commit()

    def rollback(self) -> None:
        """Roll back the current transaction."""
        self.db.rollback()

    def refresh(self, entity: ModelT) -> ModelT:
        """Reload an entity's attributes from the database."""
        self.db.refresh(entity)
        return entity

    def expire(self, entity: ModelT) -> None:
        """Expire cached attributes/relationships on an entity."""
        self.db.expire(entity)

    def save(self, entity: ModelT, *, commit: bool = True) -> ModelT:
        """Add an entity, optionally commit, and refresh generated columns."""
        self.db.add(entity)
        if commit:
            self.db.commit()
            self.db.refresh(entity)
        return entity
