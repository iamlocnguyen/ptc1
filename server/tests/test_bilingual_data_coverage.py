import pytest
from server.app.services.restaurant_menu_align_service import THEME_DISH_CATALOG
from server.app.db.fnb_translations import (
    DISH_TRANSLATIONS,
    THEME_DESCRIPTIONS_EN,
    get_dish_translation,
    get_restaurant_description_en,
)


def test_all_catalog_dishes_have_translations():
    """Kiểm tra 100% món ăn trong THEME_DISH_CATALOG đều có bản dịch F&B chuẩn hóa."""
    missing_dishes = []
    for theme, items in THEME_DISH_CATALOG.items():
        for item in items:
            name = item[0]
            if name not in DISH_TRANSLATIONS:
                missing_dishes.append(name)

    assert not missing_dishes, f"Các món ăn thiếu bản dịch trong DISH_TRANSLATIONS: {missing_dishes}"


def test_all_themes_have_descriptions_en():
    """Kiểm tra toàn bộ các chủ đề quán ăn trong THEME_DISH_CATALOG đều có mô tả tiếng Anh."""
    missing_themes = []
    for theme in THEME_DISH_CATALOG.keys():
        if theme not in THEME_DESCRIPTIONS_EN:
            missing_themes.append(theme)

    assert not missing_themes, f"Các theme thiếu mô tả tiếng Anh: {missing_themes}"


def test_translation_getters_integrity_and_fallback():
    """Kiểm tra hàm get_dish_translation và get_restaurant_description_en hoạt động chuẩn xác."""
    # 1. Món có trong từ điển
    en_name, en_desc = get_dish_translation("Phở bò tái lăn đặc biệt")
    assert en_name == "Special Stir-fried Rare Beef Pho"
    assert "wok-seared" in en_desc

    # 2. Món lạ có từ khóa
    fallback_name, fallback_desc = get_dish_translation("Phở bò sốt vang lạ")
    assert fallback_name == "Traditional Beef Pho"
    assert "Vietnamese flat rice noodle soup" in fallback_desc

    # 3. Mô tả quán theo theme
    desc_pho = get_restaurant_description_en("pho", "Phở Gia Truyền")
    assert "pho noodle soup" in desc_pho

    desc_bbq = get_restaurant_description_en("lau_nuong", "Quán Nướng Ngon")
    assert "BBQ" in desc_bbq
