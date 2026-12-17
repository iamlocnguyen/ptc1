import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Tuple
from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from server.app.core.auth import revoke_actor_sessions
from server.app.core.security import hash_password, verify_password
from server.app.models.admin import Admin
from server.app.models.user import User
from server.app.models.restaurant import Restaurant
from server.app.models.category import Category
from server.app.models.dish import Dish
from server.app.models.context_rule import ContextRule
from server.app.models.restaurant_report import RestaurantReport
from server.app.models.ingredient import Ingredient
from server.app.models.notification import Notification
from server.app.models.review import Review
from server.app.models.user_history import UserHistory
from server.app.typedefs.admin import (
    BehaviorStatsDict,
    InteractionDistributionDict,
    SystemStatsDict,
    TagMutationResultDict,
    TagSummaryDict,
    TopRestaurantStatDict,
)


# Lớp dịch vụ quản trị hệ thống, thống kê và kiểm soát quyền admin
class AdminService:
    # Tra cứu thông tin quản trị viên theo email duy nhất
    @staticmethod
    def get_admin_by_email(db: Session, email: str) -> Optional[Admin]:
        """Tìm tài khoản quản trị viên theo email."""
        # Thực hiện câu lệnh truy vấn tìm kiếm admin theo email
        statement = select(Admin).where(Admin.email == email.strip().lower())
        return db.scalars(statement).first()

    # Xác thực đăng nhập quản trị viên qua email và mật khẩu
    @staticmethod
    def authenticate_admin(db: Session, email: str, password: str) -> Optional[Admin]:
        """Xác thực thông tin đăng nhập admin."""
        # 1. Tìm tài khoản admin
        admin = AdminService.get_admin_by_email(db, email)
        if not admin:
            return None
        # 2. So khớp mật khẩu đã băm
        if not verify_password(password, admin.hashed_password):
            return None
        # 3. Từ chối tài khoản quản trị đã bị vô hiệu hóa (cùng mã 401 để không lộ trạng thái)
        if not admin.is_active:
            return None
        return admin

    # Tự động nạp tài khoản Admin quản trị mặc định ban đầu nếu chưa có
    @staticmethod
    def seed_default_admin(db: Session) -> Admin:
        """Tự động khởi tạo tài khoản Admin mặc định nếu chưa tồn tại trong hệ thống."""
        default_email = "admin@example.com"
        # 1. Kiểm tra tài khoản admin mặc định
        admin = AdminService.get_admin_by_email(db, default_email)
        if not admin:
            # 2. Tạo tài khoản admin cấp 1
            admin = Admin(
                email=default_email,
                hashed_password=hash_password("admin123"),
                full_name="System Administrator",
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
        return admin

    # Thống kê tổng hợp số liệu CSDL phục vụ hiển thị trên Admin Dashboard
    @staticmethod
    def get_system_stats(db: Session) -> SystemStatsDict:
        """Thống kê tổng quan dữ liệu toàn hệ thống cho Dashboard Quản Trị."""
        # 1. Đếm tổng số cơ sở ẩm thực
        total_restaurants = db.scalar(select(func.count(Restaurant.id))) or 0
        # 2. Đếm số quán ăn đang hoạt động
        active_restaurants = db.scalar(select(func.count(Restaurant.id)).where(Restaurant.is_active.is_(True))) or 0
        inactive_restaurants = total_restaurants - active_restaurants
        # 3. Đếm số món ăn, danh mục và người dùng
        total_dishes = db.scalar(select(func.count(Dish.id))) or 0
        total_categories = db.scalar(select(func.count(Category.id))) or 0
        total_users = db.scalar(select(func.count(User.id))) or 0

        # 4. Đếm số báo cáo chờ duyệt, quán bị cắm cờ, nguyên liệu và thông báo
        pending_reports = db.scalar(
            select(func.count(RestaurantReport.id)).where(RestaurantReport.status == "PENDING")
        ) or 0
        flagged_restaurants = db.scalar(
            select(func.count(Restaurant.id)).where(
                Restaurant.is_closure_highlighted.is_(True),
                Restaurant.is_active.is_(True),
            )
        ) or 0
        total_ingredients = db.scalar(select(func.count(Ingredient.id))) or 0
        total_notifications = db.scalar(select(func.count(Notification.id))) or 0
        total_reviews = db.scalar(select(func.count(Review.id))) or 0
        total_route_clicks = db.scalar(
            select(func.count(UserHistory.id)).where(UserHistory.action_type == "click_route")
        ) or 0
        avg_rating_raw = db.scalar(select(func.avg(Review.rating)))
        average_rating = round(float(avg_rating_raw), 2) if avg_rating_raw is not None else 0.0

        # 5. Trả về đối tượng dictionary thống kê
        return {
            "total_restaurants": total_restaurants,
            "active_restaurants": active_restaurants,
            "inactive_restaurants": inactive_restaurants,
            "total_dishes": total_dishes,
            "total_categories": total_categories,
            "total_users": total_users,
            "pending_reports_count": pending_reports,
            "flagged_restaurants_count": flagged_restaurants,
            "total_ingredients": total_ingredients,
            "total_notifications": total_notifications,
            "total_reviews": total_reviews,
            "total_route_clicks": total_route_clicks,
            "average_rating": average_rating,
        }

    @staticmethod
    def _top_restaurants_by_action(
        db: Session, action_type: str, limit: int = 5
    ) -> List[TopRestaurantStatDict]:
        """Thống kê Top quán ăn theo loại hành vi tương tác trong user_history."""
        rows = db.execute(
            select(
                Restaurant.id,
                Restaurant.name,
                Restaurant.rating,
                func.count(UserHistory.id).label("cnt"),
            )
            .join(Restaurant, Restaurant.id == UserHistory.restaurant_id)
            .where(UserHistory.action_type == action_type)
            .group_by(Restaurant.id, Restaurant.name, Restaurant.rating)
            .order_by(func.count(UserHistory.id).desc(), Restaurant.id.asc())
            .limit(limit)
        ).all()
        return [
            {
                "restaurant_id": r.id,
                "restaurant_name": r.name,
                "count": int(r.cnt or 0),
                "rating": float(r.rating) if r.rating is not None else None,
            }
            for r in rows
        ]

    @staticmethod
    def get_behavior_statistics(db: Session) -> BehaviorStatsDict:
        """Phân tích hành vi từ bảng user_history: Top 5 route/view, phân bố khung giờ & thời tiết."""
        top_route = AdminService._top_restaurants_by_action(db, "click_route", limit=5)
        top_viewed = AdminService._top_restaurants_by_action(db, "view", limit=5)

        vn_tz = timezone(timedelta(hours=7))
        slot_counts: Dict[str, int] = {
            "Sáng (05-10h)": 0,
            "Trưa (10-14h)": 0,
            "Chiều (14-18h)": 0,
            "Tối (18-05h)": 0,
        }
        weather_counts: Dict[str, int] = {}

        history_rows = db.execute(
            select(UserHistory.created_at, UserHistory.weather_label)
        ).all()
        for created_at, weather_label in history_rows:
            if created_at is not None:
                dt = created_at
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                hour = dt.astimezone(vn_tz).hour
                if 5 <= hour < 10:
                    slot_counts["Sáng (05-10h)"] += 1
                elif 10 <= hour < 14:
                    slot_counts["Trưa (10-14h)"] += 1
                elif 14 <= hour < 18:
                    slot_counts["Chiều (14-18h)"] += 1
                else:
                    slot_counts["Tối (18-05h)"] += 1

            w_key = (weather_label or "").strip() or "Chưa ghi nhận"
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

    # Lấy danh sách người dùng đã đăng ký trong hệ thống theo phân trang
    @staticmethod
    def get_all_users(db: Session, skip: int = 0, limit: Optional[int] = 100) -> List[User]:
        """Lấy danh sách người dùng (User/Thực khách) trong hệ thống có phân trang an toàn."""
        # Truy vấn danh sách người dùng sắp xếp theo ID giảm dần
        stmt = select(User).order_by(User.id.desc()).offset(skip)
        if limit is not None and limit > 0:
            stmt = stmt.limit(limit)
        return list(db.scalars(stmt).all())

    # Xoá vĩnh viễn tài khoản người dùng khỏi hệ thống theo quyền quản trị viên
    @staticmethod
    def delete_user_as_admin(db: Session, user_id: int) -> bool:
        """Xoá người dùng theo quyền Admin (cascade xoá options và favourites)."""
        user = db.get(User, user_id)
        if not user:
            return False
        revoke_actor_sessions(db, "user", user_id)
        db.delete(user)
        db.commit()
        return True

    @staticmethod
    def update_user_status(db: Session, user_id: int, status_val: str) -> Optional[User]:
        """Khóa hoặc mở khóa tài khoản người dùng (active | banned)."""
        user = db.get(User, user_id)
        if not user:
            return None
        user.status = status_val
        db.commit()
        db.refresh(user)
        if status_val == "banned":
            revoke_actor_sessions(db, "user", user_id)
        return user

    # Bật hoặc tắt trạng thái kích hoạt của quán ăn theo quyền quản trị viên
    @staticmethod
    def update_restaurant_status(db: Session, restaurant_id: int, is_active: bool) -> Optional[Restaurant]:
        """Bật/tắt trạng thái hoạt động của quán ăn theo quyền Admin."""
        # 1. Tìm quán ăn theo ID
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            return None
        # 2. Cập nhật trạng thái và commit
        restaurant.is_active = is_active
        db.commit()
        db.refresh(restaurant)
        return restaurant

    # Xoá vĩnh viễn cơ sở quán ăn khỏi hệ thống theo quyền quản trị viên
    @staticmethod
    def delete_restaurant_as_admin(db: Session, restaurant_id: int) -> bool:
        """Xoá quán ăn theo quyền Admin."""
        # 1. Tìm quán ăn theo ID
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            return False
        # 2. Xoá khỏi database
        db.delete(restaurant)
        db.commit()
        return True

    # ==========================================================================
    # QUẢN LÝ TAG ĐỘNG (Tổng hợp từ dishes, context_rules và algorithm_configs)
    # ==========================================================================

    @staticmethod
    def _clean_tag(raw: Optional[str]) -> str:
        return " ".join(unicodedata.normalize("NFC", str(raw or "")).split())

    @staticmethod
    def _rewrite_tag_list(
        tags: Optional[List[str]],
        target_cf: str,
        new_clean: Optional[str] = None,
        new_cf: str = "",
    ) -> Tuple[bool, List[str]]:
        changed = False
        seen = set()
        updated: List[str] = []
        for raw_t in (tags or []):
            t_clean = AdminService._clean_tag(raw_t)
            if not t_clean:
                continue
            t_cf = t_clean.casefold()
            if t_cf == target_cf:
                changed = True
                if new_clean is None:
                    continue
                target, res_cf = new_clean, new_cf
            else:
                target, res_cf = t_clean, t_cf
            if res_cf not in seen:
                seen.add(res_cf)
                updated.append(target)
        return changed, updated

    @staticmethod
    def _rewrite_tag_across_entities(
        db: Session,
        target_cf: str,
        new_clean: Optional[str] = None,
        new_cf: str = "",
    ) -> Tuple[int, int]:
        affected_dishes = 0
        for dish in db.scalars(select(Dish).where(Dish.tags.is_not(None))).all():
            changed, updated = AdminService._rewrite_tag_list(dish.tags, target_cf, new_clean, new_cf)
            if changed:
                dish.tags = updated
                affected_dishes += 1

        affected_rules = 0
        for rule in db.scalars(select(ContextRule)).all():
            changed, updated = AdminService._rewrite_tag_list(rule.suggested_tags, target_cf, new_clean, new_cf)
            if changed:
                rule.suggested_tags = updated
                affected_rules += 1

        return affected_dishes, affected_rules

    @staticmethod
    def list_tags(db: Session) -> List[TagSummaryDict]:
        """Thống kê toàn bộ tag từ bảng dishes, context_rules và tag_keyword_rules."""
        from server.app.services.algorithm_config_service import AlgorithmConfigService

        algo_cfg = AlgorithmConfigService.get_active_config(db)
        rules_map = algo_cfg.tag_keyword_rules or {}

        tags_by_cf: Dict[str, TagSummaryDict] = {}

        def _ensure_entry(display: str) -> TagSummaryDict:
            cf = display.casefold()
            if cf not in tags_by_cf:
                tags_by_cf[cf] = {
                    "name": display,
                    "dish_count": 0,
                    "rule_count": 0,
                    "keywords": [],
                    "in_config": False,
                }
            return tags_by_cf[cf]

        # 1. Từ từ điển tag_keyword_rules trong algorithm_configs
        for k, kws in rules_map.items():
            clean = AdminService._clean_tag(k)
            if not clean:
                continue
            entry = _ensure_entry(clean)
            entry["keywords"] = list(kws or [])
            entry["in_config"] = True

        # 2. Từ context_rules.suggested_tags
        for rule in db.scalars(select(ContextRule)).all():
            seen_in_rule = set()
            for raw_t in (rule.suggested_tags or []):
                clean = AdminService._clean_tag(raw_t)
                if not clean:
                    continue
                cf = clean.casefold()
                if cf in seen_in_rule:
                    continue
                seen_in_rule.add(cf)
                entry = _ensure_entry(clean)
                entry["rule_count"] += 1

        # 3. Từ dishes.tags
        for dish_tags in db.scalars(select(Dish.tags).where(Dish.tags.is_not(None))).all():
            seen_in_dish = set()
            for raw_t in (dish_tags or []):
                clean = AdminService._clean_tag(raw_t)
                if not clean:
                    continue
                cf = clean.casefold()
                if cf in seen_in_dish:
                    continue
                seen_in_dish.add(cf)
                entry = _ensure_entry(clean)
                entry["dish_count"] += 1

        return sorted(
            tags_by_cf.values(),
            key=lambda x: (-x["dish_count"], -x["rule_count"], x["name"].casefold()),
        )

    @staticmethod
    def create_tag(db: Session, name: str, keywords: List[str]) -> TagSummaryDict:
        """Thêm tag mới và từ khóa nhận diện món vào cấu hình động trong DB."""
        from server.app.services.algorithm_config_service import AlgorithmConfigService

        clean_name = AdminService._clean_tag(name)
        existing = {item["name"].casefold(): item for item in AdminService.list_tags(db)}
        if clean_name.casefold() in existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Tag '{existing[clean_name.casefold()]['name']}' đã tồn tại.",
            )

        row = AlgorithmConfigService.ensure_config_row(db)
        new_rules = dict(row.tag_keyword_rules or {})
        new_rules[clean_name.lower()] = list(keywords or [])
        row.tag_keyword_rules = new_rules
        row.updated_at = datetime.now(timezone.utc)
        db.commit()
        AlgorithmConfigService.invalidate_cache()

        return {
            "name": clean_name.lower(),
            "dish_count": 0,
            "rule_count": 0,
            "keywords": list(keywords or []),
            "in_config": True,
        }

    @staticmethod
    def update_tag(db: Session, old_name: str, new_name: str, keywords: List[str]) -> TagMutationResultDict:
        """Đổi tên / gộp tag trên mọi món ăn & luật CARS, đồng thời cập nhật từ khóa nhận diện."""
        from server.app.services.algorithm_config_service import AlgorithmConfigService

        old_clean = AdminService._clean_tag(old_name)
        new_clean = AdminService._clean_tag(new_name)
        old_cf = old_clean.casefold()
        new_cf = new_clean.casefold()

        affected_dishes, affected_rules = AdminService._rewrite_tag_across_entities(
            db, old_cf, new_clean, new_cf
        )

        row = AlgorithmConfigService.ensure_config_row(db)
        new_rules: Dict[str, List[str]] = {}
        merged_kws: List[str] = []
        seen_kw = set()
        for k, v in (row.tag_keyword_rules or {}).items():
            k_clean = AdminService._clean_tag(k)
            if not k_clean:
                continue
            k_cf = k_clean.casefold()
            if k_cf in (old_cf, new_cf):
                if k_cf == new_cf and old_cf != new_cf:
                    for kw in (v or []):
                        kw_c = AdminService._clean_tag(kw)
                        if kw_c and kw_c.casefold() not in seen_kw:
                            seen_kw.add(kw_c.casefold())
                            merged_kws.append(kw_c)
                continue
            new_rules[k_clean.lower()] = list(v or [])

        for kw in (keywords or []):
            kw_c = AdminService._clean_tag(kw)
            if kw_c and kw_c.casefold() not in seen_kw:
                seen_kw.add(kw_c.casefold())
                merged_kws.append(kw_c)

        new_rules[new_clean.lower()] = merged_kws
        row.tag_keyword_rules = new_rules
        row.updated_at = datetime.now(timezone.utc)

        db.commit()
        AlgorithmConfigService.invalidate_cache()

        refreshed = next(
            (t for t in AdminService.list_tags(db) if t["name"].casefold() == new_cf),
            None,
        )
        msg = (
            f"Đã gộp tag '{old_clean}' vào '{new_clean}'"
            if old_cf != new_cf
            else f"Đã cập nhật tag '{new_clean}'"
        )
        return {
            "message": f"{msg} ({affected_dishes} món, {affected_rules} luật CARS).",
            "affected_dishes": affected_dishes,
            "affected_rules": affected_rules,
            "tag": refreshed,
        }

    @staticmethod
    def delete_tag(db: Session, name: str) -> TagMutationResultDict:
        """Xoá hẳn một tag khỏi mọi món ăn, luật CARS và từ điển từ khóa."""
        from server.app.services.algorithm_config_service import AlgorithmConfigService

        target_clean = AdminService._clean_tag(name)
        if not target_clean:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tên tag không được để trống.")
        target_cf = target_clean.casefold()

        affected_dishes, affected_rules = AdminService._rewrite_tag_across_entities(db, target_cf)

        row = AlgorithmConfigService.ensure_config_row(db)
        new_rules = {
            k: list(v or [])
            for k, v in (row.tag_keyword_rules or {}).items()
            if AdminService._clean_tag(k).casefold() != target_cf
        }
        in_config = len(new_rules) != len(row.tag_keyword_rules or {})
        if in_config:
            row.tag_keyword_rules = new_rules
            row.updated_at = datetime.now(timezone.utc)

        if affected_dishes == 0 and affected_rules == 0 and not in_config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy tag '{target_clean}'.",
            )

        db.commit()
        AlgorithmConfigService.invalidate_cache()
        return {
            "message": f"Đã xoá tag '{target_clean}' ({affected_dishes} món, {affected_rules} luật CARS).",
            "affected_dishes": affected_dishes,
            "affected_rules": affected_rules,
            "tag": None,
        }
