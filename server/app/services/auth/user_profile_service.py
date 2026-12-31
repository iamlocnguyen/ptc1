"""User health profile, allergy/dietary links, category preferences, and health-data erasure service."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, Set

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from server.app.core.recommendation_config import (
    ALLERGEN_SPECS,
    CATEGORY_SCORE_DEFAULT,
    CATEGORY_SCORE_MAX,
    CATEGORY_SCORE_MIN,
    CATEGORY_SCORE_SURVEY_FAV_DELTA,
)
from server.app.models.allergen import Allergen, UserAllergen, UserAllergy
from server.app.models.category import Category
from server.app.models.dietary_type import DietaryType, UserDietaryPreference
from server.app.models.ingredient import Ingredient
from server.app.models.user import User
from server.app.models.user_category_preference import UserCategoryPreference
from server.app.schemas.user_profile import UserProfileUpdate
from server.app.services.media.image_upload_service import ImageUploadService

_HEALTH_FIELDS = ("height_cm", "weight_kg", "gender", "birth_year", "activity_level", "target_goal")


def _clamp_score(val: int) -> int:
    return max(CATEGORY_SCORE_MIN, min(CATEGORY_SCORE_MAX, int(val)))


class UserProfileService:
    """Manages user health metrics, consents, allergies, dietary regimes, and category preferences."""

    @staticmethod
    def get_user_profile(db: Session, user_id: int) -> User:
        """Load a user with eager-loaded category preferences, allergies, allergens, and dietary links."""
        user = db.scalar(
            select(User)
            .options(
                selectinload(User.category_preferences),
                selectinload(User.allergy_links).selectinload(UserAllergy.ingredient),
                selectinload(User.allergen_links).selectinload(UserAllergen.allergen),
                selectinload(User.dietary_links).selectinload(UserDietaryPreference.dietary_type),
            )
            .where(User.id == user_id)
        )
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        return user

    get_or_create_profile = get_user_profile

    @staticmethod
    def update_profile(db: Session, user_id: int, data: UserProfileUpdate) -> User:
        """Update user profile, respecting explicit health-data consent (UC-02) and syncing normalized tables."""
        user = UserProfileService.get_user_profile(db, user_id)
        now = datetime.now(timezone.utc)
        payload = data.model_dump(exclude_unset=True, exclude={"complete_onboarding"})

        health_consent = payload.pop("health_consent", None)
        if health_consent is False:
            # Per UC-02: if user declines health consent, store only preferences/budget and skip health & allergies
            for hf in _HEALTH_FIELDS:
                payload.pop(hf, None)
            payload.pop("allergies", None)
            payload.pop("allergen_ids", None)
            payload.pop("allergy_ingredient_ids", None)
        else:
            has_health_payload = any(payload.get(hf) is not None for hf in _HEALTH_FIELDS) or any(
                k in payload for k in ("allergies", "allergen_ids", "allergy_ingredient_ids")
            )
            if health_consent is True or (has_health_payload and user.health_consent_at is None):
                user.health_consent_at = now

        fav_cat_ids = payload.pop("favorite_category_ids", None)
        allergies_names = payload.pop("allergies", None)
        allergen_ids = payload.pop("allergen_ids", None)
        allergy_ing_ids = payload.pop("allergy_ingredient_ids", None)
        dietary_codes = payload.pop("dietary_preferences", None)
        dietary_ids = payload.pop("dietary_type_ids", None)
        payload.pop("spicy_tolerance", None)

        for field, value in payload.items():
            if field in ("height_cm", "weight_kg") and value is not None:
                setattr(user, field, Decimal(str(round(float(value), 2))))
            elif hasattr(user, field):
                setattr(user, field, value)

        if data.complete_onboarding and user.onboarded_at is None:
            user.onboarded_at = now

        if fav_cat_ids is not None:
            UserProfileService._sync_favourite_categories(db, int(user.id), fav_cat_ids, now)

        if allergen_ids is not None or allergy_ing_ids is not None or allergies_names is not None:
            UserProfileService._sync_allergies(
                db,
                int(user.id),
                allergies_names=allergies_names,
                allergen_ids=allergen_ids,
                allergy_ingredient_ids=allergy_ing_ids,
            )

        if dietary_ids is not None or dietary_codes is not None:
            UserProfileService._sync_dietary_preferences(
                db,
                int(user.id),
                dietary_codes=dietary_codes,
                dietary_type_ids=dietary_ids,
            )

        user.updated_at = now
        db.commit()
        db.expire(user)
        return UserProfileService.get_user_profile(db, int(user.id))

    @staticmethod
    def _sync_favourite_categories(db: Session, user_id: int, raw_cat_ids: List[int], now: datetime) -> None:
        """Apply Section 3.5.7 rules: selecting a favourite adds +30 (50 -> 80), deselecting subtracts -30."""
        valid_cat_ids: Set[int] = set(
            db.scalars(select(Category.id).where(Category.id.in_(raw_cat_ids))).all()
        ) if raw_cat_ids else set()

        existing_rows = {
            int(row.category_id): row
            for row in db.scalars(
                select(UserCategoryPreference).where(UserCategoryPreference.user_id == user_id)
            ).all()
        }

        for cid in valid_cat_ids:
            row = existing_rows.get(cid)
            if row is None:
                db.add(
                    UserCategoryPreference(
                        user_id=user_id,
                        category_id=cid,
                        score=_clamp_score(CATEGORY_SCORE_DEFAULT + CATEGORY_SCORE_SURVEY_FAV_DELTA),
                        is_favourite=True,
                        created_at=now,
                        updated_at=now,
                    )
                )
            elif not row.is_favourite:
                row.is_favourite = True
                row.score = _clamp_score(int(row.score) + CATEGORY_SCORE_SURVEY_FAV_DELTA)
                row.updated_at = now

        for cid, row in existing_rows.items():
            if cid not in valid_cat_ids and row.is_favourite:
                row.is_favourite = False
                row.score = _clamp_score(int(row.score) - CATEGORY_SCORE_SURVEY_FAV_DELTA)
                row.updated_at = now

    @staticmethod
    def _sync_allergies(
        db: Session,
        user_id: int,
        allergies_names: Optional[List[str]] = None,
        allergen_ids: Optional[List[int]] = None,
        allergy_ingredient_ids: Optional[List[int]] = None,
    ) -> None:
        """Sync `user_allergens` and `user_allergies` from explicit IDs or legacy string names."""
        target_allergen_ids: Set[int] = set()
        target_ingredient_ids: Set[int] = set()

        if allergen_ids is not None:
            valid = set(db.scalars(select(Allergen.id).where(Allergen.id.in_(allergen_ids))).all()) if allergen_ids else set()
            target_allergen_ids.update(int(x) for x in valid)

        if allergy_ingredient_ids is not None:
            valid = set(db.scalars(select(Ingredient.id).where(Ingredient.id.in_(allergy_ingredient_ids))).all()) if allergy_ingredient_ids else set()
            target_ingredient_ids.update(int(x) for x in valid)

        if allergies_names is not None:
            all_allergens = list(db.scalars(select(Allergen)).all())
            allergen_by_code = {a.code.upper(): int(a.id) for a in all_allergens if a.id is not None}
            allergen_by_name = {a.name.strip().lower(): int(a.id) for a in all_allergens if a.id is not None}
            all_ings = list(db.scalars(select(Ingredient)).all())
            ing_by_name = {i.name.strip().lower(): int(i.id) for i in all_ings if i.id is not None}

            for raw_name in allergies_names:
                cleaned = str(raw_name).strip()
                if not cleaned:
                    continue
                low = cleaned.lower()
                if low in ing_by_name:
                    target_ingredient_ids.add(ing_by_name[low])
                if cleaned.upper() in allergen_by_code:
                    target_allergen_ids.add(allergen_by_code[cleaned.upper()])
                elif low in allergen_by_name:
                    target_allergen_ids.add(allergen_by_name[low])
                else:
                    for code, _, kws in ALLERGEN_SPECS:
                        if any(kw in low for kw in kws) and code in allergen_by_code:
                            target_allergen_ids.add(allergen_by_code[code])

        db.execute(delete(UserAllergen).where(UserAllergen.user_id == user_id))
        db.execute(delete(UserAllergy).where(UserAllergy.user_id == user_id))
        for aid in sorted(target_allergen_ids):
            db.add(UserAllergen(user_id=user_id, allergen_id=aid))
        for iid in sorted(target_ingredient_ids):
            db.add(UserAllergy(user_id=user_id, ingredient_id=iid))

    @staticmethod
    def _sync_dietary_preferences(
        db: Session,
        user_id: int,
        dietary_codes: Optional[List[str]] = None,
        dietary_type_ids: Optional[List[int]] = None,
    ) -> None:
        """Sync `user_dietary_preferences` from IDs or codes/names."""
        target_ids: Set[int] = set()
        if dietary_type_ids is not None:
            valid = set(db.scalars(select(DietaryType.id).where(DietaryType.id.in_(dietary_type_ids))).all()) if dietary_type_ids else set()
            target_ids.update(int(x) for x in valid)

        if dietary_codes is not None:
            alias = {
                "vegan": "VEGAN",
                "thuần chay": "VEGAN",
                "vegetarian": "VEGETARIAN",
                "ăn chay": "VEGETARIAN",
                "chay": "VEGETARIAN",
                "gluten_free": "GLUTEN_FREE",
                "không gluten": "GLUTEN_FREE",
                "keto": "KETO",
                "low_carb": "LOW_CARB",
                "ít tinh bột": "LOW_CARB",
                "high_protein": "HIGH_PROTEIN",
                "giàu đạm": "HIGH_PROTEIN",
                "healthy": "HEALTHY",
                "clean_eating": "HEALTHY",
            }
            all_dt = list(db.scalars(select(DietaryType)).all())
            dt_by_code = {dt.code.upper(): int(dt.id) for dt in all_dt if dt.id is not None}
            for raw in dietary_codes:
                key = str(raw).strip().lower()
                canonical = alias.get(key, key.upper())
                if canonical in dt_by_code:
                    target_ids.add(dt_by_code[canonical])

        db.execute(delete(UserDietaryPreference).where(UserDietaryPreference.user_id == user_id))
        for dtid in sorted(target_ids):
            db.add(UserDietaryPreference(user_id=user_id, dietary_type_id=dtid))

    @staticmethod
    def clear_health_data(db: Session, user_id: int) -> User:
        """Erase all sensitive health & allergy data and withdraw health consent (FR-U04 / Law 91/2025/QH15)."""
        user = UserProfileService.get_user_profile(db, user_id)
        for field in _HEALTH_FIELDS:
            setattr(user, field, None)
        user.health_consent_at = None
        user.updated_at = datetime.now(timezone.utc)
        db.execute(delete(UserAllergy).where(UserAllergy.user_id == user_id))
        db.execute(delete(UserAllergen).where(UserAllergen.user_id == user_id))
        db.commit()
        db.expire(user)
        return UserProfileService.get_user_profile(db, user_id)

    @staticmethod
    def set_avatar_url(db: Session, user_id: int, avatar_url: Optional[str]) -> User:
        """Update or clear `users.avatar_url` and remove the replaced local image file."""
        stmt = select(User).where(User.id == user_id).with_for_update()
        user = db.scalars(stmt).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        old_url = user.avatar_url
        user.avatar_url = avatar_url
        user.updated_at = datetime.now(timezone.utc)
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise
        if old_url and old_url != avatar_url:
            ImageUploadService.delete_local_file_by_url(old_url)
        return UserProfileService.get_user_profile(db, user_id)
