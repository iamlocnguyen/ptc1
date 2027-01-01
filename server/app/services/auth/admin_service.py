"""Administrator authentication (with lockout), dashboard statistics, user moderation, and tag management."""
from datetime import datetime, timedelta, timezone
import re
import unicodedata
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.cores.auth import revoke_actor_sessions
from server.app.cores.recommendation_config import (
    ACCOUNT_LOCKOUT_MINUTES,
    MAX_FAILED_LOGIN_ATTEMPTS,
)
from server.app.cores.security import hash_password, verify_password
from server.app.models.admin import Admin
from server.app.models.restaurant import Restaurant
from server.app.models.tag import Tag
from server.app.models.user import User
from server.app.repositories.admin_repository import AdminRepository
from server.app.repositories.restaurant_repository import RestaurantRepository
from server.app.repositories.tag_repository import TagRepository
from server.app.repositories.user_repository import UserRepository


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
        """Look up an admin account by email."""
        return AdminRepository(db).find_by_email(email.strip().lower())

    @staticmethod
    def authenticate_admin(db: Session, email: str, password: str) -> Optional[Admin]:
        """Authenticate an admin account and enforce 15-minute lockout after 5 failed attempts."""
        repo = AdminRepository(db)
        admin = repo.find_by_email(email.strip().lower())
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
            repo.commit()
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
            repo.commit()
        return admin

    @staticmethod
    def seed_default_admin(db: Session) -> Admin:
        """Ensure the default admin account exists."""
        default_email = "admin@example.com"
        repo = AdminRepository(db)
        admin = repo.find_by_email(default_email)
        if not admin:
            now = datetime.now(timezone.utc)
            admin = repo.save(
                Admin(
                    email=default_email,
                    hashed_password=hash_password("admin123"),
                    full_name="System Administrator",
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                ),
                commit=True,
            )
        return admin

    @staticmethod
    def get_system_stats(db: Session) -> Dict[str, Any]:
        """Aggregate system-wide KPIs for the Web Admin dashboard (FR-A02)."""
        c = AdminRepository(db).get_system_counts()
        avg_raw = c["avg_rating_raw"]
        return {
            "total_restaurants": c["total_restaurants"],
            "active_restaurants": c["active_restaurants"],
            "inactive_restaurants": c["total_restaurants"] - c["active_restaurants"],
            "total_dishes": c["total_dishes"],
            "total_categories": c["total_categories"],
            "total_users": c["total_users"],
            "pending_reports_count": c["pending_reports"],
            "flagged_restaurants_count": c["flagged_restaurants"],
            "total_ingredients": c["total_ingredients"],
            "total_reviews": c["total_reviews"],
            "total_route_clicks": c["total_route_clicks"],
            "average_rating": round(float(avg_raw), 2) if avg_raw is not None else 0.0,
        }

    @staticmethod
    def _top_restaurants_by_action(
        db: Session, action_type: str, limit: int = 5
    ) -> List[Dict[str, Any]]:
        rows = AdminRepository(db).top_restaurants_by_action(action_type, limit=limit)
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
    def get_behavior_statistics(db: Session) -> Dict[str, Any]:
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

        for created_at, weather_name in AdminRepository(db).list_history_timestamps_and_weather():
            if created_at is not None:
                hour = _as_utc(created_at).astimezone(vn_tz).hour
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

        return {
            "top_route_restaurants": top_route,
            "top_viewed_restaurants": top_viewed,
            "by_time_slot": [{"label": label, "count": count} for label, count in slot_counts.items()],
            "by_weather": [
                {"label": label, "count": count}
                for label, count in sorted(weather_counts.items(), key=lambda x: -x[1])
            ],
        }

    @staticmethod
    def get_all_users(db: Session, skip: int = 0, limit: Optional[int] = 100) -> List[User]:
        """List users ordered newest-first."""
        return UserRepository(db).list_all(skip=skip, limit=limit)

    @staticmethod
    def delete_user_as_admin(db: Session, user_id: int) -> bool:
        """Delete a user account and revoke all their active sessions."""
        repo = UserRepository(db)
        user = repo.find_by_id(user_id)
        if not user:
            return False
        revoke_actor_sessions(db, "user", user_id)
        repo.delete(user)
        repo.commit()
        return True

    @staticmethod
    def update_user_status(db: Session, user_id: int, status_val: str) -> Optional[User]:
        """Update user status (ACTIVE, INACTIVE, BANNED) and revoke sessions when restricted."""
        repo = UserRepository(db)
        user = repo.find_by_id(user_id)
        if not user:
            return None
        normalized = str(status_val).strip().upper()
        if normalized not in ("ACTIVE", "INACTIVE", "BANNED"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Trạng thái người dùng không hợp lệ.",
            )
        user.status = normalized
        user.updated_at = datetime.now(timezone.utc)
        repo.commit()
        repo.refresh(user)
        if normalized in ("BANNED", "INACTIVE"):
            revoke_actor_sessions(db, "user", user_id)
        return user

    @staticmethod
    def update_restaurant_status(db: Session, restaurant_id: int, is_active: bool) -> Optional[Restaurant]:
        """Toggle a restaurant's active flag."""
        repo = RestaurantRepository(db)
        restaurant = repo.find_by_id(restaurant_id)
        if not restaurant:
            return None
        restaurant.is_active = is_active
        restaurant.updated_at = datetime.now(timezone.utc)
        repo.commit()
        repo.refresh(restaurant)
        return restaurant

    @staticmethod
    def delete_restaurant_as_admin(db: Session, restaurant_id: int) -> bool:
        """Delete a restaurant by ID as Admin."""
        repo = RestaurantRepository(db)
        restaurant = repo.find_by_id(restaurant_id)
        if not restaurant:
            return False
        repo.delete(restaurant)
        repo.commit()
        return True

    @staticmethod
    def list_tags(db: Session) -> List[Dict[str, Any]]:
        """List tags with dish and context-rule usage counts."""
        repo = TagRepository(db)
        dish_counts = repo.get_dish_tag_counts()
        rule_counts = repo.get_context_rule_tag_counts()
        result: List[Dict[str, Any]] = []
        for t in repo.list_all():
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
    def create_tag(db: Session, name: str, keywords: List[str]) -> Dict[str, Any]:
        """Create a new dish tag."""
        _ = keywords
        repo = TagRepository(db)
        clean_name = " ".join(unicodedata.normalize("NFC", name).split())
        code = _slugify_tag_code(clean_name)
        existing = repo.find_by_code(code)
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Tag '{existing.name}' đã tồn tại.")
        tag = repo.save(Tag(code=code, name=clean_name, is_active=True), commit=True)
        return {"name": tag.name, "dish_count": 0, "rule_count": 0, "keywords": [tag.code], "in_config": True}

    @staticmethod
    def update_tag(db: Session, old_name: str, new_name: str, keywords: List[str]) -> Dict[str, Any]:
        """Rename an existing tag."""
        _ = keywords
        repo = TagRepository(db)
        clean_old = " ".join(unicodedata.normalize("NFC", old_name).split())
        clean_new = " ".join(unicodedata.normalize("NFC", new_name).split())
        tag = repo.find_by_name_ci(clean_old)
        if not tag:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy tag '{clean_old}'.")
        tag.name = clean_new
        repo.commit()
        refreshed = next((t for t in AdminService.list_tags(db) if t["name"].casefold() == clean_new.casefold()), None)
        return {
            "message": f"Đã cập nhật tag '{clean_new}'.",
            "affected_dishes": refreshed["dish_count"] if refreshed else 0,
            "affected_rules": refreshed["rule_count"] if refreshed else 0,
            "tag": refreshed,
        }

    @staticmethod
    def delete_tag(db: Session, name: str) -> Dict[str, Any]:
        """Delete an existing tag."""
        repo = TagRepository(db)
        clean_name = " ".join(unicodedata.normalize("NFC", name).split())
        tag = repo.find_by_name_ci(clean_name)
        if not tag:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy tag '{clean_name}'.")
        repo.delete(tag)
        repo.commit()
        return {"message": f"Đã xóa tag '{clean_name}'.", "affected_dishes": 0, "affected_rules": 0, "tag": None}
