"""Kiểm thử unit cho `scripts/seed/enrich_food_data.py` (happy path, biên & case sai S1-S6)."""

import unicodedata
from typing import List, cast

import pytest
from sqlalchemy.orm import Session

from scripts.seed.enrich_food_data import (
    assign_meal_types,
    classify_dish_category,
    detect_allergen_group,
    distribute_unused_ingredients,
    generate_dish_tags,
    norm,
    require_id,
)
from server.app.models.dish import Dish
from server.app.models.ingredient import DishIngredient, Ingredient
from server.app.models.meal_type import DishMealType


class _FakeDB:
    """Fake SQLAlchemy Session ghi nhận các object được add để kiểm tra side-effect."""

    def __init__(self) -> None:
        self.added: List[object] = []

    def add(self, instance: object) -> None:
        self.added.append(instance)


def test_happy_path_norm_allergen_category_meals_and_tags():
    """Happy path: Chuẩn hóa chuỗi, phân loại dị ứng, nhóm món, bữa ăn và tags hợp lệ."""
    assert norm("Đậu Phộng Rang") == "dau phong rang"
    assert detect_allergen_group("Tôm sú tươi", group_id=1) == "Tôm"
    assert detect_allergen_group("Tép khô", group_id=1) == "Tôm"
    assert detect_allergen_group("Sữa đậu nành") == "Đậu nành"
    assert detect_allergen_group("Nước cốt dừa") is None

    assert classify_dish_category("Phở bò tái chín", None) == 1
    assert classify_dish_category("Cơm chay thập cẩm", 2) == 11
    # Không nhầm "cháy cạnh" với "chay"
    assert classify_dish_category("Cơm cháy cạnh kho quẹt", None) == 2

    primary, meals = assign_meal_types("Phở bò tái", 1)
    assert primary == "breakfast"
    assert meals == ["breakfast", "lunch", "dinner"]

    tags = generate_dish_tags("Phở bò tái", 1, meals, 35000)
    assert "nóng" in tags
    assert "nước" in tags
    assert "bình dân" in tags
    assert len(tags) <= 7


def test_dish_meal_type_accepts_only_valid_columns_without_is_primary():
    """Hồi quy lỗi is_primary: DishMealType khởi tạo chuẩn xác không truyền field thừa."""
    link = DishMealType(dish_id=10, meal_type_id=2)
    assert link.dish_id == 10
    assert link.meal_type_id == 2
    assert not hasattr(link, "is_primary")


def test_distribute_unused_ingredients_happy_and_idempotent_s6():
    """S6 (Trùng lặp / Idempotent): Chỉ gán nguyên liệu chưa dùng và không chèn trùng existing_links."""
    fake_db = _FakeDB()
    dishes = [
        Dish(id=1, name="Lẩu Thái hải sản", restaurant_id=1, category_id=6, price=250000),
        Dish(id=2, name="Cơm tấm sườn", restaurant_id=1, category_id=2, price=45000),
    ]
    ing_used = Ingredient(id=10, name="Tôm tươi", group_id=1)
    ing_unused = Ingredient(id=11, name="Nấm Truffle Đen", group_id=4)
    ing_map = {"tom tuoi": ing_used, "nam truffle den": ing_unused}
    existing_links = {1: {10}, 2: set()}

    added = distribute_unused_ingredients(
        cast(Session, cast(object, fake_db)),
        dishes,
        ing_map,
        existing_links,
    )

    assert added == 1
    assert len(fake_db.added) == 1
    created = fake_db.added[0]
    assert isinstance(created, DishIngredient)
    assert created.dish_id == 1
    assert created.ingredient_id == 11
    assert created.is_main is False

    # Chạy lại lần 2 -> không thêm trùng
    fake_db_2 = _FakeDB()
    added_2 = distribute_unused_ingredients(
        cast(Session, cast(object, fake_db_2)),
        dishes,
        ing_map,
        existing_links,
    )
    assert added_2 == 0
    assert fake_db_2.added == []


def test_s1_missing_none_and_require_id_raises_without_side_effects():
    """S1 (Thiếu / None / Rỗng): norm(None) an toàn; require_id(None) báo RuntimeError và không ghi rác."""
    assert norm(None) == ""
    assert norm("") == ""
    assert detect_allergen_group("   ", None) is None
    assert classify_dish_category("", None) == 2

    assert require_id(42, "dish.id") == 42
    with pytest.raises(RuntimeError, match="dish\\.id is None"):
        require_id(None, "dish.id")

    fake_db = _FakeDB()
    dishes = [Dish(id=None, name="Món chưa flush", restaurant_id=1, category_id=2, price=30000)]
    ing_map = {"rau": Ingredient(id=5, name="Rau muống", group_id=4)}
    with pytest.raises(RuntimeError, match="is None"):
        distribute_unused_ingredients(
            cast(Session, cast(object, fake_db)),
            dishes,
            ing_map,
            {},
        )
    assert fake_db.added == []


def test_s2_boundaries_unicode_and_tag_limit():
    """S2 (Biên & Unicode): Biên giá 40.000 / 150.000, Unicode tổ hợp NFD và giới hạn <= 7 tags."""
    nfd_name = unicodedata.normalize("NFD", "Đồ uống Đá")
    assert norm(nfd_name) == "do uong da"

    tags_40k = generate_dish_tags("Cơm rang dưa bò", 2, ["lunch"], 40000)
    assert "bình dân" in tags_40k
    tags_40k1 = generate_dish_tags("Cơm rang dưa bò", 2, ["lunch"], 40001)
    assert "bình dân" not in tags_40k1

    tags_150k = generate_dish_tags("Set lẩu bò cay nồng chua cay thơm ngon", 6, ["dinner"], 150000)
    assert len(tags_150k) <= 7

    # "nước mắm"/"nước chấm" không bị gán nhầm tag "nước"
    tags_sauce = generate_dish_tags("Bún chả nước mắm", 2, ["lunch"], 45000)
    assert "nước" not in tags_sauce


def test_s3_injection_like_names_do_not_crash():
    """S3 (Chuỗi độc hại): SQLi/XSS trong tên món hoặc nguyên liệu được xử lý an toàn."""
    sqli = "'; DROP TABLE dishes;--"
    xss = "<script>alert(1)</script>"
    assert isinstance(norm(sqli), str)
    assert detect_allergen_group(xss, group_id=1) is None
    assert classify_dish_category(sqli, 3) == 3
    tags = generate_dish_tags(xss, 4, ["snack"], 25000)
    assert "ăn vặt" in tags
