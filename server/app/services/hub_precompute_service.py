import logging
from typing import Dict, List, Optional
import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from server.app.models.hub_preset import PrecomputedHubRestaurant
from server.app.models.restaurant import Restaurant
from server.app.utils.geo import haversine_distance

logger = logging.getLogger(__name__)

# Toạ độ trung tâm trọng điểm theo yêu cầu: Giảng đường Nguyễn Đăng (Học viện Nông nghiệp Việt Nam)
DEFAULT_HUBS = [
    {
        "code": "HVNN",
        "name": "Giảng đường Nguyễn Đăng",
        "lat": 21.006256,
        "lon": 105.932365,
    },
]

OSRM_TABLE_URL = "https://routing.openstreetmap.de/routed-foot/table/v1/driving"


class HubPrecomputeService:
    @classmethod
    def purge_stale_hubs(cls, db: Session) -> int:
        """
        Xoá sạch các bản ghi của các hub không còn nằm trong DEFAULT_HUBS (ví dụ OCEAN_PARK_1).
        Đảm bảo CSDL chỉ lưu trữ dữ liệu của các hub hợp lệ đang được hỗ trợ.
        """
        valid_hub_codes = {h["code"] for h in DEFAULT_HUBS}
        deleted = (
            db.query(PrecomputedHubRestaurant)
            .filter(~PrecomputedHubRestaurant.hub_code.in_(valid_hub_codes))
            .delete(synchronize_session=False)
        )
        if deleted > 0:
            db.commit()
            logger.info("Đã dọn dẹp %d bản ghi hub cũ không còn hỗ trợ khỏi precomputed_hub_restaurants.", deleted)
        return deleted

    @staticmethod
    def _fetch_osrm_table_chunk(
        hub_lat: float,
        hub_lon: float,
        destinations: List[tuple[int, float, float]],
        timeout: float = 6.0,
    ) -> List[tuple[int, float, float, bool]]:
        """
        Gọi OSRM Table API cho một lô điểm (chunk).
        destinations: [(restaurant_id, lat, lon), ...]
        Trả về: [(restaurant_id, walking_dist_m, walking_dur_s, is_fallback), ...]
        """
        if not destinations:
            return []

        # Chuỗi toạ độ theo chuẩn OSRM: lon,lat
        coords_str = f"{hub_lon:.6f},{hub_lat:.6f};" + ";".join(
            f"{lon:.6f},{lat:.6f}" for _, lat, lon in destinations
        )
        url = f"{OSRM_TABLE_URL}/{coords_str}?sources=0&annotations=distance,duration"
        headers = {
            "User-Agent": "PTC1-Precompute-Hub/1.0",
            "Accept": "application/json",
        }

        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.get(url, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("code") == "Ok" and "distances" in data:
                        raw_distances = data["distances"][0][1:]
                        raw_durations = data.get("durations", [[]])[0][1:]
                        results = []
                        for idx, (r_id, r_lat, r_lon) in enumerate(destinations):
                            dist = raw_distances[idx] if idx < len(raw_distances) else None
                            dur = raw_durations[idx] if idx < len(raw_durations) else None
                            if dist is not None and isinstance(dist, (int, float)):
                                results.append((r_id, round(float(dist), 1), round(float(dur or (dist / 1.25)), 1), False))
                            else:
                                # Fallback nếu điểm đó không nối được đường
                                h_dist = haversine_distance(hub_lat, hub_lon, r_lat, r_lon)
                                fb_dist = round(h_dist * 1.3, 1)
                                fb_dur = round(fb_dist / 1.25, 1)
                                results.append((r_id, fb_dist, fb_dur, True))
                        return results
        except Exception as exc:
            logger.warning("OSRM Table API chunk request failed: %s. Using Haversine fallback.", exc)

        # Fallback toàn bộ chunk nếu HTTP lỗi / timeout
        results = []
        for r_id, r_lat, r_lon in destinations:
            h_dist = haversine_distance(hub_lat, hub_lon, r_lat, r_lon)
            fb_dist = round(h_dist * 1.3, 1)
            fb_dur = round(fb_dist / 1.25, 1)
            results.append((r_id, fb_dist, fb_dur, True))
        return results

    @classmethod
    def sync_hub_presets(
        cls,
        db: Session,
        force: bool = False,
        max_walking_distance_m: float = 5000.0,
    ) -> Dict[str, int]:
        """
        Tính toán và lưu trữ danh sách quán ăn có cự ly đi bộ <= 5km quanh các trung tâm (Giảng đường Nguyễn Đăng).
        - Bước 1: Lọc thô PostGIS / Haversine bán kính 5.0km.
        - Bước 2: Đo cự ly đi bộ OSRM Table API chia lô 50 quán / request.
        - Bước 3: Lọc quán có walking_distance_m <= max_walking_distance_m (5000m).
        - Bước 4: Lưu vào bảng precomputed_hub_restaurants với rank_order.
        """
        results_count = {}

        # 0. Dọn dẹp tự động các hub cũ/mồ côi không còn nằm trong danh sách hỗ trợ
        cls.purge_stale_hubs(db)

        for hub in DEFAULT_HUBS:
            hub_code = hub["code"]
            hub_name = hub["name"]
            hub_lat = hub["lat"]
            hub_lon = hub["lon"]

            # Kiểm tra xem đã có dữ liệu chưa nếu không ép buộc force=True
            existing_count = (
                db.query(PrecomputedHubRestaurant)
                .filter(PrecomputedHubRestaurant.hub_code == hub_code)
                .count()
            )
            if existing_count > 0 and not force:
                logger.info(
                    "Hub %s đã có sẵn %d quán trong precomputed_hub_restaurants. Bỏ qua precompute.",
                    hub_code,
                    existing_count,
                )
                results_count[hub_code] = existing_count
                continue

            # 1. Lọc thô ứng viên trong bán kính 5.0km (đường chim bay)
            all_active = db.query(Restaurant).filter(Restaurant.is_active == True).all()  # noqa: E712
            candidates = []
            for r in all_active:
                h_dist = haversine_distance(hub_lat, hub_lon, r.latitude, r.longitude)
                if h_dist <= 5000.0:
                    candidates.append((r.id, r.latitude, r.longitude, h_dist))

            if not candidates:
                logger.warning("Không tìm thấy quán nào trong bán kính 5.0km quanh %s", hub_code)
                results_count[hub_code] = 0
                continue

            # 2. Chia lô và đo cự ly đi bộ OSRM
            chunk_size = 50
            computed_items = []
            for i in range(0, len(candidates), chunk_size):
                chunk = candidates[i : i + chunk_size]
                destinations = [(item[0], item[1], item[2]) for item in chunk]
                chunk_results = cls._fetch_osrm_table_chunk(hub_lat, hub_lon, destinations)
                
                # Ánh xạ kết quả đo với cự ly chim bay gốc
                cand_map = {item[0]: item[3] for item in chunk}
                for r_id, walk_dist, walk_dur, is_fb in chunk_results:
                    if walk_dist <= max_walking_distance_m:
                        straight_dist = cand_map.get(r_id, walk_dist / 1.3)
                        computed_items.append({
                            "restaurant_id": r_id,
                            "walking_distance_m": walk_dist,
                            "walking_duration_s": walk_dur,
                            "straight_distance_m": round(straight_dist, 1),
                            "is_fallback": is_fb,
                        })

            # 3. Sắp xếp tăng dần theo cự ly đi bộ
            computed_items.sort(key=lambda x: x["walking_distance_m"])

            # 4. Ghi đè vào bảng precomputed_hub_restaurants trong transaction
            db.query(PrecomputedHubRestaurant).filter(
                PrecomputedHubRestaurant.hub_code == hub_code
            ).delete()

            for rank, item in enumerate(computed_items, start=1):
                record = PrecomputedHubRestaurant(
                    hub_code=hub_code,
                    hub_name=hub_name,
                    hub_lat=hub_lat,
                    hub_lon=hub_lon,
                    restaurant_id=item["restaurant_id"],
                    walking_distance_m=item["walking_distance_m"],
                    walking_duration_s=item["walking_duration_s"],
                    straight_distance_m=item["straight_distance_m"],
                    rank_order=rank,
                    is_fallback=item["is_fallback"],
                )
                db.add(record)

            db.commit()
            results_count[hub_code] = len(computed_items)
            logger.info("Đã đồng bộ %d quán đi bộ <= 2km cho Hub %s", len(computed_items), hub_code)

        return results_count

    @classmethod
    def get_preset_restaurants(
        cls,
        db: Session,
        hub_code: Optional[str] = None,
        limit: int = 100,
    ) -> List[dict]:
        """
        Truy vấn danh sách quán ăn tiền tính toán theo trung tâm (hoặc toàn bộ).
        Trả về danh sách dictionary khớp cấu trúc NearbyRestaurantResponse.
        """
        query = (
            db.query(PrecomputedHubRestaurant, Restaurant)
            .join(Restaurant, PrecomputedHubRestaurant.restaurant_id == Restaurant.id)
            .filter(Restaurant.is_active == True)  # noqa: E712
        )

        if hub_code:
            query = query.filter(PrecomputedHubRestaurant.hub_code == hub_code.upper())

        query = query.order_by(
            PrecomputedHubRestaurant.hub_code.asc(),
            PrecomputedHubRestaurant.rank_order.asc(),
        )

        rows = query.limit(limit).all()
        results: List[dict] = []
        seen_restaurant_ids = set()

        for hub_item, rest in rows:
            # Nếu truy vấn toàn bộ (không lọc theo hub), loại bỏ trùng lặp nếu 1 quán thuộc cả 2 hub
            if not hub_code and rest.id in seen_restaurant_ids:
                continue
            seen_restaurant_ids.add(rest.id)

            walk_km = round(hub_item.walking_distance_m / 1000.0, 2)
            results.append({
                "id": rest.id,
                "name": rest.name,
                "name_en": rest.name_en,
                "address": rest.address,
                "latitude": rest.latitude,
                "longitude": rest.longitude,
                "phone": rest.phone,
                "description": rest.description,
                "description_en": rest.description_en,
                "image_url": rest.image_url,
                "open_time": rest.open_time.strftime("%H:%M") if rest.open_time else None,
                "close_time": rest.close_time.strftime("%H:%M") if rest.close_time else None,
                "service_licenses": rest.service_licenses or [],
                "is_sponsor": rest.is_sponsor,
                "rating": rest.rating,
                "admin_rating": rest.admin_rating,
                "maps_url": rest.maps_url,
                "coords_source": rest.coords_source,
                "reviews_count": rest.reviews_count,
                "is_active": rest.is_active,
                "created_at": rest.created_at,
                "distance_km": walk_km,
                "distance_meters": hub_item.walking_distance_m,
                "applied_radius_km": 2.0,
                "is_fallback": hub_item.is_fallback,
                "hub_code": hub_item.hub_code,
                "hub_name": hub_item.hub_name,
                "walking_duration_s": hub_item.walking_duration_s,
            })

        return results
