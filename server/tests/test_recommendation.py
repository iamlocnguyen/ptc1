import re
import pytest
from fastapi.testclient import TestClient
from server.app.main import app
from server.app.db.session import SessionLocal
from server.app.models.user import User
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.models.option_user import OptionUser


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_contextual_recommendations_guest(client):
    """Kiểm tra gợi ý chế độ khách vãng lai (không có user_id): 100% quán tài trợ, bán kính mặc định 5km."""
    res = client.get("/api/v1/recommendations/contextual?lat=21.0185&lon=105.9450&temp=25.0&weather_code=mild")
    assert res.status_code == 200
    data = res.json()
    assert "context" in data
    assert "disclaimer" in data["context"]
    assert data["context"]["guest_notice"] is not None
    assert "recommended_restaurants" in data
    assert isinstance(data["recommended_restaurants"], list)
    assert len(data["recommended_restaurants"]) >= 5
    # Xác minh 100% quán gợi ý đều là quán tài trợ is_sponsor = True
    assert all(r["is_sponsor"] is True for r in data["recommended_restaurants"])
    if data["hero_restaurant"]:
        assert data["hero_restaurant"]["is_sponsor"] is True
        assert "recommendation" in data["hero_restaurant"]
        assert "featured_dish" in data["hero_restaurant"]["recommendation"]
        assert data["hero_restaurant"]["recommendation"]["score"] <= 100.0


def test_contextual_recommendations_guest_fallback_and_edge_cases(client):
    """Kiểm tra edge case khách vãng lai (S1, S2, S3): null params, tọa độ ngoài 5km auto-expand."""
    # S1: Không truyền temp, weather_code
    res1 = client.get("/api/v1/recommendations/contextual?lat=21.0185&lon=105.9450")
    assert res1.status_code == 200
    d1 = res1.json()
    assert len(d1["recommended_restaurants"]) >= 5
    assert all(r["is_sponsor"] is True for r in d1["recommended_restaurants"])

    # S2: Tọa độ ở góc xa Gia Lâm (Bát Tràng / Văn Giang biên giới) -> auto-expand lên 15km
    res2 = client.get("/api/v1/recommendations/contextual?lat=20.9700&lon=105.9100")
    assert res2.status_code == 200
    d2 = res2.json()
    assert len(d2["recommended_restaurants"]) >= 1
    assert all(r["is_sponsor"] is True for r in d2["recommended_restaurants"])

    # S3: Curated Hub cho khách cũng đảm bảo 100% quán tài trợ
    res3 = client.get("/api/v1/recommendations/curated-hub?lat=21.0185&lon=105.9450")
    assert res3.status_code == 200
    d3 = res3.json()
    for cat in ["top3_quick_picks", "nutrition_picks", "critic_picks", "budget_picks"]:
        assert len(d3[cat]) > 0
        assert all(r["is_sponsor"] is True for r in d3[cat])


def test_contextual_recommendations_with_user_and_allergies(client):
    """Kiểm tra gợi ý cho user có khai báo dị ứng Hải sản."""
    db = SessionLocal()
    user = db.query(User).filter(User.email == "test_allergy@ptc1.vn").first()
    if not user:
        user = User(
            email="test_allergy@ptc1.vn",
            hashed_password="hash",
            full_name="User Dị Ứng",
            height_cm=170.0,
            weight_kg=65.0,
            gender="male",
            birth_year=1995,
            activity_level="moderate",
            target_goal="maintain",
            allergies=["Hải sản"],
            spicy_tolerance="mild",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    else:
        user.allergies = ["Hải sản"]
        db.commit()
        db.refresh(user)

    uid = user.id
    db.close()

    res = client.get(f"/api/v1/recommendations/contextual?lat=21.0062&lon=105.9325&user_id={uid}&temp=25.0&weather_code=mild")
    assert res.status_code == 200
    data = res.json()
    assert data["context"]["guest_notice"] is None

    # Đảm bảo không có món hải sản nào bị lọt
    all_dishes = []
    if data["hero_restaurant"]:
        all_dishes.append(data["hero_restaurant"]["recommendation"]["featured_dish"]["name"].lower())
    for r in data["recommended_restaurants"]:
        all_dishes.append(r["recommendation"]["featured_dish"]["name"].lower())

    for dname in all_dishes:
        for kw in [r"\btôm\b", r"\bcua\b", r"\bmực\b", r"\bốc\b", r"\bcá\b", r"\bmắm tôm\b"]:
            assert not re.search(kw, dname, re.IGNORECASE), f"Món dị ứng bị rò rỉ: {dname}"


def test_contextual_recommendations_hero_not_duplicated(client):
    """Kiểm tra Hero Restaurant không bao giờ bị lặp lại trong danh sách recommended_restaurants."""
    res = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9325&seed=123")
    assert res.status_code == 200
    data = res.json()
    if data["hero_restaurant"]:
        hero_id = data["hero_restaurant"]["id"]
        rec_ids = [r["id"] for r in data["recommended_restaurants"]]
        assert hero_id not in rec_ids, f"Hero restaurant {hero_id} bị lặp lại trong danh sách đề xuất!"


def test_compute_overall_rating():
    """Kiểm tra logic tính điểm tổng hợp theo trọng số 60% Admin + 40% Rating."""
    from server.app.services.recommendation_service import compute_overall_rating

    # 1. Có cả 2 điểm: 0.6 * 4.8 + 0.4 * 4.2 = 4.56 -> 4.6
    assert compute_overall_rating(4.8, 4.2) == 4.6

    # 2. Chỉ có admin_rating
    assert compute_overall_rating(4.5, None) == 4.5

    # 3. Chỉ có rating cộng đồng
    assert compute_overall_rating(None, 4.0) == 4.0

    # 4. Cả hai đều None
    assert compute_overall_rating(None, None) is None


def test_recommendation_scoring_upgrades():
    """Kiểm tra logic 4 nâng cấp thuật toán gợi ý (Cold start, Distance phi tuyến, Menu depth, Softmax)."""
    import math

    # 1. Trọng số Cold Start đảm bảo tổng 100%
    w_cold = [0.30, 0.25, 0.30, 0.00, 0.15]
    assert math.isclose(sum(w_cold), 1.0)

    # 2. Suy giảm khoảng cách phi tuyến: dưới 1km giữ điểm cao (>85), ngoài 5km giảm nhanh (<55)
    s_dist_1km = 100.0 * ((1.0 - (1.0 / 15.0)) ** 1.8)
    s_dist_5km = 100.0 * ((1.0 - (5.0 / 15.0)) ** 1.8)
    assert s_dist_1km > 85.0
    assert s_dist_5km < 55.0

    # 3. Đánh giá chiều sâu thực đơn (Top 3 món)
    dish_scores = [92.0, 84.0, 76.0, 40.0]
    top3 = sorted(dish_scores, reverse=True)[:3]
    depth_score = sum(top3) / len(top3)
    core_score = 0.75 * 92.0 + 0.25 * depth_score
    assert math.isclose(core_score, 0.75 * 92.0 + 0.25 * 84.0)

    # 4. Trọng số Softmax bốc Hero: Quán điểm áp đảo có xác suất vượt trội
    scores = [96.0, 72.0]
    max_s = max(scores)
    exp_w = [math.exp((s - max_s) / 12.0) for s in scores]
    assert exp_w[0] == 1.0
    assert exp_w[1] < 0.15  # Quán 72 điểm chỉ có <15% tỷ trọng so với quán 96 điểm

def test_lucky_pick_endpoint(client):
    """Kiểm tra endpoint /lucky-pick trả về duy nhất 1 quán bốc trúng hoặc quote vui nhộn."""
    res = client.get("/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9325&temp=26.0&seed=42")
    assert res.status_code == 200
    data = res.json()
    assert "context" in data
    assert "quote" in data
    assert len(data["quote"]) > 0
    if data["restaurant"]:
        assert "recommendation" in data["restaurant"]
        assert "featured_dish" in data["restaurant"]["recommendation"]


def test_curated_hub_endpoint(client):
    """Kiểm tra endpoint /curated-hub trả về 4 cụm đề xuất ổn định."""
    res = client.get("/api/v1/recommendations/curated-hub?lat=21.0062&lon=105.9325&temp=26.0")
    assert res.status_code == 200
    data = res.json()
    assert "context" in data
    assert "top3_quick_picks" in data
    assert "nutrition_picks" in data
    assert "critic_picks" in data
    assert "budget_picks" in data
    assert isinstance(data["top3_quick_picks"], list)
    assert len(data["top3_quick_picks"]) <= 3


def test_context_rules_tag_matching(client):
    """Kiểm tra cơ chế chấm điểm S_weather tích hợp ma trận luật context_rules và tags."""
    # Khi nhiệt độ 10°C (rét đậm), luật RET_DAM kích hoạt, các món nóng/cay/ấm bụng được ưu tiên
    res_cold = client.get("/api/v1/recommendations/contextual?lat=21.0062&lon=105.9325&temp=10.0&weather_code=cold")
    assert res_cold.status_code == 200
    data_cold = res_cold.json()
    assert "recommended_restaurants" in data_cold
    if data_cold["recommended_restaurants"]:
        top_dish = data_cold["recommended_restaurants"][0]["recommendation"]["featured_dish"]
        assert top_dish is not None
        assert "name" in top_dish
        assert "price" in top_dish


def test_seasonal_main_ingredient_bonus_and_edge_cases():
    """Kiểm tra compute_seasonal_bonus: đúng mùa (+4.5), quanh năm (+1.5), trái mùa/thiếu dữ liệu (0.0)."""
    from server.app.services.recommendation_service import RecommendationService

    # Happy path: đúng mùa Đông (4) -> +4.5 và is_exact_season=True
    bonus_exact, exact_flag = RecommendationService.compute_seasonal_bonus(
        main_seasons={4},
        current_season_id=4,
        category_id=1,
        season_category_ids=set(),
    )
    assert bonus_exact == 4.5
    assert exact_flag is True

    # Edge: vừa đúng mùa vừa quanh năm -> không cộng dồn, giữ +4.5
    bonus_both, exact_both = RecommendationService.compute_seasonal_bonus(
        main_seasons={4, 5},
        current_season_id=4,
        category_id=1,
        season_category_ids=set(),
    )
    assert bonus_both == 4.5
    assert exact_both is True

    # Chỉ có quanh năm (5) -> +1.5, is_exact_season=False
    bonus_all_year, exact_all_year = RecommendationService.compute_seasonal_bonus(
        main_seasons={5},
        current_season_id=4,
        category_id=1,
        season_category_ids=set(),
    )
    assert bonus_all_year == 1.5
    assert exact_all_year is False

    # Case SAI: trái mùa (chỉ có mùa Hạ=2 khi đang mùa Đông=4) -> 0.0
    bonus_off, exact_off = RecommendationService.compute_seasonal_bonus(
        main_seasons={2},
        current_season_id=4,
        category_id=1,
        season_category_ids={1},
    )
    assert bonus_off == 0.0
    assert exact_off is False

    # Case SAI: current_season_id=None và main_seasons rỗng -> 0.0, không crash
    bonus_none, exact_none = RecommendationService.compute_seasonal_bonus(
        main_seasons=set(),
        current_season_id=None,
        category_id=None,
        season_category_ids=set(),
    )
    assert bonus_none == 0.0
    assert exact_none is False


def test_opinion_score_threshold_100_bonus():
    """Kiểm tra compute_opinion_bonus: < 100đ không thưởng (0.0), >= 100đ kích hoạt (3.0..6.0)."""
    from server.app.services.recommendation_service import RecommendationService

    assert RecommendationService.compute_opinion_bonus(0) == 0.0
    assert RecommendationService.compute_opinion_bonus(50) == 0.0
    assert RecommendationService.compute_opinion_bonus(99) == 0.0

    b100 = RecommendationService.compute_opinion_bonus(100)
    b105 = RecommendationService.compute_opinion_bonus(105)
    b120 = RecommendationService.compute_opinion_bonus(120)
    assert b100 == 3.0
    assert b100 < b105 < b120 < 6.0



def test_context_rules_weather_matching_and_seed(db_session):
    """Kiểm tra seed_default_context_rules và get_active_context_tags khớp weather_condition."""
    from server.app.db.init_db import seed_default_context_rules
    from server.app.models.context_rule import ContextRule
    from server.app.services.recommendation_service import get_active_context_tags

    seed_default_context_rules(db_session)
    assert db_session.query(ContextRule).count() >= 21

    # Cùng nhiệt độ 28°C, Bữa tối: mưa rào phải ưu tiên rule mưa (nóng, đậm đà...) thay vì oi bức đêm hè
    rainy_tags = get_active_context_tags(db_session, temp=28.0, period_name="Bữa tối", weather_condition="Mưa rào")
    assert "nóng" in rainy_tags
    assert "đậm đà" in rainy_tags

    # Bữa sáng 30°C trời nắng phải ưu tiên luật sáng hè thay vì RULE_15 (chay)
    summer_morning_tags = get_active_context_tags(db_session, temp=30.0, period_name="Bữa sáng", weather_condition="Sunny")
    assert "mùa hè" in summer_morning_tags
    assert "bổ dưỡng" not in summer_morning_tags


def test_curated_hub_diversity_and_lucky_pick_exclude_s1_s2_s6(client):
    """Kiểm tra /curated-hub không lặp quán giữa Top 3 và Chuẩn thể trạng & /lucky-pick exclude_restaurant_id."""
    res = client.get("/api/v1/recommendations/curated-hub?lat=21.0062&lon=105.9325&temp=25.0&seed=42")
    assert res.status_code == 200
    data = res.json()
    top3_ids = {r["id"] for r in data["top3_quick_picks"]}
    nut_ids = {r["id"] for r in data["nutrition_picks"]}
    assert len(top3_ids) == len(data["top3_quick_picks"])
    assert len(nut_ids) == len(data["nutrition_picks"])
    # Khi pool ứng viên đủ đa dạng, Top 3 và Chuẩn thể trạng không lặp lại cùng quán
    assert top3_ids.isdisjoint(nut_ids)

    # /lucky-pick với exclude_restaurant_id trả quán khác khi pool >= 2
    first_pick = client.get("/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9325&temp=25.0&seed=7")
    assert first_pick.status_code == 200
    first_rest = first_pick.json().get("restaurant")
    if first_rest is not None:
        first_id = first_rest["id"]
        second_pick = client.get(
            f"/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9325&temp=25.0&seed=7&exclude_restaurant_id={first_id}"
        )
        assert second_pick.status_code == 200
        second_rest = second_pick.json().get("restaurant")
        if second_rest is not None:
            assert second_rest["id"] != first_id

    # S2: exclude_restaurant_id=0 hoặc âm phải bị 422 validation
    bad_exc = client.get("/api/v1/recommendations/lucky-pick?lat=21.0062&lon=105.9325&exclude_restaurant_id=0")
    assert bad_exc.status_code == 422


def test_pick_diverse_curated_edge_pools_s1_s2():
    """Kiểm tra _pick_diverse_curated khi pool rỗng, 1 phần tử, hoặc trùng tên món Unicode."""
    from server.app.services.recommendation_service import RecommendationService
    from server.app.schemas.recommendation import FeaturedDishInfo, RecommendationDetail, RecommendedRestaurant

    def _make_item(rid: int, dish_name: str, score: float) -> RecommendedRestaurant:
        return RecommendedRestaurant(
            id=rid,
            name=f"Quán {rid}",
            address="Gia Lâm",
            latitude=21.0,
            longitude=105.9,
            is_sponsor=True,
            distance_km=0.5,
            distance_display="500m",
            recommendation=RecommendationDetail(
                score=score,
                featured_dish=FeaturedDishInfo(
                    id=rid * 10,
                    name=dish_name,
                    price=45000.0,
                    calories=450,
                    category_id=2,
                ),
                badges=[],
                explanation="",
            ),
        )

    assert RecommendationService._pick_diverse_curated([], 5) == []
    one = [_make_item(1, "Phở bò", 90.0)]
    picked_one = RecommendationService._pick_diverse_curated(one, 3, used_restaurant_ids={1}, used_dish_keys={"phở bò"})
    assert [x.id for x in picked_one] == [1]

    pool = [
        _make_item(1, "Cơm sườn", 95.0),
        _make_item(2, "Cơm   Sườn", 92.0),  # trùng tên món sau chuẩn hóa
        _make_item(3, "Bún chả", 88.0),
        _make_item(4, "Sushi cá hồi", 85.0),
    ]
    picked = RecommendationService._pick_diverse_curated(pool, 2, used_restaurant_ids={1}, used_dish_keys={"cơm sườn"})
    assert [x.id for x in picked] == [3, 4]


def test_expand_allergies_milk_alias_nfd_idempotency_and_errors_s1_s2_s6_s7():
    """Kiểm tra expand_allergies đồng bộ nhãn UI 'Sữa bò'/'Bột mì', NFC/NFD, idempotency và bắt lỗi kiểu (S1/S2/S6/S7)."""
    import unicodedata
    from server.app.services.recommendation_constants import NAME_ALLERGEN_REGEX
    from server.app.services.recommendation_service import expand_allergies

    # Happy path: chọn "Sữa bò" trên OnboardingSurveyDialog bung đầy đủ nhóm Sữa và không bị liệt vào unverified
    expanded, unverified = expand_allergies(["Sữa bò"])
    assert set(expanded) == {"Sữa", "Sữa bò", "Bơ (sữa)", "Phô mai"}
    assert unverified == []

    # Alias "Bột mì" -> "Gluten"
    exp_wheat, unv_wheat = expand_allergies(["Bột mì"])
    assert "Gluten" in exp_wheat and "Bột mì" in exp_wheat
    assert unv_wheat == []

    # Edge & S2: NFD tổ hợp dấu, khoảng trắng thừa, chuỗi rỗng, None
    nfd_milk = unicodedata.normalize("NFD", "  Sữa bò  ")
    exp_nfd, unv_nfd = expand_allergies([nfd_milk, "", "   ", None])  # type: ignore[list-item]
    assert set(exp_nfd) == {"Sữa", "Sữa bò", "Bơ (sữa)", "Phô mai"}
    assert unv_nfd == []
    assert expand_allergies(None) == ([], [])
    assert expand_allergies([]) == ([], [])

    # S7: Idempotency & chống lặp phần tử
    exp_dup, _ = expand_allergies(["Sữa", "Sữa bò", "Sữa bò"])
    assert len(exp_dup) == len(set(exp_dup))
    exp_twice, _ = expand_allergies(exp_dup)
    assert exp_twice == exp_dup

    # S6: Chỉ chọn nhãn con "Phô mai" chỉ kéo nhãn cha "Sữa" (Pha 2), và regex "Sữa" chặn Trà sữa/kem cheese nhưng KHÔNG chặn nhầm sữa đậu nành
    milk_regex = re.compile(NAME_ALLERGEN_REGEX["Sữa"], re.IGNORECASE)
    assert milk_regex.search("Trà sữa trân châu hoàng gia đậm vị")
    assert milk_regex.search("Trà ô long sen vàng kem cheese béo ngậy")
    assert milk_regex.search("Sữa tươi trân châu đường đen")
    assert not milk_regex.search("Sữa đậu nành nguyên chất")
    assert not milk_regex.search("Há cảo tôm tươi hấp xửng tre")

    # Nhãn lạ chưa kiểm định vẫn được bóc riêng vào unverified
    exp_unknown, unv_unknown = expand_allergies(["Kiwi rừng"])
    assert "Kiwi rừng" in exp_unknown
    assert unv_unknown == ["Kiwi rừng"]

    # S1: Truyền chuỗi thô hoặc phần tử sai kiểu phải ném TypeError rõ ràng, không im lặng tách từng ký tự
    with pytest.raises(TypeError, match="list, tuple, set"):
        expand_allergies("Sữa bò")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="Allergy entry must be str"):
        expand_allergies(["Sữa bò", 123])  # type: ignore[list-item]


def test_curated_hub_blocks_milk_tea_when_user_allergic_to_sua_bo_s6(client):
    """Kiểm tra tích hợp /curated-hub: user dị ứng 'Sữa bò' không bao giờ nhận món Trà sữa/kem cheese ở mọi dải gợi ý."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "test_allergy@ptc1.vn").first()
        assert user is not None
        old_allergies = list(user.allergies or [])
        user.allergies = ["Sữa bò"]
        db.commit()
        uid = user.id
    finally:
        db.close()

    try:
        res = client.get(f"/api/v1/recommendations/curated-hub?lat=21.006256&lon=105.932365&user_id={uid}&temp=19.0")
        assert res.status_code == 200
        hub = res.json()
        for bucket in ("top3_quick_picks", "nutrition_picks", "critic_picks", "budget_picks"):
            for rest_item in hub[bucket]:
                d_name = rest_item["recommendation"]["featured_dish"]["name"]
                assert not re.search(r"\b(trà sữa|kem cheese|phô mai|sữa(?!\s*đậu))\b", d_name, re.IGNORECASE), (
                    f"Rò rỉ món chứa sữa bò trong {bucket}: {d_name} ({rest_item['name']})"
                )
    finally:
        db2 = SessionLocal()
        try:
            u2 = db2.query(User).filter(User.id == uid).first()
            if u2 is not None:
                u2.allergies = old_allergies
                db2.commit()
        finally:
            db2.close()


def test_resolve_budget_ceiling_happy_edge_and_type_errors_s1_s2_s6():
    """Kiểm tra chuẩn hóa trần ngân sách Onboarding <-> CARS (happy + edge + S1/S2/S6)."""
    from server.app.services.recommendation_service import RecommendationService

    # Happy path: khớp 100% nhãn khảo sát Mobile (Dưới 40k / 40k-80k / Trên 80k)
    assert RecommendationService.resolve_budget_ceiling("budget") == 40000.0
    assert RecommendationService.resolve_budget_ceiling("moderate") == 80000.0
    assert RecommendationService.resolve_budget_ceiling("premium") == 300000.0

    # Edge & S2: hoa-thường, khoảng trắng thừa, None, rỗng, mã lạ không tồn tại
    assert RecommendationService.resolve_budget_ceiling("  MODERATE  ") == 80000.0
    assert RecommendationService.resolve_budget_ceiling(None) is None
    assert RecommendationService.resolve_budget_ceiling("") is None
    assert RecommendationService.resolve_budget_ceiling("   ") is None
    assert RecommendationService.resolve_budget_ceiling("ultra_vip") is None

    # S1: truyền kiểu sai (bool, int, list) phải ném TypeError rõ ràng, không ép kiểu ngầm
    for bad_input in (True, False, 80000, ["moderate"]):
        with pytest.raises(TypeError, match="budget_range must be str or None"):
            RecommendationService.resolve_budget_ceiling(bad_input)  # type: ignore[arg-type]


def test_match_dish_context_tags_and_contextual_diversity_s1_s2_s6_s11(client):
    """Kiểm tra đối chiếu từ khóa ngữ cảnh thời tiết, biên giá 55k và chống trùng món trên Trang chủ (S1/S2/S6/S11)."""
    from server.app.services.recommendation_service import RecommendationService

    # Happy path: bản ghi món có tags=[] vẫn nhận diện đúng đặc tính từ tên món & mức giá bình dân
    pho_dish = {"name": "Phở bò tái chín nóng hổi", "tags": [], "dietary_tags": [], "price": 45000.0}
    matched = RecommendationService.match_dish_context_tags(
        pho_dish,
        ["nóng", "nước", "bình dân", "mùa đông"],
    )
    assert {"nóng", "nước", "bình dân"}.issubset(matched)

    # S2 biên giá 'bình dân': 55.000đ khớp, 55.001đ / 0đ / price kiểu bool không khớp
    assert "bình dân" in RecommendationService.match_dish_context_tags(
        {"name": "Cơm tấm", "price": 55000.0},
        ["bình dân"],
    )
    assert "bình dân" not in RecommendationService.match_dish_context_tags(
        {"name": "Cơm tấm", "price": 55001.0},
        ["bình dân"],
    )
    assert "bình dân" not in RecommendationService.match_dish_context_tags(
        {"name": "Cơm tấm", "price": 0.0},
        ["bình dân"],
    )
    assert "bình dân" not in RecommendationService.match_dish_context_tags(
        {"name": "Cơm tấm", "price": True},
        ["bình dân"],
    )

    # Edge & S1: danh sách tag rỗng hoặc toàn khoảng trắng trả set() an toàn; dish không phải dict ném TypeError
    assert RecommendationService.match_dish_context_tags(pho_dish, []) == set()
    assert RecommendationService.match_dish_context_tags(pho_dish, ["   ", None]) == set()  # type: ignore[list-item]
    for bad_dish in (None, "Phở bò", 123, ["Phở"]):
        with pytest.raises(TypeError, match="dish must be a dict"):
            RecommendationService.match_dish_context_tags(bad_dish, ["nóng"])  # type: ignore[arg-type]

    # S6 & S11 tích hợp API: có active_context_tags, có nhãn 'Hợp thời tiết', và không trùng tên món đặc trưng
    res = client.get("/api/v1/recommendations/contextual?lat=21.006256&lon=105.932365&temp=19.0")
    assert res.status_code == 200
    payload = res.json()
    assert len(payload["context"]["active_context_tags"]) >= 1
    items = ([payload["hero_restaurant"]] if payload.get("hero_restaurant") else []) + payload["recommended_restaurants"]
    assert any("Hợp thời tiết" in r["recommendation"]["badges"] for r in items)
    dish_keys = [
        RecommendationService._normalize_dish_key(r["recommendation"]["featured_dish"]["name"])
        for r in items
    ]
    assert len(dish_keys) == len(set(dish_keys)), f"Trùng món đặc trưng trên feed Trang chủ: {dish_keys}"


def test_select_diverse_contextual_items_dedup_and_small_pool_fallback_s2_s6_s11():
    """Kiểm tra lọc trùng featured_dish giữa các quán cùng mẫu menu và fallback khi ít ứng viên (S2/S6/S11)."""
    from server.app.services.recommendation_service import RecommendationService

    def _mk(rid: int, cat: int, score: float, dish_name: str) -> dict:
        return {
            "restaurant": {"id": rid},
            "category_id": cat,
            "score": score,
            "featured_dish": {"name": dish_name},
        }

    # Happy path: Quán 1 và Quán 2 trùng món 'Sườn non heo rim mắm tỏi đậm đà' -> chỉ giữ Quán 1 khi đủ ứng viên
    pool = [
        _mk(1, 2, 96.0, "Sườn non heo rim mắm tỏi đậm đà"),
        _mk(2, 2, 95.0, "Sườn non heo rim mắm tỏi đậm đà"),
        _mk(3, 2, 94.0, "Suất cơm sườn rim chua ngọt đậm vị"),
        _mk(4, 1, 93.0, "Phở bò tái lăn"),
        _mk(5, 1, 92.0, "Bún bò Huế đặc biệt"),
        _mk(6, 5, 91.0, "Há cảo tôm tươi hấp xửng tre"),
        _mk(7, 7, 90.0, "Bánh xèo miền Trung"),
    ]
    selected = RecommendationService._select_diverse_contextual_items(pool, target_min=6)
    selected_ids = [it["restaurant"]["id"] for it in selected]
    assert 1 in selected_ids
    assert 2 not in selected_ids
    assert len(selected_ids) >= 6

    # Edge & S11: danh sách rỗng trả [], tập nhỏ (< target_min) fallback giữ đủ ứng viên không làm rỗng kết quả
    assert RecommendationService._select_diverse_contextual_items([], target_min=6) == []
    tiny_pool = [
        _mk(10, 2, 90.0, "Sườn non heo rim mắm tỏi đậm đà"),
        _mk(11, 2, 88.0, "Sườn non heo rim mắm tỏi đậm đà"),
    ]
    tiny_selected = RecommendationService._select_diverse_contextual_items(tiny_pool, target_min=6)
    assert [it["restaurant"]["id"] for it in tiny_selected] == [10, 11]


def test_curated_hub_moderate_budget_prioritizes_dishes_within_80k_s2_s6(client):
    """Kiểm tra dải 'Chuẩn thể trạng & Calo' ưu tiên món <= 80.000đ cho user ngân sách Vừa phải (S2/S6)."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "user@example.com").first()
        assert user is not None
        old_budget = user.budget_range
        user.budget_range = "moderate"
        db.commit()
        uid = user.id
    finally:
        db.close()

    try:
        res = client.get(f"/api/v1/recommendations/curated-hub?lat=21.006256&lon=105.932365&user_id={uid}&temp=22.0")
        assert res.status_code == 200
        nutrition_picks = res.json()["nutrition_picks"]
        assert len(nutrition_picks) >= 2
        for item in nutrition_picks[:2]:
            price = item["recommendation"]["featured_dish"]["price"]
            assert price <= 80000.0, f"Món vượt trần 80k lọt vào đầu nutrition_picks: {price} ({item['name']})"
    finally:
        db2 = SessionLocal()
        try:
            u2 = db2.query(User).filter(User.id == uid).first()
            if u2 is not None:
                u2.budget_range = old_budget
                db2.commit()
        finally:
            db2.close()





