from typing import List

from fastapi import APIRouter, Depends, Response

from server.app.schemas.season import SeasonResponse
from server.app.services.catalog.season_service import SeasonService, get_season_service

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
)
def list_seasons(
    response: Response,
    active_only: bool = True,
    service: SeasonService = Depends(get_season_service),
) -> List[SeasonResponse]:
    response.headers["Cache-Control"] = "public, max-age=1800"
    return service.get_all_seasons(active_only=active_only)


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
)
def get_season(
    season_id: int,
    service: SeasonService = Depends(get_season_service),
) -> SeasonResponse:
    return service.get_by_id_or_raise(season_id)
