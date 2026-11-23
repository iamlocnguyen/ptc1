import os
import uuid
import time
import logging
from typing import Dict, Any
from fastapi import UploadFile, Request, HTTPException, status

from server.app.core.config import settings

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".svg"}
ALLOWED_AVATAR_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_AVATAR_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
MAX_AVATAR_PIXELS = 25_000_000  # 25MP chống decompression bomb
AVATAR_MAX_DIMENSION = 512


class ImageUploadService:
    """Dịch vụ xử lý tải ảnh từ thiết bị lên hệ thống (Cloudinary CDN và Local Fallback)."""

    @staticmethod
    async def upload_image(
        file: UploadFile,
        request: Request,
        folder: str = "ptc1/dishes",
    ) -> Dict[str, Any]:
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
                        "url": secure_url,
                        "public_id": upload_result.get("public_id"),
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
    async def _read_bounded_bytes(file: UploadFile, max_bytes: int = MAX_FILE_SIZE) -> bytes:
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
                    detail="Dung lượng ảnh đại diện vượt quá giới hạn 10MB. Vui lòng chọn ảnh nhỏ hơn.",
                )
            buf.extend(chunk)
        if total == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tập tin ảnh đại diện không có dữ liệu (rỗng).",
            )
        return bytes(buf)

    @staticmethod
    def _sanitize_avatar_to_webp(raw: bytes) -> bytes:
        """Xác thực magic bytes bằng Pillow, chặn SVG/GIF/BMP/polyglot/decompression bomb và re-encode sang WebP 512x512 (xoá EXIF)."""
        import io
        from PIL import Image, ImageOps, UnidentifiedImageError

        prev_max_pixels = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = MAX_AVATAR_PIXELS
        try:
            with Image.open(io.BytesIO(raw)) as im:
                if (im.format or "").upper() not in ALLOWED_AVATAR_FORMATS:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Ảnh đại diện chỉ hỗ trợ định dạng JPEG, PNG hoặc WEBP.",
                    )
                im.verify()

            with Image.open(io.BytesIO(raw)) as im:
                im = ImageOps.exif_transpose(im)
                if im.mode not in ("RGB", "RGBA"):
                    im = im.convert("RGBA" if "A" in im.mode or im.mode == "P" else "RGB")
                im.thumbnail((AVATAR_MAX_DIMENSION, AVATAR_MAX_DIMENSION), Image.Resampling.LANCZOS)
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
    async def upload_avatar(
        file: UploadFile,
        request: Request,
        user_id: int,
    ) -> Dict[str, Any]:
        """Xác thực nghiêm ngặt và tải ảnh đại diện người dùng (chỉ JPEG/PNG/WEBP, re-encode WebP 512x512)."""
        original_filename = os.path.basename(file.filename or "avatar.png")
        ext = os.path.splitext(original_filename)[1].lower()
        if ext and ext not in ALLOWED_AVATAR_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Định dạng ảnh đại diện '{ext}' không được hỗ trợ. Chỉ chấp nhận JPG, JPEG, PNG hoặc WEBP.",
            )

        raw_bytes = await ImageUploadService._read_bounded_bytes(file, MAX_FILE_SIZE)
        sanitized_webp = ImageUploadService._sanitize_avatar_to_webp(raw_bytes)
        unique_name = f"u{user_id}_{uuid.uuid4().hex[:12]}_{int(time.time())}.webp"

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
                    folder=f"ptc1/avatars/{user_id}",
                    public_id=os.path.splitext(unique_name)[0],
                    resource_type="image",
                    overwrite=False,
                )
                secure_url = upload_result.get("secure_url")
                if secure_url:
                    logger.info("Upload avatar thành công lên Cloudinary cho user_id=%s", user_id)
                    return {
                        "url": secure_url,
                        "public_id": upload_result.get("public_id"),
                        "local_path": None,
                        "filename": unique_name,
                        "size": len(sanitized_webp),
                        "storage": "cloudinary",
                    }
            except Exception as exc:
                logger.warning(
                    "Không thể tải avatar lên Cloudinary (%s), chuyển sang lưu cục bộ: %s",
                    type(exc).__name__,
                    exc,
                )

        # 2. Dự phòng lưu cục bộ tại UPLOAD_DIR/avatars/
        avatar_dir = os.path.join(settings.UPLOAD_DIR, "avatars")
        os.makedirs(avatar_dir, exist_ok=True)
        file_path = os.path.join(avatar_dir, unique_name)
        with open(file_path, "wb") as f:
            f.write(sanitized_webp)

        base_url = str(request.base_url).rstrip("/")
        local_url = f"{base_url}/uploads/avatars/{unique_name}"
        logger.info("Lưu avatar cục bộ thành công cho user_id=%s (%s bytes)", user_id, len(sanitized_webp))
        return {
            "url": local_url,
            "public_id": None,
            "local_path": file_path,
            "filename": unique_name,
            "size": len(sanitized_webp),
            "storage": "local",
        }

    @staticmethod
    def cleanup_uploaded_avatar(upload_result: Dict[str, Any]) -> None:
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
            logger.warning("Không thể dọn asset avatar bù trừ: %s", exc)
