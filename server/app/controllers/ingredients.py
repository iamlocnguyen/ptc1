from typing import Optional, List
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.orm import Session

from server.app.core.auth import AuthPrincipal, require_admin
from server.app.db.session import get_db
from server.app.schemas.ingredient import (
    IngredientCreate,
    IngredientUpdate,
    IngredientResponse,
    IngredientDetailResponse,
    IngredientListResponse,
)
from server.app.services.ingredient_service import IngredientService

router = APIRouter()


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/ingredients?skip=0&limit=100&search=bò&group_id=1&allergen_group=Hải sản&is_active_only=false
# Headers: (Không bắt buộc)
# Đầu vào (Query Params):
#   - skip          : 0 (int >= 0, default: 0)
#   - limit         : 100 (int 1..500, default: 100)
#   - search        : "bò" (string, tuỳ chọn - tìm kiếm theo tên hoặc mô tả)
#   - group_id      : 1 (int, tuỳ chọn - lọc theo ID nhóm nguyên liệu)
#   - allergen_group: "Hải sản" (string, tuỳ chọn - lọc theo nhóm dị ứng)
#   - is_active_only: false (bool, default: false)
# Status Code gợi ý:
#   - 200 OK                   : Lấy danh sách nguyên liệu Master Pool thành công
#   - 422 Unprocessable Content: Sai định dạng query params
@router.get(
    "",
    response_model=IngredientListResponse,
    summary="Lấy danh sách nguyên liệu toàn cục (Master Ingredients)",
)
def get_ingredients(
    skip: int = Query(0, ge=0, description="Vị trí bắt đầu lấy dữ liệu"),
    limit: int = Query(100, ge=1, le=500, description="Số lượng bản ghi tối đa trả về"),
    search: Optional[str] = Query(None, description="Từ khóa tìm kiếm theo tên hoặc mô tả"),
    group_id: Optional[int] = Query(None, description="Lọc theo ID nhóm nguyên liệu"),
    allergen_group: Optional[str] = Query(None, description="Lọc theo nhóm dị ứng (Hải sản, Sữa, Trứng...)"),
    is_active_only: bool = Query(False, description="Chỉ lấy các nguyên liệu đang hoạt động"),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    return IngredientService.get_ingredients(
        db=db,
        skip=skip,
        limit=limit,
        search=search,
        group_id=group_id,
        allergen_group=allergen_group,
        is_active_only=is_active_only,
    )


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/ingredients
# Headers:
#   Content-Type: application/json
# Đầu vào (Body raw JSON):
# {
#   "name": "Thịt Bò Mỹ",                              // string (bắt buộc, 1-100 ký tự)
#   "description": "Thịt ba chỉ bò Mỹ đông lạnh",     // string (tuỳ chọn, tối đa 500 ký tự)
#   "group_id": 1,                                    // int (tuỳ chọn - ID nhóm nguyên liệu)
#   "allergen_group": null,                           // string (tuỳ chọn - vd: Hải sản, Đậu phộng...)
#   "is_active": true                                 // bool (tuỳ chọn, default: true)
# }
# Status Code gợi ý:
#   - 201 Created              : Tạo nguyên liệu mới thành công
#   - 400 Bad Request          : Tên nguyên liệu đã tồn tại hoặc nhóm không hợp lệ
#   - 422 Unprocessable Content: Thiếu tên nguyên liệu hoặc sai kiểu dữ liệu
@router.post(
    "",
    response_model=IngredientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo mới một nguyên liệu toàn cục",
)
def create_ingredient(
    ingredient_in: IngredientCreate,
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    return IngredientService.create_ingredient(
        db=db,
        data=ingredient_in,
    )


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/ingredients/allergens
# Headers: (Không bắt buộc)
# Status Code gợi ý:
#   - 200 OK: Lấy danh sách các nhóm dị ứng thực phẩm thành công
@router.get(
    "/allergens",
    response_model=List[str],
    summary="Lấy danh sách các dị ứng thực phẩm có trong hệ thống",
)
def get_allergen_options(
    canonical_only: bool = Query(False, description="Chỉ lấy tên chuẩn (tránh lặp alias)"),
    db: Session = Depends(get_db),
):
    return IngredientService.get_allergen_options(db=db, canonical_only=canonical_only)


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/ingredients/1
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - id: 1 (int >= 1, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Lấy chi tiết nguyên liệu và danh sách món ăn sử dụng thành công
#   - 404 Not Found            : Không tìm thấy nguyên liệu
#   - 422 Unprocessable Content: id sai định dạng
@router.get(
    "/{id}",
    response_model=IngredientDetailResponse,
    summary="Xem thông tin chi tiết một nguyên liệu và danh sách món ăn sử dụng",
)
def get_ingredient_detail(
    id: int = Path(..., description="Mã định danh của nguyên liệu", ge=1),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    return IngredientService.get_ingredient_by_id(
        db=db,
        ingredient_id=id,
    )


# [POSTMAN GUIDE]
# PUT http://localhost:8001/api/v1/ingredients/1
# Headers:
#   Content-Type: application/json
# Đầu vào (Path Param):
#   - id: 1 (int >= 1, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "name": "Thịt Bò Tươi",                            // string (tuỳ chọn, 1-100 ký tự)
#   "description": "Thịt bò tươi nguyên miếng",       // string (tuỳ chọn)
#   "group_id": 1,                                    // int (tuỳ chọn)
#   "allergen_group": null,                           // string (tuỳ chọn)
#   "is_active": true                                 // bool (tuỳ chọn)
# }
# Status Code gợi ý:
#   - 200 OK                   : Cập nhật nguyên liệu thành công
#   - 400 Bad Request          : Tên nguyên liệu trùng lặp
#   - 404 Not Found            : Không tìm thấy nguyên liệu
#   - 422 Unprocessable Content: Sai định dạng body hoặc ID
@router.put(
    "/{id}",
    response_model=IngredientResponse,
    summary="Cập nhật thông tin nguyên liệu",
)
def update_ingredient(
    ingredient_in: IngredientUpdate,
    id: int = Path(..., description="Mã định danh của nguyên liệu", ge=1),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    return IngredientService.update_ingredient(
        db=db,
        ingredient_id=id,
        data=ingredient_in,
    )


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/ingredients/1?force=false
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - id   : 1 (int >= 1, bắt buộc)
# Đầu vào (Query Params):
#   - force: false (bool, default: false - nếu true sẽ cưỡng chế xoá ngay cả khi có món ăn đang dùng)
# Status Code gợi ý:
#   - 200 OK                   : Xoá nguyên liệu thành công
#   - 400 Bad Request          : Nguyên liệu đang được sử dụng bởi món ăn (khi force=false)
#   - 404 Not Found            : Không tìm thấy nguyên liệu
#   - 422 Unprocessable Content: id sai định dạng
@router.delete(
    "/{id}",
    status_code=status.HTTP_200_OK,
    summary="Xóa nguyên liệu khỏi hệ thống",
)
def delete_ingredient(
    id: int = Path(..., description="Mã định danh của nguyên liệu", ge=1),
    force: bool = Query(False, description="Bắt buộc xóa ngay cả khi đang có món ăn sử dụng"),
    db: Session = Depends(get_db),
    _admin: AuthPrincipal = Depends(require_admin),
):
    IngredientService.delete_ingredient(
        db=db,
        ingredient_id=id,
        force=force,
    )
    return {"message": f"Xóa nguyên liệu ID {id} thành công"}
