from typing import List
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.orm import Session

from server.app.core.auth import require_admin
from server.app.db.session import get_db
from server.app.schemas.ingredient_group import (
    IngredientGroupCreate,
    IngredientGroupUpdate,
    IngredientGroupResponse,
)
from server.app.services.ingredient_group_service import IngredientGroupService

router = APIRouter(dependencies=[Depends(require_admin)])


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/ingredient-groups?is_active_only=false
# Headers: (Không bắt buộc)
# Đầu vào (Query Params):
#   - is_active_only: false (bool, default: false)
# Status Code gợi ý:
#   - 200 OK: Lấy danh sách nhóm nguyên liệu F&B thành công
@router.get(
    "",
    response_model=List[IngredientGroupResponse],
    summary="Lấy danh sách các nhóm nguyên liệu (Ingredient Groups)",
)
def get_ingredient_groups(
    is_active_only: bool = Query(False, description="Chỉ lấy các nhóm đang kích hoạt"),
    db: Session = Depends(get_db),
):
    return IngredientGroupService.get_groups(
        db=db,
        is_active_only=is_active_only,
    )


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/ingredient-groups
# Headers:
#   Content-Type: application/json
# Đầu vào (Body raw JSON):
# {
#   "name": "Hải sản tươi sống",                       // string (bắt buộc, 1-100 ký tự)
#   "description": "Tôm, cua, cá, mực các loại",       // string (tuỳ chọn, tối đa 500 ký tự)
#   "display_order": 1,                                // int >= 0 (tuỳ chọn, default: 0)
#   "is_active": true                                  // bool (tuỳ chọn, default: true)
# }
# Status Code gợi ý:
#   - 201 Created              : Tạo nhóm nguyên liệu mới thành công
#   - 400 Bad Request          : Tên nhóm nguyên liệu đã tồn tại
#   - 422 Unprocessable Content: Thiếu tên nhóm hoặc sai kiểu dữ liệu
@router.post(
    "",
    response_model=IngredientGroupResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo mới một nhóm nguyên liệu",
)
def create_ingredient_group(
    group_in: IngredientGroupCreate,
    db: Session = Depends(get_db),
):
    return IngredientGroupService.create_group(
        db=db,
        data=group_in,
    )


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/ingredient-groups/1
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - id: 1 (int >= 1, bắt buộc)
# Status Code gợi ý:
#   - 200 OK                   : Lấy chi tiết nhóm nguyên liệu thành công
#   - 404 Not Found            : Không tìm thấy nhóm nguyên liệu
#   - 422 Unprocessable Content: id sai định dạng
@router.get(
    "/{id}",
    response_model=IngredientGroupResponse,
    summary="Xem chi tiết một nhóm nguyên liệu",
)
def get_ingredient_group(
    id: int = Path(..., description="ID nhóm nguyên liệu", ge=1),
    db: Session = Depends(get_db),
):
    return IngredientGroupService.get_group_by_id(
        db=db,
        group_id=id,
    )


# [POSTMAN GUIDE]
# PUT http://localhost:8001/api/v1/ingredient-groups/1
# Headers:
#   Content-Type: application/json
# Đầu vào (Path Param):
#   - id: 1 (int >= 1, bắt buộc)
# Đầu vào (Body raw JSON):
# {
#   "name": "Thịt gia súc gia cầm",                   // string (tuỳ chọn, 1-100 ký tự)
#   "description": "Thịt heo, bò, gà, vịt",           // string (tuỳ chọn)
#   "display_order": 2,                                // int >= 0 (tuỳ chọn)
#   "is_active": true                                  // bool (tuỳ chọn)
# }
# Status Code gợi ý:
#   - 200 OK                   : Cập nhật nhóm nguyên liệu thành công
#   - 400 Bad Request          : Tên nhóm trùng lặp
#   - 404 Not Found            : Không tìm thấy nhóm nguyên liệu
#   - 422 Unprocessable Content: Sai định dạng body hoặc ID
@router.put(
    "/{id}",
    response_model=IngredientGroupResponse,
    summary="Cập nhật thông tin nhóm nguyên liệu",
)
def update_ingredient_group(
    group_in: IngredientGroupUpdate,
    id: int = Path(..., description="ID nhóm nguyên liệu", ge=1),
    db: Session = Depends(get_db),
):
    return IngredientGroupService.update_group(
        db=db,
        group_id=id,
        data=group_in,
    )


# [POSTMAN GUIDE]
# DELETE http://localhost:8001/api/v1/ingredient-groups/1?force=false
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - id   : 1 (int >= 1, bắt buộc)
# Đầu vào (Query Params):
#   - force: false (bool, default: false - nếu true sẽ gỡ liên kết nguyên liệu về null)
# Status Code gợi ý:
#   - 200 OK                   : Xoá nhóm nguyên liệu thành công
#   - 400 Bad Request          : Nhóm đang có nguyên liệu trực thuộc (khi force=false)
#   - 404 Not Found            : Không tìm thấy nhóm nguyên liệu
#   - 422 Unprocessable Content: id sai định dạng
@router.delete(
    "/{id}",
    status_code=status.HTTP_200_OK,
    summary="Xóa một nhóm nguyên liệu",
)
def delete_ingredient_group(
    id: int = Path(..., description="ID nhóm nguyên liệu", ge=1),
    force: bool = Query(False, description="Bắt buộc xóa và gỡ liên kết nguyên liệu về null"),
    db: Session = Depends(get_db),
):
    IngredientGroupService.delete_group(
        db=db,
        group_id=id,
        force=force,
    )
    return {"message": f"Xóa nhóm nguyên liệu ID {id} thành công"}
