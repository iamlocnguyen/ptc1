"""Repository for `admins` lookups and Web Admin dashboard aggregate KPIs."""
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.app.models.admin import Admin
from server.app.models.category import Category
from server.app.models.dish import Dish
from server.app.models.ingredient import Ingredient
from server.app.models.restaurant import Restaurant
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.review import Review
from server.app.models.user import User
from server.app.models.user_history import UserHistory
from server.app.models.weather_label import WeatherLabel
from server.app.repositories.base_repository import BaseRepository


class AdminRepository(BaseRepository[Admin]):
    """Data-access layer for administrator accounts and dashboard analytics queries."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Admin)

    def find_by_email(self, email: str) -> Optional[Admin]:
        """Look up an admin account by normalized lowercase email."""
        return self.db.scalars(select(Admin).where(Admin.email == email)).first()

    def get_system_counts(self) -> Dict[str, Any]:
        """Query raw system-wide KPI counts and average visible rating."""
        total_restaurants = self.db.scalar(select(func.count(Restaurant.id))) or 0
        active_restaurants = self.db.scalar(
            select(func.count(Restaurant.id)).where(Restaurant.is_active.is_(True))
        ) or 0
        total_dishes = self.db.scalar(select(func.count(Dish.id))) or 0
        total_categories = self.db.scalar(select(func.count(Category.id))) or 0
        total_users = self.db.scalar(select(func.count(User.id))) or 0
        pending_reports = self.db.scalar(
            select(func.count(RestaurantReport.id)).where(RestaurantReport.status == "PENDING")
        ) or 0
        flagged_restaurants = self.db.scalar(
            select(func.count(func.distinct(RestaurantReport.restaurant_id))).where(
                RestaurantReport.status == "PENDING",
                RestaurantReport.report_type == "CLOSED",
            )
        ) or 0
        total_ingredients = self.db.scalar(select(func.count(Ingredient.id))) or 0
        total_reviews = self.db.scalar(
            select(func.count(Review.id)).where(Review.status == "VISIBLE")
        ) or 0
        total_route_clicks = self.db.scalar(
            select(func.count(UserHistory.id)).where(UserHistory.action_type == "CLICK")
        ) or 0
        avg_rating_raw = self.db.scalar(select(func.avg(Review.rating)).where(Review.status == "VISIBLE"))
        return {
            "total_restaurants": int(total_restaurants),
            "active_restaurants": int(active_restaurants),
            "total_dishes": int(total_dishes),
            "total_categories": int(total_categories),
            "total_users": int(total_users),
            "pending_reports": int(pending_reports),
            "flagged_restaurants": int(flagged_restaurants),
            "total_ingredients": int(total_ingredients),
            "total_reviews": int(total_reviews),
            "total_route_clicks": int(total_route_clicks),
            "avg_rating_raw": avg_rating_raw,
        }

    def top_restaurants_by_action(self, action_type: str, limit: int = 5) -> List[Any]:
        """Return top restaurants ranked by count of a given `user_history.action_type`."""
        return list(
            self.db.execute(
                select(
                    Restaurant.id,
                    Restaurant.name,
                    Restaurant.admin_rating,
                    func.count(UserHistory.id).label("cnt"),
                )
                .join(Restaurant, Restaurant.id == UserHistory.restaurant_id)
                .where(UserHistory.action_type == action_type)
                .group_by(Restaurant.id, Restaurant.name, Restaurant.admin_rating)
                .order_by(func.count(UserHistory.id).desc(), Restaurant.id.asc())
                .limit(limit)
            ).all()
        )

    def list_history_timestamps_and_weather(self) -> List[Tuple[Any, Any]]:
        """Return `(created_at, weather_label_name)` pairs for all `user_history` rows."""
        rows = self.db.execute(
            select(UserHistory.created_at, WeatherLabel.name).outerjoin(
                WeatherLabel, WeatherLabel.id == UserHistory.weather_label_id
            )
        ).all()
        return [(r[0], r[1]) for r in rows]
