"""Repository for `users` and user-owned preference/allergy/dietary links."""
from typing import Iterable, List, Optional, Set

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from server.app.models.allergen import Allergen
from server.app.models.category import Category
from server.app.models.dietary_type import DietaryType
from server.app.models.ingredient import Ingredient
from server.app.models.user import User
from server.app.models.user_allergen import UserAllergen
from server.app.models.user_allergy import UserAllergy
from server.app.models.user_dietary_preference import UserDietaryPreference
from server.app.repositories.base_repository import BaseRepository


class UserRepository(BaseRepository[User]):
    """Data-access layer for `users` and normalized allergy/dietary junction tables."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, User)

    def find_by_email(self, email: str) -> Optional[User]:
        """Look up a user by exact normalized lowercase email."""
        return self.db.scalars(select(User).where(User.email == email)).first()

    def find_by_id_for_update(self, user_id: int) -> Optional[User]:
        """Load a user row with a `FOR UPDATE` row lock."""
        return self.db.scalars(select(User).where(User.id == user_id).with_for_update()).first()

    def find_profile_with_relations(self, user_id: int) -> Optional[User]:
        """Load a user with eager-loaded category prefs, allergies, allergens, and dietary links."""
        return self.db.scalar(
            select(User)
            .options(
                selectinload(User.category_preferences),
                selectinload(User.allergy_links).selectinload(UserAllergy.ingredient),
                selectinload(User.allergen_links).selectinload(UserAllergen.allergen),
                selectinload(User.dietary_links).selectinload(UserDietaryPreference.dietary_type),
            )
            .where(User.id == user_id)
        )

    def list_all(self, skip: int = 0, limit: Optional[int] = 100) -> List[User]:
        """List users ordered newest-first with optional pagination."""
        stmt = select(User).order_by(User.id.desc()).offset(skip)
        if limit is not None and limit > 0:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt).all())

    def find_valid_category_ids(self, category_ids: Iterable[int]) -> Set[int]:
        """Filter an iterable of IDs down to existing `categories.id` values."""
        ids = list(category_ids)
        if not ids:
            return set()
        return {int(x) for x in self.db.scalars(select(Category.id).where(Category.id.in_(ids))).all()}

    def find_valid_allergen_ids(self, allergen_ids: Iterable[int]) -> Set[int]:
        """Filter an iterable of IDs down to existing `allergens.id` values."""
        ids = list(allergen_ids)
        if not ids:
            return set()
        return {int(x) for x in self.db.scalars(select(Allergen.id).where(Allergen.id.in_(ids))).all()}

    def find_valid_ingredient_ids(self, ingredient_ids: Iterable[int]) -> Set[int]:
        """Filter an iterable of IDs down to existing `ingredients.id` values."""
        ids = list(ingredient_ids)
        if not ids:
            return set()
        return {int(x) for x in self.db.scalars(select(Ingredient.id).where(Ingredient.id.in_(ids))).all()}

    def find_valid_dietary_type_ids(self, dietary_type_ids: Iterable[int]) -> Set[int]:
        """Filter an iterable of IDs down to existing `dietary_types.id` values."""
        ids = list(dietary_type_ids)
        if not ids:
            return set()
        return {int(x) for x in self.db.scalars(select(DietaryType.id).where(DietaryType.id.in_(ids))).all()}

    def list_all_allergens(self) -> List[Allergen]:
        """Return all master allergen rows."""
        return list(self.db.scalars(select(Allergen)).all())

    def list_all_ingredients(self) -> List[Ingredient]:
        """Return all master ingredient rows."""
        return list(self.db.scalars(select(Ingredient)).all())

    def list_all_dietary_types(self) -> List[DietaryType]:
        """Return all master dietary type rows."""
        return list(self.db.scalars(select(DietaryType)).all())

    def replace_allergies(
        self,
        user_id: int,
        allergen_ids: Iterable[int],
        ingredient_ids: Iterable[int],
    ) -> None:
        """Replace a user's `user_allergens` and `user_allergies` rows without committing."""
        self.db.execute(delete(UserAllergen).where(UserAllergen.user_id == user_id))
        self.db.execute(delete(UserAllergy).where(UserAllergy.user_id == user_id))
        for aid in sorted(set(allergen_ids)):
            self.db.add(UserAllergen(user_id=user_id, allergen_id=aid))
        for iid in sorted(set(ingredient_ids)):
            self.db.add(UserAllergy(user_id=user_id, ingredient_id=iid))

    def clear_allergies(self, user_id: int) -> None:
        """Delete all `user_allergies` and `user_allergens` rows for a user without committing."""
        self.db.execute(delete(UserAllergy).where(UserAllergy.user_id == user_id))
        self.db.execute(delete(UserAllergen).where(UserAllergen.user_id == user_id))

    def replace_dietary_preferences(self, user_id: int, dietary_type_ids: Iterable[int]) -> None:
        """Replace a user's `user_dietary_preferences` rows without committing."""
        self.db.execute(delete(UserDietaryPreference).where(UserDietaryPreference.user_id == user_id))
        for dtid in sorted(set(dietary_type_ids)):
            self.db.add(UserDietaryPreference(user_id=user_id, dietary_type_id=dtid))
