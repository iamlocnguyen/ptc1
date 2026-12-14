import logging
import re
import unicodedata
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Dict, List, Mapping, Optional, Protocol, Sequence
from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from server.app.core.url_validation import validate_image_url
from server.app.models.service_license_type import ServiceLicenseType
from server.app.schemas.service_license import (
    MAX_ACTIVE_LICENSE_TYPES,
    MAX_LICENSES_PER_RESTAURANT,
    ServiceLicenseDeleteResponse,
    ServiceLicenseTypeCreate,
    ServiceLicenseTypeResponse,
    ServiceLicenseTypeUpdate,
    validate_license_label,
)
from server.app.typedefs.recommendation import LicenseBadgeDict

if TYPE_CHECKING:
    from server.app.models.restaurant import Restaurant


class _LicenseTargetRestaurant(Protocol):
    """Giao diện quán ăn có các trường chứng chỉ để gắn danh sách badge."""

    @property
    def service_licenses(self) -> List[str]:
        ...

    @property
    def service_license_images(self) -> Dict[str, str]:
        ...

    @property
    def license_badges(self) -> List[LicenseBadgeDict]:
        ...

    @license_badges.setter
    def license_badges(self, value: Sequence[LicenseBadgeDict]) -> None:
        ...
from server.app.services.image_upload_service import (
    ImageUploadService,
    LICENSE_BADGE_UPLOAD_PROFILE,
    LICENSE_PROOF_UPLOAD_PROFILE,
)

logger = logging.getLogger(__name__)

# Danh mục hạt giống mặc định (bảo toàn 100% mã cũ đang lưu trong restaurants.service_licenses)
DEFAULT_LICENSE_SEEDS: tuple[tuple[str, str, int], ...] = (
    ("ATTP", "ATTP", 10),
    ("PCCC", "PCCC", 20),
    ("GPKD", "GPKD", 30),
)


class ServiceLicenseService:
    """Nghiệp vụ quản lý danh mục giấy phép / nhãn chứng nhận quán ăn và ánh xạ badge động."""

    @staticmethod
    def generate_code(label: str) -> str:
        """Sinh mã định danh bất biến (ASCII UPPER_SNAKE) từ tên hiển thị tiếng Việt.

        Args:
            label: Tên nhãn đã được chuẩn hoá.

        Returns:
            Mã in hoa dạng `[A-Z0-9_]` dài 2..36 ký tự (VD: "Quán sạch" -> "QUAN_SACH").
        """
        replaced = label.replace("đ", "d").replace("Đ", "D")
        nfkd = unicodedata.normalize("NFKD", replaced)
        ascii_only = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
        code = re.sub(r"[^A-Za-z0-9]+", "_", ascii_only).strip("_").upper()
        if not code:
            code = "LICENSE"
        return code[:36]

    @staticmethod
    def ensure_schema_and_seed(conn: Connection) -> None:
        """Tạo bảng, chỉ mục duy nhất không phân biệt hoa/thường, seed mặc định và backfill dữ liệu quán cũ.

        Hàm chạy idempotent (gọi lặp nhiều lần cho kết quả giống hệt nhau, không ghi đè nhãn Admin đã sửa).
        """
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS service_license_types (
                id SERIAL PRIMARY KEY,
                code VARCHAR(40) NOT NULL,
                label VARCHAR(24) NOT NULL,
                image_url VARCHAR(1000) DEFAULT NULL,
                sort_order SMALLINT NOT NULL DEFAULT 100,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """))
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_service_license_types_code_ci "
            "ON service_license_types (lower(code));"
        ))
        conn.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_service_license_types_label_ci "
            "ON service_license_types (lower(btrim(label)));"
        ))

        # 1. Seed các loại cơ bản (không ghi đè nếu đã tồn tại)
        for code, label, sort_order in DEFAULT_LICENSE_SEEDS:
            conn.execute(
                text("""
                    INSERT INTO service_license_types (code, label, sort_order, is_active)
                    VALUES (:code, :label, :sort_order, TRUE)
                    ON CONFLICT (lower(code)) DO NOTHING;
                """),
                {"code": code, "label": label, "sort_order": sort_order},
            )

        # 2. Backfill toàn bộ chuỗi đang có trong restaurants.service_licenses vào danh mục & chuẩn hoá mảng quán
        has_restaurants = conn.execute(
            text("SELECT to_regclass('public.restaurants') IS NOT NULL;")
        ).scalar()
        if not has_restaurants:
            return

        # Bổ sung cột JSONB lưu ảnh minh chứng riêng theo từng quán (idempotent cho DB hiện hữu)
        conn.execute(text("""
            ALTER TABLE restaurants
            ADD COLUMN IF NOT EXISTS service_license_images JSONB NOT NULL DEFAULT '{}'::jsonb;
        """))

        distinct_raw_rows = conn.execute(text("""
            SELECT DISTINCT btrim(elem) AS raw_val
            FROM restaurants, unnest(service_licenses) AS elem
            WHERE btrim(elem) <> ''
            ORDER BY raw_val;
        """)).fetchall()

        existing_rows = conn.execute(text(
            "SELECT code, label FROM service_license_types;"
        )).fetchall()
        code_by_lower: Dict[str, str] = {}
        label_by_lower: Dict[str, str] = {}
        for row in existing_rows:
            code_by_lower[row[0].lower()] = row[0]
            label_by_lower[row[1].strip().lower()] = row[0]

        raw_to_canonical: Dict[str, str] = {}
        for (raw_val,) in distinct_raw_rows:
            lowered = raw_val.strip().lower()
            if lowered in code_by_lower:
                raw_to_canonical[raw_val] = code_by_lower[lowered]
                continue
            if lowered in label_by_lower:
                raw_to_canonical[raw_val] = label_by_lower[lowered]
                continue

            # Tạo mục danh mục mới cho chuỗi hợp lệ chưa có
            try:
                clean_label = validate_license_label(raw_val[:24])
            except ValueError:
                continue
            base_code = ServiceLicenseService.generate_code(clean_label)
            candidate_code = base_code
            suffix = 2
            while candidate_code.lower() in code_by_lower:
                candidate_code = f"{base_code[:33]}_{suffix}"
                suffix += 1
            conn.execute(
                text("""
                    INSERT INTO service_license_types (code, label, sort_order, is_active)
                    VALUES (:code, :label, 100, TRUE)
                    ON CONFLICT (lower(code)) DO NOTHING;
                """),
                {"code": candidate_code, "label": clean_label},
            )
            code_by_lower[candidate_code.lower()] = candidate_code
            label_by_lower[clean_label.lower()] = candidate_code
            raw_to_canonical[raw_val] = candidate_code

        # 3. Chuẩn hoá lại restaurants.service_licenses nếu có biến thể hoa/thường hoặc trùng lặp
        rest_rows = conn.execute(text("""
            SELECT id, service_licenses
            FROM restaurants
            WHERE cardinality(service_licenses) > 0;
        """)).fetchall()
        for rest_id, raw_list in rest_rows:
            canonical_list: List[str] = []
            for item in raw_list or []:
                trimmed = (item or "").strip()
                if not trimmed:
                    continue
                mapped = raw_to_canonical.get(trimmed) or code_by_lower.get(trimmed.lower()) or trimmed
                if mapped not in canonical_list:
                    canonical_list.append(mapped)
            if canonical_list != list(raw_list or []):
                conn.execute(
                    text("UPDATE restaurants SET service_licenses = :codes WHERE id = :rid;"),
                    {"codes": canonical_list, "rid": rest_id},
                )

    @staticmethod
    def _ensure_defaults_if_empty(db: Session) -> None:
        """Đảm bảo danh mục có sẵn hạt giống tối thiểu trong môi trường test DB trống."""
        has_any = db.scalar(select(ServiceLicenseType.id).limit(1))
        if has_any is not None:
            return
        for code, label, sort_order in DEFAULT_LICENSE_SEEDS:
            db.add(ServiceLicenseType(code=code, label=label, sort_order=sort_order, is_active=True))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()

    @staticmethod
    def get_catalog_map(db: Session) -> Dict[str, ServiceLicenseType]:
        """Tải toàn bộ danh mục nhãn chứng nhận thành từ điển theo mã code (1 query, chống N+1)."""
        rows = db.scalars(
            select(ServiceLicenseType).order_by(ServiceLicenseType.sort_order.asc(), ServiceLicenseType.id.asc())
        ).all()
        return {row.code: row for row in rows}

    @staticmethod
    def resolve_badges(
        codes: Optional[Sequence[str]],
        catalog: Mapping[str, ServiceLicenseType],
        proof_images: Optional[Mapping[str, object]] = None,
    ) -> List[LicenseBadgeDict]:
        """Ánh xạ danh sách mã code trên quán sang danh sách badge đang kích hoạt, sắp theo `sort_order`.

        Args:
            codes: Mảng mã `service_licenses` của quán.
            catalog: Bản đồ `code -> ServiceLicenseType` đã tải trước.
            proof_images: Bản đồ `code -> proof_image_url` ảnh minh chứng riêng của quán (tuỳ chọn).

        Returns:
            Danh sách dict `{code, label, image_url, proof_image_url}` chỉ gồm các nhãn `is_active=True`.
        """
        if not codes:
            return []
        ci_lookup = {k.lower(): v for k, v in catalog.items()}
        proof_map: Dict[str, str] = {}
        if isinstance(proof_images, Mapping):
            for k, v in proof_images.items():
                if isinstance(k, str) and isinstance(v, str) and v.strip():
                    proof_map[k.strip().lower()] = v.strip()
        matched: List[ServiceLicenseType] = []
        seen_codes: set[str] = set()
        for raw in codes:
            if not raw:
                continue
            key = raw.strip()
            item = catalog.get(key) or ci_lookup.get(key.lower())
            if item is not None and item.is_active and item.code not in seen_codes:
                seen_codes.add(item.code)
                matched.append(item)
        matched.sort(key=lambda x: (x.sort_order, x.id or 0))
        return [
            {
                "code": item.code,
                "label": item.label,
                "image_url": item.image_url,
                "proof_image_url": proof_map.get(item.code.lower()),
            }
            for item in matched
        ]

    @staticmethod
    def attach_badges_to_restaurants(
        db: Session,
        restaurants: Sequence[_LicenseTargetRestaurant],
    ) -> None:
        """Gắn thuộc tính `license_badges` (kèm `proof_image_url`) cho một hoặc nhiều quán bằng đúng 1 query danh mục."""
        if not restaurants:
            return
        catalog = ServiceLicenseService.get_catalog_map(db)
        for rest in restaurants:
            rest.license_badges = ServiceLicenseService.resolve_badges(
                rest.service_licenses,
                catalog,
                rest.service_license_images,
            )

    @staticmethod
    def resolve_active_code(db: Session, raw_code: str) -> str:
        """Chuẩn hoá và xác thực 1 mã chứng chỉ phải tồn tại và đang kích hoạt trong danh mục.

        Args:
            db: Phiên làm việc SQLAlchemy.
            raw_code: Mã hoặc tên chứng chỉ truyền từ request.

        Returns:
            Mã `code` chuẩn (in hoa bất biến) trong `service_license_types`.

        Raises:
            HTTPException(422): Nếu mã rỗng, không tồn tại hoặc đang bị tạm ẩn.
        """
        token = (raw_code or "").strip()
        if not token or len(token) > 40 or "/" in token or "\\" in token or ".." in token:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Mã chứng chỉ không hợp lệ.",
            )
        ServiceLicenseService._ensure_defaults_if_empty(db)
        low = token.lower()
        rows = db.scalars(select(ServiceLicenseType)).all()
        for row in rows:
            if row.code.lower() == low or row.label.strip().lower() == low:
                if not row.is_active:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Chứng chỉ '{row.label}' hiện đang bị tạm ẩn.",
                    )
                return row.code
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Chứng chỉ '{token}' không tồn tại trong danh mục.",
        )

    @staticmethod
    def prune_removed_proof_images(
        restaurant: "Restaurant",
        allowed_codes: Sequence[str],
    ) -> List[str]:
        """Gỡ các ảnh minh chứng thuộc những chứng chỉ đã bị bỏ chọn khỏi `restaurant.service_license_images`.

        Returns:
            Danh sách URL ảnh minh chứng đã bị gỡ để gọi dọn tệp lưu trữ sau khi commit.
        """
        current = getattr(restaurant, "service_license_images", None)
        if not isinstance(current, dict) or not current:
            return []
        allowed_set = set(allowed_codes or [])
        kept: Dict[str, str] = {}
        removed_urls: List[str] = []
        changed = False
        for k, v in current.items():
            if k in allowed_set and isinstance(v, str) and v.strip():
                kept[k] = v
            else:
                changed = True
                if isinstance(v, str) and v.strip():
                    removed_urls.append(v.strip())
        if changed:
            restaurant.service_license_images = kept
            flag_modified(restaurant, "service_license_images")
        return removed_urls

    @staticmethod
    def validate_and_canonicalize_codes(
        db: Session,
        raw_codes: Sequence[str],
    ) -> List[str]:
        """Kiểm tra danh sách mã giấy phép khi tạo/sửa quán: giới hạn số lượng, khử trùng và khớp danh mục active.

        Raises:
            HTTPException(422): Nếu vượt quá 8 nhãn hoặc chứa mã không tồn tại / đã bị tắt.
        """
        if not raw_codes:
            return []

        ServiceLicenseService._ensure_defaults_if_empty(db)

        cleaned_inputs: List[str] = []
        seen_lower: set[str] = set()
        for item in raw_codes:
            s = (item or "").strip()
            if not s:
                continue
            low = s.lower()
            if low not in seen_lower:
                seen_lower.add(low)
                cleaned_inputs.append(s)

        if len(cleaned_inputs) > MAX_LICENSES_PER_RESTAURANT:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Mỗi quán chỉ được gắn tối đa {MAX_LICENSES_PER_RESTAURANT} nhãn chứng nhận.",
            )

        stmt = select(ServiceLicenseType)
        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            # Khóa FOR SHARE để tránh race condition với lệnh hard-delete song song
            stmt = stmt.with_for_update(read=True)
        catalog_rows = db.scalars(stmt).all()

        by_code_ci = {row.code.lower(): row for row in catalog_rows}
        by_label_ci = {row.label.strip().lower(): row for row in catalog_rows}

        canonical: List[str] = []
        invalid_items: List[str] = []
        for token in cleaned_inputs:
            low = token.lower()
            matched = by_code_ci.get(low) or by_label_ci.get(low)
            if matched is None or not matched.is_active:
                invalid_items.append(token)
                continue
            if matched.code not in canonical:
                canonical.append(matched.code)

        if invalid_items:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Nhãn chứng nhận không tồn tại hoặc đã bị tắt: {', '.join(invalid_items)}.",
            )
        return canonical

    @staticmethod
    def _get_usage_counts(db: Session) -> Dict[str, int]:
        """Đếm số quán đang dùng từng mã chứng nhận trong 1 truy vấn SQL (không N+1)."""
        rows = db.execute(text("""
            SELECT elem AS code, COUNT(DISTINCT id)::int AS cnt
            FROM restaurants, unnest(service_licenses) AS elem
            GROUP BY elem;
        """)).fetchall()
        return {row[0]: int(row[1]) for row in rows}

    @staticmethod
    def list_licenses(
        db: Session,
        *,
        include_inactive: bool = True,
    ) -> List[ServiceLicenseTypeResponse]:
        """Lấy danh sách danh mục nhãn chứng nhận kèm số quán đang sử dụng."""
        ServiceLicenseService._ensure_defaults_if_empty(db)
        stmt = select(ServiceLicenseType)
        if not include_inactive:
            stmt = stmt.where(ServiceLicenseType.is_active.is_(True))
        stmt = stmt.order_by(ServiceLicenseType.sort_order.asc(), ServiceLicenseType.id.asc())
        rows = db.scalars(stmt).all()
        usage_map = ServiceLicenseService._get_usage_counts(db)
        return [
            ServiceLicenseTypeResponse(
                id=row.id or 0,
                code=row.code,
                label=row.label,
                image_url=row.image_url,
                sort_order=row.sort_order,
                is_active=row.is_active,
                usage_count=usage_map.get(row.code, 0),
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
            for row in rows
        ]

    @staticmethod
    def get_license_by_id(db: Session, license_id: int) -> ServiceLicenseType:
        """Lấy 1 nhãn chứng nhận theo ID hoặc ném 404."""
        row = db.get(ServiceLicenseType, license_id)
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy nhãn chứng nhận với ID {license_id}.",
            )
        return row

    @staticmethod
    def create_license(
        db: Session,
        data: ServiceLicenseTypeCreate,
    ) -> ServiceLicenseTypeResponse:
        """Tạo mới một nhãn chứng nhận trong danh mục (tự sinh mã code bất biến)."""
        active_count = db.scalar(
            select(func.count(ServiceLicenseType.id)).where(ServiceLicenseType.is_active.is_(True))
        ) or 0
        if active_count >= MAX_ACTIVE_LICENSE_TYPES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Hệ thống chỉ cho phép tối đa {MAX_ACTIVE_LICENSE_TYPES} nhãn chứng nhận đang hoạt động.",
            )

        # Kiểm tra trùng label (không phân biệt hoa/thường) để trả lỗi 409 rõ ràng kèm bản ghi cũ
        existing_by_label = db.scalars(
            select(ServiceLicenseType).where(func.lower(func.btrim(ServiceLicenseType.label)) == data.label.lower())
        ).first()
        if existing_by_label is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": f"Nhãn '{data.label}' đã tồn tại trong danh mục (mã: {existing_by_label.code}).",
                    "code": "LICENSE_LABEL_DUPLICATE",
                    "existing_id": existing_by_label.id,
                    "existing_code": existing_by_label.code,
                    "existing_label": existing_by_label.label,
                    "existing_is_active": existing_by_label.is_active,
                },
            )

        base_code = ServiceLicenseService.generate_code(data.label)
        existing_codes = {
            c.lower() for c in db.scalars(select(ServiceLicenseType.code)).all()
        }
        candidate_code = base_code
        suffix = 2
        while candidate_code.lower() in existing_codes:
            candidate_code = f"{base_code[:33]}_{suffix}"
            suffix += 1

        now = datetime.now(timezone.utc)
        item = ServiceLicenseType(
            code=candidate_code,
            label=data.label,
            image_url=data.image_url,
            sort_order=data.sort_order,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        db.add(item)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Nhãn '{data.label}' hoặc mã '{candidate_code}' đã tồn tại.",
            ) from exc
        db.refresh(item)
        return ServiceLicenseTypeResponse(
            id=item.id or 0,
            code=item.code,
            label=item.label,
            image_url=item.image_url,
            sort_order=item.sort_order,
            is_active=item.is_active,
            usage_count=0,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    @staticmethod
    def update_license(
        db: Session,
        license_id: int,
        data: ServiceLicenseTypeUpdate,
    ) -> ServiceLicenseTypeResponse:
        """Cập nhật tên hiển thị, ảnh, thứ tự hoặc trạng thái kích hoạt của nhãn (mã code bất biến)."""
        item = db.scalars(
            select(ServiceLicenseType).where(ServiceLicenseType.id == license_id).with_for_update()
        ).first()
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy nhãn chứng nhận với ID {license_id}.",
            )

        update_data = data.model_dump(exclude_unset=True)
        old_image_url = item.image_url
        image_updated = "image_url" in update_data

        if "label" in update_data and update_data["label"] is not None:
            new_label = update_data["label"]
            conflict = db.scalars(
                select(ServiceLicenseType).where(
                    func.lower(func.btrim(ServiceLicenseType.label)) == new_label.lower(),
                    ServiceLicenseType.id != license_id,
                )
            ).first()
            if conflict is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Tên nhãn '{new_label}' đã tồn tại trong danh mục.",
                )
            item.label = new_label

        if image_updated:
            item.image_url = update_data["image_url"]
        if "sort_order" in update_data and update_data["sort_order"] is not None:
            item.sort_order = update_data["sort_order"]
        if "is_active" in update_data and update_data["is_active"] is not None:
            item.is_active = update_data["is_active"]

        item.updated_at = datetime.now(timezone.utc)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Tên nhãn đã tồn tại trong danh mục.",
            ) from exc
        db.refresh(item)

        if image_updated and old_image_url and old_image_url != item.image_url:
            ImageUploadService.cleanup_managed_image_url(
                old_image_url, profile=LICENSE_BADGE_UPLOAD_PROFILE
            )

        usage_map = ServiceLicenseService._get_usage_counts(db)
        return ServiceLicenseTypeResponse(
            id=item.id or 0,
            code=item.code,
            label=item.label,
            image_url=item.image_url,
            sort_order=item.sort_order,
            is_active=item.is_active,
            usage_count=usage_map.get(item.code, 0),
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    @staticmethod
    def set_license_image(
        db: Session,
        license_id: int,
        image_url: Optional[str],
    ) -> ServiceLicenseTypeResponse:
        """Gắn hoặc gỡ ảnh biểu tượng cho nhãn chứng nhận trong transaction có khóa hàng."""
        item = db.scalars(
            select(ServiceLicenseType).where(ServiceLicenseType.id == license_id).with_for_update()
        ).first()
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy nhãn chứng nhận với ID {license_id}.",
            )

        try:
            normalized_url = validate_image_url(image_url)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        old_image_url = item.image_url
        item.image_url = normalized_url
        item.updated_at = datetime.now(timezone.utc)
        try:
            db.commit()
            db.refresh(item)
        except Exception:
            db.rollback()
            raise

        if old_image_url and old_image_url != normalized_url:
            ImageUploadService.cleanup_managed_image_url(
                old_image_url, profile=LICENSE_BADGE_UPLOAD_PROFILE
            )

        usage_map = ServiceLicenseService._get_usage_counts(db)
        return ServiceLicenseTypeResponse(
            id=item.id or 0,
            code=item.code,
            label=item.label,
            image_url=item.image_url,
            sort_order=item.sort_order,
            is_active=item.is_active,
            usage_count=usage_map.get(item.code, 0),
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    @staticmethod
    def delete_license(
        db: Session,
        license_id: int,
        *,
        hard: bool = False,
    ) -> ServiceLicenseDeleteResponse:
        """Ẩn mềm (mặc định) hoặc xoá vĩnh viễn nhãn chứng nhận (gỡ mã khỏi mọi quán trong 1 transaction)."""
        item = db.scalars(
            select(ServiceLicenseType).where(ServiceLicenseType.id == license_id).with_for_update()
        ).first()
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Không tìm thấy nhãn chứng nhận với ID {license_id}.",
            )

        code = item.code
        label = item.label
        old_image_url = item.image_url

        if not hard:
            item.is_active = False
            item.updated_at = datetime.now(timezone.utc)
            db.commit()
            usage_map = ServiceLicenseService._get_usage_counts(db)
            return ServiceLicenseDeleteResponse(
                id=license_id,
                code=code,
                label=label,
                hard_deleted=False,
                affected_restaurants=usage_map.get(code, 0),
                message=f"Đã tạm ẩn nhãn '{label}' khỏi danh sách chọn và ứng dụng Mobile.",
            )

        # Xoá vĩnh viễn: thu thập toàn bộ ảnh minh chứng của các quán đang dùng mã này trước khi gỡ
        proof_rows = db.execute(
            text("""
                SELECT service_license_images ->> :code AS proof_url
                FROM restaurants
                WHERE service_license_images ? :code;
            """),
            {"code": code},
        ).fetchall()
        orphan_proof_urls = [row[0] for row in proof_rows if row[0]]

        # Gỡ mã khỏi mảng service_licenses và xoá khoá tương ứng trong service_license_images trong cùng 1 transaction
        res = db.execute(
            text("""
                UPDATE restaurants
                SET service_licenses = array_remove(service_licenses, :code),
                    service_license_images = service_license_images - :code
                WHERE service_licenses @> ARRAY[:code]::text[]
                   OR service_license_images ? :code;
            """),
            {"code": code},
        )
        affected = int(res.rowcount or 0)
        db.delete(item)
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise

        if old_image_url:
            ImageUploadService.cleanup_managed_image_url(
                old_image_url, profile=LICENSE_BADGE_UPLOAD_PROFILE
            )
        for proof_url in orphan_proof_urls:
            ImageUploadService.cleanup_managed_image_url(
                proof_url, profile=LICENSE_PROOF_UPLOAD_PROFILE
            )

        return ServiceLicenseDeleteResponse(
            id=license_id,
            code=code,
            label=label,
            hard_deleted=True,
            affected_restaurants=affected,
            message=f"Đã xoá vĩnh viễn nhãn '{label}' và gỡ khỏi {affected} quán ăn.",
        )
