from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status, File, UploadFile, Request
from sqlalchemy.orm import Session

from server.app.core.auth import AuthPrincipal, require_admin
from server.app.db.session import get_db
from server.app.schemas.admin import (
    SystemStatsResponse,
    BehaviorStatisticsResponse,
    TopRestaurantStatItem,
    InteractionDistributionItem,
    AdminUserItem,
    RestaurantStatusUpdate,
    UserStatusUpdate,
    AdminActionResponse,
    AdminTagItem,
    AdminTagCreate,
    AdminTagUpdate,
    AdminTagActionResponse,
)
from server.app.typedefs.admin import ImageUploadResultDict
from server.app.schemas.restaurant import RestaurantCreate, RestaurantResponse, RestaurantUpdate
from server.app.schemas.service_license import (
    ServiceLicenseDeleteResponse,
    ServiceLicenseTypeCreate,
    ServiceLicenseTypeResponse,
    ServiceLicenseTypeUpdate,
)
from server.app.schemas.algorithm_config import AlgorithmConfigPayload, AlgorithmConfigResponse
from server.app.services.admin_service import AdminService
from server.app.services.algorithm_config_service import AlgorithmConfigService
from server.app.services.restaurant_service import RestaurantService
from server.app.services.service_license_service import ServiceLicenseService
from server.app.services.image_upload_service import ImageUploadService

router = APIRouter(dependencies=[Depends(require_admin)])


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/admin/restaurants?skip=0&limit=20&active_only=false
# Headers: (Không yêu cầu)
# Đầu vào (Query Params):
#   - skip        : 0      (int, default: 0)
#   - limit       : 20     (int, tuỳ chọn)
#   - active_only : false  (bool, default: false)
# Status Code gợi ý:
#   - 200 OK                   : Lấy danh sách toàn bộ quán ăn thành công
#   - 422 Unprocessable Content: Tham số query không hợp lệ
@router.get(
    "/restaurants",
    response_model=List[RestaurantResponse],
    summary="Lấy danh sách toàn bộ Quán ăn dành cho Admin (bao gồm cả quán tạm dừng)",
)
def get_all_restaurants_for_admin(
    skip: int = Query(0, ge=0, description="Số lượng bản ghi bỏ qua"),
    limit: Optional[int] = Query(None, description="Số lượng bản ghi tối đa (mặc định: None - lấy tất cả cho Admin)"),
    active_only: bool = Query(False, description="Chỉ lấy quán đang hoạt động"),
    db: Session = Depends(get_db),
) -> List[RestaurantResponse]:
    # Truy vấn danh sách toàn bộ quán từ cơ sở dữ liệu
    return RestaurantService.get_all_active_restaurants(
        db=db, skip=skip, limit=limit, active_only=active_only
    )


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/admin/restaurants
# Headers:
#   Content-Type: application/json
# Đầu vào (Body raw JSON):
# {
#   "name": "Quán Phở Bò Gia Truyền",          // string (bắt buộc)
#   "address": "Số 12 Ngô Xuân Quảng, Hà Nội",  // string (bắt buộc)
#   "latitude": 21.00512,                       // float (-90 đến 90, bắt buộc)
#   "longitude": 105.93245,                     // float (-180 đến 180, bắt buộc)
#   "phone": "0912345678",                      // string (tuỳ chọn)
#   "opening_time": "06:00",                    // string HH:MM (tuỳ chọn)
#   "closing_time": "22:00",                    // string HH:MM (tuỳ chọn)
#   "price_min": 35000,                         // int (tuỳ chọn)
#   "price_max": 60000                          // int (tuỳ chọn)
# }
# Status Code gợi ý:
#   - 201 Created              : Tạo mới quán ăn thành công
#   - 422 Unprocessable Content: Thiếu tên quán hoặc toạ độ ngoài phạm vi
@router.post(
    "/restaurants",
    response_model=RestaurantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Admin tạo quán ăn mới",
)
def create_restaurant_as_admin(
    payload: RestaurantCreate,
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    # Gọi service tạo mới quán ăn với quyền admin
    return RestaurantService.create_restaurant(db=db, data=payload)


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/admin/stats
# Headers: (Không yêu cầu)
# Đầu vào: Không có
# Status Code gợi ý:
#   - 200 OK: Lấy thống kê hệ thống thành công (total_restaurants, total_dishes, ...)
@router.get(
    "/stats",
    response_model=SystemStatsResponse,
    summary="Thống kê tổng quan toàn hệ thống (Dành cho Admin Dashboard)",
)
def get_system_stats(db: Session = Depends(get_db)) -> SystemStatsResponse:
    # 1. Thu thập số liệu thống kê qua AdminService
    stats = AdminService.get_system_stats(db=db)
    # 2. Đóng gói vào SystemStatsResponse
    return SystemStatsResponse(**stats)


@router.get(
    "/statistics/overview",
    response_model=SystemStatsResponse,
    summary="API Thống kê tổng quan toàn hệ thống",
)
def get_statistics_overview(db: Session = Depends(get_db)) -> SystemStatsResponse:
    stats = AdminService.get_system_stats(db=db)
    return SystemStatsResponse(**stats)


@router.get(
    "/statistics/behavior",
    response_model=BehaviorStatisticsResponse,
    summary="API Phân tích hành vi người dùng từ bảng user_history",
)
def get_statistics_behavior(db: Session = Depends(get_db)) -> BehaviorStatisticsResponse:
    behavior = AdminService.get_behavior_statistics(db=db)
    return BehaviorStatisticsResponse(
        top_route_restaurants=[TopRestaurantStatItem(**it) for it in behavior["top_route_restaurants"]],
        top_viewed_restaurants=[TopRestaurantStatItem(**it) for it in behavior["top_viewed_restaurants"]],
        by_time_slot=[InteractionDistributionItem(**it) for it in behavior["by_time_slot"]],
        by_weather=[InteractionDistributionItem(**it) for it in behavior["by_weather"]],
    )


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/admin/users
# Headers: (Không yêu cầu)
# Đầu vào: Không có
# Status Code gợi ý:
#   - 200 OK: Lấy danh sách toàn bộ người dùng thành công
@router.get(
    "/users",
    response_model=List[AdminUserItem],
    summary="Lấy danh sách toàn bộ người dùng / Thực khách (Dành cho Admin)",
)
def get_all_users(
    skip: int = Query(0, ge=0, description="Số lượng bản ghi bỏ qua"),
    limit: int = Query(100, ge=1, le=1000, description="Số lượng bản ghi tối đa (mặc định: 100, tối đa: 1000)"),
    db: Session = Depends(get_db),
) -> List[AdminUserItem]:
    # Truy vấn danh sách người dùng có phân trang
    return AdminService.get_all_users(db=db, skip=skip, limit=limit)


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/admin/users/1
# Headers: (Không yêu cầu)
# Đầu vào (Path Param):
#   - user_id: 1 (int, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Xoá người dùng thành công
#   - 404 Not Found            : Không tìm thấy người dùng với ID tương ứng
#   - 422 Unprocessable Content: ID không phải số nguyên
@router.delete(
    "/users/{user_id}",
    response_model=AdminActionResponse,
    status_code=status.HTTP_200_OK,
    summary="Xóa Người dùng theo quyền Admin",
)
def delete_user_as_admin(
    user_id: int = Path(..., description="ID người dùng"),
    db: Session = Depends(get_db),
) -> AdminActionResponse:
    success = AdminService.delete_user_as_admin(db=db, user_id=user_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy người dùng với ID {user_id}.",
        )
    return AdminActionResponse(message="Đã xóa người dùng thành công.", user_id=user_id)


@router.patch(
    "/users/{user_id}/status",
    response_model=AdminUserItem,
    status_code=status.HTTP_200_OK,
    summary="Khóa hoặc mở khóa tài khoản người dùng (active | banned)",
)
def update_user_status(
    user_id: int = Path(..., description="ID người dùng"),
    status_in: UserStatusUpdate = ...,
    db: Session = Depends(get_db),
) -> AdminUserItem:
    user = AdminService.update_user_status(db=db, user_id=user_id, status_val=status_in.status)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy người dùng với ID {user_id}.",
        )
    return user


# [POSTMAN GUIDE]
# PATCH http://localhost:8001/api/v1/admin/restaurants/1/status
# Headers:
#   Content-Type: application/json
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "is_active": false  // bool (bắt buộc)
# }
# Status Code gợi ý:
#   - 200 OK                   : Cập nhật trạng thái quán ăn thành công
#   - 404 Not Found            : Không tìm thấy quán ăn
#   - 422 Unprocessable Content: Sai kiểu dữ liệu
@router.patch(
    "/restaurants/{restaurant_id}/status",
    response_model=RestaurantResponse,
    summary="Bật / Tắt trạng thái hoạt động của Quán ăn theo quyền Admin",
)
def toggle_restaurant_status(
    restaurant_id: int = Path(..., description="ID quán ăn"),
    status_in: RestaurantStatusUpdate = ...,
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    # 1. Gọi service cập nhật cờ is_active
    restaurant = AdminService.update_restaurant_status(
        db=db, restaurant_id=restaurant_id, is_active=status_in.is_active
    )
    # 2. Xử lý trường hợp không tìm thấy quán ăn
    if not restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
        )
    # 3. Trả về thông tin quán ăn sau khi đổi trạng thái
    return restaurant


# [POSTMAN GUIDE]
# PUT http://localhost:8001/api/v1/admin/restaurants/1
# Headers:
#   Content-Type: application/json
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "name": "Quán Phở Bò Gia Truyền (Đổi tên)",  // string (tuỳ chọn)
#   "address": "Số 15 Ngô Xuân Quảng, Hà Nội",   // string (tuỳ chọn)
#   "latitude": 21.00550,                        // float (tuỳ chọn)
#   "longitude": 105.93280,                      // float (tuỳ chọn)
#   "is_active": true                            // bool (tuỳ chọn)
# }
# Status Code gợi ý:
#   - 200 OK                   : Cập nhật thông tin quán ăn thành công
#   - 404 Not Found            : Không tìm thấy quán ăn
#   - 422 Unprocessable Content: Dữ liệu cập nhật không hợp lệ
@router.put(
    "/restaurants/{restaurant_id}",
    response_model=RestaurantResponse,
    summary="Cập nhật thông tin Quán ăn theo quyền Admin",
)
def update_restaurant_as_admin(
    restaurant_id: int = Path(..., description="ID quán ăn"),
    payload: RestaurantUpdate = ...,
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    return RestaurantService.update_restaurant(
        db=db, restaurant_id=restaurant_id, data=payload
    )


@router.post(
    "/restaurants/{restaurant_id}/image",
    response_model=RestaurantResponse,
    status_code=status.HTTP_200_OK,
    summary="Tải lên và cập nhật ảnh đại diện quán ăn",
    description="Tải ảnh cửa hàng (JPEG/PNG/WEBP, tối đa 10MB), nén WebP giữ tỷ lệ cạnh dài <= 1024px (xoá EXIF), lưu Cloudinary hoặc /uploads/restaurants và cập nhật restaurants.image_url.",
)
async def upload_restaurant_image_as_admin(
    request: Request,
    restaurant_id: int = Path(..., description="ID quán ăn"),
    file: UploadFile = File(..., description="Tệp ảnh cửa hàng (JPG, JPEG, PNG, WEBP, tối đa 10MB)"),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    # 1. Fail-fast: kiểm tra quán tồn tại trước khi đọc/upload file
    RestaurantService.get_restaurant_by_id(db=db, restaurant_id=restaurant_id)

    # 2. Xác thực ảnh + upload (Cloudinary CDN hoặc local fallback)
    upload_result = await ImageUploadService.upload_restaurant_image(
        file=file,
        request=request,
        restaurant_id=restaurant_id,
    )

    # 3. Lưu image_url vào DB; nếu DB lỗi thì dọn dẹp file vừa upload
    try:
        return RestaurantService.set_restaurant_image(
            db=db,
            restaurant_id=restaurant_id,
            image_url=upload_result["url"],
        )
    except Exception:
        ImageUploadService.cleanup_uploaded_image(upload_result)
        raise


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/admin/restaurants/1
# Headers: (Không yêu cầu)
# Đầu vào (Path Param):
#   - restaurant_id: 1 (int, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Xoá quán ăn thành công
#   - 404 Not Found            : Không tìm thấy quán ăn với ID tương ứng
#   - 422 Unprocessable Content: ID không phải số nguyên
@router.delete(
    "/restaurants/{restaurant_id}",
    response_model=AdminActionResponse,
    status_code=status.HTTP_200_OK,
    summary="Xoá Quán ăn theo quyền Admin",
)
def delete_restaurant_as_admin(
    restaurant_id: int = Path(..., description="ID quán ăn"),
    db: Session = Depends(get_db),
) -> AdminActionResponse:
    # 1. Gọi service xoá cơ sở quán ăn
    success = AdminService.delete_restaurant_as_admin(db=db, restaurant_id=restaurant_id)
    # 2. Kiểm tra nếu không tìm thấy quán để xoá
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy quán ăn với ID {restaurant_id}.",
        )
    # 3. Trả về thông báo thành công
    return AdminActionResponse(message="Đã xoá quán ăn thành công.", restaurant_id=restaurant_id)


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/admin/upload-image
# Headers:
#   Content-Type: multipart/form-data
# Đầu vào (form-data):
#   file: [tập tin ảnh từ thiết bị]
# Status Code gợi ý:
#   - 200 OK: Trả về URL ảnh (Cloudinary CDN hoặc lưu trữ cục bộ)
#   - 400 Bad Request: Định dạng hoặc dung lượng không hợp lệ
@router.post(
    "/upload-image",
    summary="Tải ảnh từ thiết bị lên hệ thống (Cloudinary CDN / Local Fallback)",
)
async def upload_image_as_admin(
    request: Request,
    file: UploadFile = File(..., description="Tập tin ảnh cần tải lên từ thiết bị"),
) -> ImageUploadResultDict:
    return await ImageUploadService.upload_image(file=file, request=request, folder="ptc1/dishes")


@router.get(
    "/algorithm-config",
    response_model=AlgorithmConfigResponse,
    status_code=status.HTTP_200_OK,
    summary="Lấy cấu hình trọng số, ngân sách và điểm thưởng của thuật toán CARS",
)
def get_algorithm_config(db: Session = Depends(get_db)) -> AlgorithmConfigResponse:
    return AlgorithmConfigService.get_active_config(db)


@router.put(
    "/algorithm-config",
    response_model=AlgorithmConfigResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật cấu hình trọng số và ngưỡng chấm điểm CARS",
)
def update_algorithm_config(
    payload: AlgorithmConfigPayload,
    db: Session = Depends(get_db),
) -> AlgorithmConfigResponse:
    return AlgorithmConfigService.update_config(db, payload)


@router.post(
    "/algorithm-config/reset",
    response_model=AlgorithmConfigResponse,
    status_code=status.HTTP_200_OK,
    summary="Khôi phục cấu hình thuật toán CARS về giá trị mặc định",
)
def reset_algorithm_config(db: Session = Depends(get_db)) -> AlgorithmConfigResponse:
    return AlgorithmConfigService.reset_config(db)


@router.get(
    "/tags",
    response_model=List[AdminTagItem],
    status_code=status.HTTP_200_OK,
    summary="Liệt kê toàn bộ Tag động kèm số món, số luật CARS và từ khóa nhận diện",
)
def list_admin_tags(db: Session = Depends(get_db)) -> List[AdminTagItem]:
    return [AdminTagItem(**item) for item in AdminService.list_tags(db)]


@router.post(
    "/tags",
    response_model=AdminTagItem,
    status_code=status.HTTP_201_CREATED,
    summary="Thêm Tag mới và từ khóa nhận diện món",
)
def create_admin_tag(
    payload: AdminTagCreate,
    db: Session = Depends(get_db),
) -> AdminTagItem:
    return AdminTagItem(**AdminService.create_tag(db, payload.name, payload.keywords))


@router.put(
    "/tags",
    response_model=AdminTagActionResponse,
    status_code=status.HTTP_200_OK,
    summary="Đổi tên, gộp Tag và cập nhật từ khóa đồng loạt trên món ăn & luật CARS",
)
def update_admin_tag(
    payload: AdminTagUpdate,
    db: Session = Depends(get_db),
) -> AdminTagActionResponse:
    res = AdminService.update_tag(db, payload.old_name, payload.new_name, payload.keywords)
    tag_data = res["tag"]
    return AdminTagActionResponse(
        message=res["message"],
        affected_dishes=res["affected_dishes"],
        affected_rules=res["affected_rules"],
        tag=AdminTagItem(**tag_data) if tag_data is not None else None,
    )


@router.delete(
    "/tags",
    response_model=AdminTagActionResponse,
    status_code=status.HTTP_200_OK,
    summary="Xoá hẳn một Tag khỏi món ăn, luật CARS và cấu hình",
)
def delete_admin_tag(
    name: str = Query(..., min_length=1, description="Tên tag cần xoá"),
    db: Session = Depends(get_db),
) -> AdminTagActionResponse:
    res = AdminService.delete_tag(db, name)
    tag_data = res["tag"]
    return AdminTagActionResponse(
        message=res["message"],
        affected_dishes=res["affected_dishes"],
        affected_rules=res["affected_rules"],
        tag=AdminTagItem(**tag_data) if tag_data is not None else None,
    )


# ==============================================================================
# NHÓM ENDPOINT: Quản lý danh mục nhãn chứng nhận / giấy phép quán ăn (ATTP, PCCC...)
# ==============================================================================

@router.get(
    "/service-licenses",
    response_model=List[ServiceLicenseTypeResponse],
    status_code=status.HTTP_200_OK,
    summary="Liệt kê danh mục nhãn chứng nhận / giấy phép quán ăn",
)
def list_service_licenses(
    include_inactive: bool = Query(True, description="Bao gồm cả nhãn đang tạm ẩn"),
    db: Session = Depends(get_db),
) -> List[ServiceLicenseTypeResponse]:
    """Trả về toàn bộ danh mục nhãn chứng nhận kèm số quán đang sử dụng."""
    return ServiceLicenseService.list_licenses(db, include_inactive=include_inactive)


@router.post(
    "/service-licenses",
    response_model=ServiceLicenseTypeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo mới một nhãn chứng nhận / giấy phép quán ăn",
)
def create_service_license(
    payload: ServiceLicenseTypeCreate,
    db: Session = Depends(get_db),
) -> ServiceLicenseTypeResponse:
    """Tạo nhãn chứng nhận mới (tự sinh mã code bất biến từ tên hiển thị)."""
    return ServiceLicenseService.create_license(db, payload)


@router.put(
    "/service-licenses/{license_id}",
    response_model=ServiceLicenseTypeResponse,
    status_code=status.HTTP_200_OK,
    summary="Cập nhật tên hiển thị, ảnh, thứ tự hoặc trạng thái nhãn chứng nhận",
)
def update_service_license(
    license_id: int = Path(..., ge=1, description="ID nhãn chứng nhận"),
    payload: ServiceLicenseTypeUpdate = ...,
    db: Session = Depends(get_db),
) -> ServiceLicenseTypeResponse:
    """Cập nhật thông tin nhãn chứng nhận (mã code bất biến)."""
    return ServiceLicenseService.update_license(db, license_id, payload)


@router.post(
    "/service-licenses/{license_id}/image",
    response_model=ServiceLicenseTypeResponse,
    status_code=status.HTTP_200_OK,
    summary="Tải ảnh biểu tượng từ thiết bị cho nhãn chứng nhận",
)
async def upload_service_license_image(
    request: Request,
    license_id: int = Path(..., ge=1, description="ID nhãn chứng nhận"),
    file: UploadFile = File(..., description="Tập tin ảnh JPG/PNG/WEBP từ thiết bị"),
    db: Session = Depends(get_db),
) -> ServiceLicenseTypeResponse:
    """Xác thực, nén WebP tối đa 256px và gắn ảnh biểu tượng cho nhãn chứng nhận."""
    ServiceLicenseService.get_license_by_id(db, license_id)
    upload_result = await ImageUploadService.upload_license_image(
        file=file,
        request=request,
        license_id=license_id,
    )
    try:
        return ServiceLicenseService.set_license_image(
            db=db,
            license_id=license_id,
            image_url=upload_result["url"],
        )
    except Exception:
        ImageUploadService.cleanup_uploaded_image(upload_result)
        raise


@router.delete(
    "/service-licenses/{license_id}/image",
    response_model=ServiceLicenseTypeResponse,
    status_code=status.HTTP_200_OK,
    summary="Gỡ ảnh biểu tượng khỏi nhãn chứng nhận",
)
def remove_service_license_image(
    license_id: int = Path(..., ge=1, description="ID nhãn chứng nhận"),
    db: Session = Depends(get_db),
) -> ServiceLicenseTypeResponse:
    """Xoá URL ảnh biểu tượng của nhãn chứng nhận và dọn tệp cũ nếu do hệ thống quản lý."""
    return ServiceLicenseService.set_license_image(db=db, license_id=license_id, image_url=None)


@router.delete(
    "/service-licenses/{license_id}",
    response_model=ServiceLicenseDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Ẩn mềm hoặc xoá vĩnh viễn một nhãn chứng nhận",
)
def delete_service_license(
    license_id: int = Path(..., ge=1, description="ID nhãn chứng nhận"),
    hard: bool = Query(False, description="true = xoá vĩnh viễn và gỡ khỏi mọi quán; false = tạm ẩn"),
    db: Session = Depends(get_db),
) -> ServiceLicenseDeleteResponse:
    """Ẩn mềm (mặc định) hoặc xoá vĩnh viễn nhãn chứng nhận khỏi danh mục."""
    return ServiceLicenseService.delete_license(db, license_id, hard=hard)


@router.post(
    "/restaurants/{restaurant_id}/licenses/{license_code}/image",
    response_model=RestaurantResponse,
    status_code=status.HTTP_200_OK,
    summary="Tải ảnh minh chứng giấy phép (ATTP, PCCC...) riêng cho từng quán ăn",
)
async def upload_restaurant_license_proof(
    request: Request,
    restaurant_id: int = Path(..., ge=1, description="ID quán ăn"),
    license_code: str = Path(..., min_length=1, max_length=40, description="Mã chứng chỉ đã gắn cho quán"),
    file: UploadFile = File(..., description="Tập tin ảnh JPG/PNG/WEBP từ thiết bị (tối đa 10MB)"),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    """Xác thực quán + chứng chỉ đang gắn, nén WebP tối đa 1280px và lưu ảnh minh chứng riêng của quán."""
    canonical_code = RestaurantService.assert_restaurant_has_active_license(
        db=db,
        restaurant_id=restaurant_id,
        license_code=license_code,
    )
    upload_result = await ImageUploadService.upload_license_proof_image(
        file=file,
        request=request,
        restaurant_id=restaurant_id,
    )
    try:
        return RestaurantService.set_restaurant_license_proof(
            db=db,
            restaurant_id=restaurant_id,
            license_code=canonical_code,
            image_url=upload_result["url"],
        )
    except Exception:
        ImageUploadService.cleanup_uploaded_image(upload_result)
        raise


@router.delete(
    "/restaurants/{restaurant_id}/licenses/{license_code}/image",
    response_model=RestaurantResponse,
    status_code=status.HTTP_200_OK,
    summary="Gỡ ảnh minh chứng giấy phép khỏi quán ăn",
)
def remove_restaurant_license_proof(
    restaurant_id: int = Path(..., ge=1, description="ID quán ăn"),
    license_code: str = Path(..., min_length=1, max_length=40, description="Mã chứng chỉ cần gỡ ảnh minh chứng"),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    """Xoá URL ảnh minh chứng khỏi quán ăn và dọn tệp lưu trữ cũ nếu do hệ thống quản lý."""
    return RestaurantService.set_restaurant_license_proof(
        db=db,
        restaurant_id=restaurant_id,
        license_code=license_code,
        image_url=None,
    )


