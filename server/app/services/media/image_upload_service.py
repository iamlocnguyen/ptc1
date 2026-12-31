"""Local image upload & storage service (JPG/PNG only, max 2 MB, saved on Backend disk)."""
from dataclasses import dataclass
from io import BytesIO
import logging
import os
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit
import uuid

from fastapi import HTTPException, Request, UploadFile, status

from server.app.core.config import settings
from server.app.typedefs.admin import ImageUploadResultDict

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_PIL_FORMATS = {"JPEG", "PNG"}
MAX_FILE_SIZE = settings.MAX_UPLOAD_IMAGE_BYTES  # 2 MB per Section 3.3.1 & Table 3.56


@dataclass(frozen=True)
class ImageUploadProfile:
    """Storage subfolder and naming prefix for each uploaded asset type."""

    name: str
    local_subdir: str
    file_prefix: str
    label: str


AVATAR_UPLOAD_PROFILE = ImageUploadProfile(
    name="avatar",
    local_subdir="avatars",
    file_prefix="u",
    label="ảnh đại diện",
)

RESTAURANT_UPLOAD_PROFILE = ImageUploadProfile(
    name="restaurant",
    local_subdir="restaurants",
    file_prefix="r",
    label="ảnh quán ăn",
)

DISH_UPLOAD_PROFILE = ImageUploadProfile(
    name="dish",
    local_subdir="dishes",
    file_prefix="d",
    label="ảnh món ăn",
)

LICENSE_PROOF_UPLOAD_PROFILE = ImageUploadProfile(
    name="license_proof",
    local_subdir="license-proofs",
    file_prefix="lic",
    label="ảnh minh chứng giấy phép",
)


def _detect_image_ext(contents: bytes, original_ext: str) -> str:
    """Validate actual image bytes are JPG or PNG using magic bytes (and Pillow if available)."""
    if contents.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if contents.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    try:
        from PIL import Image

        with Image.open(BytesIO(contents)) as img:
            fmt = (img.format or "").upper()
            if fmt == "JPEG":
                return ".jpg"
            if fmt == "PNG":
                return ".png"
    except Exception:
        pass
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Ảnh không đúng định dạng (chỉ hỗ trợ JPG hoặc PNG).",
    )


class ImageUploadService:
    """Validates and stores JPG/PNG images (<= 2 MB) on Backend local storage (`/uploads`)."""

    @staticmethod
    async def _save_local(
        file: UploadFile,
        request: Request,
        profile: ImageUploadProfile,
        entity_tag: str = "",
    ) -> ImageUploadResultDict:
        original_filename = file.filename or "upload.png"
        ext = os.path.splitext(original_filename)[1].lower()
        if ext and ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ảnh không đúng định dạng (chỉ hỗ trợ JPG hoặc PNG).",
            )

        contents = await file.read()
        if not contents:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tập tin ảnh rỗng.",
            )
        if len(contents) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ảnh không đúng định dạng hoặc quá lớn (tối đa 2 MB).",
            )

        verified_ext = _detect_image_ext(contents, ext)
        upload_root = Path(settings.UPLOAD_DIR).resolve()
        target_dir = upload_root / profile.local_subdir
        target_dir.mkdir(parents=True, exist_ok=True)

        prefix = f"{profile.file_prefix}_{entity_tag}_" if entity_tag else f"{profile.file_prefix}_"
        filename = f"{prefix}{uuid.uuid4().hex}{verified_ext}"
        dest_path = target_dir / filename
        dest_path.write_bytes(contents)

        rel_url = f"/uploads/{profile.local_subdir}/{filename}"
        return {
            "url": rel_url,
            "public_id": f"{profile.local_subdir}/{filename}",
            "storage": "local",
            "local_path": str(dest_path),
        }

    @staticmethod
    async def upload_image(
        file: UploadFile,
        request: Request,
        folder: str = "dishes",
    ) -> ImageUploadResultDict:
        """Upload a dish or general image to local storage."""
        subdir = folder.split("/")[-1] if folder else "dishes"
        profile = ImageUploadProfile(
            name=subdir,
            local_subdir=subdir,
            file_prefix=subdir[:4] or "img",
            label="ảnh",
        )
        return await ImageUploadService._save_local(file=file, request=request, profile=profile)

    @staticmethod
    async def upload_avatar(
        file: UploadFile,
        request: Request,
        user_id: int,
    ) -> ImageUploadResultDict:
        """Upload a user avatar (JPG/PNG <= 2 MB) to `/uploads/avatars/`."""
        return await ImageUploadService._save_local(
            file=file,
            request=request,
            profile=AVATAR_UPLOAD_PROFILE,
            entity_tag=str(user_id),
        )

    @staticmethod
    async def upload_restaurant_image(
        file: UploadFile,
        request: Request,
        restaurant_id: Optional[int] = None,
    ) -> ImageUploadResultDict:
        """Upload a restaurant cover image (JPG/PNG <= 2 MB) to `/uploads/restaurants/`."""
        tag = str(restaurant_id) if restaurant_id is not None else "new"
        return await ImageUploadService._save_local(
            file=file,
            request=request,
            profile=RESTAURANT_UPLOAD_PROFILE,
            entity_tag=tag,
        )

    @staticmethod
    async def upload_license_proof_image(
        file: UploadFile,
        request: Request,
        restaurant_id: int,
        license_code: str,
    ) -> ImageUploadResultDict:
        """Upload a restaurant license proof image (JPG/PNG <= 2 MB) to `/uploads/license-proofs/`."""
        safe_code = "".join(ch for ch in license_code.upper() if ch.isalnum())[:16] or "LIC"
        return await ImageUploadService._save_local(
            file=file,
            request=request,
            profile=LICENSE_PROOF_UPLOAD_PROFILE,
            entity_tag=f"r{restaurant_id}_{safe_code}",
        )

    @staticmethod
    def cleanup_uploaded_image(upload_result: Optional[ImageUploadResultDict]) -> None:
        """Remove a freshly written local file if the subsequent DB commit failed."""
        if not upload_result:
            return
        local_path = upload_result.get("local_path")
        if local_path and isinstance(local_path, str):
            try:
                Path(local_path).unlink(missing_ok=True)
            except OSError as exc:
                logger.warning("Could not remove temporary uploaded file %s: %s", local_path, exc)

    @staticmethod
    def delete_local_file_by_url(url: Optional[str]) -> bool:
        """Safely delete a previously stored `/uploads/...` file on disk, blocking path traversal."""
        if not url:
            return False
        path_part = urlsplit(url.strip()).path
        if not path_part.startswith("/uploads/"):
            return False
        rel = path_part[len("/uploads/"):].lstrip("/")
        upload_root = Path(settings.UPLOAD_DIR).resolve()
        try:
            candidate = (upload_root / rel).resolve()
            if upload_root not in candidate.parents:
                return False
            if candidate.is_file():
                candidate.unlink(missing_ok=True)
                return True
        except OSError as exc:
            logger.warning("Could not delete local upload %s: %s", url, exc)
        return False
