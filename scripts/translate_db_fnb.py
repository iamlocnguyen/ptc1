"""Script dịch và nạp dữ liệu tiếng Anh toàn diện vào cơ sở dữ liệu PostgreSQL PTC1.

- Tên quán ăn: Giữ nguyên tên gốc tiếng Việt theo yêu cầu của User.
- Mô tả quán ăn (description_en): Dịch theo 38 chủ đề phong cách ẩm thực đặc trưng (Phở, Bún chả, Bún bò, Cơm tấm, BBQ, Chay, Dê...).
- Món ăn (name_en & description_en): Dịch toàn bộ 768 món ăn (129 tên món chuẩn F&B) sang tiếng Anh chuẩn ẩm thực quốc tế.
"""

import sys
import logging
from sqlalchemy import select
from server.app.db.session import SessionLocal
from server.app.models.restaurant import Restaurant
from server.app.models.dish import Dish
from server.app.services.restaurant_menu_align_service import RestaurantMenuAlignService
from server.app.db.fnb_translations import get_dish_translation, get_restaurant_description_en

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def run_translation():
    with SessionLocal() as db:
        logger.info("--- BẮT ĐẦU CẬP NHẬT DỮ LIỆU TIẾNG ANH CHO PTC1 ---")

        # 1. Cập nhật 204 quán ăn: giữ nguyên tên quán, cập nhật description_en theo phong cách ẩm thực
        restaurants = db.scalars(select(Restaurant).order_by(Restaurant.id)).all()
        logger.info("Đang xử lý %d quán ăn...", len(restaurants))
        
        updated_restaurants = 0
        for rest in restaurants:
            theme = RestaurantMenuAlignService.classify_restaurant_theme(rest.name)
            desc_en = get_restaurant_description_en(theme, rest.name)
            rest.description_en = desc_en
            # Tên quán giữ nguyên bản gốc theo yêu cầu của User (không ghi đè name_en)
            updated_restaurants += 1

        db.commit()
        logger.info("✓ Đã cập nhật description_en cho %d/%d quán ăn.", updated_restaurants, len(restaurants))

        # 2. Cập nhật toàn bộ món ăn: name_en và description_en
        dishes = db.scalars(select(Dish).order_by(Dish.id)).all()
        logger.info("Đang xử lý %d món ăn...", len(dishes))

        updated_dishes = 0
        for dish in dishes:
            en_name, en_desc = get_dish_translation(dish.name)
            dish.name_en = en_name
            dish.description_en = en_desc
            updated_dishes += 1

        db.commit()
        logger.info("✓ Đã cập nhật name_en & description_en cho %d/%d món ăn.", updated_dishes, len(dishes))

        logger.info("🎉 HOÀN TẤT DỊCH THUẬT VÀ NẠP DỮ LIỆU THÀNH CÔNG!")


if __name__ == "__main__":
    run_translation()
