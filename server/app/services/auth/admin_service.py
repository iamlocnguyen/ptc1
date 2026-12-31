"""Administrator authentication (with lockout), dashboard statistics, user moderation, and tag management."""
from datetime import datetime, timedelta, timezone
import re
import unicodedata
from typing import Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.app.core.auth import revoke_actor_sessions
from server.app.core.recommendation_config import (
    ACCOUNT_LOCKOUT_MINUTES,
    MAX_FAILED_LOGIN_ATTEMPTS,
)
from server.app.core.security import hash_password, verify_password
from server.app.models.admin import Admin
from server.app.models.category import Category
from server.app.models.context_rule import ContextRuleTag
from server.app.models.dish import Dish
from server.app.models.ingredient import Ingredient
from server.app.models.restaurant import Restaurant
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.review import Review
from server.app.models.tag import DishTag, Tag
from server.app.models.user import User
from server.app.models.user_history import UserHistory
from server.app.models.weather_label import WeatherLabel
from server.app.typedefs.admin import (
    BehaviorStatsDict,
    InteractionDistributionDict,
    SystemStatsDict,
    TagMutationResultDict,
    TagSummaryDict,
    TopRestaurantStatDict,
)


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _slugify_tag_code(name: str) -> str:
    nfkd = unicodedata.normalize("NFKD", name.strip())
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    code = re.sub(r"[^A-Za-z0-9]+", "_", ascii_str).strip("_").upper()
    return (code or "TAG")[:50]


class AdminService:
    """Admin authentication, KPI analytics, account moderation, and tag CRUD."""

    @staticmethod
    def get_admin_by_email(db: Session, email: str) -> Optional[Admin]:
        return db.scalars(select(Admin).where(Admin.email == email.strip().lower())).first()

    @staticmethod
    def authenticate_admin(db: Session, email: str, password: str) -> Optional[Admin]:
        """Authenticate an admin account and enforce 15-minute lockout after 5 failed attempts."""
        admin = AdminService.get_admin_by_email(db, email)
        if not admin:
            return None

        now = datetime.now(timezone.utc)
        if admin.locked_until is not None and _as_utc(admin.locked_until) > now:
            remaining_mins = max(1, int((_as_utc(admin.locked_until) - now).total_seconds() // 60) + 1)
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Tài khoản quản trị đang bị tạm khóa. Vui lòng thử lại sau khoảng {remaining_mins} phút.",
            )

        if not verify_password(password, admin.hashed_password):
            admin.failed_login_count = int(admin.failed_login_count or 0) + 1
            if admin.failed_login_count >= MAX_FAILED_LOGIN_ATTEMPTS:
                admin.locked_until = now + timedelta(minutes=ACCOUNT_LOCKOUT_MINUTES)
            admin.updated_at = now
            db.commit()
            if admin.locked_until is not None and _as_utc(admin.locked_until) > now:
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail=f"Nhập sai mật khẩu {MAX_FAILED_LOGIN_ATTEMPTS} lần liên tiếp. Tài khoản quản trị bị khóa {ACCOUNT_LOCKOUT_MINUTES} phút.",
                )
            return None

        if not admin.is_active:
            return None

        if admin.failed_login_count or admin.locked_until is not None:
            admin.failed_login_count = 0
            admin.locked_until = None
            admin.updated_at = now
            db.commit()
        return admin

    @staticmethod
    def seed_default_admin(db: Session) -> Admin:
        """Ensure the default admin account exists."""
        default_email = "admin@example.com"
        admin = AdminService.get_admin_by_email(db, default_email)
        if not admin:
            now = datetime.now(timezone.utc)
            admin = Admin(
                email=default_email,
                hashed_password=hash_password("admin123"),
                full_name="System Administrator",
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
        return admin

    @staticmethod
    def get_system_stats(db: Session) -> SystemStatsDict:
        """Aggregate system-wide KPIs for the Web Admin dashboard (FR-A02)."""
        total_restaurants = db.scalar(select(func.count(Restaurant.id))) or 0
        active_restaurants = db.scalar(select(func.count(Restaurant.id)).where(Restaurant.is_active.is_(True))) or 0
        inactive_restaurants = total_restaurants - active_restaurants
        total_dishes = db.scalar(select(func.count(Dish.id))) or 0
        total_categories = db.scalar(select(func.count(Category.id))) or 0
        total_users = db.scalar(select(func.count(User.id))) or 0
        pending_reports = db.scalar(
            select(func.count(RestaurantReport.id)).where(RestaurantReport.status == "PENDING")
        ) or 0
        flagged_restaurants = db.scalar(
            select(func.count(func.distinct(RestaurantReport.restaurant_id))).where(
                RestaurantReport.status == "PENDING",
                RestaurantReport.report_type == "CLOSED",
            )
        ) or 0
        total_ingredients = db.scalar(select(func.count(Ingredient.id))) or 0
        total_reviews = db.scalar(select(func.count(Review.id)).where(Review.status == "VISIBLE")) or 0
        total_route_clicks = db.scalar(
            select(func.count(UserHistory.id)).where(UserHistory.action_type == "CLICK")
        ) or 0
        avg_rating_raw = db.scalar(select(func.avg(Review.rating)).where(Review.status == "VISIBLE"))
        average_rating = round(float(avg_rating_raw), 2) if avg_rating_raw is not None else 0.0

        return {
            "total_restaurants": int(total_restaurants),
            "active_restaurants": int(active_restaurants),
            "inactive_restaurants": int(inactive_restaurants),
            "total_dishes": int(total_dishes),
            "total_categories": int(total_categories),
            "total_users": int(total_users),
            "pending_reports_count": int(pending_reports),
            "flagged_restaurants_count": int(flagged_restaurants),
            "total_ingredients": int(total_ingredients),
            "total_reviews": int(total_reviews),
            "total_route_clicks": int(total_route_clicks),
            "average_rating": average_rating,
        }

    @staticmethod
    def _top_restaurants_by_action(
        db: Session, action_type: str, limit: int = 5
    ) -> List[TopRestaurantStatDict]:
        rows = db.execute(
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
        return [
            {
                "restaurant_id": int(r.id),
                "restaurant_name": str(r.name),
                "count": int(r.cnt or 0),
                "rating": float(r.admin_rating) if r.admin_rating is not None else None,
            }
            for r in rows
        ]

    @staticmethod
    def get_behavior_statistics(db: Session) -> BehaviorStatsDict:
        """Analyze user_history interactions by restaurant, meal slot, and weather label."""
        top_route = AdminService._top_restaurants_by_action(db, "CLICK", limit=5)
        top_viewed = AdminService._top_restaurants_by_action(db, "VIEW_RESTAURANT", limit=5)

        vn_tz = timezone(timedelta(hours=7))
        slot_counts: Dict[str, int] = {
            "Sáng (05-10h)": 0,
            "Trưa (10-14h)": 0,
            "Chiều (14-18h)": 0,
            "Tối (18-05h)": 0,
        }
        weather_counts: Dict[str, int] = {}

        history_rows = db.execute(
            select(UserHistory.created_at, WeatherLabel.name)
            .outerjoin(WeatherLabel, WeatherLabel.id == UserHistory.weather_label_id)
        ).all()
        for created_at, weather_name in history_rows:
            if created_at is not None:
                dt = _as_utc(created_at)
                hour = dt.astimezone(vn_tz).hour
                if 5 <= hour < 10:
                    slot_counts["Sáng (05-10h)"] += 1
                elif 10 <= hour < 14:
                    slot_counts["Trưa (10-14h)"] += 1
                elif 14 <= hour < 18:
                    slot_counts["Chiều (14-18h)"] += 1
                else:
                    slot_counts["Tối (18-05h)"] += 1
            w_key = (str(weather_name).strip() if weather_name else "") or "Chưa ghi nhận"
            weather_counts[w_key] = weather_counts.get(w_key, 0) + 1

        by_time_slot: List[InteractionDistributionDict] = [
            {"label": label, "count": count} for label, count in slot_counts.items()
        ]
        by_weather: List[InteractionDistributionDict] = [
            {"label": label, "count": count}
            for label, count in sorted(weather_counts.items(), key=lambda x: -x[1])
        ]

        return {
            "top_route_restaurants": top_route,
            "top_viewed_restaurants": top_viewed,
            "by_time_slot": by_time_slot,
            "by_weather": by_weather,
        }

    @staticmethod
    def get_all_users(db: Session, skip: int = 0, limit: Optional[int] = 100) -> List[User]:
        stmt = select(User).order_by(User.id.desc()).offset(skip)
        if limit is not None and limit > 0:
            stmt = stmt.limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def delete_user_as_admin(db: Session, user_id: int) -> bool:
        user = db.get(User, user_id)
        if not user:
            return False
        revoke_actor_sessions(db, "user", user_id)
        db.delete(user)
        db.commit()
        return True

    @staticmethod
    def update_user_status(db: Session, user_id: int, status_val: str) -> Optional[User]:
        """Update user status (ACTIVE, INACTIVE, BANNED) and revoke sessions when restricted."""
        user = db.get(User, user_id)
        if not user:
            return None
        normalized = str(status_val).strip().upper()
        if normalized not in ("ACTIVE", "INACTIVE", "BANNED"):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Trạng thái người dùng không hợp lệ.")
        user.status = normalized
        user.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(user)
        if normalized in ("BANNED", "INACTIVE"):
            revoke_actor_sessions(db, "user", user_id)
        return user

    @staticmethod
    def update_restaurant_status(db: Session, restaurant_id: int, is_active: bool) -> Optional[Restaurant]:
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            return None
        restaurant.is_active = is_active
        restaurant.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(restaurant)
        return restaurant

    @staticmethod
    def delete_restaurant_as_admin(db: Session, restaurant_id: int) -> bool:
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            return False
        db.delete(restaurant)
        db.commit()
        return True

    # Tag management backed by `tags`, `dish_tags`, and `context_rule_tags`
    @staticmethod
    def list_tags(db: Session) -> List[TagSummaryDict]:
        dish_counts = dict(
            db.execute(select(DishTag.tag_id, func.count(DishTag.dish_id)).group_by(DishTag.tag_id)).all()
        )
        rule_counts = dict(
            db.execute(select(ContextRuleTag.tag_id, func.count(ContextRuleTag.rule_id)).group_by(ContextRuleTag.tag_id)).all()
        )
        tags = list(db.scalars(select(Tag).order_by(Tag.name.asc())).all())
        result: List[TagSummaryDict] = []
        for t in tags:
            tid = int(t.id or 0)
            result.append(
                {
                    "name": t.name,
                    "dish_count": int(dish_counts.get(tid, 0)),
                    "rule_count": int(rule_counts.get(tid, 0)),
                    "keywords": [t.code],
                    "in_config": True,
                }
            )
        return sorted(result, key=lambda x: (-x["dish_count"], -x["rule_count"], x["name"].casefold()))

    @staticmethod
    def create_tag(db: Session, name: str, keywords: List[str]) -> TagSummaryDict:
        clean_name = " ".join(unicodedata.normalize("NFC", name).split())
        code = _slugify_tag_code(clean_name)
        existing = db.scalars(select(Tag).where(Tag.code == code)).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Tag '{existing.name}' đã tồn tại.")
        tag = Tag(code=code, name=clean_name, is_active=True)
        db.add(tag)
        db.commit()
        return {"name": tag.name, "dish_count": 0, "rule_count": 0, "keywords": [tag.code], "in_config": True}

    @staticmethod
    def update_tag(db: Session, old_name: str, new_name: str, keywords: List[str]) -> TagMutationResultDict:
        clean_old = " ".join(unicodedata.normalize("NFC", old_name).split())
        clean_new = " ".join(unicodedata.normalize("NFC", new_name).split())
        tag = db.scalars(select(Tag).where(func.lower(Tag.name) == clean_old.lower())).first()
        if not tag:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy tag '{clean_old}'.")
        tag.name = clean_new
        db.commit()
        refreshed = next((t for t in AdminService.list_tags(db) if t["name"].casefold() == clean_new.casefold()), None)
        return {
            "message": f"Đã cập nhật tag '{clean_new}'.",
            "affected_dishes": refreshed["dish_count"] if refreshed else 0,
            "affected_rules": refreshed["rule_count"] if refreshed else 0,
            "tag": refreshed,
        }

    @staticmethod
    def delete_tag(db: Session, name: str) -> TagMutationResultDict:
        clean_name = " ".join(unicodedata.normalize("NFC", name).split())
        tag = db.scalars(select(Tag).where(func.lower(Tag.name) == clean_name.lower())).first()
        if not tag:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy tag '{clean_name}'.")
        db.delete(tag)
        db.commit()
        return {"message": f"Đã xóa tag '{clean_name}'.", "affected_dishes": 0, "affected_rules": 0, "tag": None}
