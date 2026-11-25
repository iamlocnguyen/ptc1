from datetime import datetime, timezone
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.app.models.user import User
from server.app.models.category import Category
from server.app.models.opinion import Opinion
from server.app.schemas.opinion import OpinionCreate

ONBOARDING_OPINION_SCORE = 100
SCORE_CEILING = 100_000
MAX_OPINION_SCORE = SCORE_CEILING


class OpinionService:
    @staticmethod
    def _ensure_user_exists(db: Session, user_id: int) -> User:
        user = db.get(User, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy người dùng với ID {user_id}.",
            )
        return user

    @staticmethod
    def _ensure_category_exists(db: Session, category_id: int) -> Category:
        category = db.get(Category, category_id)
        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy danh mục với ID {category_id}.",
            )
        return category

    @staticmethod
    def get_user_opinions(
        db: Session,
        user_id: int,
        hide: Optional[bool] = None,
    ) -> List[Opinion]:
        """Lấy danh sách ý kiến / điểm thể loại của người dùng."""
        OpinionService._ensure_user_exists(db, user_id)

        query = select(Opinion).where(Opinion.user_id == user_id)
        if hide is not None:
            query = query.where(Opinion.hide == hide)
        return list(db.scalars(query).all())

    @staticmethod
    def create_or_update_opinion(
        db: Session,
        user_id: int,
        data: OpinionCreate,
    ) -> Opinion:
        """Tạo hoặc cập nhật tùy chọn ẩn/hiện danh mục cho người dùng."""
        OpinionService._ensure_user_exists(db, user_id)
        OpinionService._ensure_category_exists(db, data.category_id)

        stmt = select(Opinion).where(
            Opinion.user_id == user_id,
            Opinion.category_id == data.category_id,
        )
        existing = db.scalar(stmt)
        if existing:
            # Nếu đã là Explicit preference (hide = False), không ghi đè thành hide = True (sở thích ngầm)
            if not existing.hide and data.hide:
                existing.updated_at = datetime.now(timezone.utc)
            else:
                existing.hide = data.hide
                existing.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(existing)
            return existing

        opinion = Opinion(
            user_id=user_id,
            category_id=data.category_id,
            hide=data.hide,
            score=0,
        )
        db.add(opinion)
        db.commit()
        db.refresh(opinion)
        return opinion

    @staticmethod
    def increment_score(
        db: Session,
        user_id: int,
        category_id: int,
        delta: int = 1,
        hide: bool = False,
    ) -> Opinion:
        """Cộng điểm nguyên tử (atomic upsert) cho (user_id, category_id) trong bảng opinion."""
        if delta <= 0 or delta > 10:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Giá trị delta phải nằm trong khoảng 1..10.",
            )

        OpinionService._ensure_user_exists(db, user_id)
        OpinionService._ensure_category_exists(db, category_id)

        try:
            row = db.execute(
                text(
                    """
                    INSERT INTO opinion (user_id, category_id, hide, score, created_at, updated_at)
                    VALUES (
                        :user_id,
                        :category_id,
                        CASE WHEN :delta >= :threshold THEN FALSE ELSE :hide END,
                        LEAST(:max_score, :delta),
                        NOW(),
                        NOW()
                    )
                    ON CONFLICT (user_id, category_id) DO UPDATE
                    SET
                        score = LEAST(:max_score, opinion.score + :delta),
                        hide = CASE
                            WHEN opinion.score < :threshold AND (opinion.score + :delta) >= :threshold THEN FALSE
                            ELSE opinion.hide
                        END,
                        updated_at = NOW()
                    RETURNING id
                    """
                ),
                {
                    "user_id": user_id,
                    "category_id": category_id,
                    "hide": hide,
                    "delta": delta,
                    "threshold": ONBOARDING_OPINION_SCORE,
                    "max_score": SCORE_CEILING,
                },
            ).one()
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Người dùng hoặc danh mục không tồn tại.",
            ) from exc

        opinion = db.get(Opinion, row[0])
        if opinion is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Không thể đọc lại bản ghi opinion sau khi cập nhật.",
            )
        db.refresh(opinion)
        return opinion

    @staticmethod
    def delete_user_opinion(db: Session, user_id: int, opinion_id: int) -> None:
        """Xóa một bản ghi opinion theo ID."""
        OpinionService._ensure_user_exists(db, user_id)

        opinion = db.get(Opinion, opinion_id)
        if not opinion or opinion.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy bản ghi opinion ID {opinion_id} của người dùng {user_id}.",
            )

        db.delete(opinion)
        db.commit()

    # Alias tương thích ngược với OptionUserService
    get_user_options = get_user_opinions
    create_user_option = create_or_update_opinion
    delete_user_option = delete_user_opinion
