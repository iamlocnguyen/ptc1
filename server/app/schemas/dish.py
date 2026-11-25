from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field, field_validator


class DishBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Tên món ăn")
    price: float = Field(..., ge=0.0, le=100000000.0, description="Đơn giá món ăn (>= 0)")
    calories: Optional[int] = Field(None, ge=0, le=20000, description="Lượng calo của món ăn (kcal, >= 0)")
    description: Optional[str] = Field(None, max_length=1000, description="Mô tả món ăn")
    image_url: Optional[str] = Field(None, max_length=1000, description="Đường dẫn ảnh minh hoạ")
    category_id: Optional[int] = Field(None, description="ID nhóm danh mục (Foreign Key)")
    category: Optional[str] = Field(None, max_length=100, description="Nhóm món (vd: Món chính, Khai vị, Đồ uống)")
    spicy_level: int = Field(0, ge=0, le=3, description="Mức độ cay (0: không cay, 1: cay nhẹ, 2: cay vừa, 3: rất cay)")
    tags: List[str] = Field(default_factory=list, description="Mảng thẻ đặc tính món ăn (hot_soup, refreshing, spicy, quick_meal...)")
    dietary_tags: List[str] = Field(default_factory=list, description="Mảng chế độ ăn (vegetarian, vegan, halal, keto...)")
    meal_types: List[str] = Field(default_factory=list, description="Mảng bữa ăn (breakfast, lunch, dinner, snack, all_day)")
    allergens: List[str] = Field(default_factory=list, description="Mảng dị ứng thực phẩm (peanut, seafood, dairy...)")
    ingredients: List[str] = Field(default_factory=list, description="Danh sách nguyên liệu món ăn (vd: ['Thịt bò', 'Hành lá'])")
    main_ingredients: List[str] = Field(default_factory=list, description="Danh sách nguyên liệu chính của món ăn")
    sub_ingredients: List[str] = Field(default_factory=list, description="Danh sách nguyên liệu phụ của món ăn")
    is_available: bool = Field(True, description="Trạng thái còn món / tạm hết món")
    best_seller: bool = Field(False, description="Đánh dấu món bán chạy / chủ lực của quán")

    @field_validator("name")
    @classmethod
    def validate_dish_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Tên món ăn không được để trống.")
        return v

    @field_validator("category")
    @classmethod
    def normalize_category_field(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            return v if v else None
        return None

    @field_validator("ingredients", "main_ingredients", "sub_ingredients", "dietary_tags", "meal_types", "allergens")
    @classmethod
    def normalize_string_list(cls, v: List[str]) -> List[str]:
        cleaned: List[str] = []
        for t in v:
            t = t.strip()
            if t and t not in cleaned:
                cleaned.append(t)
        return cleaned

    @field_validator("tags")
    @classmethod
    def normalize_tags_list(cls, v: List[str]) -> List[str]:
        cleaned: List[str] = []
        for t in v:
            t = t.strip().lower()
            if t and t not in cleaned:
                cleaned.append(t)
        return cleaned


class DishCreate(DishBase):
    pass


class DishUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Tên món ăn")
    price: Optional[float] = Field(None, ge=0.0, le=100000000.0, description="Đơn giá món ăn")
    calories: Optional[int] = Field(None, ge=0, le=20000, description="Lượng calo của món ăn (kcal)")
    description: Optional[str] = Field(None, max_length=1000, description="Mô tả món ăn")
    image_url: Optional[str] = Field(None, max_length=1000, description="Ảnh minh hoạ")
    category_id: Optional[int] = Field(None, description="ID nhóm danh mục")
    category: Optional[str] = Field(None, max_length=100, description="Nhóm món")
    spicy_level: Optional[int] = Field(None, ge=0, le=3, description="Mức độ cay (0 đến 3)")
    tags: Optional[List[str]] = Field(None, description="Mảng thẻ đặc tính món ăn")
    dietary_tags: Optional[List[str]] = Field(None, description="Mảng chế độ ăn")
    meal_types: Optional[List[str]] = Field(None, description="Mảng bữa ăn")
    allergens: Optional[List[str]] = Field(None, description="Mảng dị ứng thực phẩm")
    ingredients: Optional[List[str]] = Field(None, description="Danh sách nguyên liệu")
    main_ingredients: Optional[List[str]] = Field(None, description="Danh sách nguyên liệu chính")
    sub_ingredients: Optional[List[str]] = Field(None, description="Danh sách nguyên liệu phụ")
    is_available: Optional[bool] = Field(None, description="Trạng thái còn món")
    best_seller: Optional[bool] = Field(None, description="Đánh dấu món bán chạy / chủ lực của quán")

    @field_validator("best_seller")
    @classmethod
    def validate_best_seller_not_null(cls, v: Optional[bool]) -> bool:
        if v is None:
            raise ValueError("Trường best_seller không được là null.")
        return v

    @field_validator("name")
    @classmethod
    def validate_dish_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Tên món ăn không được để trống.")
            return v
        return None

    @field_validator("category")
    @classmethod
    def normalize_category_field(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            return v if v else None
        return None

    @field_validator("ingredients", "main_ingredients", "sub_ingredients", "dietary_tags", "meal_types", "allergens")
    @classmethod
    def normalize_string_list(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is not None:
            cleaned: List[str] = []
            for t in v:
                t = t.strip()
                if t and t not in cleaned:
                    cleaned.append(t)
            return cleaned
        return None

    @field_validator("tags")
    @classmethod
    def normalize_tags_list(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is not None:
            cleaned: List[str] = []
            for t in v:
                t = t.strip().lower()
                if t and t not in cleaned:
                    cleaned.append(t)
            return cleaned
        return None


class MacroEstimate(BaseModel):
    protein_g: int = Field(..., ge=0)
    carbs_g: int = Field(..., ge=0)
    fat_g: int = Field(..., ge=0)
    protein_pct: int = Field(..., ge=0, le=100)
    carbs_pct: int = Field(..., ge=0, le=100)
    fat_pct: int = Field(..., ge=0, le=100)
    source: str = Field(..., description="Nguồn ước tính: ingredients | category_profile")


class DishResponse(DishBase):
    id: int
    restaurant_id: int
    category_name: Optional[str] = Field(None, description="Tên nhóm danh mục liên kết")
    meal_type_name: Optional[str] = Field(None, description="Tên loại bữa ăn liên kết (nếu có)")
    macro_estimate: Optional[MacroEstimate] = Field(None, description="Ước tính dinh dưỡng đa lượng theo nguyên liệu/nhóm món")
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FavouriteDishResponse(BaseModel):
    id: int
    user_id: int
    dish_id: int
    created_at: datetime
    dish: Optional[DishResponse] = None

    model_config = ConfigDict(from_attributes=True)
