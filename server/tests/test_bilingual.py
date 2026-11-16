import pytest
from sqlalchemy.orm import Session
from sqlalchemy import text
from server.app.models.restaurant import Restaurant
from server.app.models.dish import Dish
from server.app.schemas.restaurant import RestaurantBase, RestaurantCreate, RestaurantUpdate, RestaurantResponse
from server.app.schemas.dish import DishBase, DishCreate, DishUpdate, DishResponse
from server.app.schemas.recommendation import FeaturedDishInfo, RecommendedRestaurant, RecommendationDetail
from server.app.db.init_db import apply_schema_patches


def test_restaurant_and_dish_models_bilingual_fields(db_session: Session):
    """Kiểm tra Model Restaurant và Dish lưu trữ chính xác name_en và description_en."""
    rest = Restaurant(
        name="Phở Thìn Lò Đúc",
        name_en="Pho Thin Lo Duc",
        address="13 Lò Đúc, Hai Bà Trưng, Hà Nội",
        latitude=21.0185,
        longitude=105.8567,
        description="Quán phở bò tái lăn gia truyền nổi tiếng.",
        description_en="Famous traditional stir-fried rare beef pho noodle soup.",
    )
    db_session.add(rest)
    db_session.commit()
    db_session.refresh(rest)

    assert rest.id is not None
    assert rest.name == "Phở Thìn Lò Đúc"
    assert rest.name_en == "Pho Thin Lo Duc"
    assert rest.description_en == "Famous traditional stir-fried rare beef pho noodle soup."

    dish = Dish(
        restaurant_id=rest.id,
        name="Phở bò tái lăn",
        name_en="Stir-fried Rare Beef Pho",
        price=65000.0,
        description="Thịt bò xào lăn thơm phức cùng nước dùng đậm đà.",
        description_en="Wok-tossed tender beef in aromatic savory bone broth.",
    )
    db_session.add(dish)
    db_session.commit()
    db_session.refresh(dish)

    assert dish.id is not None
    assert dish.name == "Phở bò tái lăn"
    assert dish.name_en == "Stir-fried Rare Beef Pho"
    assert dish.description_en == "Wok-tossed tender beef in aromatic savory bone broth."

    # Dọn dẹp
    db_session.delete(dish)
    db_session.delete(rest)
    db_session.commit()


def test_schemas_bilingual_validation_and_empty_normalization():
    """Kiểm tra Pydantic schemas tự động chuẩn hóa chuỗi rỗng thành None và serialize đúng."""
    # Test Restaurant Schemas
    rest_base = RestaurantBase(
        name="Bún Chả Quê",
        name_en="   ",  # Chuỗi chỉ có khoảng trắng -> chuẩn hóa về None
        address="Số 10 Phố Huế, Hà Nội",
        latitude=21.01,
        longitude=105.85,
        description="Quán bún chả thơm ngon",
        description_en="   Traditional Bun Cha   ",  # Cắt khoảng trắng thừa
    )
    assert rest_base.name_en is None
    assert rest_base.description_en == "Traditional Bun Cha"

    # Test Dish Schemas
    dish_base = DishBase(
        name="Nem cua bể",
        name_en="Crab Spring Rolls",
        price=50000.0,
        description="Nem giòn rụm nhân cua",
        description_en="",  # Rỗng -> None
    )
    assert dish_base.name_en == "Crab Spring Rolls"
    assert dish_base.description_en is None


def test_schema_patches_idempotent(db_session: Session):
    """Kiểm tra hàm apply_schema_patches có thể chạy nhiều lần mà không gặp lỗi DDL."""
    with db_session.connection() as conn:
        apply_schema_patches(conn)
        # Chạy lần 2 để kiểm chứng tính idempotent
        apply_schema_patches(conn)


def test_recommendation_schemas_include_bilingual():
    """Kiểm tra các schema RecommendationDetail, FeaturedDishInfo, RecommendedRestaurant hỗ trợ name_en."""
    dish_info = FeaturedDishInfo(
        id=1,
        name="Bún chả",
        name_en="Hanoi Bun Cha",
        price=45000.0,
    )
    assert dish_info.name_en == "Hanoi Bun Cha"

    rec_detail = RecommendationDetail(
        score=95.5,
        featured_dish=dish_info,
        badges=["Hợp Bữa trưa"],
        explanation="Ngon chuẩn vị",
    )
    assert rec_detail.featured_dish.name_en == "Hanoi Bun Cha"

    rec_rest = RecommendedRestaurant(
        id=10,
        name="Quán Hương Liên",
        name_en="Huong Lien Restaurant",
        address="24 Lê Văn Hưu",
        latitude=21.018,
        longitude=105.854,
        distance_km=0.8,
        distance_display="800m",
        recommendation=rec_detail,
    )
    assert rec_rest.name_en == "Huong Lien Restaurant"
    assert rec_rest.recommendation.featured_dish.name_en == "Hanoi Bun Cha"
