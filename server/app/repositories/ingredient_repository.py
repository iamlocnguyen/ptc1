"""Repository for `ingredients`, `allergens`, `ingredient_seasons`, and `ingredient_allergens`."""
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete, exists, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from server.app.models.allergen import Allergen
from server.app.models.dish_ingredient import DishIngredient
from server.app.models.ingredient import Ingredient
from server.app.models.ingredient_allergen import IngredientAllergen
from server.app.models.ingredient_group import IngredientGroup
from server.app.models.ingredient_season import IngredientSeason
from server.app.models.season import Season
from server.app.repositories.base_repository import BaseRepository


class IngredientRepository(BaseRepository[Ingredient]):
    """Data-access layer for master ingredients, allergen catalog, and seasonal/allergen links."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Ingredient)

    def list_allergens(self) -> List[Allergen]:
        """Return all structured allergen catalog rows ordered by `id`."""
        return list(self.db.scalars(select(Allergen).order_by(Allergen.id)).all())

    def list_allergen_names(self) -> List[str]:
        """Return all allergen group names sorted alphabetically."""
        return list(self.db.scalars(select(Allergen.name).order_by(Allergen.name.asc())).all())

    def find_allergen_by_name_or_code(self, value: str) -> Optional[Allergen]:
        """Look up an allergen matching either lowercase name or lowercase code."""
        low = value.strip().lower()
        return self.db.scalars(
            select(Allergen).where((func.lower(Allergen.name) == low) | (func.lower(Allergen.code) == low))
        ).first()

    def find_by_name_ci(
        self,
        name: str,
        *,
        exclude_id: Optional[int] = None,
    ) -> Optional[Ingredient]:
        """Look up an ingredient by case-insensitive exact name."""
        stmt = select(Ingredient).where(func.lower(Ingredient.name) == name.lower())
        if exclude_id is not None:
            stmt = stmt.where(Ingredient.id != exclude_id)
        return self.db.scalar(stmt)

    def find_with_relations(self, ingredient_id: int) -> Optional[Ingredient]:
        """Load an ingredient with eager-loaded group, season links, and allergen links."""
        return self.db.scalar(
            select(Ingredient)
            .options(
                joinedload(Ingredient.group),
                selectinload(Ingredient.season_links),
                selectinload(Ingredient.allergen_links).joinedload(IngredientAllergen.allergen),
            )
            .where(Ingredient.id == ingredient_id)
        )

    def list_filtered(
        self,
        *,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        group_id: Optional[int] = None,
        allergen_group: Optional[str] = None,
        is_active_only: bool = False,
    ) -> Tuple[int, List[Ingredient]]:
        """Return `(total_count, page_items)` matching catalog filters."""
        stmt = select(Ingredient).options(
            joinedload(Ingredient.group),
            selectinload(Ingredient.season_links),
            selectinload(Ingredient.allergen_links).joinedload(IngredientAllergen.allergen),
        )
        count_stmt = select(func.count(Ingredient.id))

        if is_active_only:
            stmt = stmt.where(Ingredient.is_active.is_(True))
            count_stmt = count_stmt.where(Ingredient.is_active.is_(True))
        if group_id is not None:
            stmt = stmt.where(Ingredient.group_id == group_id)
            count_stmt = count_stmt.where(Ingredient.group_id == group_id)
        if allergen_group and allergen_group.strip():
            ag = allergen_group.strip().lower()
            cond = exists(
                select(IngredientAllergen.ingredient_id)
                .join(Allergen, IngredientAllergen.allergen_id == Allergen.id)
                .where(
                    IngredientAllergen.ingredient_id == Ingredient.id,
                    (func.lower(Allergen.name) == ag) | (func.lower(Allergen.code) == ag),
                )
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        if search and search.strip():
            kw = f"%{search.strip()}%"
            stmt = stmt.where(Ingredient.name.ilike(kw))
            count_stmt = count_stmt.where(Ingredient.name.ilike(kw))

        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(stmt.order_by(Ingredient.name.asc()).offset(skip).limit(limit)).unique().all()
        )
        return total, items

    def get_dish_counts(self, ingredient_ids: List[int]) -> Dict[int, int]:
        """Return `{ingredient_id: dish_count}` for the given IDs."""
        if not ingredient_ids:
            return {}
        rows = self.db.execute(
            select(DishIngredient.ingredient_id, func.count(DishIngredient.dish_id))
            .where(DishIngredient.ingredient_id.in_(ingredient_ids))
            .group_by(DishIngredient.ingredient_id)
        ).all()
        return {int(iid): int(cnt) for iid, cnt in rows}

    def count_dishes(self, ingredient_id: int) -> int:
        """Count dishes referencing `ingredient_id`."""
        return int(
            self.db.scalar(
                select(func.count(DishIngredient.dish_id)).where(DishIngredient.ingredient_id == ingredient_id)
            ) or 0
        )

    def group_exists(self, group_id: int) -> bool:
        """Return `True` if `ingredient_groups.id == group_id` exists."""
        return self.db.get(IngredientGroup, group_id) is not None

    def replace_season(self, ingredient_id: int, season_id: Optional[int]) -> None:
        """Replace an ingredient's season link without committing."""
        self.db.execute(delete(IngredientSeason).where(IngredientSeason.ingredient_id == ingredient_id))
        if season_id is not None and self.db.get(Season, season_id):
            self.db.add(IngredientSeason(ingredient_id=ingredient_id, season_id=season_id))

    def replace_allergen(self, ingredient_id: int, allergen_id: Optional[int]) -> None:
        """Replace an ingredient's allergen link without committing."""
        self.db.execute(delete(IngredientAllergen).where(IngredientAllergen.ingredient_id == ingredient_id))
        if allergen_id is not None:
            self.db.add(IngredientAllergen(ingredient_id=ingredient_id, allergen_id=allergen_id))
