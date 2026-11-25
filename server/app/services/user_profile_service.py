from datetime import datetime, timezone
from typing import List, Optional, Set
from fastapi import HTTPException, status
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from server.app.models.user import User
from server.app.models.category import Category
from server.app.models.opinion import Opinion
from server.app.schemas.user_profile import UserProfileUpdate
from server.app.services.opinion_service import ONBOARDING_OPINION_SCORE


# Lớp dịch vụ quản lý hồ sơ thể chất, mục tiêu và sở thích ẩm thực của người dùng
class UserProfileService:
    # Lấy thông tin hồ sơ người dùng trực tiếp từ bảng users
    @staticmethod
    def get_user_profile(db: Session, user_id: int) -> User:
        """Lấy hồ sơ người dùng trực tiếp từ bảng users."""
        # 1. Tìm kiếm người dùng theo ID
        user = db.get(User, user_id)
        # 2. Xử lý trường hợp không tìm thấy tài khoản
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        # 3. Trả về thực thể người dùng
        return user

    # Giữ tên cũ để tương thích ngược hoàn toàn với các unit tests và endpoints hiện tại
    get_or_create_profile = get_user_profile

    # Cập nhật thông tin thể chất, sở thích món ăn và cờ hoàn thành Onboarding
    @staticmethod
    def update_profile(db: Session, user_id: int, data: UserProfileUpdate) -> User:
        """Cập nhật thông tin hồ sơ sức khỏe & sở thích ẩm thực trực tiếp vào bảng users."""
        # 1. Truy vấn thông tin người dùng hiện tại
        user = UserProfileService.get_user_profile(db, user_id)

        # 2. Bóc tách dữ liệu cập nhật, loại bỏ cờ complete_onboarding để xử lý riêng
        update_data = data.model_dump(exclude_unset=True, exclude={"complete_onboarding"})

        old_fav_ids: Set[int] = set(user.favorite_category_ids or [])
        has_fav_update = (
            "favorite_category_ids" in update_data
            and update_data["favorite_category_ids"] is not None
        )

        # 3. Validate và lọc danh sách category IDs nếu được truyền lên
        if has_fav_update:
            cat_ids = update_data["favorite_category_ids"]
            if cat_ids:
                stmt = select(Category.id).where(Category.id.in_(cat_ids))
                valid_ids = set(db.scalars(stmt).all())
                # Giữ nguyên thứ tự và loại bỏ trùng lặp / id không hợp lệ
                filtered_ids: List[int] = []
                seen = set()
                for cid in cat_ids:
                    if cid in valid_ids and cid not in seen:
                        filtered_ids.append(cid)
                        seen.add(cid)
                update_data["favorite_category_ids"] = filtered_ids
            else:
                update_data["favorite_category_ids"] = []

        # 4. Cập nhật các trường thông tin vào thực thể User
        for field, value in update_data.items():
            setattr(user, field, value)

        # 5. Xử lý cờ hoàn thành khảo sát Onboarding lần đầu
        if data.complete_onboarding and not user.is_onboarded:
            user.is_onboarded = True
            user.onboarded_at = datetime.now(timezone.utc)

        # 6. Đồng bộ lựa chọn thể loại yêu thích sang bảng opinion (chọn = 100đ, bỏ chọn = 0đ nếu <= 100)
        if has_fav_update:
            new_fav_ids = set(update_data["favorite_category_ids"])
            UserProfileService._sync_favorites_to_opinion(
                db=db,
                user_id=user.id,
                old_ids=old_fav_ids,
                new_ids=new_fav_ids,
            )

        # 7. Ghi nhận thời gian cập nhật và lưu thay đổi vào cơ sở dữ liệu
        user.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def _sync_favorites_to_opinion(
        db: Session,
        user_id: int,
        old_ids: Set[int],
        new_ids: Set[int],
    ) -> None:
        """Đồng bộ danh sách thể loại yêu thích sang bảng opinion trong cùng transaction."""
        for cid in sorted(new_ids):
            db.execute(
                text(
                    """
                    INSERT INTO opinion (user_id, category_id, hide, score, created_at, updated_at)
                    VALUES (:user_id, :category_id, FALSE, :base_score, NOW(), NOW())
                    ON CONFLICT (user_id, category_id) DO UPDATE
                    SET
                        score = GREATEST(opinion.score, :base_score),
                        hide = FALSE,
                        updated_at = NOW()
                    """
                ),
                {
                    "user_id": user_id,
                    "category_id": cid,
                    "base_score": ONBOARDING_OPINION_SCORE,
                },
            )

        removed = sorted(old_ids - new_ids)
        if removed:
            db.execute(
                update(Opinion)
                .where(
                    Opinion.user_id == user_id,
                    Opinion.category_id.in_(removed),
                    Opinion.score <= ONBOARDING_OPINION_SCORE,
                )
                .values(score=0, updated_at=datetime.now(timezone.utc))
            )

    @staticmethod
    def set_avatar_url(db: Session, user_id: int, avatar_url: Optional[str]) -> User:
        """Cập nhật avatar_url trong transaction có khóa hàng (SELECT ... FOR UPDATE)."""
        stmt = select(User).where(User.id == user_id).with_for_update()
        user = db.scalars(stmt).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        user.avatar_url = avatar_url
        user.updated_at = datetime.now(timezone.utc)
        try:
            db.commit()
            db.refresh(user)
        except Exception:
            db.rollback()
            raise
        return user
