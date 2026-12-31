"""Helper service for restaurant licenses stored in `restaurants.licenses` JSONB."""
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence

from sqlalchemy.orm import Session

from server.app.models.restaurant import LICENSE_LABEL_MAP
from server.app.typedefs.recommendation import LicenseBadgeDict

STANDARD_LICENSE_CODES = ("ATTP", "PCCC", "GPKD")


class ServiceLicenseService:
    """Provides standard license normalization & badge resolution backed by `restaurants.licenses` JSONB."""

    @staticmethod
    def resolve_badges(
        db: Session,
        codes: Optional[Sequence[str]],
        proof_images: Optional[Dict[str, str]] = None,
    ) -> List[LicenseBadgeDict]:
        """Resolve license codes + optional proof image URLs into badge dictionaries."""
        images = proof_images or {}
        badges: List[LicenseBadgeDict] = []
        seen = set()
        for raw in (codes or []):
            code = str(raw or "").strip().upper()
            if not code or code in seen:
                continue
            seen.add(code)
            badges.append(
                {
                    "code": code,
                    "label": LICENSE_LABEL_MAP.get(code, code),
                    "image_url": None,
                    "proof_image_url": images.get(code),
                }
            )
        return badges

    @staticmethod
    def validate_and_canonicalize_codes(db: Session, raw_codes: Sequence[str]) -> List[str]:
        """Normalize license codes to uppercase deduplicated list."""
        result: List[str] = []
        seen = set()
        for raw in (raw_codes or []):
            code = str(raw or "").strip().upper()
            if code and code not in seen:
                seen.add(code)
                result.append(code)
        return result

    @staticmethod
    def list_licenses(db: Session, include_inactive: bool = False) -> List[Dict[str, object]]:
        """Return the standard 3 service license types (ATTP, PCCC, GPKD)."""
        now = datetime.now(timezone.utc)
        return [
            {
                "id": idx + 1,
                "code": code,
                "label": LICENSE_LABEL_MAP[code],
                "image_url": None,
                "sort_order": idx + 1,
                "is_active": True,
                "usage_count": 0,
                "created_at": now,
                "updated_at": now,
            }
            for idx, code in enumerate(STANDARD_LICENSE_CODES)
        ]
