"""Script khôi phục idempotent ảnh cửa hàng thật từ Cloudinary (`ptc1/restaurants/{id}-{sha}.webp`)
vào bảng `restaurants.image_url` trong `ptc1_db`, đồng thời xóa các URL ảnh món ăn (`/ptc1/dishes/`,
`/uploads/dishes/`) về `NULL` để giao diện hiển thị placeholder mặc định.

Mặc định chạy ở chế độ `--dry-run` (không ghi DB); truyền `--apply` để thực thi commit.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import cloudinary
import cloudinary.api
from sqlalchemy import create_engine, text

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from server.app.cores.config import settings
from server.app.cores.url_validation import is_dish_asset_url, validate_restaurant_image_url

PREFIX = "ptc1/restaurants/"
ASSET_RE = re.compile(r"^ptc1/restaurants/(?P<rid>\d+)-(?P<sha>[0-9a-fA-F]{12})$")
URL_PID_RE = re.compile(r"/(ptc1/restaurants/[^/?#]+?)(?:\.[A-Za-z0-9]+)?(?:[?#].*)?$")


def configure_cloudinary() -> None:
    """Cấu hình Cloudinary SDK từ biến môi trường hoặc `settings`."""
    cloudinary_url = os.environ.get("CLOUDINARY_URL", "").strip()
    if cloudinary_url:
        cloudinary.config(cloudinary_url=cloudinary_url, secure=True)
        return
    cloud_name = os.environ.get("CLOUDINARY_CLOUD_NAME") or settings.CLOUDINARY_CLOUD_NAME
    api_key = os.environ.get("CLOUDINARY_API_KEY") or settings.CLOUDINARY_API_KEY
    api_secret = os.environ.get("CLOUDINARY_API_SECRET") or settings.CLOUDINARY_API_SECRET
    if not (cloud_name and api_key and api_secret):
        raise RuntimeError("Thiếu thông tin cấu hình Cloudinary (CLOUDINARY_URL hoặc CLOUDINARY_CLOUD_NAME/KEY/SECRET).")
    cloudinary.config(
        cloud_name=cloud_name,
        api_key=api_key,
        api_secret=api_secret,
        secure=True,
    )


def fetch_assets(prefix: str = PREFIX) -> Iterable[Dict[str, Any]]:
    """Tải toàn bộ asset ảnh dưới prefix `ptc1/restaurants/` từ Cloudinary (có phân trang)."""
    cursor: Optional[str] = None
    while True:
        params: Dict[str, Any] = {
            "type": "upload",
            "resource_type": "image",
            "prefix": prefix,
            "max_results": 500,
        }
        if cursor:
            params["next_cursor"] = cursor
        page = cloudinary.api.resources(**params)
        for item in page.get("resources", []):
            yield item
        cursor = page.get("next_cursor")
        if not cursor:
            return


def index_assets(assets: Iterable[Dict[str, Any]]) -> Tuple[Dict[int, List[Dict[str, Any]]], List[str]]:
    """Phân nhóm asset theo `restaurant_id` từ `public_id`; ghi nhận các `public_id` sai định dạng."""
    by_id: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    invalid: List[str] = []
    for asset in assets:
        pid = str(asset.get("public_id") or "")
        match = ASSET_RE.match(pid)
        if not match:
            invalid.append(pid)
            continue
        by_id[int(match.group("rid"))].append(asset)
    return dict(by_id), invalid


def public_id_of(url: Optional[str]) -> Optional[str]:
    """Trích xuất Cloudinary `public_id` dạng `ptc1/restaurants/...` từ URL."""
    if not url:
        return None
    match = URL_PID_RE.search(url.strip())
    return match.group(1) if match else None


def target_url(current: Optional[str], candidates: Sequence[Dict[str, Any]]) -> Optional[str]:
    """Xác định URL đích cho 1 quán ăn (idempotent, không bao giờ giữ URL ảnh món)."""
    cur = (current or "").strip()
    pid = public_id_of(cur)
    candidate_pids = {str(a.get("public_id") or "") for a in candidates}
    if pid and pid in candidate_pids:
        return cur

    is_managed = (not cur) or is_dish_asset_url(cur) or (pid is not None)
    if not is_managed:
        try:
            return validate_restaurant_image_url(cur)
        except ValueError:
            is_managed = True

    if not candidates:
        return None

    best = max(
        candidates,
        key=lambda a: (str(a.get("created_at") or ""), str(a.get("public_id") or "")),
    )
    return validate_restaurant_image_url(str(best.get("secure_url") or ""))


def plan_updates(
    rows: Sequence[Tuple[int, Optional[str]]],
    by_id: Dict[int, List[Dict[str, Any]]],
) -> Dict[str, Any]:
    """Lập kế hoạch cập nhật idempotent và thống kê matched / nulls / orphans."""
    plan: Dict[int, Optional[str]] = {}
    changes: List[Tuple[int, Optional[str]]] = []
    matched = 0
    nulls = 0

    row_ids = {rid for rid, _ in rows}
    for rid, current_url in rows:
        candidates = by_id.get(rid, [])
        desired = target_url(current_url, candidates)
        plan[rid] = desired
        if current_url != desired:
            changes.append((rid, desired))
        desired_pid = public_id_of(desired)
        if desired_pid and desired_pid in {str(a.get("public_id") or "") for a in candidates}:
            matched += 1
        if desired is None:
            nulls += 1

    orphans = sorted(set(by_id.keys()) - row_ids)
    return {
        "plan": plan,
        "changes": changes,
        "matched": matched,
        "nulls": nulls,
        "orphans": orphans,
    }


def run_sync(
    *,
    apply: bool = False,
    expect_matched: Optional[int] = None,
    expect_null: Optional[int] = None,
    database_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Thực thi đồng bộ (hoặc dry-run) an toàn với advisory lock & cập nhật 2 pha."""
    configure_cloudinary()
    by_id, invalid = index_assets(fetch_assets())
    if not by_id:
        raise RuntimeError("ABORT: Không lấy được asset cửa hàng nào từ Cloudinary.")

    db_url = database_url or os.environ.get("DATABASE_URL") or settings.DATABASE_URL
    engine = create_engine(db_url)
    with engine.connect() as conn:
        tx = conn.begin()
        try:
            conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('req126_restore_storefront'))"))
            rows = conn.execute(text("SELECT id, image_url FROM restaurants ORDER BY id FOR UPDATE")).fetchall()
            summary = plan_updates([(int(r[0]), r[1]) for r in rows], by_id)
            summary["invalid"] = invalid
            summary["total"] = len(rows)

            if expect_matched is not None and summary["matched"] != expect_matched:
                raise RuntimeError(
                    f"ABORT: Số quán khớp ảnh Cloudinary ({summary['matched']}) != kỳ vọng ({expect_matched})."
                )
            if expect_null is not None and summary["nulls"] != expect_null:
                raise RuntimeError(
                    f"ABORT: Số quán NULL ({summary['nulls']}) != kỳ vọng ({expect_null})."
                )

            if not apply:
                tx.rollback()
                summary["applied"] = False
                return summary

            changes: List[Tuple[int, Optional[str]]] = summary["changes"]
            for rid, _ in changes:
                conn.execute(text("UPDATE restaurants SET image_url = NULL WHERE id = :id"), {"id": rid})
            for rid, new_url in changes:
                if new_url is not None:
                    conn.execute(
                        text("UPDATE restaurants SET image_url = :url WHERE id = :id"),
                        {"url": new_url, "id": rid},
                    )
            tx.commit()
            summary["applied"] = True
            return summary
        except Exception:
            if tx.is_active:
                tx.rollback()
            raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Khôi phục ảnh cửa hàng thật từ Cloudinary ptc1/restaurants/.")
    parser.add_argument("--apply", action="store_true", help="Thực sự ghi DB (mặc định là dry-run).")
    parser.add_argument("--expect-matched", type=int, default=None, help="Kiểm tra số quán khớp asset ptc1/restaurants/.")
    parser.add_argument("--expect-null", type=int, default=None, help="Kiểm tra số quán sẽ có image_url = NULL.")
    args = parser.parse_args()

    result = run_sync(
        apply=args.apply,
        expect_matched=args.expect_matched,
        expect_null=args.expect_null,
    )
    print(
        f"mode={'APPLY' if result['applied'] else 'DRY_RUN'} "
        f"total={result['total']} matched={result['matched']} "
        f"null={result['nulls']} changes={len(result['changes'])} "
        f"invalid={result['invalid']} orphans={result['orphans']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
