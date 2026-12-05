from typing import List, Optional
from urllib.parse import urlsplit
from fastapi import HTTPException, status
from sqlalchemy import select, func, literal, Float, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload
from geoalchemy2 import Geography

from server.app.core.url_validation import (
    canonical_image_url_key,
    public_restaurant_image,
    validate_restaurant_image_url,
)
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.schemas.restaurant import RestaurantCreate, RestaurantUpdate
from server.app.services.image_upload_service import (
    ImageUploadService,
    RESTAURANT_UPLOAD_PROFILE,
)


# Lớp nghiệp vụ quản lý cơ sở ẩm thực và xử lý truy vấn không gian PostGIS
class RestaurantService:
    @staticmethod
    def _populate_dish_count(db: Session, restaurant: Restaurant) -> None:
        """Gán số lượng món ăn thực tế cho instance Restaurant sau khi commit/refresh."""
        restaurant.dish_count = (
            db.scalar(select(func.count(Dish.id)).where(Dish.restaurant_id == restaurant.id))
            or 0
        )

    @staticmethod
    def _raise_duplicate_image_conflict(conflict_type: str, conflict_id: int) -> None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "URL ảnh này đã được sử dụng bởi một quán ăn hoặc món ăn khác (Zero-Duplicate Image Policy).",
                "code": "IMAGE_URL_DUPLICATE",
                "conflict_type": conflict_type,
                "conflict_id": conflict_id,
            },
        )

    @staticmethod
    def _ensure_unique_image_url(
        db: Session,
        image_url: Optional[str],
        exclude_restaurant_id: Optional[int] = None,
    ) -> None:
        """Kiểm tra URL ảnh quán không trùng với quán khác hoặc món ăn khác (DEC-025)."""
        if not image_url:
            return
        target_key = canonical_image_url_key(image_url)
        host = (urlsplit(image_url).hostname or "").strip()

        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            db.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
                {"lock_key": f"img:{target_key}"},
            )

        rest_stmt = select(Restaurant.id, Restaurant.image_url).where(Restaurant.image_url.is_not(None))
        if host:
            rest_stmt = rest_stmt.where(Restaurant.image_url.ilike(f"%{host}%"))
        if exclude_restaurant_id is not None:
            rest_stmt = rest_stmt.where(Restaurant.id != exclude_restaurant_id)
        for rid, existing_url in db.execute(rest_stmt).all():
            if existing_url and canonical_image_url_key(existing_url) == target_key:
                RestaurantService._raise_duplicate_image_conflict("restaurant", rid)

        dish_stmt = select(Dish.id, Dish.image_url).where(Dish.image_url.is_not(None))
        if host:
            dish_stmt = dish_stmt.where(Dish.image_url.ilike(f"%{host}%"))
        for did, existing_url in db.execute(dish_stmt).all():
            if existing_url and canonical_image_url_key(existing_url) == target_key:
                RestaurantService._raise_duplicate_image_conflict("dish", did)

    # Tạo mới một cơ sở ẩm thực trong hệ thống kèm trạng thái hoạt động mặc định
    @staticmethod
    def create_restaurant(
        db: Session,
        data: RestaurantCreate,
    ) -> Restaurant:
        """Tạo một quán ăn mới trong hệ thống."""
        image_url = data.image_url.strip() if data.image_url else None
        RestaurantService._ensure_unique_image_url(db=db, image_url=image_url)

        # 1. Khởi tạo thực thể quán ăn từ dữ liệu đầu vào
        restaurant = Restaurant(
            name=data.name.strip(),
            address=data.address.strip(),
            latitude=data.latitude,
            longitude=data.longitude,
            phone=data.phone.strip() if data.phone else None,
            description=data.description.strip() if data.description else None,
            image_url=image_url,
            open_time=data.open_time,
            close_time=data.close_time,
            service_licenses=data.service_licenses,
            is_sponsor=data.is_sponsor,
            rating=data.rating,
            admin_rating=data.admin_rating,
            maps_url=data.maps_url,
            is_active=True,
        )
        # 2. Lưu vào CSDL và làm mới dữ liệu
        db.add(restaurant)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            if "uq_restaurants_image_url" in str(exc):
                RestaurantService._raise_duplicate_image_conflict("restaurant", 0)
            raise
        db.refresh(restaurant)
        return restaurant

    # Lấy thông tin chi tiết của một quán ăn theo mã định danh ID
    @staticmethod
    def get_restaurant_by_id(
        db: Session,
        restaurant_id: int,
    ) -> Restaurant:
        """Lấy thông tin chi tiết của 1 quán ăn theo ID."""
        # 1. Truy vấn quán ăn theo ID
        restaurant = db.get(Restaurant, restaurant_id)
        # 2. Báo lỗi 404 nếu không tìm thấy
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )
        return restaurant

    # Cập nhật thông tin chi tiết cơ sở ẩm thực
    @staticmethod
    def update_restaurant(
        db: Session,
        restaurant_id: int,
        data: RestaurantUpdate,
    ) -> Restaurant:
        """Cập nhật thông tin quán ăn."""
        # 1. Khóa dòng quán ăn cần sửa
        restaurant = db.scalars(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        ).first()
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        # 2. Cập nhật các trường được truyền
        update_data = data.model_dump(exclude_unset=True)
        image_field_updated = "image_url" in update_data
        old_image_url = restaurant.image_url

        if image_field_updated:
            new_image_url = update_data["image_url"]
            same_image = new_image_url == old_image_url or (
                bool(new_image_url)
                and bool(old_image_url)
                and canonical_image_url_key(new_image_url)
                == canonical_image_url_key(old_image_url)
            )
            if not same_image:
                RestaurantService._ensure_unique_image_url(
                    db=db,
                    image_url=new_image_url,
                    exclude_restaurant_id=restaurant_id,
                )

        for key, value in update_data.items():
            if isinstance(value, str):
                value = value.strip()
            setattr(restaurant, key, value)

        # 3. Commit lưu thay đổi
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            if "uq_restaurants_image_url" in str(exc):
                RestaurantService._raise_duplicate_image_conflict("restaurant", 0)
            raise
        db.refresh(restaurant)

        if image_field_updated and old_image_url and old_image_url != restaurant.image_url:
            ImageUploadService.cleanup_managed_image_url(
                old_image_url, profile=RESTAURANT_UPLOAD_PROFILE
            )
        RestaurantService._populate_dish_count(db, restaurant)
        return restaurant

    @staticmethod
    def set_restaurant_image(
        db: Session,
        restaurant_id: int,
        image_url: Optional[str],
    ) -> Restaurant:
        """Cập nhật image_url của quán ăn trong transaction có khóa hàng (SELECT ... FOR UPDATE)."""
        restaurant = db.scalars(
            select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
        ).first()
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        try:
            normalized_url = validate_restaurant_image_url(image_url)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        old_image_url = restaurant.image_url
        restaurant.image_url = normalized_url
        try:
            db.commit()
            db.refresh(restaurant)
        except Exception:
            db.rollback()
            raise

        if old_image_url and old_image_url != image_url:
            ImageUploadService.cleanup_managed_image_url(
                old_image_url, profile=RESTAURANT_UPLOAD_PROFILE
            )
        RestaurantService._populate_dish_count(db, restaurant)
        return restaurant

    # Xoá cơ sở quán ăn khỏi hệ thống
    @staticmethod
    def delete_restaurant(
        db: Session,
        restaurant_id: int,
    ) -> bool:
        """Xoá một quán ăn."""
        # 1. Tìm quán ăn theo ID
        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
            )

        # 2. Xoá khỏi database
        db.delete(restaurant)
        db.commit()
        return True

    # Lấy danh sách toàn bộ quán ăn đang hoạt động phục vụ hiển thị bản đồ
    @staticmethod
    def get_all_active_restaurants(
        db: Session,
        skip: int = 0,
        limit: Optional[int] = None,
        active_only: bool = True,
    ) -> List[Restaurant]:
        """Lấy danh sách các quán ăn công khai cho khách hàng và bản đồ (không giới hạn nếu limit là None hoặc <= 0)."""
        # 1. Khởi tạo truy vấn danh sách quán ăn theo phân trang kèm eager load dishes để lấy dish_count không bị N+1
        stmt = (
            select(Restaurant)
            .options(selectinload(Restaurant.dishes))
            .order_by(Restaurant.id.desc())
            .offset(skip)
        )
        # 2. Áp dụng bộ lọc trạng thái hoạt động nếu yêu cầu
        if active_only:
            stmt = stmt.where(Restaurant.is_active.is_(True))
        if limit is not None and limit > 0:
            stmt = stmt.limit(limit)
        # 3. Trả về danh sách kết quả
        return list(db.scalars(stmt).all())

    # Tìm kiếm các quán ăn trong bán kính radius_km sử dụng không gian PostGIS ST_DWithin
    @staticmethod
    def get_nearby_restaurants(
        db: Session,
        lat: float,
        lon: float,
        radius_km: float = 2.0,
        active_only: bool = True,
        min_results: int = 5,
        max_fallback_km: float = 10.0,
        auto_expand: bool = True,
    ) -> List[dict]:
        """
        Tìm kiếm các quán ăn trong bán kính radius_km sử dụng hàm PostGIS ST_DWithin.
        Tự động tính khoảng cách thực tế (mét và km) và sắp xếp từ gần đến xa qua ST_Distance.
        """
        # 1. Tạo điểm toạ độ địa lý người dùng WGS84
        user_point = func.ST_SetSRID(func.ST_MakePoint(literal(lon, Float), literal(lat, Float)), 4326).cast(Geography)
        # 2. Tạo biểu thức tính khoảng cách bằng ST_Distance
        distance_meters_expr = func.ST_Distance(Restaurant.location, user_point).label("distance_meters")

        # 3. Hàm nội bộ truy vấn quán trong phạm vi bán kính
        def _query_within_radius(r_km: float):
            query = select(
                Restaurant,
                distance_meters_expr,
            ).where(
                func.ST_DWithin(Restaurant.location, user_point, r_km * 1000.0)
            )
            if active_only:
                query = query.where(Restaurant.is_active.is_(True))
            query = query.order_by(distance_meters_expr.asc())
            return db.execute(query).all()

        # 4. Truy vấn nấc ban đầu theo bán kính chỉ định (mặc định 2.0km)
        records = _query_within_radius(radius_km)
        is_fallback = False
        applied_radius_km = radius_km

        # 5. Cơ chế Hybrid Fallback: nếu ít hơn min_results quán và bật auto_expand
        if auto_expand and len(records) < min_results and radius_km < max_fallback_km:
            fallback_steps = [s for s in [5.0, max_fallback_km] if s > radius_km]
            for step_km in fallback_steps:
                expanded_records = _query_within_radius(step_km)
                if len(expanded_records) > len(records):
                    records = expanded_records
                    is_fallback = True
                    applied_radius_km = step_km
                    if len(records) >= min_results:
                        break

        # 6. Đóng gói danh sách kết quả kèm khoảng cách, metadata và đầy đủ thông tin định danh / thẩm định
        results = []
        for restaurant, dist_m in records:
            data = {
                "id": restaurant.id,
                "name": restaurant.name,
                "address": restaurant.address,
                "latitude": restaurant.latitude,
                "longitude": restaurant.longitude,
                "phone": restaurant.phone,
                "description": restaurant.description,
                "image_url": public_restaurant_image(restaurant.image_url),
                "open_time": restaurant.open_time,
                "close_time": restaurant.close_time,
                "service_licenses": restaurant.service_licenses or [],
                "is_sponsor": restaurant.is_sponsor,
                "rating": restaurant.rating,
                "admin_rating": restaurant.admin_rating,
                "maps_url": restaurant.maps_url,
                "coords_source": restaurant.coords_source,
                "reviews_count": restaurant.reviews_count or 0,
                "is_open": restaurant.is_open,
                "open_status": restaurant.open_status,
                "open_status_raw": restaurant.open_status_raw,
                "is_active": restaurant.is_active,
                "closure_reports_count": getattr(restaurant, "closure_reports_count", 0),
                "is_closure_highlighted": getattr(restaurant, "is_closure_highlighted", False),
                "created_at": restaurant.created_at,
                "distance_meters": round(float(dist_m), 1),
                "distance_km": round(float(dist_m) / 1000.0, 2),
                "applied_radius_km": applied_radius_km,
                "is_fallback": is_fallback,
            }
            results.append(data)
        return results

    # Tính khoảng cách đường chim bay từ vị trí người dùng đến một quán ăn cụ thể
    @staticmethod
    def calculate_distance_to_restaurant(
        db: Session,
        restaurant_id: int,
        lat: float,
        lon: float,
    ) -> dict:
        """Tính khoảng cách từ toạ độ người dùng đến quán ăn cụ thể sử dụng PostGIS."""
        # 1. Lấy thông tin quán ăn
        restaurant = RestaurantService.get_restaurant_by_id(db=db, restaurant_id=restaurant_id)
        # 2. Tạo điểm toạ độ và truy vấn khoảng cách ST_Distance
        user_point = func.ST_SetSRID(func.ST_MakePoint(literal(lon, Float), literal(lat, Float)), 4326).cast(Geography)
        stmt = select(func.ST_Distance(Restaurant.location, user_point)).where(Restaurant.id == restaurant_id)
        dist_m = db.scalar(stmt)
        if dist_m is None:
            dist_m = 0.0
        # 3. Trả về kết quả khoảng cách
        return {
            "restaurant_id": restaurant_id,
            "restaurant_name": restaurant.name,
            "distance_meters": round(float(dist_m), 1),
            "distance_km": round(float(dist_m) / 1000.0, 2),
        }
