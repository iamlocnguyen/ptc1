import pytest
from sqlalchemy.orm import Session

from server.app.models.category import Category
from server.app.models.context_rule import ContextRule
from server.app.models.dish import Dish
from server.app.models.ingredient import DishIngredient, Ingredient
from server.app.models.restaurant import Restaurant
from server.app.models.user import User
from server.app.services.algorithm_config_service import AlgorithmConfigService
from server.app.services.recommendation_service import (
    RecommendationService,
    _resolve_context_rule_category_ids,
    get_active_context_bundle,
)


def test_algorithm_config_get_update_validation_and_reset(client):
    """Kiểm tra GET / PUT / validation / reset cấu hình trọng số thuật toán CARS."""
    AlgorithmConfigService.invalidate_cache()

    res_get = client.get("/api/v1/admin/algorithm-config")
    assert res_get.status_code == 200
    cfg = res_get.json()
    assert cfg["weights_personalized"]["time"] == 0.25
    assert cfg["weights_cold_start"]["distance"] == 0.30
    assert cfg["weather_blend_category_pct"] == 0.65
    assert cfg["budget_ceilings"]["budget"] == 40000.0

    # Validation lỗi: tổng 5 trọng số != 1.0
    bad_weights = {
        **{k: cfg[k] for k in ("weights_personalized", "weights_cold_start", "weather_blend_category_pct", "budget_ceilings", "bonuses")},
        "weights_personalized": {"time": 0.5, "nutrition": 0.5, "distance": 0.5, "personal": 0.0, "weather": 0.0},
    }
    res_bad_w = client.put("/api/v1/admin/algorithm-config", json=bad_weights)
    assert res_bad_w.status_code == 422

    # Validation lỗi: trần ngân sách không tăng dần
    bad_budget = {
        **{k: cfg[k] for k in ("weights_personalized", "weights_cold_start", "weather_blend_category_pct", "budget_ceilings", "bonuses")},
        "budget_ceilings": {"budget": 90000.0, "moderate": 80000.0, "premium": 300000.0},
    }
    res_bad_b = client.put("/api/v1/admin/algorithm-config", json=bad_budget)
    assert res_bad_b.status_code == 422

    # Cập nhật hợp lệ -> giá trị mới được lưu và trả về ngay
    updated_payload = {
        "weights_personalized": {"time": 0.20, "nutrition": 0.20, "distance": 0.25, "personal": 0.20, "weather": 0.15},
        "weights_cold_start": {"time": 0.25, "nutrition": 0.20, "distance": 0.35, "personal": 0.00, "weather": 0.20},
        "weather_blend_category_pct": 0.50,
        "budget_ceilings": {"budget": 45000.0, "moderate": 90000.0, "premium": 350000.0},
        "bonuses": {"best_seller": 5.0, "attp": 6.0, "sponsor": 2.0, "high_rating": 4.5, "low_rating_penalty": 5.0},
    }
    try:
        res_put = client.put("/api/v1/admin/algorithm-config", json=updated_payload)
        assert res_put.status_code == 200
        saved = res_put.json()
        assert saved["weather_blend_category_pct"] == 0.50
        assert saved["budget_ceilings"]["budget"] == 45000.0
        assert saved["bonuses"]["attp"] == 6.0

        # Kiểm tra endpoint gợi ý đọc cấu hình mới không lỗi
        res_rec = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9325&temp=24.0")
        assert res_rec.status_code == 200
    finally:
        res_reset = client.post("/api/v1/admin/algorithm-config/reset")
        assert res_reset.status_code == 200
        reset_data = res_reset.json()
        assert reset_data["weather_blend_category_pct"] == 0.65
        assert reset_data["budget_ceilings"]["budget"] == 40000.0


def test_context_rules_suggested_categories_with_internal_commas(db_session: Session):
    """Kiểm tra tách đúng chuỗi `suggested_categories` kể cả tên danh mục có dấu phẩy ('Phở, Bún & Món nước')."""
    cats = db_session.query(Category).all()
    name_to_id = {c.name: c.id for c in cats}
    assert "Phở, Bún & Món nước" in name_to_id
    assert "Cơm & Xôi" in name_to_id

    resolved = _resolve_context_rule_category_ids(db_session, ["Phở, Bún & Món nước, Cơm & Xôi"])
    assert resolved == {name_to_id["Phở, Bún & Món nước"], name_to_id["Cơm & Xôi"]}

    # Kiểm tra get_active_context_bundle trả về cả tags và suggested_categories khi tạo rule mới
    rule = ContextRule(
        rule_code="TEST_RULE_SUGGESTED_CATS",
        rule_name="Test Trưa Mưa Gợi Ý Lẩu & Phở",
        weather_condition="RAIN",
        min_temp=18.0,
        max_temp=24.0,
        suggested_tags=["nóng", "đậm đà"],
        suggested_categories="Phở, Bún & Món nước, Lẩu & Nướng",
        is_active=True,
    )
    db_session.add(rule)
    db_session.flush()

    tags, raw_cats = get_active_context_bundle(db_session, temp=21.0, period_name="Bữa trưa", weather_condition="Rain")
    assert "đậm đà" in tags
    assert any("Lẩu & Nướng" in s for s in raw_cats)


def test_match_dish_context_tags_extended_keywords():
    """Kiểm tra các từ khóa mới của DEFAULT_CONTEXT_RULES (đậm đà, chua cay, cuốn, lai rai, cay)."""
    assert "đậm đà" in RecommendationService.match_dish_context_tags({"name": "Thịt kho tàu"}, ["đậm đà"])
    assert "chua cay" in RecommendationService.match_dish_context_tags({"name": "Lẩu Thái Tom Yum"}, ["chua cay"])
    assert "cuốn" in RecommendationService.match_dish_context_tags({"name": "Gỏi cuốn tôm thịt"}, ["cuốn"])
    assert "lai rai" in RecommendationService.match_dish_context_tags({"name": "Ốc hương xào bơ tỏi"}, ["lai rai"])
    assert "cay" in RecommendationService.match_dish_context_tags({"name": "Bún bò", "spicy_level": 2}, ["cay"])


def test_dynamic_allergen_group_from_ingredients_blocks_unsafe_and_verifies(db_session: Session):
    """Kiểm tra lọc dị ứng tận dụng `Ingredient.allergen_group` trực tiếp từ DB (kể cả nhãn mới chưa hardcode)."""
    rest = Restaurant(
        name="Quán Test Allergen Group",
        address="Trâu Quỳ, Gia Lâm, Hà Nội",
        latitude=21.0062,
        longitude=105.9341,
        is_active=True,
        is_sponsor=True,
    )
    db_session.add(rest)
    db_session.flush()

    cat = db_session.query(Category).first()
    assert cat is not None

    ing_mustard = Ingredient(name="Sốt vàng đặc biệt", allergen_group="Mù tạt", is_active=True)
    ing_octopus = Ingredient(name="Bạch tuộc baby", allergen_group="Hải sản", is_active=True)
    ing_salmon = Ingredient(name="Cá hồi Na Uy", allergen_group="Hải sản", is_active=True)
    ing_shrimp = Ingredient(name="Tôm sú tươi", allergen_group="Hải sản", is_active=True)
    ing_chicken = Ingredient(name="Ức gà nướng", allergen_group=None, is_active=True)
    db_session.add_all([ing_mustard, ing_octopus, ing_salmon, ing_shrimp, ing_chicken])
    db_session.flush()

    # Cố tình để dishes.allergens=[] để xác minh Lớp 1/Lớp 3 đọc trực tiếp từ Ingredient.allergen_group
    d_mustard = Dish(restaurant_id=rest.id, name="Salad trộn sốt vàng", price=45000.0, category_id=cat.id, allergens=[], is_available=True)
    d_mustard_name_only = Dish(restaurant_id=rest.id, name="Bò nướng sốt Mù tạt Dijon", price=95000.0, category_id=cat.id, allergens=[], is_available=True)
    d_octopus = Dish(restaurant_id=rest.id, name="Xiên nướng giòn", price=55000.0, category_id=cat.id, allergens=[], is_available=True)
    d_octopus_name_only = Dish(restaurant_id=rest.id, name="Lẩu Bạch tuộc baby cay", price=120000.0, category_id=cat.id, allergens=[], is_available=True)
    d_salmon = Dish(restaurant_id=rest.id, name="Cơm áp chảo Na Uy", price=75000.0, category_id=cat.id, allergens=[], is_available=True)
    d_shrimp = Dish(restaurant_id=rest.id, name="Miến xào tôm", price=60000.0, category_id=cat.id, allergens=[], is_available=True)
    d_chicken = Dish(restaurant_id=rest.id, name="Cơm ức gà healthy", price=50000.0, category_id=cat.id, allergens=[], is_available=True)
    db_session.add_all([d_mustard, d_mustard_name_only, d_octopus, d_octopus_name_only, d_salmon, d_shrimp, d_chicken])
    db_session.flush()

    db_session.add_all([
        DishIngredient(dish_id=d_mustard.id, ingredient_id=ing_mustard.id, is_main=True),
        DishIngredient(dish_id=d_octopus.id, ingredient_id=ing_octopus.id, is_main=True),
        DishIngredient(dish_id=d_salmon.id, ingredient_id=ing_salmon.id, is_main=True),
        DishIngredient(dish_id=d_shrimp.id, ingredient_id=ing_shrimp.id, is_main=True),
        DishIngredient(dish_id=d_chicken.id, ingredient_id=ing_chicken.id, is_main=True),
    ])
    db_session.flush()

    # 1. User dị ứng nhãn mới "Mù tạt" -> không rơi vào unverified_allergies và chặn d_mustard
    u_mustard = User(email="mustard@ptc1.vn", hashed_password="h", full_name="Mustard", allergies=["Mù tạt"])
    db_session.add(u_mustard)
    db_session.flush()

    rec_m = RecommendationService.get_contextual_recommendations(
        db=db_session, lat=21.0062, lon=105.9341, user_id=u_mustard.id, temp=25.0
    )
    assert "Mù tạt" not in rec_m.context.unverified_allergies
    items_m = ([rec_m.hero_restaurant] if rec_m.hero_restaurant else []) + rec_m.recommended_restaurants
    dish_ids_m = {
        ev["dish"]["id"]
        for r in RecommendationService._compute_contextual_bundle(db_session, 21.0062, 105.9341, user_id=u_mustard.id, temp=25.0)["scored_restaurants"]
        if r["restaurant"]["id"] == rest.id
        for ev in r["scored_dishes"]
    }
    assert d_mustard.id not in dish_ids_m
    assert d_mustard_name_only.id not in dish_ids_m
    assert d_chicken.id in dish_ids_m
    assert len(items_m) >= 1

    # 2. User dị ứng "Hải sản" -> chặn cả Bạch tuộc ("Xiên nướng giòn" & món chỉ ghi tên "Bạch tuộc baby" không gắn dish_ingredients) lẫn Cá hồi & Tôm
    u_seafood = User(email="seafood_ing@ptc1.vn", hashed_password="h", full_name="Seafood", allergies=["Hải sản"])
    db_session.add(u_seafood)
    db_session.flush()
    bundle_s = RecommendationService._compute_contextual_bundle(
        db_session, 21.0062, 105.9341, user_id=u_seafood.id, temp=25.0
    )
    dish_ids_s = {
        ev["dish"]["id"]
        for r in bundle_s["scored_restaurants"]
        if r["restaurant"]["id"] == rest.id
        for ev in r["scored_dishes"]
    }
    assert d_octopus.id not in dish_ids_s
    assert d_octopus_name_only.id not in dish_ids_s
    assert d_salmon.id not in dish_ids_s
    assert d_shrimp.id not in dish_ids_s
    assert d_chicken.id in dish_ids_s

    # 3. User chỉ dị ứng "Tôm" -> chặn d_shrimp nhưng KHÔNG chặn nhầm d_salmon dù cùng allergen_group="Hải sản"
    u_shrimp = User(email="shrimp_only@ptc1.vn", hashed_password="h", full_name="ShrimpOnly", allergies=["Tôm"])
    db_session.add(u_shrimp)
    db_session.flush()
    bundle_sh = RecommendationService._compute_contextual_bundle(
        db_session, 21.0062, 105.9341, user_id=u_shrimp.id, temp=25.0
    )
    dish_ids_sh = {
        ev["dish"]["id"]
        for r in bundle_sh["scored_restaurants"]
        if r["restaurant"]["id"] == rest.id
        for ev in r["scored_dishes"]
    }
    assert d_shrimp.id not in dish_ids_sh
    assert d_salmon.id in dish_ids_sh
    assert d_chicken.id in dish_ids_sh


def test_dynamic_allergen_and_tag_dictionaries_via_admin_config(client, db_session: Session):
    """Kiểm tra Admin thêm từ điển dị ứng (kèm alias, exclude_keywords) & tag_keyword_rules động qua API."""
    AlgorithmConfigService.invalidate_cache()
    base_cfg = client.get("/api/v1/admin/algorithm-config").json()
    assert len(base_cfg["allergen_rules"]) >= 10
    assert "nước" in base_cfg["tag_keyword_rules"]

    rest = Restaurant(
        name="Quán Test Dynamic Dict",
        address="Trâu Quỳ, Gia Lâm, Hà Nội",
        latitude=21.0062,
        longitude=105.9341,
        is_active=True,
        is_sponsor=True,
    )
    db_session.add(rest)
    db_session.flush()
    cat = db_session.query(Category).first()
    assert cat is not None

    d_celery = Dish(restaurant_id=rest.id, name="Salad cần tây giòn", price=45000.0, category_id=cat.id, allergens=[], is_available=True)
    d_water_celery = Dish(restaurant_id=rest.id, name="Rau cần nước xào tỏi", price=45000.0, category_id=cat.id, allergens=[], is_available=True)
    d_crispy = Dish(restaurant_id=rest.id, name="Gà chiên giòn mắm tỏi", price=65000.0, category_id=cat.id, allergens=[], is_available=True)
    db_session.add_all([d_celery, d_water_celery, d_crispy])
    db_session.flush()

    u_celery = User(email="celery_alias@ptc1.vn", hashed_password="h", full_name="Celery", allergies=["Cần tàu"])
    db_session.add(u_celery)
    db_session.flush()

    custom_allergens = list(base_cfg["allergen_rules"]) + [
        {
            "name": "Cần tây",
            "aliases": ["Cần tàu"],
            "children": [],
            "name_keywords": ["cần tây", "cần"],
            "exclude_keywords": ["cần nước"],
        }
    ]
    custom_tags = {**base_cfg["tag_keyword_rules"], "giòn rụm": ["chiên giòn", "rán"]}

    try:
        res_put = client.put(
            "/api/v1/admin/algorithm-config",
            json={
                "weights_personalized": base_cfg["weights_personalized"],
                "weights_cold_start": base_cfg["weights_cold_start"],
                "weather_blend_category_pct": base_cfg["weather_blend_category_pct"],
                "budget_ceilings": base_cfg["budget_ceilings"],
                "bonuses": base_cfg["bonuses"],
                "allergen_rules": custom_allergens,
                "tag_keyword_rules": custom_tags,
            },
        )
        assert res_put.status_code == 200

        # 1. /api/v1/ingredients/allergens tự động cập nhật có "Cần tây" và "Cần tàu"
        res_opts = client.get("/api/v1/ingredients/allergens")
        assert res_opts.status_code == 200
        assert "Cần tây" in res_opts.json()
        assert "Cần tàu" in res_opts.json()

        # 2. User dị ứng alias "Cần tàu" -> "Cần tây" không bị coi là unverified; chặn d_celery nhưng KHÔNG chặn d_water_celery nhờ exclude_keywords
        bundle = RecommendationService._compute_contextual_bundle(
            db_session, 21.0062, 105.9341, user_id=u_celery.id, temp=25.0
        )
        assert "Cần tàu" not in bundle["contextual_response"].context.unverified_allergies
        dish_ids = {
            ev["dish"]["id"]
            for r in bundle["scored_restaurants"]
            if r["restaurant"]["id"] == rest.id
            for ev in r["scored_dishes"]
        }
        assert d_celery.id not in dish_ids
        assert d_water_celery.id in dish_ids

        # 3. Từ điển tag_keyword_rules mới nhận diện tag "giòn rụm"
        active_cfg = AlgorithmConfigService.get_active_config(db_session)
        assert "giòn rụm" in RecommendationService.match_dish_context_tags(
            {"name": d_crispy.name, "tags": [], "dietary_tags": [], "price": d_crispy.price},
            ["giòn rụm"],
            tag_keyword_rules=active_cfg.tag_keyword_rules,
        )
    finally:
        AlgorithmConfigService.invalidate_cache()


def test_admin_dynamic_tag_management_crud_merge_and_delete(client, db_session):
    """Kiểm tra CRUD / gộp / xóa Tag động trên /api/v1/admin/tags và đồng bộ vào /dishes/tags, dishes, context_rules."""
    from server.app.models.category import Category
    from server.app.models.context_rule import ContextRule
    from server.app.models.dish import Dish
    from server.app.models.restaurant import Restaurant
    from server.app.services.algorithm_config_service import AlgorithmConfigService

    cat = Category(name="Danh mục Test Tag", is_active=True)
    rest = Restaurant(
        name="Quán Test Tag",
        address="Gia Lâm",
        latitude=21.0062,
        longitude=105.9341,
        is_active=True,
    )
    db_session.add_all([cat, rest])
    db_session.flush()

    dish = Dish(
        restaurant_id=rest.id,
        category_id=cat.id,
        name="Món test tag động",
        price=45000.0,
        tags=["tag cũ test", "tag đích test"],
        is_available=True,
    )
    rule = ContextRule(
        rule_code="TEST_TAG_RULE_01",
        rule_name="Luật test tag động",
        weather_condition="ANY",
        min_temp=0.0,
        max_temp=45.0,
        suggested_tags=["tag cũ test", "tag đích test"],
        is_active=True,
    )
    db_session.add_all([dish, rule])
    db_session.flush()

    try:
        # 1. Tạo tag mới qua Admin API -> tự xuất hiện trong /dishes/tags và /admin/tags
        res_create = client.post(
            "/api/v1/admin/tags",
            json={"name": "Đặc Sản Phố Cổ", "keywords": ["chả cá", "phở bò"]},
        )
        assert res_create.status_code == 201
        created = res_create.json()
        assert created["name"] == "đặc sản phố cổ"
        assert created["keywords"] == ["chả cá", "phở bò"]

        # Tạo trùng phải báo 400
        res_dup = client.post("/api/v1/admin/tags", json={"name": "Đặc sản phố cổ", "keywords": []})
        assert res_dup.status_code == 400

        res_dish_tags = client.get("/api/v1/dishes/tags")
        assert res_dish_tags.status_code == 200
        assert "đặc sản phố cổ" in res_dish_tags.json()["context_tags"]

        res_list = client.get("/api/v1/admin/tags")
        assert res_list.status_code == 200
        by_name = {item["name"].lower(): item for item in res_list.json()}
        assert "tag cũ test" in by_name
        assert by_name["tag cũ test"]["dish_count"] >= 1
        assert by_name["tag cũ test"]["rule_count"] >= 1

        # 2. Gộp "tag cũ test" vào "tag đích test" + cập nhật từ khóa
        res_merge = client.put(
            "/api/v1/admin/tags",
            json={
                "old_name": "tag cũ test",
                "new_name": "tag đích test",
                "keywords": ["từ khóa mới"],
            },
        )
        assert res_merge.status_code == 200
        merge_data = res_merge.json()
        assert merge_data["affected_dishes"] >= 1
        assert merge_data["affected_rules"] >= 1

        db_session.refresh(dish)
        db_session.refresh(rule)
        assert [t.lower() for t in (dish.tags or [])] == ["tag đích test"]
        assert [t.lower() for t in (rule.suggested_tags or [])] == ["tag đích test"]

        # 3. Xóa tag -> gỡ khỏi món, luật CARS và cấu hình
        res_del = client.delete("/api/v1/admin/tags", params={"name": "tag đích test"})
        assert res_del.status_code == 200
        assert res_del.json()["affected_dishes"] >= 1
        assert res_del.json()["affected_rules"] >= 1

        db_session.refresh(dish)
        db_session.refresh(rule)
        assert "tag đích test" not in [t.lower() for t in (dish.tags or [])]
        assert "tag đích test" not in [t.lower() for t in (rule.suggested_tags or [])]

        res_del_created = client.delete("/api/v1/admin/tags", params={"name": "đặc sản phố cổ"})
        assert res_del_created.status_code == 200
    finally:
        AlgorithmConfigService.invalidate_cache()


