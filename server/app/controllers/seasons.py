from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session

from server.app.db.session import get_db
from server.app.schemas.season import SeasonResponse
from server.app.services.season_service import SeasonService

router = APIRouter()


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/seasons?active_only=true
# Headers: (Không bắt buộc)
# Đầu vào (Query Params):
#   - active_only: true (bool, default: true)
# Status Code gợi ý:
#   - 200 OK: Lấy danh sách 4 mùa chuẩn hoá thành công
@router.get(
    "",
    response_model=List[SeasonResponse],
    summary="Lấy danh sách 4 mùa chuẩn hóa",
    description="Truy vấn danh sách 4 mùa (Xuân, Hạ, Thu, Đông) ứng với 4 ID cố định (1..4).",
)
def list_seasons(
    response: Response,
    active_only: bool = True,
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "public, max-age=1800"
    return SeasonService.get_all_seasons(db, active_only=active_only)


# [POSTMAN GUIDE]
# GET http://localhost:8001/api/v1/seasons/1
# Headers: (Không bắt buộc)
# Đầu vào (Path Param):
#   - season_id: 1 (int 1..4: 1-Xuân, 2-Hạ, 3-Thu, 4-Đông, bắt buộc)
# Status Code gợi ý:
#   - 200 OK       : Lấy thông tin chi tiết mùa thành công
#   - 404 Not Found: Không tìm thấy mùa với ID tương ứng
@router.get(
    "/{season_id}",
    response_model=SeasonResponse,
    summary="Chi tiết một mùa",
    description="Lấy thông tin chi tiết của mùa theo ID (1: Xuân, 2: Hạ, 3: Thu, 4: Đông).",
)
def get_season(
    season_id: int,
    db: Session = Depends(get_db),
):
    season = SeasonService.get_by_id(db, season_id)
    if not season:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy mùa có ID: {season_id}",
        )
    return season
