import logging
import math
import time
from typing import Dict, List, Mapping, Optional, Tuple, Union

import httpx
from fastapi import HTTPException, status

from server.app.core.config import settings
from server.app.schemas.map import (
    MapSearchResponse,
    MapReverseResponse,
    PlaceItem,
)
from server.app.schemas.restaurant import RestaurantRouteResponse
from server.app.typedefs.common import JsonPrimitive, JsonValue
from server.app.utils.cache import FIFOTtlCache
from server.app.utils.geo import haversine_distance

logger = logging.getLogger(__name__)

_NOMINATIM_FAILS_UNTIL: float = 0.0

# Vận tốc xe máy trung bình trong đô thị Việt Nam (~25 km/h = 6.94 m/s) và sàn thời gian tối thiểu 60s
MOTORBIKE_URBAN_SPEED_MPS: float = 6.94
MIN_MOTORBIKE_DURATION_SECONDS: float = 60.0


def compute_route_duration_seconds(
    mode: str,
    distance_meters: float,
    osrm_duration_seconds: float,
) -> float:
    """Tính thời gian di chuyển thực tế (giây) theo phương tiện trên mạng đường Việt Nam.

    Mục đích:
        Giữ nguyên hình học đường ngõ/phố từ OSRM `routed-bike` cho `motorbike`, nhưng quy đổi
        thời gian chạy xe theo vận tốc xe máy đô thị (`6.94 m/s` ~ `25 km/h`) thay vì vận tốc
        xe đạp (`~10.6 km/h`) của OSRM, tránh việc quãng đường 886 m xe máy bị báo tới 5 phút.
    Tham số:
        mode: Phương tiện đã chuẩn hóa (`"walk"`, `"motorbike"`, `"car"`).
        distance_meters: Độ dài lộ trình tính bằng mét (`>= 0`, hữu hạn).
        osrm_duration_seconds: Thời gian gốc do OSRM trả về tính bằng giây (`>= 0`, hữu hạn).
    Trả về:
        Số giây di chuyển làm tròn 1 chữ số thập phân (`>= 60.0` với `motorbike`).
    Lỗi/Throw:
        ValueError: Nếu `distance_meters` hoặc `osrm_duration_seconds` là `bool`, không phải số,
            `NaN`/`Infinity`, hoặc âm.
    """
    for field_name, raw_val in (
        ("distance_meters", distance_meters),
        ("osrm_duration_seconds", osrm_duration_seconds),
    ):
        if (
            isinstance(raw_val, bool)
            or not isinstance(raw_val, (int, float))
            or not math.isfinite(float(raw_val))
            or float(raw_val) < 0.0
        ):
            raise ValueError(f"OSRM {field_name}={raw_val!r} không hợp lệ")

    if mode == "motorbike":
        # Áp sàn 60 giây để cự ly rất ngắn hoặc bằng 0 không bao giờ trả 0 phút hay lỗi chia 0
        return max(
            MIN_MOTORBIKE_DURATION_SECONDS,
            round(float(distance_meters) / MOTORBIKE_URBAN_SPEED_MPS, 1),
        )

    return round(float(osrm_duration_seconds), 1)


class MapService:
    def __init__(
        self,
        base_url: Optional[str] = None,
        user_agent: Optional[str] = None,
        timeout: Optional[float] = None,
        client: Optional[httpx.AsyncClient] = None,
        foot_router_url: Optional[str] = None,
    ):
        self.base_url = (base_url or settings.NOMINATIM_BASE_URL).rstrip("/")
        self.user_agent = user_agent or settings.NOMINATIM_USER_AGENT
        self.timeout = timeout if timeout is not None else settings.NOMINATIM_TIMEOUT_SECONDS
        self._client = client
        self._route_client: Optional[httpx.AsyncClient] = None
        self.foot_router_url = (foot_router_url or "https://routing.openstreetmap.de/routed-foot/route/v1/driving").rstrip("/")
        self.route_cache: FIFOTtlCache[Tuple[float, float, int, str], RestaurantRouteResponse] = FIFOTtlCache(
            maxsize=1000, ttl_seconds=300.0
        )

    def set_route_client(self, client: Optional[httpx.AsyncClient]) -> None:
        """Cập nhật httpx client dùng riêng cho dịch vụ tìm đường đi bộ."""
        self._route_client = client

    def _get_headers(self) -> Dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept": "application/json",
        }

    async def _send_request(
        self,
        endpoint: str,
        params: Mapping[str, Union[str, int, float]],
    ) -> JsonValue:
        global _NOMINATIM_FAILS_UNTIL
        # Circuit breaker: Nếu Nominatim đang gián đoạn, bỏ qua chờ đợi vô ích để phản hồi ngay lập tức
        if self._client is None and time.time() < _NOMINATIM_FAILS_UNTIL:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="OpenStreetMap tạm thời không phản hồi (Circuit breaker).",
            )

        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        headers = self._get_headers()

        async def _execute(c: httpx.AsyncClient) -> httpx.Response:
            return await c.get(url, params=params, headers=headers)

        req_timeout = self.timeout if self._client is not None else min(self.timeout, 2.0)

        try:
            if self._client is not None:
                response = await _execute(self._client)
            else:
                async with httpx.AsyncClient(timeout=req_timeout) as c:
                    response = await _execute(c)

            if response.status_code == 403:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Dịch vụ bản đồ OpenStreetMap tạm thời từ chối yêu cầu (403). Vui lòng thử lại sau.",
                )
            response.raise_for_status()
            return response.json()
        except httpx.TimeoutException:
            if self._client is None:
                _NOMINATIM_FAILS_UNTIL = time.time() + 300.0
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Dịch vụ OpenStreetMap không phản hồi kịp thời (Timeout).",
            )
        except httpx.HTTPError as exc:
            if self._client is None:
                _NOMINATIM_FAILS_UNTIL = time.time() + 300.0
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Lỗi khi kết nối với máy chủ OpenStreetMap: {str(exc)}",
            )

    async def search(self, query: str, limit: int = 10) -> MapSearchResponse:
        params: Dict[str, Union[str, int, float]] = {
            "q": query,
            "format": "jsonv2",
            "limit": limit,
            "addressdetails": 1,
        }
        try:
            data = await self._send_request("search", params)
            results: List[PlaceItem] = []
            if isinstance(data, list):
                for item in data:
                    if not isinstance(item, Mapping):
                        continue
                    try:
                        raw_bbox = item.get("boundingbox")
                        bbox: Optional[List[str]] = (
                            [str(b) for b in raw_bbox] if isinstance(raw_bbox, list) else None
                        )
                        raw_lat = item.get("lat", 0.0)
                        raw_lon = item.get("lon", 0.0)
                        lat_f = float(raw_lat) if isinstance(raw_lat, (int, float, str)) else 0.0
                        lon_f = float(raw_lon) if isinstance(raw_lon, (int, float, str)) else 0.0
                        raw_place_id = item.get("place_id")
                        raw_osm_id = item.get("osm_id")
                        raw_imp = item.get("importance")
                        results.append(
                            PlaceItem(
                                place_id=int(raw_place_id) if isinstance(raw_place_id, int) else None,
                                osm_id=int(raw_osm_id) if isinstance(raw_osm_id, int) else None,
                                osm_type=str(item["osm_type"]) if item.get("osm_type") is not None else None,
                                display_name=str(item.get("display_name") or ""),
                                lat=lat_f,
                                lon=lon_f,
                                category=str(item["category"]) if item.get("category") is not None else None,
                                type=str(item["type"]) if item.get("type") is not None else None,
                                importance=float(raw_imp) if isinstance(raw_imp, (int, float, str)) else None,
                                boundingbox=bbox,
                            )
                        )
                    except (ValueError, TypeError):
                        continue
            return MapSearchResponse(query=query, count=len(results), results=results)
        except HTTPException:
            if self._client is not None:
                raise
            logger.warning("Nominatim search HTTP error for query '%s'", query)
        except Exception as exc:
            if self._client is not None:
                raise
            logger.warning("Nominatim search failed for query '%s': %s", query, exc)

        # Fallback 1: Photon Komoot Geocoder
        try:
            photon_url = "https://photon.komoot.io/api/"
            photon_params = {"q": query, "limit": limit}
            headers = {"User-Agent": "PTC1-RestaurantApp/1.0"}
            async with httpx.AsyncClient(timeout=4.0) as c:
                p_resp = await c.get(photon_url, params=photon_params, headers=headers)
                if p_resp.status_code == 200:
                    p_data = p_resp.json()
                    features = p_data.get("features", [])
                    p_results: List[PlaceItem] = []
                    for f in features:
                        coords = f.get("geometry", {}).get("coordinates", [])
                        props = f.get("properties", {})
                        if len(coords) >= 2:
                            name_parts = [props.get("name"), props.get("district"), props.get("city"), props.get("country")]
                            disp = ", ".join([str(p) for p in name_parts if p]) or query
                            p_results.append(
                                PlaceItem(
                                    display_name=disp,
                                    lat=float(coords[1]),
                                    lon=float(coords[0]),
                                    type=props.get("type"),
                                )
                            )
                    if p_results:
                        return MapSearchResponse(query=query, count=len(p_results), results=p_results)
        except Exception as exc:
            logger.warning("Photon search fallback failed: %s", exc)

        return MapSearchResponse(
            query=query,
            count=0,
            results=[],
        )

    async def reverse(self, lat: float, lon: float) -> MapReverseResponse:
        params: Dict[str, Union[str, int, float]] = {
            "lat": lat,
            "lon": lon,
            "format": "jsonv2",
            "addressdetails": 1,
        }
        try:
            data = await self._send_request("reverse", params)
            if isinstance(data, dict) and "error" not in data:
                raw_addr = data.get("address")
                addr_clean: Dict[str, JsonPrimitive] = (
                    {
                        str(k): v
                        for k, v in raw_addr.items()
                        if v is None or isinstance(v, (str, int, float, bool))
                    }
                    if isinstance(raw_addr, Mapping)
                    else {}
                )
                raw_pid = data.get("place_id")
                raw_oid = data.get("osm_id")
                raw_lat = data.get("lat", lat)
                raw_lon = data.get("lon", lon)
                return MapReverseResponse(
                    place_id=int(raw_pid) if isinstance(raw_pid, int) else None,
                    osm_id=int(raw_oid) if isinstance(raw_oid, int) else None,
                    osm_type=str(data["osm_type"]) if data.get("osm_type") is not None else None,
                    lat=float(raw_lat) if isinstance(raw_lat, (int, float, str)) else lat,
                    lon=float(raw_lon) if isinstance(raw_lon, (int, float, str)) else lon,
                    display_name=str(data.get("display_name") or ""),
                    address=addr_clean,
                )
            if self._client is not None:
                error_msg = data.get("error", "Không tìm thấy thông tin địa chỉ tại toạ độ này") if isinstance(data, dict) else "Không tìm thấy thông tin địa chỉ tại toạ độ này"
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=error_msg)
        except HTTPException:
            if self._client is not None:
                raise
            logger.warning("Nominatim reverse HTTP error for lat=%s, lon=%s", lat, lon)
        except Exception as exc:
            if self._client is not None:
                raise
            logger.warning("Nominatim reverse failed for lat=%s, lon=%s: %s", lat, lon, exc)

        # Fallback 1: BigDataCloud Reverse Geocoding API
        try:
            bg_url = "https://api.bigdatacloud.net/data/reverse-geocode-client"
            bg_params = {"latitude": lat, "longitude": lon, "localityLanguage": "vi"}
            async with httpx.AsyncClient(timeout=4.0) as c:
                bg_resp = await c.get(bg_url, params=bg_params, follow_redirects=True)
                if bg_resp.status_code == 200:
                    bg_data = bg_resp.json()
                    locality = bg_data.get("locality") or bg_data.get("city")
                    subdivision = bg_data.get("principalSubdivision")
                    country = bg_data.get("countryName") or "Việt Nam"
                    parts = [str(p) for p in (locality, subdivision, country) if p]
                    disp_name = ", ".join(parts) if parts else f"Toạ độ ({lat:.4f}, {lon:.4f})"
                    return MapReverseResponse(
                        lat=lat,
                        lon=lon,
                        display_name=disp_name,
                        address={
                            "locality": locality or "",
                            "city": subdivision or "",
                            "country": country,
                        },
                    )
        except Exception as exc:
            logger.warning("BigDataCloud reverse fallback failed: %s", exc)

        # Fallback 2: Local coordinate-based fallback (never throws 502/500)
        disp_name = f"Toạ độ ({lat:.4f}, {lon:.4f})"
        city = "Việt Nam"
        if 20.5 <= lat <= 21.6 and 105.2 <= lon <= 106.3:
            disp_name = "Hà Nội, Việt Nam"
            city = "Hà Nội"
        elif 10.3 <= lat <= 11.2 and 106.3 <= lon <= 107.2:
            disp_name = "TP. Hồ Chí Minh, Việt Nam"
            city = "TP. Hồ Chí Minh"
        elif 15.8 <= lat <= 16.3 and 108.0 <= lon <= 108.5:
            disp_name = "Đà Nẵng, Việt Nam"
            city = "Đà Nẵng"

        return MapReverseResponse(
            lat=lat,
            lon=lon,
            display_name=disp_name,
            address={"city": city, "country": "Việt Nam"},
        )

    async def get_walking_route_to_restaurant(
        self,
        restaurant_id: int,
        restaurant_name: str,
        user_lat: float,
        user_lon: float,
        rest_lat: float,
        rest_lon: float,
        mode: str = "walk",
    ) -> RestaurantRouteResponse:
        """
        Tìm tuyến đường ngắn nhất từ vị trí người dùng đến quán ăn theo phương tiện (`walk`, `motorbike`, `car`).
        - Kiểm tra cache in-memory FIFO TTL (key: toạ độ làm tròn 4 chữ số, restaurant_id, mode).
        - Gọi OSRM Routing Engine tương ứng (routed-foot / routed-bike / routed-car) qua HTTP GET với timeout 5s.
        - Nếu lỗi / timeout / 429 / 5xx / NoRoute: fallback về đường nối 2 điểm với cự ly Haversine * 1.3 và vận tốc tương ứng.
        """
        mode_alias = {
            "foot": "walk",
            "walk": "walk",
            "motorbike": "motorbike",
            "car": "car",
        }
        norm_mode = mode_alias.get(str(mode or "foot").strip().lower(), "walk")
        cache_key = (round(user_lat, 4), round(user_lon, 4), restaurant_id, norm_mode)
        cached = self.route_cache.get(cache_key)
        if cached is not None:
            return cached

        router_urls = {
            "walk": settings.OSRM_FOOT_URL.rstrip("/"),
            "motorbike": settings.OSRM_MOTORBIKE_URL.rstrip("/"),
            "car": settings.OSRM_CAR_URL.rstrip("/"),
        }
        fallback_speeds_mps = {
            "walk": 1.25,       # ~4.5 km/h
            "motorbike": MOTORBIKE_URBAN_SPEED_MPS,  # ~25 km/h
            "car": 9.72,        # ~35 km/h
        }

        base_router_url = router_urls[norm_mode]
        url = f"{base_router_url}/{user_lon:.6f},{user_lat:.6f};{rest_lon:.6f},{rest_lat:.6f}"
        params = {"overview": "full", "geometries": "geojson"}
        headers = {
            "User-Agent": f"{self.user_agent} - PTC1 Route Service ({norm_mode})",
            "Accept": "application/json",
        }

        client = self._client or self._route_client
        try:
            if client is not None:
                resp = await client.get(url, params=params, headers=headers, timeout=5.0)
            else:
                async with httpx.AsyncClient(timeout=5.0) as c:
                    resp = await c.get(url, params=params, headers=headers)

            if resp.status_code != 200:
                raise ValueError(f"OSRM HTTP {resp.status_code}: {resp.text[:200]}")

            data = resp.json()
            if not isinstance(data, dict):
                raise ValueError("OSRM response không phải JSON object")

            code = data.get("code")
            if code != "Ok":
                raise ValueError(f"OSRM code '{code}' khác 'Ok'")

            routes = data.get("routes")
            if not isinstance(routes, list) or len(routes) == 0:
                raise ValueError("OSRM routes rỗng")

            r0 = routes[0]
            if not isinstance(r0, dict):
                raise ValueError("OSRM route item không hợp lệ")

            dist = r0.get("distance")
            dur = r0.get("duration")
            if (
                isinstance(dist, bool)
                or isinstance(dur, bool)
                or not isinstance(dist, (int, float))
                or not isinstance(dur, (int, float))
            ):
                raise ValueError("OSRM distance/duration không phải kiểu số")

            eff_dur = compute_route_duration_seconds(norm_mode, float(dist), float(dur))

            coords = r0.get("geometry", {}).get("coordinates")
            if not isinstance(coords, list) or len(coords) < 2:
                raise ValueError("OSRM coordinates không đủ dữ liệu toạ độ")

            result = RestaurantRouteResponse(
                restaurant_id=restaurant_id,
                restaurant_name=restaurant_name,
                distance_meters=round(float(dist), 1),
                duration_seconds=eff_dur,
                coordinates=coords,
                is_fallback=False,
            )
            # CHỈ lưu vào cache khi thành công thực tế
            self.route_cache.set(cache_key, result)
            return result

        except Exception as exc:
            logger.warning(
                "OSRM %s routing fallback kích hoạt cho quán %s (%s). Lý do: %s",
                norm_mode, restaurant_id, restaurant_name, exc,
            )
            # Fallback to straight-line distance per Table 3.66 (never claim road distance when OSRM fails)
            h_dist = haversine_distance(user_lat, user_lon, rest_lat, rest_lon)
            fb_dist = round(h_dist, 1)
            fb_speed = fallback_speeds_mps[norm_mode]
            raw_fb_dur = round(fb_dist / fb_speed, 1)
            fb_dur = (
                max(MIN_MOTORBIKE_DURATION_SECONDS, raw_fb_dur)
                if norm_mode == "motorbike"
                else raw_fb_dur
            )
            fb_coords = [[user_lon, user_lat], [rest_lon, rest_lat]]

            return RestaurantRouteResponse(
                restaurant_id=restaurant_id,
                restaurant_name=restaurant_name,
                distance_meters=fb_dist,
                duration_seconds=fb_dur,
                coordinates=fb_coords,
                is_fallback=True,
            )


map_service = MapService()
