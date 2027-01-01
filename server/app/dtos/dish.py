"""Pydantic DTOs for `dishes` and `favourite_dishes` (Tables 3.24 & 3.47)."""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class DishBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    price: float = Field(..., ge=0.0, le=100000000.0)
    calories: Optional[int] = Field(None, ge=0, le=20000)
    description: Optional[str] = Field(None, max_length=1000)
    image_url: Optional[str] = Field(None, max_length=1000)
    category_id: Optional[int] = Field(None)
    category: Optional[str] = Field(None, max_length=100)
    tags: List[str] = Field(default_factory=list)
    dietary_types: List[str] = Field(default_factory=list)
    meal_types: List[str] = Field(default_factory=list)
    allergens: List[str] = Field(default_factory=list)
    ingredients: List[str] = Field(default_factory=list)
    main_ingredients: List[str] = Field(default_factory=list)
    sub_ingredients: List[str] = Field(default_factory=list)
    allergen_verified: bool = Field(False)
    is_active: bool = Field(True)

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

    @field_validator("ingredients", "main_ingredients", "sub_ingredients", "dietary_types", "meal_types", "allergens")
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
    tags: Optional[List[str]] = Field(None)
    dietary_types: Optional[List[str]] = Field(None)
    meal_types: Optional[List[str]] = Field(None)
    allergens: Optional[List[str]] = Field(None)
    ingredients: Optional[List[str]] = Field(None)
    main_ingredients: Optional[List[str]] = Field(None)
    sub_ingredients: Optional[List[str]] = Field(None)
    allergen_verified: Optional[bool] = Field(None)
    is_active: Optional[bool] = Field(None)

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

    @field_validator("ingredients", "main_ingredients", "sub_ingredients", "dietary_types", "meal_types", "allergens")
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


class DishResponse(DishBase):
    id: int
    restaurant_id: int
    category_name: Optional[str] = Field(None)
    meal_type_name: Optional[str] = Field(None)
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class FavouriteDishResponse(BaseModel):
    user_id: int
    dish_id: int
    created_at: datetime
    dish: Optional[DishResponse] = None

    model_config = ConfigDict(from_attributes=True)
