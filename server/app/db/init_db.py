import logging
from sqlalchemy import text
from server.app.core.config import settings
from server.app.db.base import Base
from server.app.db.session import engine, SessionLocal
from server.app.services.admin_service import AdminService
from server.app.services.user_service import UserService
from server.app.services.meal_type_service import MealTypeService
from server.app.services.weather_service import WeatherService
from server.app.services.category_service import CategoryService
# Import models để Base.metadata nhận diện các bảng trước khi create_all
import server.app.models  # noqa: F401

logger = logging.getLogger(__name__)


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

    # --- TASK-053: Bổ sung trường service_licenses (Restaurant), season (Weather), và calories (Dish) ---
    conn.execute(text("ALTER TABLE IF EXISTS users ADD COLUMN IF NOT EXISTS phone VARCHAR(50) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS service_licenses TEXT[] NOT NULL DEFAULT '{}';"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_restaurants_service_licenses_gin ON restaurants USING gin (service_licenses);"))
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
                    UPDATE weather_categories SET category_id = rec.keep_id WHERE category_id = ANY(rec.all_ids) AND category_id != rec.keep_id;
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

    # --- TASK-036: CSDL song ngữ Việt - Anh (name_en, description_en) cho restaurants và dishes ---
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS name_en VARCHAR(255) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS description_en TEXT DEFAULT NULL;"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_restaurants_name_en ON restaurants (name_en);"))
    conn.execute(text("ALTER TABLE IF EXISTS restaurants ADD COLUMN IF NOT EXISTS image_url VARCHAR(1000) DEFAULT NULL;"))

    conn.execute(text("ALTER TABLE IF EXISTS dishes ADD COLUMN IF NOT EXISTS name_en VARCHAR(255) DEFAULT NULL;"))
    conn.execute(text("ALTER TABLE IF EXISTS dishes ADD COLUMN IF NOT EXISTS description_en TEXT DEFAULT NULL;"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_dishes_name_en ON dishes (name_en);"))

    # Backfill bản dịch mẫu cho các món ăn và quán ăn phổ biến
    conn.execute(text("""
        UPDATE dishes SET name_en = 'Special Beef Pho', description_en = 'Signature beef noodle soup with rich bone broth' WHERE name ILIKE '%phở bò%' AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Chicken Pho', description_en = 'Classic aromatic chicken noodle soup' WHERE name ILIKE '%phở gà%' AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Hanoi Bun Cha', description_en = 'Grilled pork with fresh vermicelli and dipping sauce' WHERE name ILIKE '%bún chả%' AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Hue Spicy Beef Noodle Soup', description_en = 'Spicy lemongrass noodle soup with tender beef' WHERE name ILIKE '%bún bò%' AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Broken Rice with Grilled Pork', description_en = 'Steamed broken rice served with marinated grilled pork' WHERE name ILIKE '%cơm tấm%' AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Vietnamese Baguette', description_en = 'Crispy baguette with savory fillings' WHERE name ILIKE '%bánh mì%' AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Tofu & Pork Platter with Vermicelli', description_en = 'Crispy fried tofu and boiled pork served with vermicelli' WHERE name ILIKE '%bún đậu%' AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Crispy Spring Rolls', description_en = 'Deep-fried rolls stuffed with minced pork and vegetables' WHERE (name ILIKE '%nem rán%' OR name ILIKE '%chả giò%') AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Vietnamese Iced Milk Coffee', description_en = 'Traditional dark drip coffee with sweet condensed milk' WHERE (name ILIKE '%cà phê sữa%' OR name ILIKE '%cafe sữa%') AND (name_en IS NULL OR name_en = '');
        UPDATE dishes SET name_en = 'Vietnamese Iced Tea', description_en = 'Refreshing light green iced tea' WHERE name ILIKE '%trà đá%' AND (name_en IS NULL OR name_en = '');
        UPDATE restaurants SET description_en = 'Authentic local dining spot offering signature Vietnamese cuisine.' WHERE (description_en IS NULL OR description_en = '') AND description IS NOT NULL AND description <> '';
    """))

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


def init_database() -> None:
    """Tự động cập nhật schema PostgreSQL, tạo bảng và seed dữ liệu mặc định."""
    with engine.begin() as conn:
        apply_schema_patches(conn)

    Base.metadata.create_all(bind=engine)

    # Tự động seed tài khoản Admin, MealTypes và Weathers mặc định
    with SessionLocal() as db:
        AdminService.seed_default_admin(db)
        UserService.seed_default_user(db)
        MealTypeService.seed_default_meal_types(db)
        CategoryService.seed_default_categories(db)
        WeatherService.seed_weather_patterns(db)
        if getattr(settings, "AUTO_SEED_INITIAL_DATA", True):
            from server.app.services.initial_seed_service import InitialSeedService
            InitialSeedService.seed_initial_data_if_needed(db)
            from server.app.services.ingredient_seed_service import IngredientSeedService
            from server.app.services.restaurant_menu_align_service import RestaurantMenuAlignService
            from server.app.services.hub_precompute_service import HubPrecomputeService
            from server.app.services.restaurant_signature_service import sync_all_restaurant_signature_images
            from server.app.services.image_deduplication_service import run_image_deduplication
            InitialSeedService.sync_restaurant_ratings(db)
            InitialSeedService.sync_restaurant_metadata(db)
            IngredientSeedService.seed_master_ingredients(db)
            RestaurantMenuAlignService.align_menus_for_all_restaurants(db)
            backfill_dish_best_sellers(db.connection())
            db.commit()
            # Khử trùng lặp ảnh trên món ăn và quán ăn (Zero-Duplicate Image Policy)
            run_image_deduplication(db)
            sync_all_restaurant_signature_images(db, force_overwrite=False, ensure_unique=True)
            run_image_deduplication(db)
            HubPrecomputeService.sync_hub_presets(db)
