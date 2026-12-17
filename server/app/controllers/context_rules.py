from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from server.app.core.auth import require_admin
from server.app.db.session import get_db
from server.app.models.context_rule import ContextRule
from server.app.schemas.context_rule import (
    ContextRuleCreate,
    ContextRuleUpdate,
    ContextRuleResponse,
)

router = APIRouter(dependencies=[Depends(require_admin)])


def _normalize_tags(tags: Optional[List[str]]) -> List[str]:
    if not tags:
        return []
    seen = set()
    cleaned: List[str] = []
    for t in tags:
        val = str(t).strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            cleaned.append(val)
    return cleaned


@router.get(
    "",
    response_model=List[ContextRuleResponse],
    summary="Danh sách luật ngữ cảnh (context_rules)",
)
def list_context_rules(
    active_only: Optional[bool] = Query(None, description="Lọc theo trạng thái hoạt động"),
    db: Session = Depends(get_db),
):
    stmt = (
        select(ContextRule)
        .options(joinedload(ContextRule.meal_type_ref))
        .order_by(ContextRule.id.asc())
    )
    if active_only is not None:
        stmt = stmt.where(ContextRule.is_active == active_only)
    return list(db.scalars(stmt).all())


@router.post(
    "",
    response_model=ContextRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo luật ngữ cảnh mới",
)
def create_context_rule(
    data: ContextRuleCreate,
    db: Session = Depends(get_db),
):
    code = data.rule_code.strip()
    exists = db.scalar(select(ContextRule.id).where(ContextRule.rule_code == code))
    if exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Mã luật '{code}' đã tồn tại.",
        )

    rule = ContextRule(
        rule_code=code,
        rule_name=data.rule_name.strip(),
        weather_condition=data.weather_condition.strip(),
        min_temp=data.min_temp,
        max_temp=data.max_temp,
        meal_type_id=data.meal_type_id,
        suggested_tags=_normalize_tags(data.suggested_tags),
        suggested_categories=data.suggested_categories.strip() if data.suggested_categories else None,
        user_intent=data.user_intent.strip() if data.user_intent else None,
        is_active=data.is_active,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return db.scalar(
        select(ContextRule)
        .options(joinedload(ContextRule.meal_type_ref))
        .where(ContextRule.id == rule.id)
    )


@router.put(
    "/{rule_id}",
    response_model=ContextRuleResponse,
    summary="Cập nhật luật ngữ cảnh",
)
def update_context_rule(
    rule_id: int,
    data: ContextRuleUpdate,
    db: Session = Depends(get_db),
):
    rule = db.scalar(
        select(ContextRule)
        .options(joinedload(ContextRule.meal_type_ref))
        .where(ContextRule.id == rule_id)
    )
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy luật ngữ cảnh ID {rule_id}.",
        )

    payload = data.model_dump(exclude_unset=True)
    if "rule_code" in payload and payload["rule_code"] is not None:
        new_code = payload["rule_code"].strip()
        dup = db.scalar(
            select(ContextRule.id).where(ContextRule.rule_code == new_code, ContextRule.id != rule_id)
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Mã luật '{new_code}' đã tồn tại.",
            )
        payload["rule_code"] = new_code

    new_min = payload.get("min_temp", rule.min_temp)
    new_max = payload.get("max_temp", rule.max_temp)
    if new_min > new_max:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="min_temp phải nhỏ hơn hoặc bằng max_temp.",
        )

    if "suggested_tags" in payload:
        payload["suggested_tags"] = _normalize_tags(payload["suggested_tags"])
    for str_field in ("rule_name", "weather_condition", "suggested_categories", "user_intent"):
        if str_field in payload and isinstance(payload[str_field], str):
            payload[str_field] = payload[str_field].strip() or None if str_field in ("suggested_categories", "user_intent") else payload[str_field].strip()

    for key, val in payload.items():
        setattr(rule, key, val)

    db.commit()
    db.refresh(rule)
    return db.scalar(
        select(ContextRule)
        .options(joinedload(ContextRule.meal_type_ref))
        .where(ContextRule.id == rule.id)
    )


@router.delete(
    "/{rule_id}",
    summary="Xoá luật ngữ cảnh",
)
def delete_context_rule(
    rule_id: int,
    db: Session = Depends(get_db),
):
    rule = db.get(ContextRule, rule_id)
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy luật ngữ cảnh ID {rule_id}.",
        )
    db.delete(rule)
    db.commit()
    return {"message": f"Đã xoá luật ngữ cảnh ID {rule_id} thành công."}
