"""Repository for `tags` along with `dish_tags` and `context_rule_tags` usage counts."""
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.app.models.context_rule_tag import ContextRuleTag
from server.app.models.dish_tag import DishTag
from server.app.models.tag import Tag
from server.app.repositories.base_repository import BaseRepository


class TagRepository(BaseRepository[Tag]):
    """Data-access layer for master `tags` and tag usage counts."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Tag)

    def find_by_code(self, code: str) -> Optional[Tag]:
        """Look up a tag by its unique uppercase code."""
        return self.db.scalars(select(Tag).where(Tag.code == code)).first()

    def find_by_name_ci(self, name: str) -> Optional[Tag]:
        """Look up a tag by case-insensitive exact name."""
        return self.db.scalars(select(Tag).where(func.lower(Tag.name) == name.lower())).first()

    def list_all(self) -> List[Tag]:
        """Return all tags ordered alphabetically by name."""
        return list(self.db.scalars(select(Tag).order_by(Tag.name.asc())).all())

    def get_dish_tag_counts(self) -> Dict[int, int]:
        """Return `{tag_id: dish_count}` from `dish_tags`."""
        return {
            int(tid): int(cnt)
            for tid, cnt in self.db.execute(
                select(DishTag.tag_id, func.count(DishTag.dish_id)).group_by(DishTag.tag_id)
            ).all()
        }

    def get_context_rule_tag_counts(self) -> Dict[int, int]:
        """Return `{tag_id: rule_count}` from `context_rule_tags`."""
        return {
            int(tid): int(cnt)
            for tid, cnt in self.db.execute(
                select(ContextRuleTag.tag_id, func.count(ContextRuleTag.rule_id)).group_by(ContextRuleTag.tag_id)
            ).all()
        }
