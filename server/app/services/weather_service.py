import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional, Tuple
import httpx
from sqlalchemy import select, text, func, or_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from server.app.core.config import settings
from server.app.models.weather import Weather
from server.app.utils.cache import FIFOTtlCache
from server.app.schemas.weather import (
    WeatherCreate,
    WeatherUpdate,
    WeatherResponse,
    CurrentWeatherResponse,
    HourlyWeatherPointSchema,
    WeatherLabelSummary,
    WeatherPagedResponse,
)
from server.app.schemas.category import CategoryResponse
from server.app.models.category import Category
from server.app.typedefs.weather import WeatherRawPayload
from server.app.services.weather import (
    CompositeWeatherProvider,
    OpenMeteoProvider,
    OpenWeatherMapProvider,
    VN_TZ,
    WeatherCacheProtocol,
    WeatherProvider,
    find_weather_data_file,
    map_condition_to_code as _map_condition_to_code,
    parse_openweather_payload,
    parse_weather_payload,
    resolve_fallback_icon as _resolve_fallback_icon,
    resolve_season_for_weather,
    to_vn_datetime,
)

logger = logging.getLogger(__name__)


def _find_weather_data_file(*filenames: str) -> Optional[Path]:
    """Dò tìm tệp dữ liệu thời tiết qua các thư mục tổ tiên từ gốc repo."""
    return find_weather_data_file(*filenames, anchor=Path(__file__))


class WeatherService:
    _shared_http_client: Optional[httpx.AsyncClient] = None
    _weather_cache: FIFOTtlCache[Tuple[float, float], WeatherRawPayload] = FIFOTtlCache(
        maxsize=500, ttl_seconds=1200.0
    )

    @classmethod
    def get_shared_client(cls) -> httpx.AsyncClient:
        """Tái sử dụng HTTP client kết nối sẵn với OpenWeatherMap."""
        if cls._shared_http_client is None or cls._shared_http_client.is_closed:
            cls._shared_http_client = httpx.AsyncClient(timeout=5.0)
        return cls._shared_http_client

    @staticmethod
    def seed_weather_labels(db: Session) -> int:
        """Seed 15 nhãn ngữ cảnh thời tiết (0..14) vào bảng weather_labels (chuẩn 3NF)."""
        from server.app.core.weather_encoder import WEATHER_LABEL_NAMES
        from server.app.models.weather_label import WeatherLabel

        existing = {wl.id: wl for wl in db.scalars(select(WeatherLabel)).all()}
        added = 0
        for lbl_id, lbl_code in WEATHER_LABEL_NAMES.items():
            if lbl_id in existing:
                if existing[lbl_id].code != lbl_code:
                    existing[lbl_id].code = lbl_code
            else:
                db.add(
                    WeatherLabel(
                        id=lbl_id,
                        code=lbl_code,
                        name=lbl_code.replace("_", " ").title(),
                        is_active=True,
                    )
                )
                added += 1
        db.commit()
        return added

    @staticmethod
    def seed_default_weathers(db: Session) -> List[Weather]:
        """(Deprecated) Đã thay thế hoàn toàn bằng nạp mẫu thời tiết chuẩn."""
        # Tự động dọn sạch các mã thời tiết cũ nếu có
        db.execute(text("DELETE FROM weather WHERE code IN ('hot', 'rainy', 'cold', 'mild');"))
        db.commit()
        return []

    @staticmethod
    def get_weather_flat_json_path() -> Path:
        """Lấy đường dẫn tệp JSON chứa 96,000 mẫu thời tiết phẳng theo giờ (không chứa date)."""
        found = _find_weather_data_file("weather_4000_mau_so_flat_hourly.json")
        if found is not None:
            return found
        return WeatherService.get_weather_json_path()

    @staticmethod
    def get_weather_json_path() -> Path:
        """Lấy đường dẫn tệp JSON chứa mẫu thời tiết theo mùa."""
        found = _find_weather_data_file(
            "weather_4000_mau_so_2000_2025.json",
            "weather_400_mau_so_2000_2025.json",
        )
        if found is not None:
            return found
        return Path(__file__).resolve().parents[3] / "scripts" / "data" / "weather" / "weather_4000_mau_so_2000_2025.json"

    @staticmethod
    def seed_weather_patterns(db: Session, force: bool = False) -> int:
        """Tự động dọn dẹp các mẫu cũ và nạp/ghi đè 96,000 mẫu thời tiết phẳng (bỏ cột date, chỉ lấy hour) vào bảng weather."""
        from server.app.models.seed_meta import SeedMeta

        json_file = WeatherService.get_weather_flat_json_path()
        if not json_file.exists():
            logger.warning("[WeatherSeed] Không tìm thấy tệp JSON thời tiết tại: %s", json_file)
            return 0

        # 1. Luôn tự động dọn sạch các bản ghi thời tiết cũ (hot, rainy, cold, mild hoặc mẫu cũ chưa có định dạng _H)
        db.execute(text("DELETE FROM weather WHERE code IN ('hot', 'rainy', 'cold', 'mild') OR (code LIKE '%_PATTERN_%' AND code NOT LIKE '%_H__');"))

        seed_key = "weather_96000_flat_patterns_v1"
        existing_meta = db.get(SeedMeta, seed_key)
        pattern_count = db.scalar(select(func.count(Weather.id)).where(Weather.code.like("%_PATTERN_%"))) or 0
        labeled_count = (
            db.scalar(
                select(func.count(Weather.id)).where(
                    Weather.code.like("%_PATTERN_%"),
                    Weather.label.is_not(None),
                )
            )
            or 0
        )

        # Nếu đã có đủ 96000 mẫu có label và đã ghi nhận seed_key thì bỏ qua trừ khi force
        if not force and existing_meta and pattern_count == 96000 and labeled_count == 96000:
            db.commit()
            return 0

        try:
            with open(json_file, "r", encoding="utf-8") as f:
                patterns: List[dict] = json.load(f)
        except Exception as e:
            logger.error("[WeatherSeed] Lỗi khi đọc tệp %s: %s", json_file, e)
            return 0

        # Nạp theo lô 2000 bản ghi bằng Bulk Upsert PostgreSQL ON CONFLICT (code) DO UPDATE (tránh quá 65535 params)
        from server.app.core.weather_encoder import compute_weather_label
        from server.app.repositories.season_repository import SeasonRepository
        from server.app.services.season_service import SeasonService
        SeasonService(SeasonRepository(db)).seed_default_seasons()

        upserted_count = 0
        batch_size = 2000
        for i in range(0, len(patterns), batch_size):
            batch = patterns[i : i + batch_size]
            clean_batch = []
            for item in batch:
                # Xử lý parse created_at
                raw_created = item.get("created_at")
                if isinstance(raw_created, str):
                    try:
                        c_at = datetime.strptime(raw_created, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                    except Exception:
                        c_at = datetime.now(timezone.utc)
                elif isinstance(raw_created, datetime):
                    c_at = raw_created
                else:
                    c_at = datetime.now(timezone.utc)

                pat_code = item.get("pattern_code") or item.get("code")
                h = item.get("hour")
                # Chuẩn hóa code: nếu có hour thì code = f"{pat_code}_H{int(h):02d}", ngược lại dùng code sẵn có
                if h is not None and pat_code:
                    c_code = f"{pat_code}_H{int(h):02d}"
                else:
                    c_code = item.get("code") or pat_code

                precip_val = float(item.get("precipitation") or 0.0)
                w_code_val = int(item.get("weather_code") or 0)
                raw_lbl = item.get("label")
                lbl_val = (
                    int(raw_lbl)
                    if raw_lbl is not None
                    else compute_weather_label(
                        temperature=item.get("temperature"),
                        humidity=item.get("humidity"),
                        precipitation=precip_val,
                        condition=item.get("condition"),
                        season=item.get("season"),
                        hour=h,
                        weather_code=w_code_val,
                    )
                )

                clean_batch.append({
                    "id": item.get("id"),
                    "code": c_code,
                    "pattern_code": pat_code,
                    "hour": int(h) if h is not None else None,
                    "name": item["name"],
                    "description": item.get("description"),
                    "temperature": item.get("temperature"),
                    "humidity": item.get("humidity"),
                    "precipitation": precip_val,
                    "weather_code": w_code_val,
                    "condition": item.get("condition"),
                    "icon": item.get("icon"),
                    "season_id": {"spring": 1, "summer": 2, "autumn": 3, "winter": 4}.get((item.get("season") or "").lower(), 1),
                    "label": lbl_val,
                    "sort_order": item.get("sort_order", 0),
                    "is_active": item.get("is_active", True),
                    "created_at": c_at,
                })

            stmt = pg_insert(Weather).values(clean_batch)
            stmt = stmt.on_conflict_do_update(
                index_elements=[Weather.code],
                set_={
                    "pattern_code": stmt.excluded.pattern_code,
                    "hour": stmt.excluded.hour,
                    "name": stmt.excluded.name,
                    "description": stmt.excluded.description,
                    "temperature": stmt.excluded.temperature,
                    "humidity": stmt.excluded.humidity,
                    "precipitation": stmt.excluded.precipitation,
                    "weather_code": stmt.excluded.weather_code,
                    "condition": stmt.excluded.condition,
                    "icon": stmt.excluded.icon,
                    "season_id": stmt.excluded.season_id,
                    "label": stmt.excluded.label,
                    "sort_order": stmt.excluded.sort_order,
                    "is_active": stmt.excluded.is_active,
                },
            )
            db.execute(stmt)
            upserted_count += len(clean_batch)

        # Cập nhật marker SeedMeta
        db.merge(SeedMeta(key=seed_key, version=1))

        # Đồng bộ sequence auto-increment ID cho bảng weather
        try:
            db.execute(text("SELECT setval(pg_get_serial_sequence('weather', 'id'), COALESCE((SELECT MAX(id) FROM weather), 1), true);"))
        except Exception as seq_err:
            logger.debug("[WeatherSeed] Không cần cập nhật sequence hoặc DB không hỗ trợ: %s", seq_err)

        db.commit()
        logger.info("[WeatherSeed] Đã tự động nạp và ghi đè thành công %s mẫu thời tiết chuẩn vào database (không dùng cột date).", upserted_count)
        return upserted_count

    @staticmethod
    def get_all_weathers(
        db: Session,
        active_only: bool = True,
        pattern_code: Optional[str] = None,
        hour: Optional[int] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> List[Weather]:
        """Lấy danh sách các điều kiện thời tiết trong hệ thống."""
        stmt = select(Weather)
        if active_only:
            stmt = stmt.where(Weather.is_active.is_(True))
        if pattern_code:
            stmt = stmt.where(Weather.pattern_code == pattern_code.strip())
        if hour is not None:
            stmt = stmt.where(Weather.hour == hour)
        stmt = stmt.order_by(Weather.sort_order.asc(), Weather.id.asc())
        if limit is not None:
            stmt = stmt.offset(offset).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_weathers_paged(
        db: Session,
        active_only: bool = False,
        season: Optional[str] = None,
        label: Optional[int] = None,
        hour: Optional[int] = None,
        search: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> WeatherPagedResponse:
        """Truy vấn danh sách bản ghi thời tiết có lọc & phân trang từ server."""
        stmt = select(Weather)
        count_stmt = select(func.count(Weather.id))

        filters = []
        if active_only:
            filters.append(Weather.is_active.is_(True))
        if season:
            season_id_map = {"spring": 1, "summer": 2, "autumn": 3, "winter": 4, "all_year": 5}
            sid = season_id_map.get(season.strip().lower())
            if sid is not None:
                filters.append(Weather.season_id == sid)
            else:
                filters.append(Weather.season_id == -1)
        if label is not None:
            filters.append(Weather.label == label)
        if hour is not None:
            filters.append(Weather.hour == hour)
        if search and search.strip():
            kw = f"%{search.strip()}%"
            filters.append(
                or_(
                    Weather.code.ilike(kw),
                    Weather.pattern_code.ilike(kw),
                    Weather.name.ilike(kw),
                    Weather.condition.ilike(kw),
                )
            )

        for f in filters:
            stmt = stmt.where(f)
            count_stmt = count_stmt.where(f)

        total = int(db.scalar(count_stmt) or 0)
        items = list(
            db.scalars(
                stmt.order_by(Weather.id.asc()).offset(offset).limit(limit)
            ).all()
        )
        return WeatherPagedResponse(
            items=[WeatherResponse.model_validate(item) for item in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    @staticmethod
    def get_weather_labels_summary(db: Session) -> List[WeatherLabelSummary]:
        """Trả về thống kê 15 nhãn ngữ cảnh thời tiết (0..14) kèm nhóm món ăn gợi ý."""
        from server.app.core.weather_encoder import WEATHER_LABEL_NAMES
        from server.app.core.weather_food_rules import classify_food_categories

        # Metadata tiếng Việt + thông số đại diện để lấy nhóm món gợi ý từ rule engine
        label_meta = {
            0: ("Mưa to / Bão dông", "Lượng mưa ≥ 5.0mm hoặc dông bão", dict(temperature=24.0, humidity=92.0, precipitation=10.0, condition="HEAVY_RAIN", season="summer", hour=18)),
            1: ("Mưa vừa trời lạnh", "Mưa ≥ 1.0mm và nhiệt độ < 18°C", dict(temperature=15.0, humidity=88.0, precipitation=3.0, condition="MODERATE_RAIN", season="winter", hour=18)),
            2: ("Mưa vừa trời ấm", "Mưa ≥ 1.0mm và nhiệt độ ≥ 18°C", dict(temperature=25.0, humidity=88.0, precipitation=3.0, condition="MODERATE_RAIN", season="summer", hour=18)),
            3: ("Mưa phùn trời lạnh", "Mưa phùn (< 1.0mm) và nhiệt độ < 18°C", dict(temperature=15.0, humidity=88.0, precipitation=0.5, condition="LIGHT_DRIZZLE", season="spring", hour=12)),
            4: ("Mưa phùn nồm ẩm", "Mưa phùn (< 1.0mm) và nhiệt độ ≥ 18°C", dict(temperature=22.0, humidity=92.0, precipitation=0.5, condition="LIGHT_DRIZZLE", season="spring", hour=12)),
            5: ("Rét đậm", "Không mưa, nhiệt độ < 12°C", dict(temperature=10.0, humidity=70.0, precipitation=0.0, condition="CLOUDY", season="winter", hour=12)),
            6: ("Lạnh khô ráo", "Không mưa, 12–18°C, độ ẩm < 75%", dict(temperature=15.0, humidity=60.0, precipitation=0.0, condition="SUNNY", season="winter", hour=12)),
            7: ("Lạnh ẩm", "Không mưa, 12–18°C, độ ẩm ≥ 75%", dict(temperature=15.0, humidity=82.0, precipitation=0.0, condition="CLOUDY", season="winter", hour=12)),
            8: ("Mát mẻ dễ chịu", "Không mưa, 18–23°C, độ ẩm < 85%", dict(temperature=21.0, humidity=68.0, precipitation=0.0, condition="PARTLY_CLOUDY", season="autumn", hour=12)),
            9: ("Mát hơi ẩm", "Không mưa, 18–23°C, độ ẩm ≥ 85%", dict(temperature=21.0, humidity=88.0, precipitation=0.0, condition="CLOUDY", season="spring", hour=12)),
            10: ("Ấm áp dễ chịu", "Không mưa, 23–28°C, độ ẩm < 80%", dict(temperature=25.5, humidity=68.0, precipitation=0.0, condition="PARTLY_CLOUDY", season="autumn", hour=12)),
            11: ("Ấm oi ẩm", "Không mưa, 23–28°C, độ ẩm ≥ 80%", dict(temperature=26.0, humidity=85.0, precipitation=0.0, condition="CLOUDY", season="summer", hour=12)),
            12: ("Nắng nóng", "Không mưa, 28–33°C, khô hoặc nắng", dict(temperature=30.5, humidity=65.0, precipitation=0.0, condition="SUNNY", season="summer", hour=12)),
            13: ("Nóng hầm hập", "Không mưa, 28–33°C, độ ẩm ≥ 75%", dict(temperature=30.5, humidity=82.0, precipitation=0.0, condition="CLOUDY", season="summer", hour=12)),
            14: ("Nắng nóng gay gắt", "Không mưa, nhiệt độ ≥ 33°C", dict(temperature=35.5, humidity=65.0, precipitation=0.0, condition="SUNNY", season="summer", hour=13)),
        }

        rows = db.execute(
            select(Weather.label, func.count(Weather.id))
            .where(Weather.label.is_not(None))
            .group_by(Weather.label)
        ).all()
        counts = {int(lbl): int(cnt) for lbl, cnt in rows if lbl is not None}

        # Đọc cấu hình danh mục theo nhãn đã lưu trong bảng category_weather_labels (chuẩn 3NF)
        from server.app.models.weather_label import CategoryWeatherLabel

        links = list(db.scalars(select(CategoryWeatherLabel)).all())
        has_db_links = len(links) > 0
        db_cats_by_label: dict[int, List[int]] = {i: [] for i in WEATHER_LABEL_NAMES}
        for link in links:
            if link.weather_label_id in db_cats_by_label:
                db_cats_by_label[link.weather_label_id].append(link.category_id)

        result: List[WeatherLabelSummary] = []
        for idx, code in WEATHER_LABEL_NAMES.items():
            name_vi, criteria, sample_params = label_meta[idx]
            cat_ids = db_cats_by_label[idx] if has_db_links else classify_food_categories(**sample_params)
            result.append(
                WeatherLabelSummary(
                    label=idx,
                    code=code,
                    name_vi=name_vi,
                    criteria=criteria,
                    sample_count=counts.get(idx, 0),
                    recommended_category_ids=cat_ids,
                )
            )
        return result

    @staticmethod
    def set_label_category_link(
        db: Session,
        label: int,
        category_id: int,
        enabled: bool,
    ) -> List[int]:
        """Bật hoặc tắt liên kết giữa một nhãn thời tiết (0..14) và một danh mục món ăn."""
        from server.app.core.weather_encoder import WEATHER_LABEL_NAMES

        if label not in WEATHER_LABEL_NAMES:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Nhãn thời tiết {label} không hợp lệ (chỉ hỗ trợ 0..14).",
            )

        target_cat = db.get(Category, category_id)
        if not target_cat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy danh mục ID {category_id}.",
            )

        from server.app.models.weather_label import CategoryWeatherLabel

        WeatherService.seed_weather_labels(db)

        # Nếu nhãn chưa từng được cấu hình trong DB, khởi tạo theo rule mặc định trước khi sửa
        existing_for_label = list(
            db.scalars(
                select(CategoryWeatherLabel.category_id).where(CategoryWeatherLabel.weather_label_id == label)
            ).all()
        )
        if not existing_for_label:
            summary = next((s for s in WeatherService.get_weather_labels_summary(db) if s.label == label), None)
            default_ids = set(summary.recommended_category_ids if summary else [])
            for cid in default_ids:
                db.add(CategoryWeatherLabel(category_id=cid, weather_label_id=label))
            db.flush()

        existing_link = db.scalar(
            select(CategoryWeatherLabel).where(
                CategoryWeatherLabel.category_id == category_id,
                CategoryWeatherLabel.weather_label_id == label,
            )
        )
        if enabled:
            if not existing_link:
                db.add(CategoryWeatherLabel(category_id=category_id, weather_label_id=label))
        else:
            if existing_link:
                db.delete(existing_link)

        db.commit()
        updated_ids = list(
            db.scalars(
                select(CategoryWeatherLabel.category_id)
                .where(CategoryWeatherLabel.weather_label_id == label)
                .order_by(CategoryWeatherLabel.category_id.asc())
            ).all()
        )
        return updated_ids

    @staticmethod
    def get_weather_by_id(db: Session, weather_id: int) -> Weather:
        """Lấy chi tiết một trạng thái thời tiết."""
        w = db.get(Weather, weather_id)
        if not w:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy trạng thái thời tiết với ID {weather_id}.",
            )
        return w

    @staticmethod
    def create_weather(db: Session, data: WeatherCreate) -> Weather:
        """Tạo mới một trạng thái thời tiết."""
        code_clean = data.code.strip()
        stmt = select(Weather).where(Weather.code == code_clean)
        if db.scalar(stmt):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Mã trạng thái thời tiết '{code_clean}' đã tồn tại.",
            )

        if data.temperature is not None and not (-50.0 <= data.temperature <= 60.0):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nhiệt độ phải nằm trong khoảng -50°C đến 60°C.",
            )
        if data.humidity is not None and not (0.0 <= data.humidity <= 100.0):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Độ ẩm phải nằm trong khoảng 0% đến 100%.",
            )
        if data.hour is not None and not (0 <= data.hour <= 23):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Khung giờ phải nằm trong khoảng 0 đến 23.",
            )

        season_map = {"spring": 1, "summer": 2, "autumn": 3, "winter": 4, "all_year": 5}
        resolved_season_id = data.season_id if data.season_id else (
            season_map.get((data.season or "").strip().lower()) if data.season else None
        )

        w = Weather(
            code=code_clean,
            pattern_code=data.pattern_code.strip() if data.pattern_code else None,
            hour=data.hour,
            name=data.name.strip(),
            description=data.description.strip() if data.description else None,
            temperature=data.temperature,
            humidity=data.humidity,
            precipitation=data.precipitation if data.precipitation is not None else 0.0,
            weather_code=data.weather_code if data.weather_code is not None else 0,
            condition=data.condition.strip() if data.condition else None,
            icon=data.icon.strip() if data.icon else None,
            season_id=resolved_season_id,
            sort_order=data.sort_order,
            is_active=data.is_active,
        )
        db.add(w)
        db.commit()
        db.refresh(w)
        return w

    @staticmethod
    def update_weather(db: Session, weather_id: int, data: WeatherUpdate) -> Weather:
        """Cập nhật thông tin cấu hình một trạng thái thời tiết."""
        w = db.get(Weather, weather_id)
        if not w:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy trạng thái thời tiết với ID {weather_id}.",
            )

        update_dict = data.model_dump(exclude_unset=True)
        if "season" in update_dict:
            s_val = update_dict.pop("season")
            s_clean = str(s_val).strip().lower() if s_val is not None else ""
            if s_clean and "season_id" not in update_dict:
                season_map = {"spring": 1, "summer": 2, "autumn": 3, "winter": 4, "all_year": 5}
                mapped_id = season_map.get(s_clean)
                if mapped_id is None:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail=f"Mùa '{s_val}' không hợp lệ (chỉ chấp nhận: spring, summer, autumn, winter, all_year).",
                    )
                update_dict["season_id"] = mapped_id
        for key, val in update_dict.items():
            if val is not None and isinstance(val, str):
                setattr(w, key, val.strip())
            else:
                setattr(w, key, val)

        if w.temperature is not None and not (-50.0 <= w.temperature <= 60.0):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nhiệt độ phải nằm trong khoảng -50°C đến 60°C.",
            )

        if w.humidity is not None and not (0.0 <= w.humidity <= 100.0):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Độ ẩm phải nằm trong khoảng 0% đến 100%.",
            )

        if w.hour is not None and not (0 <= w.hour <= 23):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Khung giờ phải nằm trong khoảng 0 đến 23.",
            )

        db.add(w)
        db.commit()
        db.refresh(w)
        return w

    @staticmethod
    def delete_weather(db: Session, weather_id: int) -> None:
        """Xoá một trạng thái thời tiết khỏi hệ thống."""
        w = db.get(Weather, weather_id)
        if not w:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy trạng thái thời tiết với ID {weather_id}.",
            )
        db.delete(w)
        db.commit()

    @staticmethod
    def map_condition_to_code(
        temp: float,
        condition_main: Optional[str] = None,
        description: Optional[str] = None,
        weather_id: Optional[int] = None,
    ) -> str:
        """Ánh xạ điều kiện thời tiết thực tế về 4 mã hệ thống: rainy, cold, hot, mild."""
        return _map_condition_to_code(
            temp=temp,
            condition_main=condition_main,
            description=description,
            weather_id=weather_id,
        )

    @staticmethod
    async def fetch_current_weather(
        db: Session,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        client: Optional[httpx.AsyncClient] = None,
        use_cache: Optional[bool] = None,
        now: Optional[datetime] = None,
        provider: Optional[WeatherProvider] = None,
        cache: Optional[WeatherCacheProtocol] = None,
    ) -> CurrentWeatherResponse:
        """
        Lấy thông tin thời tiết thời gian thực (ưu tiên Open-Meteo không cần key + dự báo theo giờ,
        tự động dự phòng sang OpenWeatherMap nếu cấu hình key).
        - Mặc định tọa độ là Học viện Nông nghiệp Việt Nam (HVNN Gia Lâm, Hà Nội).
        - Hỗ trợ Dependency Injection cho `provider` (WeatherProvider) và `cache` (WeatherCacheProtocol).
        - Nếu mọi API gặp sự cố, tự động fallback an toàn mà không làm sập request.
        """
        actual_lat = lat if lat is not None else settings.DEFAULT_WEATHER_LAT
        actual_lon = lon if lon is not None else settings.DEFAULT_WEATHER_LON

        active_cache: WeatherCacheProtocol = cache if cache is not None else WeatherService._weather_cache
        active_provider: Optional[WeatherProvider] = provider
        if active_provider is None:
            client_factory = (lambda: client) if client is not None else WeatherService.get_shared_client
            providers: List[WeatherProvider] = []
            if getattr(settings, "WEATHER_USE_OPEN_METEO", True):
                providers.append(
                    OpenMeteoProvider(
                        base_url=settings.OPENMETEO_BASE_URL,
                        client_factory=client_factory,
                        timeout=settings.OPENMETEO_TIMEOUT_SECONDS,
                    )
                )
            api_key = settings.OPENWEATHERMAP_API_KEY.strip()
            if api_key:
                providers.append(
                    OpenWeatherMapProvider(
                        api_key=api_key,
                        base_url=settings.OPENWEATHERMAP_BASE_URL,
                        client_factory=client_factory,
                    )
                )
            if len(providers) == 1:
                active_provider = providers[0]
            elif len(providers) > 1:
                active_provider = CompositeWeatherProvider(providers)

        data: Optional[WeatherRawPayload] = None
        is_live = False

        if active_provider is not None:
            should_use_cache = (client is None and provider is None) if use_cache is None else use_cache
            cache_key = (round(actual_lat, 2), round(actual_lon, 2))
            cached_data = active_cache.get(cache_key) if should_use_cache else None
            if cached_data is not None:
                data = cached_data
                is_live = True
            else:
                fetched = await active_provider.fetch_raw(actual_lat, actual_lon)
                if fetched is not None:
                    data = fetched
                    if should_use_cache:
                        active_cache.set(cache_key, data)
                    is_live = True

        reading = parse_weather_payload(
            data,
            now=now,
            default_location_name=settings.DEFAULT_WEATHER_LOCATION_NAME,
            is_live=is_live,
        )
        temp = reading.temperature
        feels_like = reading.feels_like
        humidity = reading.humidity
        precipitation = reading.precipitation
        w_id = reading.weather_id
        condition = reading.condition
        desc = reading.description
        icon_code = reading.icon_code
        location_name = reading.location_name
        icon_url = reading.icon_url
        is_live = reading.is_live

        # Xác định nhóm mùa và tìm mẫu thời tiết trong 96000 mẫu phù hợp nhất (kết hợp nhiệt độ, độ ẩm, lượng mưa, giờ VN)
        now_dt = to_vn_datetime(now)
        current_hour = now_dt.hour
        target_season, target_season_id = resolve_season_for_weather(now_dt.month, temp)

        # Chuẩn hóa trạng thái API về cụm từ chuẩn DB (SUNNY, CLOUDY, SLIGHT_RAIN...) rồi suy ra mã nhãn số `label` (0..14)
        from server.app.core.weather_encoder import (
            get_weather_label_name,
            normalize_to_db_condition,
            predict_weather_label,
        )

        db_condition = normalize_to_db_condition(
            condition=condition,
            description=desc,
            weather_id=w_id,
            precipitation=precipitation,
        )
        predicted_label = predict_weather_label(
            temperature=temp,
            humidity=float(humidity),
            precipitation=precipitation,
            condition=db_condition,
            season=target_season,
            hour=current_hour,
            weather_code=w_id,
        )

        weighted_distance = (
            func.abs(func.coalesce(Weather.temperature, temp) - temp) * 2.0
            + func.abs(func.coalesce(Weather.humidity, float(humidity)) - float(humidity)) * 0.15
            + func.abs(func.coalesce(Weather.precipitation, 0.0) - precipitation) * 1.5
            + func.abs(func.coalesce(Weather.hour, current_hour) - current_hour) * 0.25
        )

        # Ưu tiên khớp bản ghi Weather trong đúng cụm `Weather.label == predicted_label` & mùa mục tiêu
        stmt_cluster_season = (
            select(Weather)
            .where(Weather.label == predicted_label, Weather.season_id == target_season_id)
            .order_by(weighted_distance, Weather.id)
            .limit(1)
        )
        matched_weather = db.scalars(stmt_cluster_season).first()
        if not matched_weather:
            matched_weather = db.scalars(
                select(Weather)
                .where(Weather.label == predicted_label)
                .order_by(weighted_distance, Weather.id)
                .limit(1)
            ).first()

        stmt_pattern = (
            select(Weather)
            .where(Weather.season_id == target_season_id)
            .order_by(weighted_distance, Weather.id)
            .limit(1)
        )
        if not matched_weather:
            matched_weather = db.scalars(stmt_pattern).first()
        if not matched_weather:
            matched_weather = db.scalars(
                select(Weather).order_by(weighted_distance, Weather.id).limit(1)
            ).first()

        if not matched_weather:
            WeatherService.seed_weather_patterns(db)
            matched_weather = (
                db.scalars(select(Weather).where(Weather.label == predicted_label).order_by(weighted_distance, Weather.id).limit(1)).first()
                or db.scalars(stmt_pattern).first()
                or db.scalars(select(Weather).order_by(Weather.id).limit(1)).first()
            )

        effective_label = (
            matched_weather.label
            if (matched_weather is not None and matched_weather.label is not None)
            else predicted_label
        )
        effective_label_name = get_weather_label_name(effective_label)

        recommended_categories: List[CategoryResponse] = []
        try:
            cats: List[Category] = []
            has_db_links = False
            if effective_label is not None:
                from server.app.models.weather_label import CategoryWeatherLabel

                has_db_links = db.scalar(select(CategoryWeatherLabel.category_id).limit(1)) is not None
                cats = list(
                    db.scalars(
                        select(Category)
                        .join(CategoryWeatherLabel, CategoryWeatherLabel.category_id == Category.id)
                        .where(CategoryWeatherLabel.weather_label_id == effective_label)
                        .order_by(Category.display_order.asc(), Category.id.asc())
                    ).all()
                )
            if not cats and not has_db_links:
                from server.app.core.weather_food_rules import classify_food_categories

                cat_ids = classify_food_categories(
                    temperature=temp,
                    hour=current_hour,
                    precipitation=precipitation,
                    condition=db_condition,
                    season=target_season,
                    humidity=float(humidity),
                    weather_code=w_id,
                )
                cats = list(db.scalars(select(Category).where(Category.id.in_(cat_ids))).all())
                if not cats:
                    cats = list(db.scalars(select(Category).limit(5)).all())
            recommended_categories = [CategoryResponse.model_validate(c) for c in cats]
        except Exception as e:
            logger.debug("Chưa có danh mục cho weather label %s: %s", effective_label, e)

        return CurrentWeatherResponse(
            temperature=round(temp, 1),
            feels_like=round(feels_like, 1) if feels_like is not None else None,
            humidity=humidity,
            precipitation=round(precipitation, 2) if precipitation is not None else None,
            precipitation_probability=reading.precipitation_probability,
            wind_speed_kmh=reading.wind_speed_kmh,
            uv_index=reading.uv_index,
            cloud_cover=reading.cloud_cover,
            condition=condition,
            description=desc,
            icon=icon_code,
            icon_url=icon_url,
            latitude=actual_lat,
            longitude=actual_lon,
            location_name=location_name,
            db_condition=db_condition,
            weather_label=effective_label,
            weather_label_name=effective_label_name,
            matched_weather=WeatherResponse.model_validate(matched_weather) if matched_weather else None,
            recommended_categories=recommended_categories,
            is_live=is_live,
            provider=reading.provider,
            hourly_forecast=[
                HourlyWeatherPointSchema(
                    time=pt.time,
                    temperature=pt.temperature,
                    precipitation_probability=pt.precipitation_probability,
                    precipitation=pt.precipitation,
                    weather_code=pt.weather_code,
                    description=pt.description,
                    icon_url=f"https://openweathermap.org/img/wn/{pt.icon_code}@2x.png" if pt.icon_code else None,
                    uv_index=pt.uv_index,
                )
                for pt in reading.hourly_forecast
            ],
        )
