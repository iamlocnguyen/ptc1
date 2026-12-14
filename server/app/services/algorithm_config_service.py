import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.app.models.algorithm_config import AlgorithmConfig
from server.app.schemas.algorithm_config import (
    AlgorithmBonusesSchema,
    AlgorithmConfigPayload,
    AlgorithmConfigResponse,
    AllergenRuleSchema,
    BudgetCeilingsSchema,
    ScoringWeightsSchema,
)
from server.app.typedefs.common import AllergenRuleMapping
from server.app.services.recommendation_constants import (
    BUDGET_CEILING_MAP,
    DEFAULT_ALLERGEN_RULES,
    DEFAULT_TAG_KEYWORD_RULES,
    SCORING_WEIGHTS_COLD_START,
    SCORING_WEIGHTS_PERSONALIZED,
)

DEFAULT_CONFIG_KEY = "default"
_CACHE_TTL_SECONDS = 30.0


def _to_allergen_rule_mapping(rule: AllergenRuleSchema) -> AllergenRuleMapping:
    """Chuyển đổi `AllergenRuleSchema` sang `AllergenRuleMapping` tĩnh để lưu JSONB."""
    return {
        "name": rule.name,
        "aliases": list(rule.aliases),
        "children": list(rule.children),
        "name_keywords": list(rule.name_keywords),
        "exclude_keywords": list(rule.exclude_keywords),
    }


def build_default_allergen_rules() -> List[AllergenRuleSchema]:
    return [AllergenRuleSchema(**item) for item in DEFAULT_ALLERGEN_RULES]


def build_default_tag_keyword_rules() -> Dict[str, List[str]]:
    return {k: list(v) for k, v in DEFAULT_TAG_KEYWORD_RULES.items()}


def build_default_config_payload() -> AlgorithmConfigPayload:
    """Khởi tạo bộ tham số & từ điển mặc định ban đầu cho bảng `algorithm_configs`."""
    wp = SCORING_WEIGHTS_PERSONALIZED
    wc = SCORING_WEIGHTS_COLD_START
    return AlgorithmConfigPayload(
        weights_personalized=ScoringWeightsSchema(
            time=wp[0], nutrition=wp[1], distance=wp[2], personal=wp[3], weather=wp[4]
        ),
        weights_cold_start=ScoringWeightsSchema(
            time=wc[0], nutrition=wc[1], distance=wc[2], personal=wc[3], weather=wc[4]
        ),
        weather_blend_category_pct=0.65,
        budget_ceilings=BudgetCeilingsSchema(
            budget=BUDGET_CEILING_MAP["budget"],
            moderate=BUDGET_CEILING_MAP["moderate"],
            premium=BUDGET_CEILING_MAP["premium"],
        ),
        bonuses=AlgorithmBonusesSchema(
            best_seller=4.5,
            attp=5.0,
            sponsor=3.0,
            high_rating=4.0,
            low_rating_penalty=5.0,
            season_exact=4.5,
            season_all_year=1.5,
            season_category_fallback=2.0,
        ),
        allergen_rules=build_default_allergen_rules(),
        tag_keyword_rules=build_default_tag_keyword_rules(),
    )


class AlgorithmConfigService:
    _cache_entry: Optional[Tuple[float, AlgorithmConfigResponse]] = None

    @classmethod
    def invalidate_cache(cls) -> None:
        cls._cache_entry = None

    @classmethod
    def get_active_config(cls, db: Optional[Session]) -> AlgorithmConfigResponse:
        """Đọc cấu hình & từ điển đang kích hoạt (cache 30s; fallback về mặc định nếu DB chưa cấu hình)."""
        now = time.monotonic()
        if cls._cache_entry is not None:
            ts, cached = cls._cache_entry
            if (now - ts) < _CACHE_TTL_SECONDS:
                return cached

        default_payload = build_default_config_payload()
        if db is None:
            return AlgorithmConfigResponse(**default_payload.model_dump(), config_key=DEFAULT_CONFIG_KEY)

        try:
            row = db.scalar(select(AlgorithmConfig).where(AlgorithmConfig.config_key == DEFAULT_CONFIG_KEY))
        except Exception:
            row = None

        if row is None:
            resp = AlgorithmConfigResponse(**default_payload.model_dump(), config_key=DEFAULT_CONFIG_KEY)
            cls._cache_entry = (now, resp)
            return resp

        try:
            raw_allergens = row.allergen_rules if row.allergen_rules else None
            raw_tags = row.tag_keyword_rules if row.tag_keyword_rules else None
            allergen_rules = (
                [AllergenRuleSchema(**r) for r in raw_allergens]
                if raw_allergens is not None
                else build_default_allergen_rules()
            )
            tag_keyword_rules = (
                {str(k): list(v or []) for k, v in raw_tags.items()}
                if raw_tags is not None
                else build_default_tag_keyword_rules()
            )
            resp = AlgorithmConfigResponse(
                config_key=row.config_key,
                weights_personalized=ScoringWeightsSchema(**(row.weights_personalized or {})),
                weights_cold_start=ScoringWeightsSchema(**(row.weights_cold_start or {})),
                weather_blend_category_pct=float(row.weather_blend_category_pct),
                budget_ceilings=BudgetCeilingsSchema(**(row.budget_ceilings or {})),
                bonuses=AlgorithmBonusesSchema(**(row.bonuses or {})),
                allergen_rules=allergen_rules,
                tag_keyword_rules=tag_keyword_rules,
                updated_at=row.updated_at,
            )
        except Exception:
            resp = AlgorithmConfigResponse(**default_payload.model_dump(), config_key=DEFAULT_CONFIG_KEY)

        cls._cache_entry = (now, resp)
        return resp

    @classmethod
    def ensure_config_row(cls, db: Session) -> AlgorithmConfig:
        """Đảm bảo bản ghi cấu hình mặc định tồn tại trong DB trước khi cập nhật cục bộ."""
        row = db.scalar(select(AlgorithmConfig).where(AlgorithmConfig.config_key == DEFAULT_CONFIG_KEY))
        default_payload = build_default_config_payload()
        if row is None:
            row = AlgorithmConfig(
                config_key=DEFAULT_CONFIG_KEY,
                weights_personalized=default_payload.weights_personalized.model_dump(),
                weights_cold_start=default_payload.weights_cold_start.model_dump(),
                weather_blend_category_pct=float(default_payload.weather_blend_category_pct),
                budget_ceilings=default_payload.budget_ceilings.model_dump(),
                bonuses=default_payload.bonuses.model_dump(),
                allergen_rules=[_to_allergen_rule_mapping(r) for r in (default_payload.allergen_rules or [])],
                tag_keyword_rules={k: list(v) for k, v in (default_payload.tag_keyword_rules or {}).items()},
                updated_at=datetime.now(timezone.utc),
            )
            db.add(row)
            db.flush()
        elif not row.tag_keyword_rules:
            row.tag_keyword_rules = build_default_tag_keyword_rules()
            db.flush()
        cls.invalidate_cache()
        return row

    @classmethod
    def update_config(cls, db: Session, payload: AlgorithmConfigPayload) -> AlgorithmConfigResponse:
        """Lưu cấu hình mới do Admin chỉnh sửa và xóa cache ngay lập tức."""
        row = db.scalar(select(AlgorithmConfig).where(AlgorithmConfig.config_key == DEFAULT_CONFIG_KEY))
        now_utc = datetime.now(timezone.utc)
        if row is None:
            row = AlgorithmConfig(config_key=DEFAULT_CONFIG_KEY)
            db.add(row)

        row.weights_personalized = payload.weights_personalized.model_dump()
        row.weights_cold_start = payload.weights_cold_start.model_dump()
        row.weather_blend_category_pct = float(payload.weather_blend_category_pct)
        row.budget_ceilings = payload.budget_ceilings.model_dump()
        row.bonuses = payload.bonuses.model_dump()

        if payload.allergen_rules is not None:
            row.allergen_rules = [_to_allergen_rule_mapping(r) for r in payload.allergen_rules]
        elif not row.allergen_rules:
            row.allergen_rules = [_to_allergen_rule_mapping(r) for r in build_default_allergen_rules()]

        if payload.tag_keyword_rules is not None:
            row.tag_keyword_rules = payload.tag_keyword_rules
        elif not row.tag_keyword_rules:
            row.tag_keyword_rules = build_default_tag_keyword_rules()

        row.updated_at = now_utc

        db.commit()
        db.refresh(row)
        cls.invalidate_cache()
        return cls.get_active_config(db)

    @classmethod
    def reset_config(cls, db: Session) -> AlgorithmConfigResponse:
        """Khôi phục cấu hình & từ điển về giá trị mặc định ban đầu."""
        return cls.update_config(db, build_default_config_payload())
