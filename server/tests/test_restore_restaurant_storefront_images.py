"""Unit tests cho script khôi phục ảnh cửa hàng từ Cloudinary (`REQ-126`, S1–S11)."""

from __future__ import annotations

import pytest
from pytest import MonkeyPatch

from scripts.seed import restore_restaurant_storefront_images as sync_mod
from server.app.core.url_validation import (
    is_dish_asset_url,
    public_restaurant_image,
    validate_restaurant_image_url,
)


def _asset(pid: str, created: str = "2026-12-01T00:00:00Z") -> dict:
    return {
        "public_id": pid,
        "created_at": created,
        "secure_url": f"https://res.cloudinary.com/xorb9yvs/image/upload/v1/{pid}.webp",
    }


def test_url_validation_rejects_dish_assets_and_sanitizes_reads():
    dish_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/r1/d1.jpg"
    encoded_dish_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1%2Fdishes/r1/d1.jpg"
    local_dish_url = "http://localhost:8001/uploads/dishes/d1.webp"
    store_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/restaurants/159-6d59f620d13e.webp"

    assert is_dish_asset_url(dish_url) is True
    assert is_dish_asset_url(encoded_dish_url) is True
    assert is_dish_asset_url(local_dish_url) is True
    assert is_dish_asset_url(store_url) is False
    assert is_dish_asset_url(None) is False
    assert is_dish_asset_url("   ") is False

    # S3: Write validator rejects dish directories
    with pytest.raises(ValueError):
        validate_restaurant_image_url(dish_url)
    with pytest.raises(ValueError):
        validate_restaurant_image_url(local_dish_url)

    assert validate_restaurant_image_url(store_url) == store_url
    assert validate_restaurant_image_url("   ") is None

    # S2/S3: Read sanitizer returns None on dish/empty/invalid URLs without raising
    assert public_restaurant_image(dish_url) is None
    assert public_restaurant_image(encoded_dish_url) is None
    assert public_restaurant_image("javascript:alert(1)") is None
    assert public_restaurant_image("   ") is None
    assert public_restaurant_image(store_url) == store_url


def test_index_assets_and_target_url_selection_s1_to_s7():
    a_old = _asset("ptc1/restaurants/159-aaaaaaaaaaaa", created="2026-11-01T00:00:00Z")
    a_new = _asset("ptc1/restaurants/159-bbbbbbbbbbbb", created="2026-12-01T00:00:00Z")
    bad = _asset("ptc1/restaurants/bad_format_name")
    dish_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/r159/d1.jpg"

    by_id, invalid = sync_mod.index_assets([a_old, a_new, bad])
    assert list(by_id.keys()) == [159]
    assert len(by_id[159]) == 2
    assert invalid == ["ptc1/restaurants/bad_format_name"]

    # S3: Replaces dish URL with newest restaurant asset
    assert sync_mod.target_url(dish_url, by_id[159]) == a_new["secure_url"]

    # S1: No asset -> clears dish URL / empty to None
    assert sync_mod.target_url(dish_url, []) is None
    assert sync_mod.target_url("", []) is None
    assert sync_mod.target_url(None, []) is None

    # S6: Idempotent — keeps current valid restaurant asset even if newer exists
    assert sync_mod.target_url(a_old["secure_url"], by_id[159]) == a_old["secure_url"]

    # Preserves external admin-set custom restaurant URL
    admin_url = "https://cdn.example.com/custom-storefront.webp"
    assert sync_mod.target_url(admin_url, by_id[159]) == admin_url


def test_plan_updates_reports_orphans_and_idempotency():
    a1 = _asset("ptc1/restaurants/159-aaaaaaaaaaaa")
    a_orphan = _asset("ptc1/restaurants/999-cccccccccccc")
    by_id, _ = sync_mod.index_assets([a1, a_orphan])
    dish_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/r160/d2.jpg"

    rows = [
        (159, dish_url),
        (160, dish_url),
    ]
    plan = sync_mod.plan_updates(rows, by_id)
    assert plan["matched"] == 1
    assert plan["nulls"] == 1
    assert plan["orphans"] == [999]
    assert plan["changes"] == [
        (159, a1["secure_url"]),
        (160, None),
    ]

    # Second pass after applying changes produces 0 changes (S6 idempotency)
    rows_after = [
        (159, a1["secure_url"]),
        (160, None),
    ]
    plan2 = sync_mod.plan_updates(rows_after, by_id)
    assert plan2["changes"] == []
    assert plan2["matched"] == 1
    assert plan2["nulls"] == 1


def test_run_sync_aborts_when_cloudinary_returns_empty_s8(monkeypatch: MonkeyPatch):
    monkeypatch.setattr(sync_mod, "configure_cloudinary", lambda: None)
    monkeypatch.setattr(sync_mod, "fetch_assets", lambda prefix=sync_mod.PREFIX: [])
    with pytest.raises(RuntimeError, match="Không lấy được asset"):
        sync_mod.run_sync(apply=False)
