from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field, field_validator


class DishBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    price: float = Field(..., ge=0.0, le=100000000.0)
    calories: Optional[int] = Field(None, ge=0, le=20000)
    description: Optional[str] = Field(None, max_length=1000)
    image_url: Optional[str] = Field(None, max_length=1000)
    category_id: Optional[int] = Field(None)
    category: Optional[str] = Field(None, max_length=100)
    spicy_level: int = Field(0, ge=0, le=3)
    tags: List[str] = Field(default_factory=list)
    dietary_tags: List[str] = Field(default_factory=list)
    meal_types: List[str] = Field(default_factory=list)
    allergens: List[str] = Field(default_factory=list)
    ingredients: List[str] = Field(default_factory=list)
    main_ingredients: List[str] = Field(default_factory=list)
    sub_ingredients: List[str] = Field(default_factory=list)
    is_available: bool = Field(True)
    best_seller: bool = Field(False)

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
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    price: Optional[float] = Field(None, ge=0.0, le=100000000.0)
    calories: Optional[int] = Field(None, ge=0, le=20000)
    description: Optional[str] = Field(None, max_length=1000)
    image_url: Optional[str] = Field(None, max_length=1000)
    category_id: Optional[int] = Field(None)
    category: Optional[str] = Field(None, max_length=100)
    spicy_level: Optional[int] = Field(None, ge=0, le=3)
    tags: Optional[List[str]] = Field(None)
    dietary_tags: Optional[List[str]] = Field(None)
    meal_types: Optional[List[str]] = Field(None)
    allergens: Optional[List[str]] = Field(None)
    ingredients: Optional[List[str]] = Field(None)
    main_ingredients: Optional[List[str]] = Field(None)
    sub_ingredients: Optional[List[str]] = Field(None)
    is_available: Optional[bool] = Field(None)
    is_active: Optional[bool] = Field(None)
    allergen_verified: Optional[bool] = Field(None)
    best_seller: Optional[bool] = Field(None)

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
    source: str = Field(...)


class DishResponse(DishBase):
    id: int
    restaurant_id: int
    is_active: bool = Field(True)
    allergen_verified: bool = Field(False)
    category_name: Optional[str] = Field(None)
    meal_type_name: Optional[str] = Field(None)
    macro_estimate: Optional[MacroEstimate] = Field(None)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FavouriteDishResponse(BaseModel):
    id: Optional[int] = None
    user_id: int
    dish_id: int
    created_at: datetime
    dish: Optional[DishResponse] = None

    model_config = ConfigDict(from_attributes=True)
