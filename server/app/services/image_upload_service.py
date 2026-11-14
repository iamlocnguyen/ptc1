import os
import uuid
import time
import logging
from typing import Dict, Any, Optional
from fastapi import UploadFile, Request, HTTPException, status

from server.app.core.config import settings

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".svg"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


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

        # 4. Dự phòng lưu trữ cục bộ trên máy chủ (Local Storage)
        upload_dir = settings.UPLOAD_DIR
        os.makedirs(upload_dir, exist_ok=True)

        unique_name = f"{uuid.uuid4().hex[:12]}_{int(time.time())}{ext}"
        local_path = os.path.join(upload_dir, unique_name)

        with open(local_path, "wb") as f:
            f.write(contents)

        base_url = str(request.base_url).rstrip("/")
        local_url = f"{base_url}/uploads/{unique_name}"

        logger.info("Lưu ảnh thành công cục bộ: %s", local_url)
        return {
            "url": local_url,
            "filename": original_filename,
            "size": file_size,
            "storage": "local",
        }
