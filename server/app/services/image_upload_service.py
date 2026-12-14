import os
import uuid
import time
import logging
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlsplit
from fastapi import UploadFile, Request, HTTPException, status

from server.app.core.config import settings
from server.app.typedefs.admin import ImageUploadResultDict

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".svg"}
ALLOWED_STRICT_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_STRICT_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
MAX_AVATAR_PIXELS = 25_000_000  # 25MP chống decompression bomb
AVATAR_MAX_DIMENSION = 512
RESTAURANT_IMAGE_MAX_DIMENSION = 1024
LICENSE_IMAGE_MAX_DIMENSION = 256
LICENSE_PROOF_IMAGE_MAX_DIMENSION = 1280


@dataclass(frozen=True)
class ImageUploadProfile:
    """Cấu hình chuẩn hoá và lưu trữ ảnh theo từng thực thể."""

    name: str
    max_dimension: int
    cloud_folder_prefix: str
    local_subdir: str
    file_prefix: str
    label: str


AVATAR_UPLOAD_PROFILE = ImageUploadProfile(
    name="avatar",
    max_dimension=AVATAR_MAX_DIMENSION,
    cloud_folder_prefix="ptc1/avatars",
    local_subdir="avatars",
    file_prefix="u",
    label="ảnh đại diện",
)

RESTAURANT_UPLOAD_PROFILE = ImageUploadProfile(
    name="restaurant",
    max_dimension=RESTAURANT_IMAGE_MAX_DIMENSION,
    cloud_folder_prefix="ptc1/restaurants",
    local_subdir="restaurants",
    file_prefix="r",
    label="ảnh cửa hàng",
)

LICENSE_BADGE_UPLOAD_PROFILE = ImageUploadProfile(
    name="license",
    max_dimension=LICENSE_IMAGE_MAX_DIMENSION,
    cloud_folder_prefix="ptc1/licenses",
    local_subdir="licenses",
    file_prefix="lic",
    label="ảnh nhãn chứng nhận",
)

LICENSE_PROOF_UPLOAD_PROFILE = ImageUploadProfile(
    name="license_proof",
    max_dimension=LICENSE_PROOF_IMAGE_MAX_DIMENSION,
    cloud_folder_prefix="ptc1/license-proofs",
    local_subdir="license-proofs",
    file_prefix="proof",
    label="ảnh minh chứng giấy phép",
)


class ImageUploadService:
    """Dịch vụ xử lý tải ảnh từ thiết bị lên hệ thống (Cloudinary CDN và Local Fallback)."""

    @staticmethod
    async def upload_image(
        file: UploadFile,
        request: Request,
        folder: str = "ptc1/dishes",
    ) -> ImageUploadResultDict:
        """Xác thực tập tin ảnh, upload lên Cloudinary CDN hoặc lưu trữ cục bộ nếu offline."""
        original_filename = file.filename or "upload.png"
        ext = os.path.splitext(original_filename)[1].lower()

        # 1. Kiểm tra phần mở rộng tập tin
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Định dạng ảnh '{ext}' không được hỗ trợ. Vui lòng chọn ảnh JPG, PNG, WEBP, GIF hoặc SVG.",
            )

        # 2. Đọc nội dung file và kiểm tra dung lượng
        contents = await file.read()
        file_size = len(contents)

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tập tin ảnh không có dữ liệu (rỗng).",
            )

        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Dung lượng ảnh vượt quá giới hạn 10MB. Vui lòng nén hoặc chọn ảnh nhỏ hơn.",
            )

        # 3. Thử tải lên Cloudinary nếu có cấu hình
        cld_name = os.getenv("CLOUDINARY_CLOUD_NAME") or settings.CLOUDINARY_CLOUD_NAME
        cld_key = os.getenv("CLOUDINARY_API_KEY") or settings.CLOUDINARY_API_KEY
        cld_secret = os.getenv("CLOUDINARY_API_SECRET") or settings.CLOUDINARY_API_SECRET

        if cld_name and cld_key and cld_secret:
            try:
                import cloudinary
                import cloudinary.uploader

                cloudinary.config(
                    cloud_name=cld_name,
                    api_key=cld_key,
                    api_secret=cld_secret,
                    secure=True,
                )

                upload_result = cloudinary.uploader.upload(
                    contents,
                    folder=folder,
                    resource_type="image",
                    overwrite=True,
                )

                secure_url = upload_result.get("secure_url")
                if secure_url:
                    logger.info("Upload ảnh thành công lên Cloudinary: %s", secure_url)
                    return {
                        "url": str(secure_url),
                        "public_id": str(upload_result.get("public_id")) if upload_result.get("public_id") is not None else None,
                        "local_path": None,
                        "filename": original_filename,
                        "size": file_size,
                        "storage": "cloudinary",
                    }
            except Exception as exc:
                logger.warning(
                    "Không thể tải ảnh lên Cloudinary (%s), tự động chuyển sang lưu cục bộ: %s",
                    type(exc).__name__,
                    exc,
                )

        # 4. Dự phòng lưu trữ cục bộ trên máy chủ (Tự động nén WebP tối ưu tải trang)
        upload_dir = settings.UPLOAD_DIR
        os.makedirs(upload_dir, exist_ok=True)

        unique_name, saved_size = ImageUploadService._optimize_and_save_local(contents, ext, upload_dir)

        base_url = str(request.base_url).rstrip("/")
        local_url = f"{base_url}/uploads/{unique_name}"

        logger.info("Lưu và tối ưu ảnh thành công cục bộ: %s (kích thước: %s bytes)", local_url, saved_size)
        return {
            "url": local_url,
            "filename": original_filename,
            "size": saved_size,
            "storage": "local",
        }

    @staticmethod
    def _optimize_and_save_local(contents: bytes, ext: str, upload_dir: str) -> tuple[str, int]:
        """Tự động nén kích thước tối đa 1200px và chuyển đổi sang WebP chất lượng 85% để tối ưu tốc độ tải trang."""
        unique_base = f"{uuid.uuid4().hex[:12]}_{int(time.time())}"
        # Giữ nguyên định dạng gốc cho SVG và GIF động
        if ext in {".svg", ".gif"}:
            filename = f"{unique_base}{ext}"
            file_path = os.path.join(upload_dir, filename)
            with open(file_path, "wb") as f:
                f.write(contents)
            return filename, len(contents)

        try:
            import io
            from PIL import Image

            img = Image.open(io.BytesIO(contents))
            # Giới hạn kích thước tối đa 1200x1200px giữ nguyên tỉ lệ
            max_size = (1200, 1200)
            img.thumbnail(max_size, Image.Resampling.LANCZOS)

            # Đảm bảo color mode tương thích WebP
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA" if "A" in img.mode else "RGB")

            filename = f"{unique_base}.webp"
            file_path = os.path.join(upload_dir, filename)
            img.save(file_path, "WEBP", quality=85, method=6)
            optimized_size = os.path.getsize(file_path)
            return filename, optimized_size
        except Exception as exc:
            logger.warning("Không thể nén ảnh sang WebP (%s), lưu tệp gốc: %s", type(exc).__name__, exc)
            filename = f"{unique_base}{ext}"
            file_path = os.path.join(upload_dir, filename)
            with open(file_path, "wb") as f:
                f.write(contents)
            return filename, len(contents)

    @staticmethod
    async def _read_bounded_bytes(
        file: UploadFile,
        max_bytes: int = MAX_FILE_SIZE,
        *,
        label: str = "ảnh đại diện",
    ) -> bytes:
        """Đọc file theo chunk có giới hạn trần để tránh cạn bộ nhớ (OOM)."""
        buf = bytearray()
        total = 0
        chunk_size = 64 * 1024
        while True:
            chunk = await file.read(chunk_size)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Dung lượng {label} vượt quá giới hạn 10MB. Vui lòng chọn ảnh nhỏ hơn.",
                )
            buf.extend(chunk)
        if total == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Tập tin {label} không có dữ liệu (rỗng).",
            )
        return bytes(buf)

    @staticmethod
    def _sanitize_image_to_webp(
        raw: bytes,
        *,
        max_dimension: int = AVATAR_MAX_DIMENSION,
        label: str = "ảnh đại diện",
    ) -> bytes:
        """Xác thực magic bytes bằng Pillow, chặn SVG/GIF/BMP/ảnh động/polyglot/decompression bomb và re-encode sang WebP (xoá EXIF)."""
        import io
        from PIL import Image, ImageOps, UnidentifiedImageError

        prev_max_pixels = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = MAX_AVATAR_PIXELS
        try:
            with Image.open(io.BytesIO(raw)) as im:
                if (im.format or "").upper() not in ALLOWED_STRICT_IMAGE_FORMATS:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Tập tin {label} chỉ hỗ trợ định dạng JPEG, PNG hoặc WEBP.",
                    )
                if getattr(im, "n_frames", 1) > 1:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Không hỗ trợ {label} dạng ảnh động nhiều khung hình.",
                    )
                width, height = im.size
                if width * height > MAX_AVATAR_PIXELS:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Ảnh vượt quá giới hạn độ phân giải cho phép.",
                    )
                im.verify()

            with Image.open(io.BytesIO(raw)) as im:
                if getattr(im, "n_frames", 1) > 1:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Không hỗ trợ {label} dạng ảnh động nhiều khung hình.",
                    )
                im = ImageOps.exif_transpose(im)
                if im.mode not in ("RGB", "RGBA"):
                    im = im.convert("RGBA" if ("A" in im.mode or im.mode == "P") else "RGB")
                im.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
                out = io.BytesIO()
                im.save(out, "WEBP", quality=85, method=6)
                return out.getvalue()
        except HTTPException:
            raise
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tập tin không phải ảnh hợp lệ hoặc vượt quá giới hạn kích thước ảnh.",
            )
        finally:
            Image.MAX_IMAGE_PIXELS = prev_max_pixels

    @staticmethod
    async def _upload_sanitized_webp(
        file: UploadFile,
        request: Request,
        entity_id: int,
        profile: ImageUploadProfile,
    ) -> ImageUploadResultDict:
        """Pipeline dùng chung: kiểm tra đuôi/magic bytes/size, nén WebP xoá EXIF, lưu Cloudinary hoặc local."""
        original_filename = os.path.basename(file.filename or f"{profile.name}.png")
        ext = os.path.splitext(original_filename)[1].lower()
        if ext and ext not in ALLOWED_STRICT_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Định dạng {profile.label} '{ext}' không được hỗ trợ. Chỉ chấp nhận JPG, JPEG, PNG hoặc WEBP.",
            )

        raw_bytes = await ImageUploadService._read_bounded_bytes(
            file, MAX_FILE_SIZE, label=profile.label
        )
        sanitized_webp = ImageUploadService._sanitize_image_to_webp(
            raw_bytes,
            max_dimension=profile.max_dimension,
            label=profile.label,
        )
        unique_name = f"{profile.file_prefix}{entity_id}_{uuid.uuid4().hex[:12]}_{int(time.time())}.webp"

        # 1. Thử tải lên Cloudinary CDN
        cld_name = os.getenv("CLOUDINARY_CLOUD_NAME") or settings.CLOUDINARY_CLOUD_NAME
        cld_key = os.getenv("CLOUDINARY_API_KEY") or settings.CLOUDINARY_API_KEY
        cld_secret = os.getenv("CLOUDINARY_API_SECRET") or settings.CLOUDINARY_API_SECRET

        if cld_name and cld_key and cld_secret:
            try:
                import cloudinary
                import cloudinary.uploader

                cloudinary.config(
                    cloud_name=cld_name,
                    api_key=cld_key,
                    api_secret=cld_secret,
                    secure=True,
                )

                upload_result = cloudinary.uploader.upload(
                    sanitized_webp,
                    folder=f"{profile.cloud_folder_prefix}/{entity_id}",
                    public_id=os.path.splitext(unique_name)[0],
                    resource_type="image",
                    overwrite=False,
                )
                secure_url = upload_result.get("secure_url")
                if secure_url:
                    logger.info(
                        "Upload %s thành công lên Cloudinary cho id=%s",
                        profile.name,
                        entity_id,
                    )
                    return {
                        "url": str(secure_url),
                        "public_id": str(upload_result.get("public_id")) if upload_result.get("public_id") is not None else None,
                        "local_path": None,
                        "filename": unique_name,
                        "size": len(sanitized_webp),
                        "storage": "cloudinary",
                    }
            except Exception as exc:
                logger.warning(
                    "Không thể tải %s lên Cloudinary (%s), chuyển sang lưu cục bộ: %s",
                    profile.name,
                    type(exc).__name__,
                    exc,
                )

        # 2. Dự phòng lưu cục bộ tại UPLOAD_DIR/<local_subdir>/
        target_dir = os.path.join(settings.UPLOAD_DIR, profile.local_subdir)
        os.makedirs(target_dir, exist_ok=True)
        file_path = os.path.join(target_dir, unique_name)
        with open(file_path, "wb") as f:
            f.write(sanitized_webp)

        base_url = str(request.base_url).rstrip("/")
        local_url = f"{base_url}/uploads/{profile.local_subdir}/{unique_name}"
        logger.info(
            "Lưu %s cục bộ thành công cho id=%s (%s bytes)",
            profile.name,
            entity_id,
            len(sanitized_webp),
        )
        return {
            "url": local_url,
            "public_id": None,
            "local_path": file_path,
            "filename": unique_name,
            "size": len(sanitized_webp),
            "storage": "local",
        }

    @staticmethod
    async def upload_avatar(
        file: UploadFile,
        request: Request,
        user_id: int,
    ) -> ImageUploadResultDict:
        """Xác thực nghiêm ngặt và tải ảnh đại diện người dùng (JPEG/PNG/WEBP, re-encode WebP 512x512)."""
        return await ImageUploadService._upload_sanitized_webp(
            file=file,
            request=request,
            entity_id=user_id,
            profile=AVATAR_UPLOAD_PROFILE,
        )

    @staticmethod
    async def upload_restaurant_image(
        file: UploadFile,
        request: Request,
        restaurant_id: int,
    ) -> ImageUploadResultDict:
        """Xác thực nghiêm ngặt và tải ảnh đại diện cửa hàng (JPEG/PNG/WEBP, re-encode WebP tối đa 1024px)."""
        return await ImageUploadService._upload_sanitized_webp(
            file=file,
            request=request,
            entity_id=restaurant_id,
            profile=RESTAURANT_UPLOAD_PROFILE,
        )

    @staticmethod
    async def upload_license_image(
        file: UploadFile,
        request: Request,
        license_id: int,
    ) -> ImageUploadResultDict:
        """Xác thực nghiêm ngặt và tải ảnh biểu tượng nhãn chứng nhận (JPEG/PNG/WEBP, re-encode WebP tối đa 256px)."""
        return await ImageUploadService._upload_sanitized_webp(
            file=file,
            request=request,
            entity_id=license_id,
            profile=LICENSE_BADGE_UPLOAD_PROFILE,
        )

    @staticmethod
    async def upload_license_proof_image(
        file: UploadFile,
        request: Request,
        restaurant_id: int,
    ) -> ImageUploadResultDict:
        """Xác thực nghiêm ngặt và tải ảnh minh chứng giấy phép riêng của từng quán (JPEG/PNG/WEBP, re-encode WebP tối đa 1280px)."""
        return await ImageUploadService._upload_sanitized_webp(
            file=file,
            request=request,
            entity_id=restaurant_id,
            profile=LICENSE_PROOF_UPLOAD_PROFILE,
        )

    @staticmethod
    def cleanup_uploaded_image(upload_result: ImageUploadResultDict) -> None:
        """Dọn dẹp asset vừa upload nếu bước lưu DB bị lỗi (compensation)."""
        try:
            local_path = upload_result.get("local_path")
            if local_path and os.path.exists(local_path):
                os.remove(local_path)
            public_id = upload_result.get("public_id")
            if public_id and upload_result.get("storage") == "cloudinary":
                import cloudinary.uploader
                cloudinary.uploader.destroy(public_id, resource_type="image")
        except Exception as exc:
            logger.warning("Không thể dọn asset ảnh bù trừ: %s", exc)

    @staticmethod
    def cleanup_managed_image_url(
        url: Optional[str],
        *,
        profile: ImageUploadProfile = RESTAURANT_UPLOAD_PROFILE,
    ) -> None:
        """Chỉ dọn ảnh cũ nếu là asset do chính hệ thống lưu (local subdir hoặc folder Cloudinary của profile)."""
        if not url or not isinstance(url, str):
            return
        try:
            parsed = urlsplit(url.strip())
            path = parsed.path or ""
            marker = f"/uploads/{profile.local_subdir}/"
            if marker in path:
                filename = os.path.basename(path.split(marker, 1)[1])
                if filename and "/" not in filename and "\\" not in filename and ".." not in filename:
                    base_dir = os.path.abspath(os.path.join(settings.UPLOAD_DIR, profile.local_subdir))
                    candidate = os.path.abspath(os.path.join(base_dir, filename))
                    if candidate.startswith(base_dir + os.sep) and os.path.exists(candidate):
                        os.remove(candidate)
                return

            cloud_marker = f"/{profile.cloud_folder_prefix}/"
            if "cloudinary.com" in (parsed.hostname or "").lower() and cloud_marker in path:
                cld_name = os.getenv("CLOUDINARY_CLOUD_NAME") or settings.CLOUDINARY_CLOUD_NAME
                cld_key = os.getenv("CLOUDINARY_API_KEY") or settings.CLOUDINARY_API_KEY
                cld_secret = os.getenv("CLOUDINARY_API_SECRET") or settings.CLOUDINARY_API_SECRET
                if cld_name and cld_key and cld_secret:
                    tail = path.split(cloud_marker, 1)[1]
                    public_id = f"{profile.cloud_folder_prefix}/{os.path.splitext(tail)[0]}"
                    import cloudinary
                    import cloudinary.uploader

                    cloudinary.config(
                        cloud_name=cld_name,
                        api_key=cld_key,
                        api_secret=cld_secret,
                        secure=True,
                    )
                    cloudinary.uploader.destroy(public_id, resource_type="image")
        except Exception as exc:
            logger.warning("Không thể dọn asset ảnh cũ (%s): %s", url, exc)
