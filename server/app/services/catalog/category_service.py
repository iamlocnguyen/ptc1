"""Service managing global food categories (`categories`)."""
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from server.app.dtos.category import CategoryCreate, CategoryResponse, CategoryUpdate
from server.app.models.category import Category
from server.app.repositories.category_repository import CategoryRepository


class CategoryService:
    """CRUD and seeding service for global dish categories."""

    @staticmethod
    def create_category(
        db: Session, data: CategoryCreate, restaurant_id: Optional[int] = None
    ) -> CategoryResponse:
        """Create a new master category, rejecting case-insensitive duplicate names."""
        _ = restaurant_id
        repo = CategoryRepository(db)
        if repo.find_by_name_ci(data.name):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Danh mục '{data.name}' đã tồn tại trong hệ thống",
            )
        category = repo.save(
            Category(
                name=data.name,
                description=data.description,
                display_order=data.display_order,
                is_active=data.is_active,
            ),
            commit=True,
        )
        res = CategoryResponse.model_validate(category)
        res.dish_count = 0
        return res

    @staticmethod
    def get_categories(
        db: Session, restaurant_id: Optional[int] = None, is_active_only: bool = False
    ) -> List[CategoryResponse]:
        """List categories with aggregated dish counts."""
        rows = CategoryRepository(db).list_with_dish_counts(
            restaurant_id=restaurant_id,
            is_active_only=is_active_only,
        )
        results: List[CategoryResponse] = []
        for cat, dish_count in rows:
            cat_res = CategoryResponse.model_validate(cat)
            cat_res.dish_count = dish_count
            results.append(cat_res)
        return results

    @staticmethod
    def get_category_by_id(db: Session, category_id: int) -> CategoryResponse:
        """Return a category by ID along with its dish count."""
        repo = CategoryRepository(db)
        cat = repo.find_by_id(category_id)
        if not cat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy danh mục món ăn",
            )
        res = CategoryResponse.model_validate(cat)
        res.dish_count = repo.count_dishes(int(cat.id))
        return res

    @staticmethod
    def update_category(
        db: Session, category_id: int, data: CategoryUpdate
    ) -> CategoryResponse:
        """Update category fields while preventing duplicate names."""
        repo = CategoryRepository(db)
        cat = repo.find_by_id(category_id)
        if not cat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy danh mục món ăn",
            )
        update_dict = data.model_dump(exclude_unset=True)
        if "name" in update_dict and update_dict["name"] is not None:
            new_name = update_dict["name"]
            if repo.find_by_name_ci(new_name, exclude_id=cat.id):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Danh mục '{new_name}' đã tồn tại trong hệ thống",
                )
        for key, value in update_dict.items():
            setattr(cat, key, value)
        repo.commit()
        repo.refresh(cat)
        res = CategoryResponse.model_validate(cat)
        res.dish_count = repo.count_dishes(int(cat.id))
        return res

    @staticmethod
    def delete_category(db: Session, category_id: int) -> None:
        """Delete a category by ID."""
        repo = CategoryRepository(db)
        cat = repo.find_by_id(category_id)
        if not cat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Không tìm thấy danh mục món ăn",
            )
        repo.delete(cat)
        repo.commit()

    @staticmethod
    def seed_default_categories(db: Session) -> None:
        """Seed or normalize the 10 standard Vietnamese food categories."""
        repo = CategoryRepository(db)
        categories_data = [
            (
                "Phở, Bún & Món nước",
                "Các món nước thanh ngọt, sợi bún phở mềm mịn, nước dùng hầm xương đậm đà chuẩn vị truyền thống.",
                1,
                ["phở & bún"],
            ),
            (
                "Cơm & Xôi",
                "Cơm niêu giòn đáy, cơm sườn nướng mật ong và xôi nếp dẻo thơm chắc dạ trọn vẹn từng bữa ăn.",
                2,
                [],
            ),
            (
                "Bánh mì",
                "Bánh mì nướng giòn rụm, đầy đặn nhân pate thịt nguội, xúc xích và rau thơm tươi ngon.",
                3,
                [],
            ),
            (
                "Bánh truyền thống & Món cuốn",
                "Bún chả, bún đậu mắm tôm, gỏi cuốn tôm thịt, bánh cuốn nóng và các món bánh dân dã truyền thống.",
                4,
                [],
            ),
            (
                "Lẩu & Nướng",
                "Nồi lẩu bốc khói nghi ngút và thịt nướng xèo xèo thơm phức lý tưởng cho những buổi hội ngộ sum vầy.",
                5,
                [],
            ),
            (
                "Ốc & Quán lai rai",
                "Ốc hương xào bơ tỏi, ngao hấp sả, chân gà sả tắc và các món nhậu lai rai đậm đà chuẩn vị.",
                6,
                [],
            ),
            (
                "Đồ ăn vặt",
                "Nem chua rán giòn rụm, bánh tráng nướng, khoai tây lắc phô mai thơm ngon cho bữa xế vui vẻ.",
                7,
                [],
            ),
            (
                "Chè & Tráng miệng",
                "Chè bưởi, tàu hũ trân châu, caramen béo ngậy và các món tráng miệng ngọt ngào thanh mát.",
                8,
                [],
            ),
            (
                "Cà phê & Thức uống giải khát",
                "Cà phê đậm đà, trà hoa quả thanh mát giải nhiệt và thức uống giải khát sảng khoái.",
                9,
                ["cà phê & trà sữa"],
            ),
            (
                "Ẩm thực Chay & Thực dưỡng",
                "Món chay thanh tịnh, lẩu nấm dưỡng sinh thanh lọc cơ thể từ rau củ quả tự nhiên.",
                10,
                ["món chay"],
            ),
        ]
        for name, desc, order, legacy_aliases in categories_data:
            cat = repo.find_by_name_ci(name)
            if not cat and legacy_aliases:
                for alias in legacy_aliases:
                    cat = repo.find_by_name_ci(alias)
                    if cat:
                        break
            if cat:
                cat.name = name
                cat.description = desc
                cat.display_order = order
                cat.is_active = True
            else:
                repo.add(
                    Category(
                        name=name,
                        description=desc,
                        display_order=order,
                        is_active=True,
                    )
                )
        repo.commit()
