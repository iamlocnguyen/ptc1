from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class OpinionBase(BaseModel):
    category_id: int = Field(..., gt=0, description="ID danh mục món ăn")
    hide: bool = Field(False, description="Trạng thái ẩn (true: ẩn, false: hiển thị)")


class OpinionCreate(OpinionBase):
    hide: bool = Field(True, description="Trạng thái ẩn (true: ẩn, false: hiển thị)")


class OpinionUpdate(BaseModel):
    hide: bool = Field(..., description="Cập nhật trạng thái ẩn (true/false)")


class OpinionIncrementRequest(BaseModel):
    category_id: int = Field(..., gt=0, description="ID danh mục cần cộng điểm")
    delta: int = Field(default=1, ge=1, le=10, description="Số điểm cộng thêm mỗi lần (mặc định 1)")
    hide: bool = Field(default=False, description="Trạng thái ẩn mặc định nếu tạo bản ghi mới")


class OpinionResponse(BaseModel):
    id: int
    user_id: int
    category_id: int
    hide: bool
    score: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
