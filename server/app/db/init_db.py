import logging
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from server.app.core.config import settings
from server.app.core.url_validation import image_url_check_sql, restaurant_image_not_dish_check_sql
from server.app.db.base import Base
from server.app.db.session import engine, SessionLocal
from server.app.models.context_rule import ContextRule
from server.app.services.admin_service import AdminService
from server.app.services.user_service import UserService
from server.app.services.meal_type_service import MealTypeService
from server.app.services.weather_service import WeatherService
from server.app.services.category_service import CategoryService
# Import models để Base.metadata nhận diện các bảng trước khi create_all
import server.app.models  # noqa: F401

logger = logging.getLogger(__name__)


def apply_restaurant_image_url_constraint(conn) -> None:
    """Chuẩn hóa lossless và gắn CHECK constraint ck_restaurants_image_url_format (idempotent)."""
    if conn.dialect.name != "postgresql":
        return
    table_exists = conn.execute(text("SELECT to_regclass('public.restaurants')")).scalar()
    if not table_exists:
        return

    conn.execute(text("SET LOCAL lock_timeout = '5s'"))
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('ptc1_restaurant_image_url_ck'))"))

    check_sql = image_url_check_sql("image_url")
    exists = conn.execute(
        text(
            "SELECT 1 FROM pg_constraint "
            "WHERE conname = 'ck_restaurants_image_url_format' "
            "AND conrelid = 'restaurants'::regclass"
        )
    ).first()
    if not exists:
        conn.execute(
            text(
                "UPDATE restaurants SET image_url = NULL "
                "WHERE image_url IS NOT NULL AND btrim(image_url) = ''"
            )
        )
        conn.execute(
            text(
                "UPDATE restaurants SET image_url = btrim(image_url) "
                "WHERE image_url IS NOT NULL AND image_url <> btrim(image_url)"
            )
        )

        bad_cond = f"image_url IS NOT NULL AND NOT ({check_sql})"
        bad_count = conn.execute(
            text(f"SELECT COUNT(*) FROM restaurants WHERE {bad_cond}")
        ).scalar() or 0
        if bad_count > 0:
            conn.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS restaurant_image_url_quarantine (
                        id SERIAL PRIMARY KEY,
                        restaurant_id INTEGER NOT NULL,
                        old_image_url TEXT,
                        reason VARCHAR(100) NOT NULL,
                        quarantined_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                    """
                )
            )
            conn.execute(
                text(
                    f"""
                    INSERT INTO restaurant_image_url_quarantine (restaurant_id, old_image_url, reason)
                    SELECT id, image_url, 'invalid_format_before_ck'
                    FROM restaurants
                    WHERE {bad_cond}
                    """
                )
            )
            conn.execute(
                text(f"UPDATE restaurants SET image_url = NULL WHERE {bad_cond}")
            )
            logger.warning(
                "Cách ly %s giá trị restaurants.image_url không hợp lệ vào bảng restaurant_image_url_quarantine.",
                bad_count,
            )

        conn.execute(
            text(
                f"ALTER TABLE restaurants ADD CONSTRAINT ck_restaurants_image_url_format "
                f"CHECK ({check_sql})"
            )
        )

    not_dish_exists = conn.execute(
        text(
            "SELECT 1 FROM pg_constraint "
            "WHERE conname = 'ck_restaurants_image_url_not_dish' "
            "AND conrelid = 'restaurants'::regclass"
        )
    ).first()
    if not not_dish_exists:
        conn.execute(
            text(
                "UPDATE restaurants SET image_url = NULL "
                "WHERE image_url IS NOT NULL AND image_url ~* '/(ptc1|uploads)/dishes/'"
            )
        )
        not_dish_sql = restaurant_image_not_dish_check_sql("image_url")
        conn.execute(
            text(
                f"ALTER TABLE restaurants ADD CONSTRAINT ck_restaurants_image_url_not_dish "
                f"CHECK ({not_dish_sql})"
            )
        )

    dup_exists = conn.execute(
        text(
            "SELECT 1 FROM restaurants WHERE image_url IS NOT NULL "
            "GROUP BY image_url HAVING COUNT(*) > 1 LIMIT 1"
        )
    ).first()
    if not dup_exists:
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_restaurants_image_url "
                "ON restaurants (image_url) WHERE image_url IS NOT NULL"
            )
        )
    else:
        logger.warning(
            "Chưa tạo unique index uq_restaurants_image_url do còn bản ghi trùng lặp cần deduplicate trước."
        )


def backfill_dish_best_sellers(conn) -> int:
    """Backfill idempotent đúng 1 món best_seller = TRUE cho mỗi quán chưa có món best_seller nào."""
    table_exists = conn.execute(text("SELECT to_regclass('public.dishes')")).scalar()
    if not table_exists:
        return 0
    result = conn.execute(text("""
        WITH candidate_restaurants AS (
            SELECT DISTINCT d.restaurant_id
            FROM dishes d
            WHERE NOT EXISTS (
                SELECT 1
                FROM dishes d2
                WHERE d2.restaurant_id = d.restaurant_id
                  AND d2.best_seller = TRUE
            )
        ),
        ranked_dishes AS (
            SELECT
                d.id,
                ROW_NUMBER() OVER (
                    PARTITION BY d.restaurant_id
                    ORDER BY
                        CASE WHEN d.is_available THEN 0 ELSE 1 END,
                        CASE WHEN d.image_url IS NOT NULL AND btrim(d.image_url) <> '' THEN 0 ELSE 1 END,
                        CASE WHEN d.calories IS NOT NULL AND d.calories > 0 THEN 0 ELSE 1 END,
                        d.id ASC
                ) AS rn
            FROM dishes d
            INNER JOIN candidate_restaurants cr ON cr.restaurant_id = d.restaurant_id
        )
        UPDATE dishes d
        SET best_seller = TRUE
        FROM ranked_dishes rd
        WHERE d.id = rd.id
          AND rd.rn = 1;
    """))
    return int(result.rowcount or 0)


def apply_schema_patches(conn) -> None:
    """Thực thi các câu lệnh DDL vá schema cơ sở dữ liệu và tương thích ngược."""
    conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
    conn.execute(text("ALTER TABLE IF EXISTS admins DROP COLUMN IF EXISTS role_level CASCADE;"))
    conn.execute(text("ALTER TABLE IF EXISTS users DROP COLUMN IF EXISTS is_active CASCADE;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants DROP COLUMN IF EXISTS seller_id CASCADE;"))
    conn.execute(text("DROP TABLE IF EXISTS sellers CASCADE;"))
    conn.execute(text("DROP TABLE IF EXISTS user_profiles CASCADE;"))
    conn.execute(text("ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS open_time TIME;"))
    conn.execute(text("ALTER TABLE restaurants ADD COLUMN IF NOT EXISTS close_time TIME;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS height_cm DOUBLE PRECISION DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS weight_kg DOUBLE PRECISION DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS gender VARCHAR(20) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS birth_year INTEGER DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS activity_level VARCHAR(30) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS target_goal VARCHAR(50) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS favorite_category_ids INTEGER[] NOT NULL DEFAULT '{}';"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS dietary_preferences TEXT[] NOT NULL DEFAULT '{}';"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS spicy_tolerance VARCHAR(20) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS allergies TEXT[] NOT NULL DEFAULT '{}';"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS budget_range VARCHAR(20) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS is_onboarded BOOLEAN NOT NULL DEFAULT FALSE;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS onboarded_at TIMESTAMPTZ DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();"))
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'active';"))

    # --- TASK-053: Bổ sung trường service_licenses (Restaurant), season (Weather), và calories (Dish) ---
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS phone VARCHAR(50) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS service_licenses TEXT[] NOT NULL DEFAULT '{}';"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_restaurants_service_licenses_gin ON restaurants USING gin (service_licenses);"))
    from server.app.services.service_license_service import ServiceLicenseService
    ServiceLicenseService.ensure_schema_and_seed(conn)
    conn.execute(text("ALTER TABLE IF EXISTS weather ADD COLUMN IF NOT EXISTS season VARCHAR(50) DEFAULT NULL;"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_weather_season ON weather (season);"))

    # TASK-121 & TASK-141: Chuẩn hóa cột humidity (Float), temperature (Float), hourly (JSONB) và mở rộng 96,000 bản ghi phẳng (bỏ date, chỉ lấy hour)
    conn.execute(text("ALTER TABLE IF EXISTS weather ADD COLUMN IF NOT EXISTS temperature DOUBLE PRECISION DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS weather ADD COLUMN IF NOT EXISTS humidity DOUBLE PRECISION DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS weather DROP COLUMN IF EXISTS hourly CASCADE;"))
    conn.execute(text("ALTER TABLE IF EXISTS weather ALTER COLUMN code TYPE VARCHAR(60);"))
    conn.execute(text("ALTER TABLE IF EXISTS weather ADD COLUMN IF NOT EXISTS pattern_code VARCHAR(50);"))
    conn.execute(text("ALTER TABLE IF EXISTS weather ADD COLUMN IF NOT EXISTS hour INTEGER DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS weather ADD COLUMN IF NOT EXISTS precipitation DOUBLE PRECISION DEFAULT 0.0;"))
    conn.execute(text("ALTER TABLE IF EXISTS weather ADD COLUMN IF NOT EXISTS weather_code INTEGER DEFAULT 0;"))
    conn.execute(text("ALTER TABLE IF EXISTS weather DROP COLUMN IF EXISTS date CASCADE;"))
    conn.execute(text("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_weather_hour_valid') THEN
                ALTER TABLE weather ADD CONSTRAINT ck_weather_hour_valid CHECK (hour IS NULL OR (hour >= 0 AND hour <= 23));
            END IF;
        END $$;
    """))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_weather_pattern_code ON weather (pattern_code);"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_weather_hour ON weather (hour);"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_weather_pattern_hour ON weather (pattern_code, hour);"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_weather_season_temp ON weather (season, temperature);"))

    conn.execute(text("ALTER TABLE IF EXISTS dishes ADD COLUMN IF NOT EXISTS calories INTEGER DEFAULT NULL;"))
    conn.execute(text("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_dishes_calories_non_negative') THEN
                ALTER TABLE dishes ADD CONSTRAINT ck_dishes_calories_non_negative CHECK (calories IS NULL OR calories >= 0);
            END IF;
        END $$;
    """))

    # --- TASK-038: Cải tổ Schema: Categories toàn cục, Dish đa dạng phân loại & Restaurant tài trợ ---
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS is_sponsor BOOLEAN NOT NULL DEFAULT FALSE;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS rating DOUBLE PRECISION DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS admin_rating DOUBLE PRECISION DEFAULT NULL;"))
    conn.execute(text("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_restaurant_admin_rating') THEN
                ALTER TABLE restaurants ADD CONSTRAINT ck_restaurant_admin_rating CHECK (admin_rating IS NULL OR (admin_rating >= 0.0 AND admin_rating <= 5.0));
            END IF;
        END $$;
    """))
    conn.execute(text("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_restaurant_rating') THEN
                ALTER TABLE restaurants ADD CONSTRAINT ck_restaurant_rating CHECK (rating IS NULL OR (rating >= 0.0 AND rating <= 5.0));
            END IF;
        END $$;
    """))

    # --- TASK-042: Bổ sung 6 cột metadata crawler Google Maps cho bảng restaurants ---
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS maps_url TEXT;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS coords_source VARCHAR(50);"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS reviews_count INTEGER NOT NULL DEFAULT 0;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS is_open BOOLEAN;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS open_status VARCHAR(100);"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS open_status_raw TEXT;"))
    conn.execute(text("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_restaurant_reviews_count') THEN
                ALTER TABLE restaurants ADD CONSTRAINT ck_restaurant_reviews_count CHECK (reviews_count >= 0);
            END IF;
        END $$;
    """))
    conn.execute(text("ALTER TABLE IF EXISTS dishes ADD COLUMN IF NOT EXISTS spicy_level SMALLINT NOT NULL DEFAULT 0;"))
    conn.execute(text("ALTER TABLE IF EXISTS dishes ADD COLUMN IF NOT EXISTS dietary_tags TEXT[] NOT NULL DEFAULT '{}';"))
    conn.execute(text("ALTER TABLE IF EXISTS dishes ADD COLUMN IF NOT EXISTS meal_types TEXT[] NOT NULL DEFAULT '{}';"))
    conn.execute(text("ALTER TABLE IF EXISTS dishes ADD COLUMN IF NOT EXISTS allergens TEXT[] NOT NULL DEFAULT '{}';"))

    conn.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='dishes' AND column_name='meal_type') THEN
                UPDATE dishes SET meal_types = ARRAY[meal_type] WHERE (meal_types IS NULL OR cardinality(meal_types) = 0) AND meal_type IS NOT NULL;
            END IF;
            UPDATE dishes SET meal_types = ARRAY['all_day'] WHERE (meal_types IS NULL OR cardinality(meal_types) = 0);
        END $$;
    """))

    conn.execute(text("""
        DO $$
        DECLARE
            rec RECORD;
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='categories' AND column_name='restaurant_id') THEN
                FOR rec IN 
                    SELECT lower(name) AS l_name, min(id) AS keep_id, array_agg(id) AS all_ids 
                    FROM categories 
                    GROUP BY lower(name) 
                    HAVING count(*) > 1
                LOOP
                    UPDATE dishes SET category_id = rec.keep_id WHERE category_id = ANY(rec.all_ids) AND category_id != rec.keep_id;
                    DELETE FROM categories WHERE id = ANY(rec.all_ids) AND id != rec.keep_id;
                END LOOP;
            END IF;
        END $$;
    """))

    conn.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='categories' AND column_name='restaurant_id') THEN
                ALTER TABLE categories DROP CONSTRAINT IF EXISTS uq_restaurant_category_name;
                ALTER TABLE categories DROP COLUMN IF EXISTS restaurant_id CASCADE;
            END IF;
        END $$;
    """))

    # Bỏ bảng trung gian weather_categories (chuyển sang lưu mảng số nguyên weather_labels trực tiếp trên categories)
    conn.execute(text("DROP TABLE IF EXISTS weather_categories CASCADE;"))
    conn.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'categories' AND column_name = 'weather_labels' AND udt_name <> '_int4'
            ) THEN
                ALTER TABLE categories DROP COLUMN weather_labels CASCADE;
            END IF;
        END $$;
    """))
    conn.execute(text("""
        ALTER TABLE categories
        ADD COLUMN IF NOT EXISTS weather_labels INTEGER[] NOT NULL DEFAULT '{}'::integer[];
    """))
    conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_categories_weather_labels_gin
        ON categories USING GIN (weather_labels);
    """))
    from server.app.core.weather_food_rules import CATEGORY_WEATHER_LABELS
    for cid, labels in CATEGORY_WEATHER_LABELS.items():
        conn.execute(
            text(
                "UPDATE categories SET weather_labels = :labels "
                "WHERE id = :cid AND (weather_labels IS NULL OR cardinality(weather_labels) = 0)"
            ),
            {"cid": cid, "labels": labels},
        )

    conn.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='dishes' AND column_name='meal_type') THEN
                ALTER TABLE dishes DROP CONSTRAINT IF EXISTS ck_dishes_meal_type;
                ALTER TABLE dishes DROP COLUMN IF EXISTS meal_type CASCADE;
            END IF;
            IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='dishes' AND column_name='meal_type_id') THEN
                ALTER TABLE dishes DROP COLUMN IF EXISTS meal_type_id CASCADE;
            END IF;
        END $$;
    """))

    conn.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='users') THEN
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='phone') THEN
                    ALTER TABLE users ADD COLUMN phone VARCHAR(50);
                END IF;
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='users' AND column_name='avatar_url') THEN
                    ALTER TABLE users ADD COLUMN avatar_url VARCHAR(1000) DEFAULT NULL;
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_users_avatar_url_format') THEN
                    ALTER TABLE users ADD CONSTRAINT ck_users_avatar_url_format
                    CHECK (
                        avatar_url IS NULL OR (
                            char_length(avatar_url) <= 1000
                            AND avatar_url ~* '^https?://[^\\s]+$'
                        )
                    ) NOT VALID;
                END IF;
            END IF;
        END $$;
    """))

    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_categories_name_lower ON categories (lower(name));"))

    conn.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='weather') THEN
                ALTER TABLE weather ALTER COLUMN code TYPE VARCHAR(60);
                ALTER TABLE weather ALTER COLUMN name TYPE VARCHAR(255);
                ALTER TABLE weather ALTER COLUMN description TYPE TEXT;
                ALTER TABLE weather ALTER COLUMN condition TYPE VARCHAR(100);

                -- Cột mới: temperature, humidity, hourly, pattern_code, hour, precipitation, weather_code
                ALTER TABLE weather ADD COLUMN IF NOT EXISTS temperature DOUBLE PRECISION DEFAULT NULL;
                ALTER TABLE weather ADD COLUMN IF NOT EXISTS humidity DOUBLE PRECISION DEFAULT NULL;
                ALTER TABLE weather DROP COLUMN IF EXISTS hourly CASCADE;
                ALTER TABLE weather ADD COLUMN IF NOT EXISTS pattern_code VARCHAR(50);
                ALTER TABLE weather ADD COLUMN IF NOT EXISTS hour INTEGER DEFAULT NULL;
                ALTER TABLE weather ADD COLUMN IF NOT EXISTS precipitation DOUBLE PRECISION DEFAULT 0.0;
                ALTER TABLE weather ADD COLUMN IF NOT EXISTS weather_code INTEGER DEFAULT 0;
                ALTER TABLE weather DROP COLUMN IF EXISTS date CASCADE;

                -- Backfill từ cột cũ nếu còn tồn tại
                IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='weather' AND column_name='min_temp') THEN
                    UPDATE weather SET
                        temperature = COALESCE(temperature, (COALESCE(min_temp, 0) + COALESCE(max_temp, 0)) / 2.0)
                    WHERE temperature IS NULL AND (min_temp IS NOT NULL OR max_temp IS NOT NULL);
                END IF;

                IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='weather' AND column_name='min_humidity') THEN
                    UPDATE weather SET
                        humidity = COALESCE(humidity, (COALESCE(min_humidity, 0) + COALESCE(max_humidity, 0)) / 2.0)
                    WHERE humidity IS NULL AND (min_humidity IS NOT NULL OR max_humidity IS NOT NULL);
                END IF;

                -- Xóa các check constraints cũ
                ALTER TABLE weather DROP CONSTRAINT IF EXISTS ck_weather_temp_range;
                ALTER TABLE weather DROP CONSTRAINT IF EXISTS ck_weather_humidity_range;
                ALTER TABLE weather DROP CONSTRAINT IF EXISTS ck_weather_humidity_valid;
                ALTER TABLE weather DROP CONSTRAINT IF EXISTS ck_weather_temperature_valid;
                ALTER TABLE weather DROP CONSTRAINT IF EXISTS ck_weather_hour_valid;

                -- Thêm lại constraints mới chuẩn hóa
                ALTER TABLE weather ADD CONSTRAINT ck_weather_temperature_valid
                    CHECK (temperature IS NULL OR (temperature >= -50.0 AND temperature <= 60.0));
                ALTER TABLE weather ADD CONSTRAINT ck_weather_humidity_valid
                    CHECK (humidity IS NULL OR (humidity >= 0.0 AND humidity <= 100.0));
                ALTER TABLE weather ADD CONSTRAINT ck_weather_hour_valid
                    CHECK (hour IS NULL OR (hour >= 0 AND hour <= 23));

                -- Xóa các cột cũ không còn trong bảng
                ALTER TABLE weather DROP COLUMN IF EXISTS min_temp;
                ALTER TABLE weather DROP COLUMN IF EXISTS max_temp;
                ALTER TABLE weather DROP COLUMN IF EXISTS min_humidity;
                ALTER TABLE weather DROP COLUMN IF EXISTS max_humidity;
                ALTER TABLE weather DROP COLUMN IF EXISTS avg_temp;
                ALTER TABLE weather DROP COLUMN IF EXISTS avg_humidity;
                ALTER TABLE weather DROP COLUMN IF EXISTS apparent_temp;
                ALTER TABLE weather DROP COLUMN IF EXISTS weather_label;

                -- Gỡ 4 cột đặc trưng số trung gian (chuyển sang tính ngầm) và giữ duy nhất 1 cột label (INTEGER 0..14)
                ALTER TABLE weather DROP COLUMN IF EXISTS condition_score;
                ALTER TABLE weather DROP COLUMN IF EXISTS season_score;
                ALTER TABLE weather DROP COLUMN IF EXISTS hour_sin;
                ALTER TABLE weather DROP COLUMN IF EXISTS hour_cos;
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = 'weather' AND column_name = 'label' AND data_type <> 'integer'
                ) THEN
                    ALTER TABLE weather DROP COLUMN label;
                END IF;
                ALTER TABLE weather ADD COLUMN IF NOT EXISTS label INTEGER DEFAULT NULL;
                CREATE INDEX IF NOT EXISTS ix_weather_label ON weather (label);

                -- Dọn sạch các mã mẫu cũ không đúng chuẩn
                DELETE FROM weather WHERE code IN ('hot', 'rainy', 'cold', 'mild');
            END IF;
        END $$;
    """))


    # --- TASK-145: Chuẩn hóa bảng seasons (4 ID cố định 1..4) và liên kết weather.season_id ---
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS seasons (
            id INTEGER PRIMARY KEY,
            code VARCHAR(20) NOT NULL UNIQUE,
            name VARCHAR(50) NOT NULL,
            description VARCHAR(255) DEFAULT NULL,
            start_date VARCHAR(5) DEFAULT NULL,
            end_date VARCHAR(5) DEFAULT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT ck_seasons_id CHECK (id >= 1 AND id <= 4)
        );
    """))
    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_seasons_code ON seasons (code);"))

    conn.execute(text("ALTER TABLE IF EXISTS seasons ADD COLUMN IF NOT EXISTS start_date VARCHAR(5);"))
    conn.execute(text("ALTER TABLE IF EXISTS seasons ADD COLUMN IF NOT EXISTS end_date VARCHAR(5);"))

    conn.execute(text("""
        INSERT INTO seasons (id, code, name, description, start_date, end_date, sort_order, is_active) VALUES
            (1, 'spring', 'Xuân', 'Mùa xuân ấm áp', '02-01', '04-30', 1, TRUE),
            (2, 'summer', 'Hạ', 'Mùa hè nắng nóng', '05-01', '08-31', 2, TRUE),
            (3, 'autumn', 'Thu', 'Mùa thu mát mẻ', '09-01', '11-30', 3, TRUE),
            (4, 'winter', 'Đông', 'Mùa đông lạnh giá', '12-01', '01-31', 4, TRUE)
        ON CONFLICT (id) DO UPDATE SET
            code = EXCLUDED.code,
            name = EXCLUDED.name,
            description = EXCLUDED.description,
            start_date = COALESCE(seasons.start_date, EXCLUDED.start_date),
            end_date = COALESCE(seasons.end_date, EXCLUDED.end_date),
            sort_order = EXCLUDED.sort_order;
    """))

    conn.execute(text("""
        DO $$ BEGIN
          IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_seasons_date_format') THEN
            ALTER TABLE seasons ADD CONSTRAINT ck_seasons_date_format CHECK (
              (start_date IS NULL OR start_date ~ '^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$') AND
              (end_date   IS NULL OR end_date   ~ '^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$')
            );
          END IF;
        END $$;
    """))

    conn.execute(text("ALTER TABLE IF EXISTS weather ADD COLUMN IF NOT EXISTS season_id INTEGER REFERENCES seasons(id) ON DELETE SET NULL;"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_weather_season_id ON weather (season_id);"))

    conn.execute(text("""
        UPDATE weather
        SET season_id = CASE lower(season)
            WHEN 'spring' THEN 1
            WHEN 'summer' THEN 2
            WHEN 'autumn' THEN 3
            WHEN 'winter' THEN 4
            ELSE 1
        END
        WHERE season_id IS NULL;
    """))


    # --- TASK-146: Tách nguyên liệu món ăn thành bảng ingredients và dish_ingredients ---
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS ingredients (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            description TEXT DEFAULT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
    """))
    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_ingredients_name ON ingredients (name);"))
    conn.execute(text("ALTER TABLE IF EXISTS ingredients ADD COLUMN IF NOT EXISTS allergen_group VARCHAR(100) DEFAULT NULL;"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ingredients_allergen_group ON ingredients (allergen_group);"))

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS ingredient_groups (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            description TEXT DEFAULT NULL,
            display_order INTEGER NOT NULL DEFAULT 0,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        CREATE UNIQUE INDEX IF NOT EXISTS uq_ingredient_groups_name ON ingredient_groups (name);
        CREATE INDEX IF NOT EXISTS ix_ingredient_groups_display_order ON ingredient_groups (display_order);

        ALTER TABLE IF EXISTS ingredients ADD COLUMN IF NOT EXISTS group_id INTEGER DEFAULT NULL;
        CREATE INDEX IF NOT EXISTS ix_ingredients_group_id ON ingredients (group_id);
    """))

    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS dish_ingredients (
            id SERIAL PRIMARY KEY,
            dish_id INTEGER NOT NULL REFERENCES dishes(id) ON DELETE CASCADE,
            ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_dish_ingredient UNIQUE (dish_id, ingredient_id)
        );
    """))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_dish_ingredients_dish_id ON dish_ingredients (dish_id);"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_dish_ingredients_ingredient_id ON dish_ingredients (ingredient_id);"))

    conn.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='dishes' AND column_name='ingredients') THEN
                ALTER TABLE ingredients ALTER COLUMN is_active SET DEFAULT TRUE;

                INSERT INTO ingredients (name, is_active)
                SELECT DISTINCT ON (lower(n)) n, TRUE
                FROM (
                    SELECT left(btrim(regexp_replace(x, '\\s+', ' ', 'g')), 100) AS n
                    FROM dishes, unnest(ingredients) AS x
                ) t
                WHERE n <> ''
                ORDER BY lower(n), n
                ON CONFLICT (name) DO NOTHING;

                INSERT INTO dish_ingredients (dish_id, ingredient_id)
                SELECT DISTINCT d.id, i.id
                FROM dishes d
                CROSS JOIN LATERAL unnest(d.ingredients) AS x
                JOIN ingredients i ON lower(i.name) = lower(btrim(regexp_replace(x, '\\s+', ' ', 'g')))
                ON CONFLICT (dish_id, ingredient_id) DO NOTHING;
            END IF;
        END $$;
    """))

    # --- TASK-044: Bảng notifications chung toàn hệ thống ---
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS notifications (
            id SERIAL PRIMARY KEY,
            title VARCHAR(200) NOT NULL,
            message TEXT NOT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        CREATE INDEX IF NOT EXISTS ix_notifications_created_at ON notifications (created_at DESC);
    """))

    conn.execute(text("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM notifications LIMIT 1) THEN
                INSERT INTO notifications (title, message, is_active, created_at)
                VALUES 
                ('Chào mừng bạn đến với PTC1!', 'Khám phá thế giới ẩm thực thông minh theo thời tiết và vị trí GPS của bạn.', TRUE, NOW()),
                ('Cập nhật mới: Yêu thích offline', 'Hệ thống đã hỗ trợ lưu quán ăn và món ăn yêu thích offline trên thiết bị.', TRUE, NOW());
            END IF;
        END $$;
    """))

    # --- TASK-047/REQ-070: Chuẩn hóa cột bảng restaurants (loại bỏ song ngữ, giữ image_url) ---
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS image_url VARCHAR(1000) DEFAULT NULL;"))
    apply_restaurant_image_url_constraint(conn)


    # --- TASK-057: Bảng precomputed_hub_restaurants lưu trữ quán ăn đi bộ <= 2km quanh 2 trung tâm ---
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS precomputed_hub_restaurants (
            id SERIAL PRIMARY KEY,
            hub_code VARCHAR(32) NOT NULL,
            hub_name VARCHAR(100) NOT NULL,
            hub_lat DOUBLE PRECISION NOT NULL,
            hub_lon DOUBLE PRECISION NOT NULL,
            restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
            walking_distance_m DOUBLE PRECISION NOT NULL,
            walking_duration_s DOUBLE PRECISION NOT NULL,
            straight_distance_m DOUBLE PRECISION NOT NULL,
            rank_order INTEGER NOT NULL DEFAULT 1,
            is_fallback BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_precomputed_hub_restaurant UNIQUE (hub_code, restaurant_id)
        );
        CREATE INDEX IF NOT EXISTS ix_precomputed_hub_code_rank ON precomputed_hub_restaurants (hub_code, rank_order);
        CREATE INDEX IF NOT EXISTS ix_precomputed_hub_restaurant_id ON precomputed_hub_restaurants (restaurant_id);
    """))

    # --- TASK: Quản lý báo cáo quán đóng cửa (Restaurant Reports & 10+ Highlight) ---
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS closure_reports_count INTEGER NOT NULL DEFAULT 0;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS is_closure_highlighted BOOLEAN NOT NULL DEFAULT FALSE;"))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS restaurant_reports (
            id SERIAL PRIMARY KEY,
            restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            device_id VARCHAR(100),
            client_ip VARCHAR(50),
            report_type VARCHAR(50) NOT NULL DEFAULT 'CLOSED',
            note TEXT,
            status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            resolved_at TIMESTAMPTZ,
            resolved_by INTEGER REFERENCES admins(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS ix_restaurant_reports_restaurant_status ON restaurant_reports (restaurant_id, status);
        CREATE INDEX IF NOT EXISTS ix_restaurant_reports_created_at ON restaurant_reports (created_at DESC);
    """))
    conn.execute(text("ALTER TABLE IF EXISTS restaurant_reports ADD COLUMN IF NOT EXISTS user_name VARCHAR(255);"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurant_reports ADD COLUMN IF NOT EXISTS device_id VARCHAR(100);"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurant_reports ADD COLUMN IF NOT EXISTS client_ip VARCHAR(50);"))

    # --- REQ-039: Bảng favourite_restaurants & reviews + bảo toàn seed_rating/seed_reviews_count ---
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS seed_rating DOUBLE PRECISION DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS seed_reviews_count INTEGER NOT NULL DEFAULT 0;"))
    conn.execute(text("""
        UPDATE restaurants
        SET seed_rating = rating,
            seed_reviews_count = COALESCE(reviews_count, 0)
        WHERE seed_rating IS NULL AND (rating IS NOT NULL OR COALESCE(reviews_count, 0) > 0);
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS favourite_restaurants (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_user_favourite_restaurant UNIQUE (user_id, restaurant_id)
        );
        CREATE INDEX IF NOT EXISTS ix_favourite_restaurants_user_created ON favourite_restaurants (user_id, created_at DESC);
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS reviews (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
            rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
            comment VARCHAR(1000),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_review_user_restaurant UNIQUE (user_id, restaurant_id)
        );
        CREATE INDEX IF NOT EXISTS ix_reviews_restaurant_created ON reviews (restaurant_id, created_at DESC);
    """))

    # --- REQ-045: Bổ sung cột best_seller cho bảng dishes + partial index + backfill idempotent ---
    conn.execute(text("ALTER TABLE IF EXISTS dishes ADD COLUMN IF NOT EXISTS best_seller BOOLEAN NOT NULL DEFAULT FALSE;"))
    conn.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name='dishes') THEN
                CREATE INDEX IF NOT EXISTS ix_dishes_restaurant_best_seller
                    ON dishes (restaurant_id)
                    WHERE best_seller = TRUE;
            END IF;
        END $$;
    """))
    backfill_dish_best_sellers(conn)

    # --- REQ-079: Đổi tên bảng option_users -> opinion và bổ sung cột score ---
    migrate_option_users_to_opinion(conn)

    # --- REQ-080: Thêm mùa Quanh năm (id=5), weather_season_id cho ingredients, is_main cho dish_ingredients và main/sub_ingredients cho dishes ---
    migrate_ingredient_season_and_dish_roles(conn)


def migrate_option_users_to_opinion(conn) -> None:
    """
    Migration idempotent từ bảng `option_users` sang `opinion`:
    - Nếu có `option_users` và chưa có `opinion`: RENAME TABLE sang `opinion`.
    - Nếu chưa có `opinion`: tạo mới bảng `opinion` với cột `score`.
    - Nếu đã có `opinion`: đảm bảo có cột `score INTEGER NOT NULL DEFAULT 0` và `hide BOOLEAN NOT NULL DEFAULT FALSE`.
    - Nếu tồn tại song song cả 2 bảng: gộp dữ liệu an toàn rồi xóa `option_users`.
    - Chuẩn hóa unique constraint `uq_opinion_user_cat`, check constraint `ck_opinion_score_range`, và các index.
    """
    has_option_users = conn.execute(
        text("SELECT to_regclass('public.option_users') IS NOT NULL")
    ).scalar()
    has_opinion = conn.execute(
        text("SELECT to_regclass('public.opinion') IS NOT NULL")
    ).scalar()

    if has_option_users and not has_opinion:
        conn.execute(text("ALTER TABLE public.option_users RENAME TO opinion;"))
        has_opinion = True
        has_option_users = False

    if not has_opinion:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.opinion (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
                category_id INTEGER NOT NULL REFERENCES public.categories(id) ON DELETE CASCADE,
                hide BOOLEAN NOT NULL DEFAULT FALSE,
                score INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                CONSTRAINT uq_opinion_user_cat UNIQUE (user_id, category_id),
                CONSTRAINT ck_opinion_score_range CHECK (score >= 0 AND score <= 100)
            );
        """))
    else:
        conn.execute(text("ALTER TABLE public.opinion ADD COLUMN IF NOT EXISTS score INTEGER NOT NULL DEFAULT 0;"))
        conn.execute(text("ALTER TABLE public.opinion ADD COLUMN IF NOT EXISTS hide BOOLEAN NOT NULL DEFAULT FALSE;"))
        conn.execute(text("ALTER TABLE public.opinion ALTER COLUMN hide SET DEFAULT FALSE;"))

    if has_option_users and has_opinion:
        conn.execute(text("""
            INSERT INTO public.opinion (user_id, category_id, hide, score, created_at, updated_at)
            SELECT
                ou.user_id,
                ou.category_id,
                COALESCE(ou.hide, FALSE),
                0,
                COALESCE(ou.created_at, NOW()),
                COALESCE(ou.updated_at, NOW())
            FROM public.option_users ou
            ON CONFLICT (user_id, category_id) DO UPDATE
            SET
                hide = public.opinion.hide OR EXCLUDED.hide,
                updated_at = NOW();
        """))
        conn.execute(text("DROP TABLE public.option_users;"))

    conn.execute(text("""
        DO $$
        DECLARE
            existing_uq text;
        BEGIN
            SELECT con.conname INTO existing_uq
            FROM pg_constraint con
            JOIN pg_class rel ON rel.oid = con.conrelid
            JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
            WHERE nsp.nspname = 'public'
              AND rel.relname = 'opinion'
              AND con.contype = 'u'
              AND (
                  SELECT array_agg(att.attname::text ORDER BY u.attpos)
                  FROM unnest(con.conkey) WITH ORDINALITY AS u(attnum, attpos)
                  JOIN pg_attribute att ON att.attrelid = rel.oid AND att.attnum = u.attnum
              ) = ARRAY['user_id', 'category_id']::text[];

            IF existing_uq IS NULL THEN
                ALTER TABLE public.opinion
                ADD CONSTRAINT uq_opinion_user_cat UNIQUE (user_id, category_id);
            ELSIF existing_uq <> 'uq_opinion_user_cat' THEN
                EXECUTE format('ALTER TABLE public.opinion RENAME CONSTRAINT %I TO uq_opinion_user_cat', existing_uq);
            END IF;

            ALTER TABLE public.opinion
            DROP CONSTRAINT IF EXISTS ck_opinion_score_range;

            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint con
                JOIN pg_class rel ON rel.oid = con.conrelid
                JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
                WHERE nsp.nspname = 'public'
                  AND rel.relname = 'opinion'
                  AND con.conname = 'ck_opinion_score_nonneg'
            ) THEN
                ALTER TABLE public.opinion
                ADD CONSTRAINT ck_opinion_score_nonneg CHECK (score >= 0);
            END IF;
        END $$;
    """))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_opinion_user_id ON public.opinion (user_id);"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_opinion_category_id ON public.opinion (category_id);"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_opinion_user_hide ON public.opinion (user_id, hide);"))

    # Đồng bộ các favorite_category_ids đã chọn của user trước đây sang bảng opinion (>= 100đ, hide=false)
    has_fav_col = conn.execute(text("""
        SELECT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'users' AND column_name = 'favorite_category_ids'
        )
    """)).scalar()
    if (
        has_fav_col
        and conn.execute(text("SELECT to_regclass('public.users') IS NOT NULL")).scalar()
        and conn.execute(text("SELECT to_regclass('public.categories') IS NOT NULL")).scalar()
    ):
        conn.execute(text("""
            INSERT INTO public.opinion (user_id, category_id, hide, score, created_at, updated_at)
            SELECT u.id, cid, FALSE, 100, NOW(), NOW()
            FROM public.users u
            CROSS JOIN LATERAL unnest(COALESCE(u.favorite_category_ids, '{}'::integer[])) AS cid
            JOIN public.categories c ON c.id = cid
            ON CONFLICT (user_id, category_id) DO UPDATE
            SET
                score = GREATEST(public.opinion.score, 100),
                hide = FALSE,
                updated_at = NOW();
        """))


def migrate_ingredient_season_and_dish_roles(conn) -> None:
    """
    Migration idempotent (REQ-080):
    1. Nới `ck_seasons_id` lên `1..5` và seed bản ghi `id=5` (`all_year` - `Quanh năm`).
    2. Thêm `ingredients.weather_season_id` (FK -> `seasons.id`, CHECK `1..5`, index) và backfill cho nguyên liệu.
    3. Thêm `dish_ingredients.is_main` (`BOOLEAN NOT NULL DEFAULT FALSE`, index) và `dishes.main_ingredients` / `sub_ingredients` (`TEXT[]`, GIN index).
    4. Backfill `dish_ingredients.is_main` và đồng bộ `dishes.main_ingredients`, `dishes.sub_ingredients`.
    """
    from server.app.core.ingredient_season_roles import (
        classify_ingredient_weather_season,
        is_main_ingredient_for_dish,
    )

    # 1. Seasons: nới ck_seasons_id lên 1..5 và seed id=5 (Quanh năm)
    if conn.execute(text("SELECT to_regclass('public.seasons') IS NOT NULL")).scalar():
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conname = 'ck_seasons_id' AND conrelid = 'public.seasons'::regclass
                ) THEN
                    ALTER TABLE public.seasons DROP CONSTRAINT ck_seasons_id;
                END IF;
                ALTER TABLE public.seasons
                    ADD CONSTRAINT ck_seasons_id CHECK (id >= 1 AND id <= 5);
            END $$;
        """))
        conn.execute(text("""
            INSERT INTO public.seasons (id, code, name, description, start_date, end_date, sort_order, is_active)
            VALUES (5, 'all_year', 'Quanh năm', 'Áp dụng quanh năm cho nguyên liệu phổ biến', NULL, NULL, 5, TRUE)
            ON CONFLICT (id) DO UPDATE
            SET
                code = EXCLUDED.code,
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                sort_order = EXCLUDED.sort_order,
                is_active = TRUE;
        """))
        conn.execute(text("""
            SELECT setval(
                pg_get_serial_sequence('public.seasons', 'id'),
                COALESCE((SELECT MAX(id) FROM public.seasons), 5),
                true
            );
        """))

    # 2. Ingredients: thêm weather_season_id
    if conn.execute(text("SELECT to_regclass('public.ingredients') IS NOT NULL")).scalar():
        conn.execute(text("""
            ALTER TABLE public.ingredients
            ADD COLUMN IF NOT EXISTS weather_season_id INTEGER REFERENCES public.seasons(id) ON DELETE SET NULL;
        """))
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conname = 'ck_ingredients_weather_season_id_range'
                      AND conrelid = 'public.ingredients'::regclass
                ) THEN
                    ALTER TABLE public.ingredients
                    ADD CONSTRAINT ck_ingredients_weather_season_id_range
                    CHECK (weather_season_id IS NULL OR (weather_season_id >= 1 AND weather_season_id <= 5));
                END IF;
            END $$;
        """))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ingredients_weather_season_id ON public.ingredients (weather_season_id);"))

        # Backfill weather_season_id cho các nguyên liệu chưa có giá trị
        ing_rows = conn.execute(
            text("SELECT id, name, group_id FROM public.ingredients WHERE weather_season_id IS NULL")
        ).fetchall()
        for ing_id, ing_name, grp_id in ing_rows:
            season_id = classify_ingredient_weather_season(ing_name, grp_id)
            conn.execute(
                text("UPDATE public.ingredients SET weather_season_id = :sid WHERE id = :iid"),
                {"sid": season_id, "iid": ing_id},
            )

    # 3. DishIngredients: thêm is_main (chuẩn 3NF, không lưu trùng main_ingredients/sub_ingredients trên dishes)
    if conn.execute(text("SELECT to_regclass('public.dish_ingredients') IS NOT NULL")).scalar():
        conn.execute(text("""
            ALTER TABLE public.dish_ingredients
            ADD COLUMN IF NOT EXISTS is_main BOOLEAN NOT NULL DEFAULT FALSE;
        """))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_dish_ingredients_dish_is_main ON public.dish_ingredients (dish_id, is_main);"))

    # 4. Backfill dish_ingredients.is_main (cho các món chưa có dòng is_main = TRUE nào)
    if (
        conn.execute(text("SELECT to_regclass('public.dish_ingredients') IS NOT NULL")).scalar()
        and conn.execute(text("SELECT to_regclass('public.dishes') IS NOT NULL")).scalar()
        and conn.execute(text("SELECT to_regclass('public.ingredients') IS NOT NULL")).scalar()
    ):
        di_rows = conn.execute(text("""
            SELECT di.id, di.dish_id, d.name AS dish_name, i.name AS ing_name, i.group_id, di.is_main
            FROM public.dish_ingredients di
            JOIN public.dishes d ON d.id = di.dish_id
            JOIN public.ingredients i ON i.id = di.ingredient_id
            ORDER BY di.dish_id, di.id
        """)).fetchall()

        by_dish = {}
        for di_id, dish_id, dish_name, ing_name, grp_id, cur_is_main in di_rows:
            by_dish.setdefault(dish_id, []).append((di_id, dish_name, ing_name, grp_id, cur_is_main))

        for dish_id, items in by_dish.items():
            if any(it[4] for it in items):
                continue
            main_ids = [
                it[0]
                for it in items
                if is_main_ingredient_for_dish(it[1], it[2], it[3])
            ]
            if not main_ids and items:
                main_ids = [items[0][0]]
            if main_ids:
                conn.execute(
                    text("UPDATE public.dish_ingredients SET is_main = TRUE WHERE id = ANY(:ids)"),
                    {"ids": main_ids},
                )


def apply_3nf_migration(conn) -> None:
    """Chuẩn hóa 3NF idempotent cho DB hiện hữu: tạo bảng từ điển/trung gian, backfill và gỡ cột trùng lặp."""
    from server.app.core.weather_encoder import WEATHER_LABEL_NAMES

    # 1. Tạo & seed weather_labels (0..14)
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS public.weather_labels (
            id INTEGER PRIMARY KEY,
            code VARCHAR(60) NOT NULL UNIQUE,
            name VARCHAR(100) NOT NULL,
            description TEXT DEFAULT NULL,
            is_active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT ck_weather_labels_id_range CHECK (id >= 0 AND id <= 14)
        );
    """))
    for lbl_id, lbl_code in WEATHER_LABEL_NAMES.items():
        conn.execute(
            text("""
                INSERT INTO public.weather_labels (id, code, name, is_active)
                VALUES (:id, :code, :name, TRUE)
                ON CONFLICT (id) DO UPDATE SET code = EXCLUDED.code;
            """),
            {"id": lbl_id, "code": lbl_code, "name": lbl_code.replace("_", " ").title()},
        )

    # 2. category_weather_labels & bỏ categories.weather_labels
    if conn.execute(text("SELECT to_regclass('public.categories') IS NOT NULL")).scalar():
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS public.category_weather_labels (
                id SERIAL PRIMARY KEY,
                category_id INTEGER NOT NULL REFERENCES public.categories(id) ON DELETE CASCADE,
                weather_label_id INTEGER NOT NULL REFERENCES public.weather_labels(id) ON DELETE CASCADE,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                CONSTRAINT uq_category_weather_label UNIQUE (category_id, weather_label_id)
            );
        """))
        has_cat_wl = conn.execute(text("""
            SELECT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'categories' AND column_name = 'weather_labels'
            )
        """)).scalar()
        if has_cat_wl:
            conn.execute(text("""
                INSERT INTO public.category_weather_labels (category_id, weather_label_id)
                SELECT c.id, wl_id
                FROM public.categories c
                CROSS JOIN LATERAL unnest(COALESCE(c.weather_labels, '{}'::integer[])) AS wl_id
                JOIN public.weather_labels wl ON wl.id = wl_id
                ON CONFLICT (category_id, weather_label_id) DO NOTHING;
            """))
            conn.execute(text("DROP INDEX IF EXISTS ix_categories_weather_labels_gin;"))
            conn.execute(text("ALTER TABLE public.categories DROP COLUMN IF EXISTS weather_labels CASCADE;"))

    # 3. dish_meal_types & bỏ cột trùng trên dishes
    if conn.execute(text("SELECT to_regclass('public.dishes') IS NOT NULL")).scalar():
        if conn.execute(text("SELECT to_regclass('public.meal_types') IS NOT NULL")).scalar():
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS public.dish_meal_types (
                    id SERIAL PRIMARY KEY,
                    dish_id INTEGER NOT NULL REFERENCES public.dishes(id) ON DELETE CASCADE,
                    meal_type_id INTEGER NOT NULL REFERENCES public.meal_types(id) ON DELETE CASCADE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    CONSTRAINT uq_dish_meal_type UNIQUE (dish_id, meal_type_id)
                );
            """))
            has_dish_mt = conn.execute(text("""
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'dishes' AND column_name = 'meal_types'
                )
            """)).scalar()
            if has_dish_mt:
                conn.execute(text("""
                    INSERT INTO public.dish_meal_types (dish_id, meal_type_id)
                    SELECT d.id, mt.id
                    FROM public.dishes d
                    CROSS JOIN LATERAL unnest(COALESCE(d.meal_types, '{}'::text[])) AS mt_code
                    JOIN public.meal_types mt ON lower(mt.code) = lower(btrim(mt_code))
                    ON CONFLICT (dish_id, meal_type_id) DO NOTHING;
                """))
        has_dish_cat = conn.execute(text("""
            SELECT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'dishes' AND column_name = 'category'
            )
        """)).scalar()
        if has_dish_cat and conn.execute(text("SELECT to_regclass('public.categories') IS NOT NULL")).scalar():
            conn.execute(text("""
                UPDATE public.dishes d
                SET category_id = c.id
                FROM public.categories c
                WHERE d.category_id IS NULL
                  AND d.category IS NOT NULL
                  AND lower(btrim(d.category)) = lower(btrim(c.name));
            """))
        conn.execute(text("DROP INDEX IF EXISTS ix_dishes_restaurant_category;"))
        conn.execute(text("DROP INDEX IF EXISTS ix_dishes_ingredients_gin;"))
        conn.execute(text("DROP INDEX IF EXISTS ix_dishes_main_ingredients_gin;"))
        conn.execute(text("DROP INDEX IF EXISTS ix_dishes_sub_ingredients_gin;"))
        conn.execute(text("DROP INDEX IF EXISTS ix_dishes_meal_types_gin;"))
        conn.execute(text("""
            ALTER TABLE public.dishes
            DROP COLUMN IF EXISTS category CASCADE,
            DROP COLUMN IF EXISTS meal_types CASCADE,
            DROP COLUMN IF EXISTS ingredients CASCADE,
            DROP COLUMN IF EXISTS main_ingredients CASCADE,
            DROP COLUMN IF EXISTS sub_ingredients CASCADE;
        """))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_dishes_restaurant_category_id ON public.dishes (restaurant_id, category_id);"))

    # 4. weather: bỏ weather.season & gắn FK weather.label -> weather_labels(id)
    if conn.execute(text("SELECT to_regclass('public.weather') IS NOT NULL")).scalar():
        conn.execute(text("DROP INDEX IF EXISTS ix_weather_season;"))
        conn.execute(text("DROP INDEX IF EXISTS ix_weather_season_temp;"))
        conn.execute(text("ALTER TABLE public.weather DROP COLUMN IF EXISTS season CASCADE;"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_weather_season_id_temp ON public.weather (season_id, temperature);"))
        conn.execute(text("UPDATE public.weather SET label = NULL WHERE label IS NOT NULL AND (label < 0 OR label > 14);"))
        conn.execute(text("""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint
                    WHERE conname = 'fk_weather_label_weather_labels' AND conrelid = 'public.weather'::regclass
                ) THEN
                    ALTER TABLE public.weather
                    ADD CONSTRAINT fk_weather_label_weather_labels
                    FOREIGN KEY (label) REFERENCES public.weather_labels(id) ON DELETE SET NULL;
                END IF;
            END $$;
        """))

    # 5. users: bỏ favorite_category_ids (đã đồng bộ sang opinion ở bước trước)
    if conn.execute(text("SELECT to_regclass('public.users') IS NOT NULL")).scalar():
        conn.execute(text("ALTER TABLE public.users DROP COLUMN IF EXISTS favorite_category_ids CASCADE;"))

    # 6. context_rules: thay meal_period bằng meal_type_id FK -> meal_types(id)
    if conn.execute(text("SELECT to_regclass('public.context_rules') IS NOT NULL")).scalar():
        if conn.execute(text("SELECT to_regclass('public.meal_types') IS NOT NULL")).scalar():
            conn.execute(text("""
                ALTER TABLE public.context_rules
                ADD COLUMN IF NOT EXISTS meal_type_id INTEGER REFERENCES public.meal_types(id) ON DELETE SET NULL;
            """))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_context_rules_meal_type_id ON public.context_rules (meal_type_id);"))
        conn.execute(text("ALTER TABLE public.context_rules DROP COLUMN IF EXISTS meal_period CASCADE;"))

    # 7. algorithm_configs: bổ sung cột từ điển động allergen_rules & tag_keyword_rules nếu bảng đã tồn tại
    if conn.execute(text("SELECT to_regclass('public.algorithm_configs') IS NOT NULL")).scalar():
        conn.execute(text("""
            ALTER TABLE public.algorithm_configs
            ADD COLUMN IF NOT EXISTS allergen_rules JSONB NOT NULL DEFAULT '[]'::jsonb;
        """))
        conn.execute(text("""
            ALTER TABLE public.algorithm_configs
            ADD COLUMN IF NOT EXISTS tag_keyword_rules JSONB NOT NULL DEFAULT '{}'::jsonb;
        """))

    # 8. user_history: bổ sung cột weather_label phục vụ thống kê tương tác theo thời tiết
    if conn.execute(text("SELECT to_regclass('public.user_history') IS NOT NULL")).scalar():
        conn.execute(text("""
            ALTER TABLE public.user_history
            ADD COLUMN IF NOT EXISTS weather_label VARCHAR(100);
        """))


def build_default_init_steps() -> list:
    """Build the ordered, idempotent DbInitStep pipeline (OCP/SRP)."""
    from server.app.db.init_steps import CallableInitStep, InitContext

    def _run_schema_and_3nf(ctx: InitContext) -> None:
        if ctx.engine is None:
            raise RuntimeError("InitContext.engine is required for schema migration")
        with ctx.engine.begin() as conn:
            apply_schema_patches(conn)
            apply_3nf_migration(conn)

    def _run_ddl(ctx: InitContext) -> None:
        if ctx.engine is None:
            raise RuntimeError("InitContext.engine is required for DDL creation")
        Base.metadata.create_all(bind=ctx.engine)

    def _run_core_seeds(ctx: InitContext) -> None:
        db = ctx.session_factory()
        if db is None:
            raise RuntimeError("InitContext.session_factory returned None")
        with db:
            AdminService.seed_default_admin(db)
            UserService.seed_default_user(db)
            MealTypeService.seed_default_meal_types(db)
            WeatherService.seed_weather_labels(db)
            CategoryService.seed_default_categories(db)
            WeatherService.seed_weather_patterns(db)
            seed_default_context_rules(db)

    def _run_initial_data_seeds(ctx: InitContext) -> None:
        if not getattr(settings, "AUTO_SEED_INITIAL_DATA", True):
            return
        db = ctx.session_factory()
        if db is None:
            raise RuntimeError("InitContext.session_factory returned None")
        with db:
            from server.app.services.initial_seed_service import InitialSeedService
            from server.app.services.ingredient_seed_service import IngredientSeedService
            from server.app.services.restaurant_menu_align_service import RestaurantMenuAlignService
            from server.app.services.hub_precompute_service import HubPrecomputeService
            from server.app.services.image_deduplication_service import run_image_deduplication
            from server.app.models.seed_meta import SeedMeta

            InitialSeedService.seed_initial_data_if_needed(db)
            InitialSeedService.sync_restaurant_ratings(db)
            InitialSeedService.sync_restaurant_metadata(db)
            InitialSeedService.sync_restaurant_images(db)
            IngredientSeedService.seed_master_ingredients(db)
            if not db.query(SeedMeta).filter(SeedMeta.key == "initial_menu_aligned_v1").first():
                RestaurantMenuAlignService.align_menus_for_all_restaurants(db)
                db.add(SeedMeta(key="initial_menu_aligned_v1", version=1))
            backfill_dish_best_sellers(db.connection())
            db.commit()
            # Khử trùng lặp ảnh trên món ăn và quán ăn (Zero-Duplicate Image Policy);
            # không tự ghi đè ảnh món ăn vào restaurants.image_url (REQ-126).
            run_image_deduplication(db)
            HubPrecomputeService.sync_hub_presets(db)

    return [
        CallableInitStep("schema_patches_and_3nf", _run_schema_and_3nf),
        CallableInitStep("ddl_create_all", _run_ddl),
        CallableInitStep("core_reference_seeds", _run_core_seeds),
        CallableInitStep("initial_data_and_dedup_seeds", _run_initial_data_seeds),
    ]


def init_database(steps=None) -> None:
    """Tự động cập nhật schema PostgreSQL, tạo bảng và seed dữ liệu mặc định qua DbInitPipeline (OCP)."""
    from server.app.db.init_steps import DbInitPipeline, InitContext

    pipeline = DbInitPipeline(steps if steps is not None else build_default_init_steps())
    pipeline.run(InitContext(engine=engine, session_factory=SessionLocal))


DEFAULT_CONTEXT_RULES = (
    ("RULE_01_RET_DAM_MUA_TRUA_TOI", "Rét đậm mưa gió bữa Trưa / Tối", "Mưa rào / Mưa phùn / Rét buốt", 5.0, 14.0, "Bữa trưa, Bữa tối", ["nóng", "lẩu", "cay", "ấm bụng", "mùa đông", "đậm đà"], "Lẩu & Nướng, Phở & Bún"),
    ("RULE_02_RET_DAM_SANG_SOM", "Sáng sớm mùa đông rét buốt", "Trời lạnh khô / Sương mù / Gió bấc", 6.0, 15.0, "Bữa sáng", ["nóng", "nước", "ấm bụng", "bình dân", "mùa đông"], "Phở, Bún & Món nước, Cơm & Xôi"),
    ("RULE_03_LANH_KHO_TRUA_CONG_SO", "Trưa đông hanh khô no bụng", "Trời nhiều mây / Hanh khô se lạnh", 14.0, 19.0, "Bữa trưa", ["nóng", "đậm đà", "no lâu", "bình dân", "mùa đông"], "Cơm & Xôi, Phở, Bún & Món nước"),
    ("RULE_04_LANH_TOI_LAI_RAI", "Tối se lạnh tụ tập nướng lẩu", "Gió mùa đông bắc / Se lạnh", 13.0, 19.0, "Bữa tối, Đêm", ["nóng", "nướng", "lai rai", "cay", "ấm bụng"], "Lẩu & Nướng, Ốc & Quán lai rai"),
    ("RULE_05_NOM_AM_MUA_XUAN_SANG", "Sáng xuân mưa phùn nồm ẩm", "Mưa phùn / Nồm ẩm / Độ ẩm cao", 18.0, 24.0, "Bữa sáng", ["nóng", "nước", "thanh đạm", "bình dân", "mùa xuân"], "Phở, Bún & Món nước, Bánh mì"),
    ("RULE_06_NOM_AM_TRUA_GIAI_NGAY", "Trưa nồm ẩm giải ngấy", "Ẩm ướt / Trời âm u nồm", 20.0, 25.0, "Bữa trưa", ["chua cay", "thanh đạm", "cuốn", "mùa xuân"], "Bánh truyền thống & Món cuốn, Phở, Bún & Món nước"),
    ("RULE_07_MAT_ME_DE_CHIU_SANG", "Sáng mùa thu mát mẻ khoan khoái", "Trời mát / Nắng nhẹ / Dễ chịu", 20.0, 26.0, "Bữa sáng", ["nước", "thanh đạm", "bình dân", "quanh năm"], "Phở, Bún & Món nước, Cà phê & Thức uống giải khát"),
    ("RULE_08_MAT_ME_CHIEU_XE_AN_VAT", "Chiều thu se lạnh ăn vặt xế chiều", "Trời mát / Gió hiu hiu / Nắng vàng hanh", 20.0, 26.0, "Bữa xế", ["ăn vặt", "ấm", "bình dân", "ngọt", "mùa thu"], "Đồ ăn vặt, Chè & Tráng miệng"),
    ("RULE_09_NANG_NONG_TRUA_HE_OI_BUC", "Trưa hè nắng gắt oi ả (>33°C)", "Nắng gắt / Nắng nóng cực độ / Nắng chói", 32.0, 42.0, "Bữa trưa", ["thanh đạm", "giải nhiệt", "chua cay", "bình dân", "mùa hè"], "Phở, Bún & Món nước, Cơm & Xôi"),
    ("RULE_10_NANG_NONG_CHIEU_GIAI_KHAT", "Xế chiều hè nóng cần giải khát", "Nắng nóng kéo dài / Oi ả", 31.0, 40.0, "Bữa xế", ["lạnh", "giải nhiệt", "ngọt", "ăn vặt", "mùa hè"], "Cà phê & Thức uống giải khát, Chè & Tráng miệng"),
    ("RULE_11_MUA_RAO_HE_CHIEU_TOI", "Mưa rào dông chiều hè bất chợt", "Mưa dông / Sấm chớp / Mưa to gió lớn", 25.0, 31.0, "Bữa tối", ["nóng", "đậm đà", "nước", "no lâu", "ấm bụng"], "Phở, Bún & Món nước, Cơm & Xôi"),
    ("RULE_12_OI_BUC_DEM_HE_LAI_RAI", "Tối đêm hè oi bức nhậu lai rai", "Oi bức về đêm / Nóng ẩm", 28.0, 35.0, "Bữa tối, Đêm", ["thanh đạm", "lai rai", "lạnh", "giải nhiệt"], "Ốc & Quán lai rai, Cà phê & Thức uống giải khát"),
    ("RULE_13_HANH_KHO_TRUA_THU", "Trưa thu hanh vàng cấp nước", "Nắng hanh / Độ ẩm thấp / Khô ráo", 23.0, 29.0, "Bữa trưa", ["nước", "thanh đạm", "no lâu", "quanh năm"], "Phở, Bún & Món nước, Cơm & Xôi"),
    ("RULE_14_DEM_KHUYA_DOI_BUNG", "Đêm khuya đói bụng làm ấm người", "Trời lạnh về đêm / Sương đêm", 14.0, 22.0, "Đêm", ["nóng", "nước", "ấm bụng", "bình dân", "no lâu"], "Phở, Bún & Món nước, Bánh mì"),
    ("RULE_15_CHAY_THANH_TINH_MUNG_1", "Mùng một / Ngày rằm ẩm thực thanh tịnh", "Thời tiết ôn hòa / Bất kỳ", 16.0, 32.0, "Bữa sáng, Bữa trưa, Bữa tối", ["thanh đạm", "bổ dưỡng", "nước", "quanh năm"], "Ẩm thực Chay & Thực dưỡng"),
    ("RULE_16_CUOI_TUAN_TU_TAP_TOI", "Tối cuối tuần tụ tập bạn bè xôm tụ", "Trời mát / Dễ chịu / Khô ráo", 18.0, 27.0, "Bữa tối", ["nóng", "nướng", "lẩu", "lai rai", "đậm đà"], "Lẩu & Nướng, Ốc & Quán lai rai"),
    ("RULE_17_SANG_HE_NANG_AM", "Sáng mùa hè nắng ấm", "Trời nắng / Ấm áp / Dễ chịu", 26.0, 38.0, "Bữa sáng", ["nước", "thanh đạm", "bình dân", "mùa hè"], "Phở, Bún & Món nước, Bánh mì"),
    ("RULE_18_TRUA_AM_NANG_NHE", "Trưa nắng ấm trước cao điểm hè", "Trời nắng / Ấm áp / Nắng nhẹ", 29.0, 32.0, "Bữa trưa", ["thanh đạm", "giải nhiệt", "bình dân", "quanh năm"], "Cơm & Xôi, Phở, Bún & Món nước"),
    ("RULE_19_XE_CHIEU_LANH", "Bữa xế chiều trời lạnh", "Trời lạnh / Gió mùa / Se lạnh", 5.0, 20.0, "Bữa xế", ["nóng", "ấm", "ăn vặt", "bình dân", "mùa đông"], "Đồ ăn vặt, Chè & Tráng miệng"),
    ("RULE_20_XE_CHIEU_MAT_AM", "Bữa xế chiều trời mát ấm", "Trời mát / Nắng nhẹ / Ấm áp", 26.0, 31.0, "Bữa xế", ["giải nhiệt", "ăn vặt", "ngọt", "quanh năm"], "Đồ ăn vặt, Chè & Tráng miệng, Cà phê & Thức uống giải khát"),
    ("RULE_21_MUA_BAN_NGAY_HE", "Mưa rào ban ngày mùa hè", "Mưa rào / Mưa dông / Mưa vừa", 24.0, 32.0, "Bữa sáng, Bữa trưa, Bữa xế", ["nóng", "nước", "đậm đà", "ấm bụng"], "Phở, Bún & Món nước, Cơm & Xôi"),
    ("RULE_22_DEM_MAT_ME_AN_DEM", "Đêm mát mẻ ăn khuya", "Trời mát / Dễ chịu / Sương đêm", 22.0, 28.0, "Đêm", ["nóng", "nước", "ấm bụng", "bình dân", "lai rai"], "Phở, Bún & Món nước, Ốc & Quán lai rai"),
    ("RULE_23_DEM_MUA_GIO", "Đêm khuya mưa rào ấm bụng", "Mưa rào / Mưa phùn / Mưa dông", 18.0, 28.0, "Đêm", ["nóng", "nước", "lẩu", "cay", "ấm bụng"], "Phở, Bún & Món nước, Lẩu & Nướng"),
    ("RULE_24_TOI_MAT_GIA_DINH", "Tối trời mát ăn cơm gia đình", "Trời mát / Dễ chịu / Có mây", 20.0, 28.0, "Bữa tối", ["đậm đà", "no lâu", "thanh đạm", "quanh năm"], "Cơm & Xôi, Lẩu & Nướng"),
    ("RULE_25_SANG_MAT_CUOI_TUAN", "Sáng cuối tuần trời mát nhâm nhi", "Trời mát / Nắng nhẹ / Có mây", 18.0, 25.0, "Bữa sáng", ["nước", "bình dân", "thanh đạm", "ấm bụng"], "Phở, Bún & Món nước, Bánh mì"),
)


def seed_default_context_rules(db: Session) -> int:
    """Tự động nạp các luật ngữ cảnh mặc định còn thiếu vào bảng context_rules."""
    from server.app.models.meal_type import MealType

    meal_map = {mt.code.lower(): mt.id for mt in db.scalars(select(MealType)).all()}
    def _resolve_meal_type_id(period_str: str):
        p = period_str.lower()
        if "sáng" in p and "trưa" in p and ("tối" in p or "xế" in p):
            return meal_map.get("all_day")
        if "đêm" in p and "tối" not in p:
            return meal_map.get("snack")
        if "sáng" in p:
            return meal_map.get("breakfast")
        if "trưa" in p:
            return meal_map.get("lunch")
        if "tối" in p:
            return meal_map.get("dinner")
        if "xế" in p or "đêm" in p:
            return meal_map.get("snack")
        return meal_map.get("all_day")

    existing_rules = {
        r.rule_code: r for r in db.scalars(select(ContextRule)).all()
    }
    added = 0
    updated = 0
    for code, name, weather, min_t, max_t, period, tags, cats in DEFAULT_CONTEXT_RULES:
        target_meal_id = _resolve_meal_type_id(period)
        if code in existing_rules:
            existing_rule = existing_rules[code]
            if existing_rule.meal_type_id is None and target_meal_id is not None:
                existing_rule.meal_type_id = target_meal_id
                updated += 1
            continue
        db.add(
            ContextRule(
                rule_code=code,
                rule_name=name,
                weather_condition=weather,
                min_temp=min_t,
                max_temp=max_t,
                meal_type_id=target_meal_id,
                suggested_tags=tags,
                suggested_categories=cats,
            )
        )
        added += 1
    if added or updated:
        db.commit()
    return added
