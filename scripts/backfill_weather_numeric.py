"""Script tính ngầm điểm thời tiết và backfill cột `label` cho toàn bộ bảng `weather`.

Chạy idempotent: đọc từng lô bản ghi `weather`, gọi `weather_encoder.compute_weather_label`
để tính ngầm vector điểm số và cập nhật cột `label` hàng loạt.
"""

import logging
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import select, text, func
from sqlalchemy.orm import Session

from server.app.core.weather_encoder import compute_weather_label
from server.app.db.init_db import apply_schema_patches
from server.app.db.session import SessionLocal, engine
from server.app.models.weather import Weather

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def backfill_weather_labels(db: Session, batch_size: int = 5000) -> int:
    """Tính ngầm và cập nhật cột `label` cho toàn bộ bản ghi `weather` theo từng lô."""
    total_rows = db.scalar(select(func.count(Weather.id))) or 0
    if total_rows == 0:
        logger.info("Bảng `weather` đang trống, không có bản ghi nào cần backfill.")
        return 0

    updated = 0
    last_id = 0

    update_stmt = text("""
        UPDATE weather
        SET label = :label
        WHERE id = :id
    """)

    _SEASON_MAP = {1: "spring", 2: "summer", 3: "autumn", 4: "winter", 5: "all_year"}

    while True:
        rows = db.execute(
            select(
                Weather.id,
                Weather.temperature,
                Weather.humidity,
                Weather.precipitation,
                Weather.condition,
                Weather.season_id,
                Weather.hour,
                Weather.weather_code,
            )
            .where(Weather.id > last_id)
            .order_by(Weather.id.asc())
            .limit(batch_size)
        ).all()

        if not rows:
            break

        payload = []
        for row in rows:
            label = compute_weather_label(
                temperature=row.temperature,
                humidity=row.humidity,
                precipitation=row.precipitation,
                condition=row.condition,
                season=_SEASON_MAP.get(row.season_id),
                hour=row.hour,
                weather_code=row.weather_code,
            )
            payload.append({
                "id": row.id,
                "label": label,
            })
            last_id = row.id

        db.execute(update_stmt, payload)
        db.commit()
        updated += len(payload)
        logger.info("Đã tính & ghi label: %d / %d dòng...", updated, total_rows)

    return updated


def main() -> None:
    with engine.begin() as conn:
        apply_schema_patches(conn)
    with SessionLocal() as db:
        count = backfill_weather_labels(db)
        logger.info("Hoàn tất backfill label cho %d bản ghi `weather`.", count)


if __name__ == "__main__":
    main()
