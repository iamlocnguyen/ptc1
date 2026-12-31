"""Service xá»­ lÃ½ triá»‡t Ä‘á»ƒ áº£nh trÃ¹ng láº·p (Zero-Duplicate Image Policy) cho CSDL PTC1.

Ä áº£m báº£o trÃªn toÃ n bá»™ báº£ng dishes vÃ  restaurants:
- Má»—i URL áº£nh chá»‰ Ä‘Æ°á»£c phÃ©p xuáº¥t hiá»‡n tá»‘i Ä‘a 1 láº§n (COUNT <= 1).
- Táº¥t cáº£ cÃ¡c báº£n ghi trÃ¹ng láº·p phÃ­a sau sáº½ Ä‘Æ°á»£c gÃ¡n vá»  None (NULL),
  kÃ­ch hoáº¡t cÆ¡ cháº¿ fallback placeholder Ä‘á»“ há» a trÃªn Mobile vÃ  Web.
"""

import logging
from typing import List
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.typedefs.admin import (
    AllDedupSummaryDict,
    DishDedupSummaryDict,
    RestaurantDedupSummaryDict,
)

logger = logging.getLogger(__name__)


class ImageDeduplicationService:
    """Service loáº¡i bá»  triá»‡t Ä‘á»ƒ áº£nh trÃ¹ng láº·p giá»¯a cÃ¡c mÃ³n Äƒn vÃ  quÃ¡n Äƒn."""

    @staticmethod
    def deduplicate_dish_images(db: Session) -> DishDedupSummaryDict:
        """QuÃ©t toÃ n bá»™ báº£ng dishes vÃ  loáº¡i bá»  cÃ¡c áº£nh trÃ¹ng láº·p:
        - Giá»¯ láº¡i 1 mÃ³n Äƒn duy nháº¥t cÃ³ id nhá»  nháº¥t cho má»—i URL áº£nh.
        - Táº¥t cáº£ cÃ¡c mÃ³n Äƒn cÃ²n láº¡i cÃ³ cÃ¹ng URL sáº½ bá»‹ set image_url = None.
        """
        # TÃ¬m danh sÃ¡ch cÃ¡c URL bá»‹ trÃ¹ng láº·p (xuáº¥t hiá»‡n > 1 láº§n)
        dup_query = (
            select(Dish.image_url, func.count(Dish.id).label("cnt"))
            .where(Dish.image_url.is_not(None))
            .where(Dish.image_url != "")
            .group_by(Dish.image_url)
            .having(func.count(Dish.id) > 1)
        )
        dup_urls = db.execute(dup_query).fetchall()

        total_cleared = 0
        total_groups = len(dup_urls)

        for url, count in dup_urls:
            # Láº¥y táº¥t cáº£ cÃ¡c mÃ³n cÃ³ URL nÃ y, sáº¯p xáº¿p theo id tÄƒng dáº§n
            dishes_with_url: List[Dish] = (
                db.query(Dish)
                .filter(Dish.image_url == url)
                .order_by(Dish.id.asc())
                .all()
            )

            # Giá»¯ láº¡i mÃ³n Ä‘áº§u tiÃªn (index 0)
            # CÃ¡c mÃ³n tá»« index 1 trá»Ÿ Ä‘i sáº½ bá»‹ xÃ³a áº£nh trÃ¹ng
            for duplicate_dish in dishes_with_url[1:]:
                duplicate_dish.image_url = None
                total_cleared += 1

        db.commit()

        logger.info(
            f"[Deduplicate Dishes] Ä Ã£ xá»­ lÃ½ {total_groups} nhÃ³m trÃ¹ng, "
            f"xÃ³a {total_cleared} áº£nh trÃ¹ng láº·p vá»  NULL."
        )

        return {
            "duplicate_groups": total_groups,
            "dishes_cleared": total_cleared,
            "distinct_dishes_with_image": len(dup_urls) + (
                db.query(Dish.image_url)
                .filter(Dish.image_url.is_not(None), Dish.image_url != "")
                .distinct()
                .count()
            ) - len(dup_urls),
        }

    @staticmethod
    def deduplicate_restaurant_images(db: Session) -> RestaurantDedupSummaryDict:
        """QuÃ©t toÃ n bá»™ báº£ng restaurants vÃ  loáº¡i bá»  cÃ¡c áº£nh Ä‘áº¡i diá»‡n trÃ¹ng láº·p:
        - Giá»¯ láº¡i 1 quÃ¡n duy nháº¥t cÃ³ id nhá»  nháº¥t cho má»—i URL áº£nh.
        - Táº¥t cáº£ cÃ¡c quÃ¡n cÃ²n láº¡i sáº½ bá»‹ set image_url = None.
        """
        dup_query = (
            select(Restaurant.image_url, func.count(Restaurant.id).label("cnt"))
            .where(Restaurant.image_url.is_not(None))
            .where(Restaurant.image_url != "")
            .group_by(Restaurant.image_url)
            .having(func.count(Restaurant.id) > 1)
        )
        dup_urls = db.execute(dup_query).fetchall()

        total_cleared = 0
        total_groups = len(dup_urls)

        for url, count in dup_urls:
            rests_with_url: List[Restaurant] = (
                db.query(Restaurant)
                .filter(Restaurant.image_url == url)
                .order_by(Restaurant.id.asc())
                .all()
            )

            # Giá»¯ láº¡i quÃ¡n Ä‘áº§u tiÃªn
            for duplicate_rest in rests_with_url[1:]:
                duplicate_rest.image_url = None
                total_cleared += 1

        db.commit()

        logger.info(
            f"[Deduplicate Restaurants] Ä Ã£ xá»­ lÃ½ {total_groups} nhÃ³m trÃ¹ng, "
            f"xÃ³a {total_cleared} áº£nh trÃ¹ng láº·p vá»  NULL."
        )

        return {
            "duplicate_groups": total_groups,
            "restaurants_cleared": total_cleared,
        }

    @classmethod
    def deduplicate_all(cls, db: Session) -> AllDedupSummaryDict:
        """Thá»±c hiá»‡n loáº¡i bá»  triá»‡t Ä‘á»ƒ áº£nh trÃ¹ng trÃªn cáº£ dishes vÃ  restaurants."""
        dish_res = cls.deduplicate_dish_images(db)
        rest_res = cls.deduplicate_restaurant_images(db)
        return {
            "dishes": dish_res,
            "restaurants": rest_res,
        }


def run_image_deduplication(db: Session) -> AllDedupSummaryDict:
    """HÃ m tiá»‡n Ã­ch gá» i nhanh tá»« init_db hoáº·c scripts."""
    return ImageDeduplicationService.deduplicate_all(db)
