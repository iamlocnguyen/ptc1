import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.app.core.ingredient_season_roles import (
    classify_ingredient_weather_season,
    is_main_ingredient_for_dish,
)
from server.app.db.init_db import migrate_ingredient_season_and_dish_roles
from server.app.models.dish import Dish
from server.app.models.ingredient import DishIngredient, Ingredient
from server.app.models.ingredient_group import IngredientGroup
from server.app.models.restaurant import Restaurant
from server.app.models.season import Season
from server.app.services.season_service import SeasonService


def test_seasons_include_all_year_and_date_lookup_unaffected(db_session: Session):
    """Happy path: Season id=5 (Quanh năm) tồn tại nhưng get_season_by_date vẫn trả đúng 1 trong 4 mùa 1..4."""
    SeasonService.seed_default_seasons(db_session)
    all_year = db_session.get(Season, 5)
    assert all_year is not None
    assert all_year.code == "all_year"
    assert all_year.name == "Quanh năm"
    assert all_year.start_date is None
    assert all_year.end_date is None

    winter = SeasonService.get_season_by_date(db_session, 1, 15)
    assert winter is not None
    assert winter.id == 4
    assert winter.code == "winter"

    summer = SeasonService.get_season_by_date(db_session, 7, 10)
    assert summer is not None
    assert summer.id == 2
    assert summer.code == "summer"


def test_classify_season_and_main_sub_ingredient_rules():
    """Kiểm tra phân loại mùa (1..5) và nguyên liệu chính/phụ theo nhóm & tên món."""
    assert classify_ingredient_weather_season("Rau muống nước", 4) == 2  # Hạ
    assert classify_ingredient_weather_season("Gừng củ tươi", 9) == 4  # Đông
    assert classify_ingredient_weather_season("Hạt sen tươi", 7) == 3  # Thu
    assert classify_ingredient_weather_season("Măng tươi Tây Bắc", 4) == 1  # Xuân
    assert classify_ingredient_weather_season("Gạo thơm ST25", 8) == 5  # Quanh năm

    assert is_main_ingredient_for_dish("Phở bò tái", "Thịt bò bắp hoa", 2) is True
    assert is_main_ingredient_for_dish("Phở bò tái", "Bánh phở tươi Hà Nội", 8) is True
    assert is_main_ingredient_for_dish("Phở bò tái", "Nước mắm cá cơm Phú Quốc", 9) is False
    assert is_main_ingredient_for_dish("Phở bò tái", "Hành hoa Hà Nội", None) is False


def test_migrate_and_backfill_dish_main_sub_idempotent(db_session: Session):
    """Happy path & Idempotency: migration backfill đúng weather_season_id, is_main, main_ingredients, sub_ingredients."""
    SeasonService.seed_default_seasons(db_session)
    for gid, gname in [(2, "Thịt gia súc"), (8, "Tinh bột & Ngũ cốc"), (9, "Gia vị & Nước xốt")]:
        if not db_session.get(IngredientGroup, gid):
            db_session.add(IngredientGroup(id=gid, name=gname))
    db_session.flush()

    r = Restaurant(name="Quán Test Role", address="Gia Lâm", latitude=21.0, longitude=105.9)
    db_session.add(r)
    db_session.flush()

    ing_beef = Ingredient(name="Thịt bò test role", group_id=2)
    ing_noodle = Ingredient(name="Bánh phở test role", group_id=8)
    ing_sauce = Ingredient(name="Nước mắm test role", group_id=9)
    db_session.add_all([ing_beef, ing_noodle, ing_sauce])
    db_session.flush()

    dish = Dish(
        restaurant_id=r.id,
        name="Phở bò test role",
        price=45000.0,
        ingredients=[ing_beef.name, ing_noodle.name, ing_sauce.name],
    )
    db_session.add(dish)
    db_session.flush()

    db_session.add_all([
        DishIngredient(dish_id=dish.id, ingredient_id=ing_beef.id),
        DishIngredient(dish_id=dish.id, ingredient_id=ing_noodle.id),
        DishIngredient(dish_id=dish.id, ingredient_id=ing_sauce.id),
    ])
    db_session.commit()

    conn = db_session.connection()
    migrate_ingredient_season_and_dish_roles(conn)
    migrate_ingredient_season_and_dish_roles(conn)  # Chạy lần 2 kiểm tra idempotent
    db_session.commit()

    db_session.refresh(ing_beef)
    db_session.refresh(ing_sauce)
    db_session.refresh(dish)

    assert ing_beef.weather_season_id in (1, 2, 3, 4, 5)
    assert ing_sauce.weather_season_id == 5
    assert set(dish.main_ingredients) == {"Thịt bò test role", "Bánh phở test role"}
    assert dish.sub_ingredients == ["Nước mắm test role"]


@pytest.mark.parametrize("bad_season_id", [0, -1, 6, 999])
def test_invalid_weather_season_id_rejected_s2_s3(db_session: Session, bad_season_id: int):
    """Case SAI (S2, S3): weather_season_id ngoài 1..5 hoặc FK không tồn tại bị DB từ chối."""
    SeasonService.seed_default_seasons(db_session)
    ing = Ingredient(name=f"NL lỗi mùa {bad_season_id}", weather_season_id=bad_season_id)
    db_session.add(ing)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
