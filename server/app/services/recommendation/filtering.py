"""Bước 2: Lọc quán ăn và món ăn (Chương 3.5.2).

Chỉ lọc danh sách quán/món phía hệ thống theo điều kiện người dùng và giờ Việt Nam hiện tại:
1. Bỏ quán đóng cửa (thiếu giờ -> giữ, mở = đóng -> 24h, đóng < mở -> qua đêm).
2. Bỏ món chứa nguyên liệu hoặc nhóm chất gây dị ứng người dùng cần tránh (món chưa xác minh
   vẫn được giữ lại kèm cảnh báo).
3. Bỏ món không đáp ứng đủ tất cả chế độ ăn bắt buộc.
4. Bỏ quán không còn món hợp lệ nào.

Kết quả chỉ giữ tạm trong bộ nhớ (`FilteredRecommendationData`), không lưu vào CSDL.
"""
from dataclasses import dataclass
from datetime import time
from typing import List, Optional, Set

from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.services.recommendation.input_preparation import PreparedRecommendationInput


@dataclass(frozen=True)
class FilteredRestaurantCandidate:
    """Một quán đang mở cùng các món đã qua bước lọc dị ứng và chế độ ăn bắt buộc."""

    restaurant: Restaurant
    distance_km: float
    valid_dishes: List[Dish]


@dataclass(frozen=True)
class FilteredRecommendationData:
    """Kết quả Bước 2 giữ trong bộ nhớ để chuyển sang Bước 3 chấm điểm."""

    candidates: List[FilteredRestaurantCandidate]


def is_restaurant_open(open_time: Optional[time], close_time: Optional[time], now_t: time) -> bool:
    """Kiểm tra quán có đang mở cửa theo giờ Việt Nam `now_t` không.

    - Thiếu giờ mở hoặc đóng -> giữ lại (True).
    - Giờ mở bằng giờ đóng -> mở 24h (True).
    - Giờ đóng nhỏ hơn giờ mở -> quán mở qua đêm.
    """
    if open_time is None or close_time is None:
        return True
    if open_time == close_time:
        return True
    if close_time < open_time:
        return now_t >= open_time or now_t < close_time
    return open_time <= now_t < close_time


def filter_system_candidates(prepared: PreparedRecommendationInput) -> FilteredRecommendationData:
    """Lọc danh sách quán và món ứng viên theo ràng buộc người dùng và giờ hiện tại."""
    u = prepared.user_data
    s = prepared.system_data
    now_t = s.now_vn.time()

    candidates: List[FilteredRestaurantCandidate] = []
    for rest, dist_km in s.nearby_restaurants:
        # 1. Bỏ quán đang đóng cửa
        if not is_restaurant_open(rest.open_time, rest.close_time, now_t):
            continue

        rid = int(rest.id or 0)
        cand_dishes = s.dishes_by_rest.get(rid, [])
        if not cand_dishes:
            continue

        valid_dishes: List[Dish] = []
        for dish in cand_dishes:
            did = int(dish.id or 0)
            d_ings = s.dish_ing_ids_map.get(did, set())

            # 2. Bỏ món chứa nguyên liệu hoặc nhóm chất gây dị ứng cần tránh
            if u.user_allergy_ing_ids and (d_ings & u.user_allergy_ing_ids):
                continue
            if u.user_allergen_ids:
                dish_allergens: Set[int] = set()
                for iid in d_ings:
                    dish_allergens.update(s.ing_allergen_ids_map.get(iid, set()))
                if dish_allergens & u.user_allergen_ids:
                    continue

            # 3. Bỏ món không thỏa đủ tất cả chế độ ăn bắt buộc
            d_dietary = s.dish_dietary_ids_map.get(did, set())
            if u.strict_dietary_ids and not u.strict_dietary_ids.issubset(d_dietary):
                continue

            valid_dishes.append(dish)

        # 4. Bỏ quán không còn món hợp lệ nào
        if not valid_dishes:
            continue

        candidates.append(
            FilteredRestaurantCandidate(
                restaurant=rest,
                distance_km=dist_km,
                valid_dishes=valid_dishes,
            )
        )

    return FilteredRecommendationData(candidates=candidates)
