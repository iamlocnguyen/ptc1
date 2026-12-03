import unicodedata
from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def _clean_str_list(items: List[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for raw in items:
        s = unicodedata.normalize("NFC", str(raw)).strip()
        if s and s.casefold() not in seen:
            seen.add(s.casefold())
            out.append(s)
    return out


class ScoringWeightsSchema(BaseModel):
    time: float = Field(..., ge=0.0, le=1.0)
    nutrition: float = Field(..., ge=0.0, le=1.0)
    distance: float = Field(..., ge=0.0, le=1.0)
    personal: float = Field(..., ge=0.0, le=1.0)
    weather: float = Field(..., ge=0.0, le=1.0)

    @model_validator(mode="after")
    def check_sum_equals_one(self) -> "ScoringWeightsSchema":
        total = self.time + self.nutrition + self.distance + self.personal + self.weather
        if abs(total - 1.0) > 0.005:
            raise ValueError(f"Tổng 5 trọng số phải bằng 1.00 (100%), hiện tại là {total:.4f}.")
        return self


class BudgetCeilingsSchema(BaseModel):
    budget: float = Field(..., gt=0.0, le=2_000_000.0)
    moderate: float = Field(..., gt=0.0, le=2_000_000.0)
    premium: float = Field(..., gt=0.0, le=5_000_000.0)

    @model_validator(mode="after")
    def check_increasing_order(self) -> "BudgetCeilingsSchema":
        if not (self.budget < self.moderate < self.premium):
            raise ValueError("Trần ngân sách phải tăng dần: budget < moderate < premium.")
        return self


class AlgorithmBonusesSchema(BaseModel):
    best_seller: float = Field(..., ge=0.0, le=20.0)
    attp: float = Field(..., ge=0.0, le=20.0)
    sponsor: float = Field(..., ge=0.0, le=20.0)
    high_rating: float = Field(..., ge=0.0, le=20.0)
    low_rating_penalty: float = Field(..., ge=0.0, le=20.0)
    season_exact: float = Field(4.5, ge=0.0, le=20.0)
    season_all_year: float = Field(1.5, ge=0.0, le=20.0)
    season_category_fallback: float = Field(2.0, ge=0.0, le=20.0)


class AllergenRuleSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    aliases: List[str] = Field(default_factory=list)
    children: List[str] = Field(default_factory=list)
    name_keywords: List[str] = Field(default_factory=list)
    exclude_keywords: List[str] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        cleaned = unicodedata.normalize("NFC", v).strip()
        if not cleaned:
            raise ValueError("Tên chất gây dị ứng không được để trống.")
        return cleaned

    @field_validator("aliases", "children", "name_keywords", "exclude_keywords")
    @classmethod
    def normalize_lists(cls, v: List[str]) -> List[str]:
        return _clean_str_list(v or [])


class AlgorithmConfigPayload(BaseModel):
    weights_personalized: ScoringWeightsSchema
    weights_cold_start: ScoringWeightsSchema
    weather_blend_category_pct: float = Field(..., ge=0.0, le=1.0)
    budget_ceilings: BudgetCeilingsSchema
    bonuses: AlgorithmBonusesSchema
    allergen_rules: Optional[List[AllergenRuleSchema]] = None
    tag_keyword_rules: Optional[Dict[str, List[str]]] = None

    @field_validator("tag_keyword_rules")
    @classmethod
    def normalize_tag_rules(cls, v: Optional[Dict[str, List[str]]]) -> Optional[Dict[str, List[str]]]:
        if v is None:
            return None
        cleaned: Dict[str, List[str]] = {}
        for k, kws in v.items():
            tag_key = unicodedata.normalize("NFC", str(k)).strip().lower()
            if tag_key:
                cleaned[tag_key] = _clean_str_list(kws or [])
        return cleaned


class AlgorithmConfigResponse(BaseModel):
    config_key: str = "default"
    weights_personalized: ScoringWeightsSchema
    weights_cold_start: ScoringWeightsSchema
    weather_blend_category_pct: float
    budget_ceilings: BudgetCeilingsSchema
    bonuses: AlgorithmBonusesSchema
    allergen_rules: List[AllergenRuleSchema] = Field(default_factory=list)
    tag_keyword_rules: Dict[str, List[str]] = Field(default_factory=dict)
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
