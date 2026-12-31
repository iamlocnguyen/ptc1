"""Read-only context rules controller (rules are fixed in Backend source config per Section 3.5.8)."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from server.app.core.auth import require_admin
from server.app.db.session import get_db
from server.app.models.context_rule import ContextRule, ContextRuleCategory, ContextRuleTag
from server.app.schemas.context_rule import ContextRuleResponse

router = APIRouter(dependencies=[Depends(require_admin)])


@router.get(
    "",
    response_model=List[ContextRuleResponse],
)
def list_context_rules(
    active_only: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
):
    """Return fixed context rules seeded from Backend configuration."""
    stmt = (
        select(ContextRule)
        .options(
            joinedload(ContextRule.weather_label_ref),
            joinedload(ContextRule.meal_type_ref),
            selectinload(ContextRule.category_links).joinedload(ContextRuleCategory.category),
            selectinload(ContextRule.tag_links).joinedload(ContextRuleTag.tag),
        )
        .order_by(ContextRule.priority.desc(), ContextRule.id.asc())
    )
    if active_only is not None:
        stmt = stmt.where(ContextRule.is_active == active_only)
    return list(db.scalars(stmt).unique().all())


@router.post("", status_code=status.HTTP_403_FORBIDDEN)
def create_context_rule_disabled() -> dict:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Bộ quy tắc ngữ cảnh được định nghĩa cố định trong mã nguồn Backend và không chỉnh sửa từ Web Admin.",
    )


@router.put("/{rule_id}", status_code=status.HTTP_403_FORBIDDEN)
def update_context_rule_disabled(rule_id: int) -> dict:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Bộ quy tắc ngữ cảnh được định nghĩa cố định trong mã nguồn Backend và không chỉnh sửa từ Web Admin.",
    )


@router.delete("/{rule_id}", status_code=status.HTTP_403_FORBIDDEN)
def delete_context_rule_disabled(rule_id: int) -> dict:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Bộ quy tắc ngữ cảnh được định nghĩa cố định trong mã nguồn Backend và không chỉnh sửa từ Web Admin.",
    )
