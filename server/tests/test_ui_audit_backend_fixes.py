"""Tests verifying ADM-005, ADM-008, MOB-001 resilience, and MOB-003 backend fixes."""

from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.app.models.dish import Dish
from server.app.models.ingredient import Ingredient
from server.app.models.ingredient_group import IngredientGroup
from server.app.models.restaurant import Restaurant
from server.app.services.ingredient_service import IngredientService
from server.app.services.recommendation_service import RecommendationService
from server.app.services.restaurant_menu_align_service import RestaurantMenuAlignService


# ---------------------------------------------------------------------------
# 1. ADM-005: Explicit null vs omitted fields in PUT /ingredients & /groups
# ---------------------------------------------------------------------------


def test_adm005_ingredient_update_explicit_null_clears_and_omitted_preserves(
    client: TestClient, db_session: Session
) -> None:
    """Happy + Edge + S1/S2: explicit null clears nullable fields; omitted fields remain unchanged."""
    grp_res = client.post(
        "/api/v1/ingredient-groups",
        json={"name": "Nhóm ADM005 Test", "description": "Mô tả nhóm ban đầu"},
    )
    assert grp_res.status_code == 201, grp_res.text
    group_id = grp_res.json()["id"]

    create_res = client.post(
        "/api/v1/ingredients",
        json={
            "name": "Nguyên Liệu ADM005 Test",
            "description": "Mô tả nguyên liệu ban đầu",
            "group_id": group_id,
            "allergen_group": "Hải sản",
            "weather_season_id": 2,
            "is_active": True,
        },
    )
    assert create_res.status_code == 201, create_res.text
    ing_id = create_res.json()["id"]

    # Omitted fields: updating only `name` must NOT clear nullable fields
    omit_res = client.put(
        f"/api/v1/ingredients/{ing_id}",
        json={"name": "Nguyên Liệu ADM005 Đổi Tên"},
    )
    assert omit_res.status_code == 200, omit_res.text
    omitted_body = omit_res.json()
    assert omitted_body["name"] == "Nguyên Liệu ADM005 Đổi Tên"
    assert omitted_body["description"] == "Mô tả nguyên liệu ban đầu"
    assert omitted_body["group_id"] == group_id
    assert omitted_body["allergen_group"] == "Hải sản"
    assert omitted_body["weather_season_id"] == 2

    # Explicit null: clears description, group_id, allergen_group, weather_season_id to None
    clear_res = client.put(
        f"/api/v1/ingredients/{ing_id}",
        json={
            "description": None,
            "group_id": None,
            "allergen_group": None,
            "weather_season_id": None,
        },
    )
    assert clear_res.status_code == 200, clear_res.text
    cleared = clear_res.json()
    assert cleared["description"] is None
    assert cleared["group_id"] is None
    assert cleared["group_name"] is None
    assert cleared["allergen_group"] is None
    assert cleared["weather_season_id"] is None

    db_ing = db_session.get(Ingredient, ing_id)
    assert db_ing is not None
    assert db_ing.description is None
    assert db_ing.group_id is None
    assert db_ing.allergen_group is None
    assert db_ing.weather_season_id is None

    # Whitespace-only description/allergen_group & group_id=0 also normalize to None
    repopulate = client.put(
        f"/api/v1/ingredients/{ing_id}",
        json={
            "description": "Tạm có mô tả",
            "group_id": group_id,
            "allergen_group": "Sữa",
        },
    )
    assert repopulate.status_code == 200
    ws_clear = client.put(
        f"/api/v1/ingredients/{ing_id}",
        json={"description": "   ", "group_id": 0, "allergen_group": "   "},
    )
    assert ws_clear.status_code == 200
    assert ws_clear.json()["description"] is None
    assert ws_clear.json()["group_id"] is None
    assert ws_clear.json()["allergen_group"] is None

    # S1/S2 error cases: invalid name / season / non-existent group_id must fail without side effects
    assert client.put(f"/api/v1/ingredients/{ing_id}", json={"name": "   "}).status_code == 422
    assert client.put(f"/api/v1/ingredients/{ing_id}", json={"weather_season_id": 0}).status_code == 422
    assert client.put(f"/api/v1/ingredients/{ing_id}", json={"weather_season_id": 6}).status_code == 422
    assert client.put(f"/api/v1/ingredients/{ing_id}", json={"group_id": 999999}).status_code == 404
    assert client.put("/api/v1/ingredients/999999", json={"description": None}).status_code == 404

    db_session.refresh(db_ing)
    assert db_ing.name == "Nguyên Liệu ADM005 Đổi Tên"
    assert db_ing.group_id is None


def test_adm005_ingredient_group_update_explicit_null_and_omitted(
    client: TestClient, db_session: Session
) -> None:
    """Happy + Edge + S1/S2: IngredientGroup.description clears on null and preserves when omitted."""
    grp_res = client.post(
        "/api/v1/ingredient-groups",
        json={"name": "Nhóm Mô Tả Test", "description": "Mô tả gốc"},
    )
    assert grp_res.status_code == 201
    group_id = grp_res.json()["id"]

    # Omitted description preserves existing value
    omit_res = client.put(f"/api/v1/ingredient-groups/{group_id}", json={"display_order": 7})
    assert omit_res.status_code == 200
    assert omit_res.json()["description"] == "Mô tả gốc"
    assert omit_res.json()["display_order"] == 7

    # Explicit null clears description
    clear_res = client.put(f"/api/v1/ingredient-groups/{group_id}", json={"description": None})
    assert clear_res.status_code == 200
    assert clear_res.json()["description"] is None
    db_grp = db_session.get(IngredientGroup, group_id)
    assert db_grp is not None
    assert db_grp.description is None

    # Whitespace description clears to None
    client.put(f"/api/v1/ingredient-groups/{group_id}", json={"description": "Có lại"})
    ws_res = client.put(f"/api/v1/ingredient-groups/{group_id}", json={"description": "   "})
    assert ws_res.status_code == 200
    assert ws_res.json()["description"] is None

    # S1/S2 error cases
    assert client.put(f"/api/v1/ingredient-groups/{group_id}", json={"name": "   "}).status_code == 422
    assert client.put(f"/api/v1/ingredient-groups/{group_id}", json={"display_order": -1}).status_code == 422
    assert client.put("/api/v1/ingredient-groups/999999", json={"description": None}).status_code == 404


# ---------------------------------------------------------------------------
# 2. ADM-008: Canonical allergen options without alias duplicates
# ---------------------------------------------------------------------------


def test_adm008_allergen_options_omit_aliases_and_map_db_aliases(
    client: TestClient, db_session: Session
) -> None:
    """Happy + Edge: canonical_only=true excludes rule.aliases & maps DB aliases; canonical_only=false preserves full contract."""
    # Seed ingredients holding alias labels + one genuinely new custom label
    db_session.add_all([
        Ingredient(name="Nguyên liệu alias mì chính", allergen_group="Bột ngọt (mì chính)", is_active=True),
        Ingredient(name="Nguyên liệu alias sữa", allergen_group="Sữa bò", is_active=True),
        Ingredient(name="Nguyên liệu alias vừng", allergen_group="Mè (vừng)", is_active=True),
        Ingredient(name="Nguyên liệu dị ứng mới", allergen_group="Kiwi", is_active=True),
    ])
    db_session.flush()

    # 1. canonical_only=true (used by Web Admin & Mobile): strictly canonical, no aliases/children
    for endpoint in ("/api/v1/ingredients/allergens", "/api/v1/allergens"):
        canon_res = client.get(endpoint, params={"canonical_only": True})
        assert canon_res.status_code == 200
        canon = canon_res.json()
        for expected in ("Hải sản", "Sữa", "Vừng", "Mì chính", "Kiwi"):
            assert expected in canon
        for hidden in (
            "Bột ngọt (mì chính)",
            "Bột ngọt",
            "Sữa bò",
            "Sữa tươi",
            "Mè (vừng)",
            "Mè / Vừng",
            "Đồ biển",
            "Tôm sú",
            "Bột mì",
            "Lạc",
            "Đậu phụ",
            "Tôm",
            "Phô mai",
            "Bơ (sữa)",
            "Động vật có vỏ",
        ):
            assert hidden not in canon, f"'{hidden}' không được xuất hiện khi canonical_only=true"
        assert len({o.lower() for o in canon}) == len(canon)

    # 2. canonical_only=false (default): preserves existing contract (canonicals + children + aliases)
    full_res = client.get("/api/v1/ingredients/allergens")
    assert full_res.status_code == 200
    full_options = full_res.json()
    for expected in ("Hải sản", "Sữa", "Vừng", "Mì chính", "Tôm", "Phô mai", "Bơ (sữa)", "Kiwi"):
        assert expected in full_options
    assert len({o.lower() for o in full_options}) == len(full_options)


# ---------------------------------------------------------------------------
# 3. MOB-001: Lucky pick & weather/config helper resilience
# ---------------------------------------------------------------------------


def test_mob001_lucky_pick_resilience_on_edge_inputs_and_db_fallbacks(
    client: TestClient, db_session: Session
) -> None:
    """Happy + Edge + S1/S2: lucky-pick never raises 500 on valid/edge coords, weather, or user_id."""
    # Edge coordinates (empty pool returns 200 with restaurant=None + quote)
    for lat, lon in [(0.0, 0.0), (90.0, 180.0), (-90.0, -180.0)]:
        r = client.get(f"/api/v1/recommendations/lucky-pick?lat={lat}&lon={lon}")
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["restaurant"] is None
        assert isinstance(body["quote"], str) and len(body["quote"]) > 0

    # Edge weather params + unknown weather_code + overflow/non-positive user_id
    for query in [
        "lat=21.0062&lon=105.9325&temp=-10.0&humidity=0.0&precipitation=500.0&condition=",
        "lat=21.0062&lon=105.9325&weather_code=UNKNOWN_CODE_XYZ",
        "lat=21.0062&lon=105.9325&weather_code=HOT",
        "lat=21.0062&lon=105.9325&user_id=0",
        "lat=21.0062&lon=105.9325&user_id=-5",
        "lat=21.0062&lon=105.9325&user_id=9999999999",
    ]:
        r = client.get(f"/api/v1/recommendations/lucky-pick?{query}")
        assert r.status_code == 200, f"{query} -> {r.status_code}: {r.text}"
        assert "context" in r.json()

    # Normal call must resolve non-null season_name (regression guard against savepoint/commit conflict)
    normal_rec = client.get("/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9325")
    assert normal_rec.status_code == 200
    assert normal_rec.json()["context"]["season_name"] in ("Xuân", "Hạ", "Thu", "Đông")

    # Service-level resilience: NaN/Inf weather inputs, RF failure, and out-of-range weather_label
    with patch("server.app.services.recommendation_service.predict_weather_label", side_effect=RuntimeError("rf error")):
        res = RecommendationService.get_lucky_pick(
            db=db_session,
            lat=21.0062,
            lon=105.9325,
            temp=float("nan"),
            humidity=float("inf"),
            precipitation=-5.0,
            user_id=9999999999,
        )
        assert 0 <= (res.context.weather_label or 0) <= 14

        rec = RecommendationService.get_contextual_recommendations(
            db=db_session,
            lat=21.0062,
            lon=105.9325,
            weather_label=999,
            user_id=9999999999,
        )
        assert 0 <= (rec.context.weather_label or 0) <= 14

    # DB helper error resilience: SeasonService raising RuntimeError must not poison transaction or 500
    with patch("server.app.services.recommendation_service.SeasonService.get_season_by_date", side_effect=RuntimeError("season db err")):
        res_season_err = RecommendationService.get_lucky_pick(
            db=db_session,
            lat=21.0062,
            lon=105.9325,
        )
        assert res_season_err.context.season_name is None

    # S1/S2 invalid HTTP params -> 422
    assert client.get("/api/v1/recommendations/lucky-pick?lat=91.0&lon=105.9325").status_code == 422
    assert client.get("/api/v1/recommendations/lucky-pick?lat=21.0062&lon=181.0").status_code == 422
    assert client.get("/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9325&temp=60").status_code == 422
    assert client.get("/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9325&humidity=101").status_code == 422
    assert client.get("/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9325&exclude_restaurant_id=0").status_code == 422


# ---------------------------------------------------------------------------
# 4. MOB-003: align_menus_for_all_restaurants updates description & DEC-025 image
# ---------------------------------------------------------------------------


def test_mob003_align_menus_updates_description_and_enforces_dec025_images(
    db_session: Session,
) -> None:
    """Happy + Edge: align_menus_for_all_restaurants replaces stale descriptions & prevents duplicate images."""
    r_oc = Restaurant(
        name="Ốc Béo Test MOB003",
        address="10 Trâu Quỳ, Gia Lâm",
        latitude=21.006,
        longitude=105.933,
    )
    r_pho1 = Restaurant(
        name="Phở Bò Test A MOB003",
        address="11 Trâu Quỳ, Gia Lâm",
        latitude=21.006,
        longitude=105.934,
    )
    r_pho2 = Restaurant(
        name="Phở Bò Test B MOB003",
        address="12 Trâu Quỳ, Gia Lâm",
        latitude=21.006,
        longitude=105.935,
    )
    db_session.add_all([r_oc, r_pho1, r_pho2])
    db_session.flush()

    # Dish on r_oc has wrong old name + stale description + old image_url
    stale_dish = Dish(
        restaurant_id=r_oc.id,
        name="Bún cá rô đồng chiên giòn",
        price=40000,
        description="Bún cá rô đồng chiên giòn nước dùng chua thanh đặc sản chuẩn vị.",
        image_url="https://example.com/old-bun-ca-mob003.jpg",
        allergens=["Cá"],
    )
    # Two restaurants with identical matching dish name AND duplicate image_url (DEC-025 test)
    dup_url = "https://example.com/dup-pho-mob003.jpg"
    pho_dish_1 = Dish(
        restaurant_id=r_pho1.id,
        name="Phở bò tái lăn đặc biệt",
        price=55000,
        description="Phở bò tái lăn đặc biệt chuẩn vị.",
        image_url=dup_url,
    )
    pho_dish_2 = Dish(
        restaurant_id=r_pho2.id,
        name="Phở bò tái lăn đặc biệt",
        price=55000,
        description="",  # empty description should also be populated
        image_url=dup_url,
    )
    db_session.add_all([stale_dish, pho_dish_1, pho_dish_2])
    db_session.flush()

    summary = RestaurantMenuAlignService.align_menus_for_all_restaurants(db_session)
    assert summary["total_restaurants"] >= 3
    assert summary["total_dishes"] >= 9

    db_session.refresh(stale_dish)
    assert stale_dish.name != "Bún cá rô đồng chiên giòn"
    assert stale_dish.description is not None
    assert stale_dish.name.lower() in stale_dish.description.lower()
    assert "bún cá rô đồng" not in stale_dish.description.lower()
    # Renamed dish must not keep old dish's image_url
    assert stale_dish.image_url is None

    # Newly created dishes on r_oc must also have matching descriptions
    oc_dishes = db_session.scalars(select(Dish).where(Dish.restaurant_id == r_oc.id).order_by(Dish.id)).all()
    assert len(oc_dishes) >= 3
    for d in oc_dishes:
        assert d.description is not None and d.name.lower() in d.description.lower()

    # DEC-025 zero-duplicate check on the duplicated pho image
    db_session.refresh(pho_dish_1)
    db_session.refresh(pho_dish_2)
    kept_imgs = [d.image_url for d in (pho_dish_1, pho_dish_2) if d.image_url is not None]
    assert kept_imgs == [dup_url]
    assert pho_dish_2.description is not None and "phở bò tái lăn đặc biệt" in pho_dish_2.description.lower()

    # Global zero-duplicate invariant across dishes table
    dups = (
        db_session.query(Dish.image_url, func.count(Dish.id))
        .filter(Dish.image_url.is_not(None), Dish.image_url != "")
        .group_by(Dish.image_url)
        .having(func.count(Dish.id) > 1)
        .all()
    )
    assert len(dups) == 0


def test_mob003_cas_description_repair_idempotency_and_edge_cases(
    db_session: Session,
) -> None:
    """Happy + Edge + Idempotency (S1/S2): CAS repair updates only stale template descriptions, preserves image_url & manual rows."""
    rest = Restaurant(
        name="Quán CAS Test MOB003",
        address="15 Trâu Quỳ, Gia Lâm",
        latitude=21.006,
        longitude=105.933,
    )
    db_session.add(rest)
    db_session.flush()

    stale_1 = Dish(
        restaurant_id=rest.id,
        name="Ốc móng tay xào rau muống tỏi giòn",
        price=60000,
        description="Bún cá rô đồng chiên giòn đặc sản chuẩn vị tại Quán CAS Test MOB003, chế biến tươi ngon từ nguyên liệu sạch mỗi ngày.",
        image_url="https://example.com/cas-keep-img-1.jpg",
    )
    stale_2 = Dish(
        restaurant_id=rest.id,
        name="Bánh tráng cuộn sốt bơ béo ngậy",
        price=35000,
        description="Dimsum há cảo tôm thịt hấp lồng tre thơm ngon đậm đà tại Quán CAS Test MOB003, nguồn nguyên liệu chất lượng cao.",
        image_url="https://example.com/cas-keep-img-2.jpg",
    )
    manual_mismatch = Dish(
        restaurant_id=rest.id,
        name="Món Đặc Biệt Tự Viết",
        price=75000,
        description="Mô tả thủ công không dùng mẫu tự động.",
        image_url="https://example.com/cas-keep-img-3.jpg",
    )
    already_good = Dish(
        restaurant_id=rest.id,
        name="Phở bò tái lăn đặc biệt",
        price=55000,
        description="Phở bò tái lăn đặc biệt thơm ngon đậm đà tại Quán CAS Test MOB003, nguồn nguyên liệu chất lượng cao.",
        image_url="https://example.com/cas-keep-img-4.jpg",
    )
    db_session.add_all([stale_1, stale_2, manual_mismatch, already_good])
    db_session.flush()

    # 1. Dry-run finds exactly the 2 stale template dishes without mutating DB
    dry = RestaurantMenuAlignService.repair_mismatched_dish_descriptions(db_session, dry_run=True)
    assert dry["mismatched_template_found"] >= 2
    assert dry["updated"] == 0
    assert stale_1.id in dry["sample_ids"] or len(dry["sample_ids"]) > 0
    db_session.refresh(stale_1)
    assert "Bún cá rô đồng" in (stale_1.description or "")

    # 2. Apply updates ONLY mismatched template descriptions and preserves image_url & manual/already_good rows
    applied = RestaurantMenuAlignService.repair_mismatched_dish_descriptions(db_session, dry_run=False)
    assert applied["updated"] == applied["mismatched_template_found"]
    assert applied["updated"] >= 2
    assert applied["skipped_cas_conflict"] == 0

    db_session.refresh(stale_1)
    db_session.refresh(stale_2)
    db_session.refresh(manual_mismatch)
    db_session.refresh(already_good)

    assert "ốc móng tay xào rau muống tỏi giòn" in (stale_1.description or "").lower()
    assert "bún cá rô đồng" not in (stale_1.description or "").lower()
    assert stale_1.image_url == "https://example.com/cas-keep-img-1.jpg"

    assert "bánh tráng cuộn sốt bơ béo ngậy" in (stale_2.description or "").lower()
    assert "dimsum" not in (stale_2.description or "").lower()
    assert stale_2.image_url == "https://example.com/cas-keep-img-2.jpg"

    assert manual_mismatch.description == "Mô tả thủ công không dùng mẫu tự động."
    assert already_good.description == "Phở bò tái lăn đặc biệt thơm ngon đậm đà tại Quán CAS Test MOB003, nguồn nguyên liệu chất lượng cao."

    # 3. Idempotency: running a second time finds 0 mismatched templates and updates 0 rows
    second = RestaurantMenuAlignService.repair_mismatched_dish_descriptions(db_session, dry_run=False)
    assert second["mismatched_template_found"] == 0
    assert second["updated"] == 0

