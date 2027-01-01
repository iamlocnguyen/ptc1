"""Read-only repository aggregating database queries for the Chapter 3.5 recommendation engine."""
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple

from geoalchemy2 import Geography
from sqlalchemy import Float, func, literal, select
from sqlalchemy.orm import Session, selectinload

from server.app.models.context_rule import ContextRule
from server.app.models.dietary_type import DietaryType
from server.app.models.dish import Dish
from server.app.models.dish_dietary_type import DishDietaryType
from server.app.models.dish_ingredient import DishIngredient
from server.app.models.dish_meal_type import DishMealType
from server.app.models.dish_tag import DishTag
from server.app.models.favourite_dish import FavouriteDish
from server.app.models.favourite_restaurant import FavouriteRestaurant
from server.app.models.ingredient_allergen import IngredientAllergen
from server.app.models.ingredient_season import IngredientSeason
from server.app.models.meal_type import MealType
from server.app.models.restaurant import Restaurant
from server.app.models.review import Review
from server.app.models.season import Season
from server.app.models.user import User
from server.app.models.user_allergen import UserAllergen
from server.app.models.user_allergy import UserAllergy
from server.app.models.user_category_preference import UserCategoryPreference
from server.app.models.user_dietary_preference import UserDietaryPreference
from server.app.models.user_history import UserHistory
from server.app.models.weather_label import WeatherLabel


class RecommendationRepository:
    """Read-only data-access repository backing `RecommendationService`."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_seasons(self) -> List[Season]:
        """Return all seasons."""
        return list(self.db.scalars(select(Season)).all())

    def list_active_context_rules(self) -> List[ContextRule]:
        """Return active context rules with category/tag links ordered by `priority DESC`."""
        return list(
            self.db.scalars(
                select(ContextRule)
                .options(
                    selectinload(ContextRule.category_links),
                    selectinload(ContextRule.tag_links),
                )
                .where(ContextRule.is_active.is_(True))
                .order_by(ContextRule.priority.desc(), ContextRule.created_at.asc(), ContextRule.id.asc())
            ).all()
        )

    def find_meal_type_by_code(self, code: str) -> Optional[MealType]:
        """Find a meal type by exact code."""
        return self.db.scalars(select(MealType).where(MealType.code == code)).first()

    def find_weather_label_by_code_ci(self, code: str) -> Optional[WeatherLabel]:
        """Find a weather label by case-insensitive code."""
        return self.db.scalars(
            select(WeatherLabel).where(func.upper(WeatherLabel.code) == code.strip().upper())
        ).first()

    def find_user_by_id(self, user_id: int) -> Optional[User]:
        """Find a user by primary key."""
        return self.db.get(User, user_id)

    def load_user_context(self, user_id: int, cutoff_7d: datetime) -> Dict[str, object]:
        """Batch-load allergies, dietary types, favourites, category scores, and 7-day history for a user."""
        user_allergen_ids = {
            int(x) for x in self.db.scalars(select(UserAllergen.allergen_id).where(UserAllergen.user_id == user_id)).all()
        }
        user_allergy_ing_ids = {
            int(x) for x in self.db.scalars(select(UserAllergy.ingredient_id).where(UserAllergy.user_id == user_id)).all()
        }
        strict_dietary_ids: Set[int] = set()
        non_strict_dietary_ids: Set[int] = set()
        for dtid, is_strict in self.db.execute(
            select(DietaryType.id, DietaryType.is_strict)
            .join(UserDietaryPreference, UserDietaryPreference.dietary_type_id == DietaryType.id)
            .where(UserDietaryPreference.user_id == user_id, DietaryType.is_active.is_(True))
        ).all():
            if is_strict:
                strict_dietary_ids.add(int(dtid))
            else:
                non_strict_dietary_ids.add(int(dtid))

        fav_dish_ids = {
            int(x) for x in self.db.scalars(select(FavouriteDish.dish_id).where(FavouriteDish.user_id == user_id)).all()
        }
        fav_rest_ids = {
            int(x)
            for x in self.db.scalars(
                select(FavouriteRestaurant.restaurant_id).where(FavouriteRestaurant.user_id == user_id)
            ).all()
        }
        cat_scores = {
            int(cid): int(sc)
            for cid, sc in self.db.execute(
                select(UserCategoryPreference.category_id, UserCategoryPreference.score).where(
                    UserCategoryPreference.user_id == user_id
                )
            ).all()
        }
        recent_dish_ids: Set[int] = set()
        recent_rest_ids: Set[int] = set()
        for h_did, h_rid in self.db.execute(
            select(UserHistory.dish_id, UserHistory.restaurant_id).where(
                UserHistory.user_id == user_id,
                UserHistory.created_at >= cutoff_7d,
                UserHistory.action_type.in_(["VIEW_DISH", "VIEW_RESTAURANT", "CLICK"]),
            )
        ).all():
            if h_did is not None:
                recent_dish_ids.add(int(h_did))
            if h_rid is not None:
                recent_rest_ids.add(int(h_rid))

        return {
            "user_allergen_ids": user_allergen_ids,
            "user_allergy_ing_ids": user_allergy_ing_ids,
            "strict_dietary_ids": strict_dietary_ids,
            "non_strict_dietary_ids": non_strict_dietary_ids,
            "fav_dish_ids": fav_dish_ids,
            "fav_rest_ids": fav_rest_ids,
            "cat_scores": cat_scores,
            "recent_dish_ids": recent_dish_ids,
            "recent_rest_ids": recent_rest_ids,
        }

    def list_active_restaurants_within(
        self,
        lat: float,
        lon: float,
        radius_km: float,
    ) -> List[Tuple[Restaurant, float]]:
        """Query active restaurants within `radius_km` using PostGIS `ST_DWithin` ordered by distance (meters)."""
        user_point = func.ST_SetSRID(func.ST_MakePoint(literal(lon, Float), literal(lat, Float)), 4326).cast(Geography)
        dist_expr = func.ST_Distance(Restaurant.location, user_point).label("distance_m")
        rows = self.db.execute(
            select(Restaurant, dist_expr)
            .where(
                Restaurant.is_active.is_(True),
                func.ST_DWithin(Restaurant.location, user_point, radius_km * 1000.0),
            )
            .order_by(dist_expr.asc())
        ).all()
        return [(rest, float(dm)) for rest, dm in rows]

    def has_active_restaurant_within(self, lat: float, lon: float, radius_km: float) -> bool:
        """Return `True` if at least one active restaurant exists within `radius_km`."""
        user_point = func.ST_SetSRID(func.ST_MakePoint(literal(lon, Float), literal(lat, Float)), 4326).cast(Geography)
        cnt = (
            self.db.scalar(
                select(func.count(Restaurant.id)).where(
                    Restaurant.is_active.is_(True),
                    func.ST_DWithin(Restaurant.location, user_point, radius_km * 1000.0),
                )
            )
            or 0
        )
        return cnt > 0

    def load_dish_feature_maps(self, rest_ids: List[int]) -> Dict[str, object]:
        """Batch-load active dishes, meal types, tags, dietary, ingredients, allergens, seasons, and reviews."""
        dishes_by_rest: Dict[int, List[Dish]] = {}
        dish_ids: List[int] = []
        if rest_ids:
            for d in self.db.scalars(
                select(Dish).where(Dish.restaurant_id.in_(rest_ids), Dish.is_active.is_(True))
            ).all():
                dishes_by_rest.setdefault(int(d.restaurant_id), []).append(d)
                if d.id is not None:
                    dish_ids.append(int(d.id))

        dish_meal_codes: Dict[int, Set[str]] = {}
        dish_tag_ids_map: Dict[int, Set[int]] = {}
        dish_dietary_ids_map: Dict[int, Set[int]] = {}
        dish_ing_ids_map: Dict[int, Set[int]] = {}
        dish_main_ing_ids_map: Dict[int, Set[int]] = {}
        ing_allergen_ids_map: Dict[int, Set[int]] = {}
        ing_season_ids_map: Dict[int, Set[int]] = {}
        review_stats: Dict[int, Tuple[int, Optional[float]]] = {}

        if dish_ids:
            for did, mcode in self.db.execute(
                select(DishMealType.dish_id, MealType.code)
                .join(MealType, DishMealType.meal_type_id == MealType.id)
                .where(DishMealType.dish_id.in_(dish_ids))
            ).all():
                dish_meal_codes.setdefault(int(did), set()).add(str(mcode).upper())

            for did, tid in self.db.execute(
                select(DishTag.dish_id, DishTag.tag_id).where(DishTag.dish_id.in_(dish_ids))
            ).all():
                dish_tag_ids_map.setdefault(int(did), set()).add(int(tid))

            for did, dtid in self.db.execute(
                select(DishDietaryType.dish_id, DishDietaryType.dietary_type_id).where(
                    DishDietaryType.dish_id.in_(dish_ids)
                )
            ).all():
                dish_dietary_ids_map.setdefault(int(did), set()).add(int(dtid))

            all_ing_ids: Set[int] = set()
            for did, iid, is_main in self.db.execute(
                select(DishIngredient.dish_id, DishIngredient.ingredient_id, DishIngredient.is_main).where(
                    DishIngredient.dish_id.in_(dish_ids)
                )
            ).all():
                d_int, i_int = int(did), int(iid)
                all_ing_ids.add(i_int)
                dish_ing_ids_map.setdefault(d_int, set()).add(i_int)
                if is_main:
                    dish_main_ing_ids_map.setdefault(d_int, set()).add(i_int)

            if all_ing_ids:
                for iid, aid in self.db.execute(
                    select(IngredientAllergen.ingredient_id, IngredientAllergen.allergen_id).where(
                        IngredientAllergen.ingredient_id.in_(all_ing_ids)
                    )
                ).all():
                    ing_allergen_ids_map.setdefault(int(iid), set()).add(int(aid))

                for iid, sid in self.db.execute(
                    select(IngredientSeason.ingredient_id, IngredientSeason.season_id).where(
                        IngredientSeason.ingredient_id.in_(all_ing_ids)
                    )
                ).all():
                    ing_season_ids_map.setdefault(int(iid), set()).add(int(sid))

        if rest_ids:
            for rid, cnt, avg_r in self.db.execute(
                select(Review.restaurant_id, func.count(Review.id), func.avg(Review.rating))
                .where(Review.restaurant_id.in_(rest_ids), Review.status == "VISIBLE")
                .group_by(Review.restaurant_id)
            ).all():
                review_stats[int(rid)] = (int(cnt), float(avg_r) if avg_r is not None else None)

        return {
            "dishes_by_rest": dishes_by_rest,
            "dish_meal_codes": dish_meal_codes,
            "dish_tag_ids_map": dish_tag_ids_map,
            "dish_dietary_ids_map": dish_dietary_ids_map,
            "dish_ing_ids_map": dish_ing_ids_map,
            "dish_main_ing_ids_map": dish_main_ing_ids_map,
            "ing_allergen_ids_map": ing_allergen_ids_map,
            "ing_season_ids_map": ing_season_ids_map,
            "review_stats": review_stats,
        }
