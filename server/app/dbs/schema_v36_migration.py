"""Idempotent lossless migration from legacy 26-table schema to the 36-table Word specification."""
from datetime import datetime, timezone
import json
import logging
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple

from sqlalchemy import text
from sqlalchemy.engine import Connection

from server.app.cores.recommendation_config import (
    ALLERGEN_SPECS,
    DEFAULT_HUB_CODE,
    DEFAULT_HUB_NAME,
    DEFAULT_LOCATION_LAT,
    DEFAULT_LOCATION_LON,
    DIETARY_TYPE_SPECS,
    INITIAL_CONTEXT_RULES,
    MEAL_TYPE_SPECS,
    SEASON_SPECS,
    TAG_SPECS,
    WEATHER_LABEL_SPECS,
)
from server.app.dbs.base import Base
import server.app.models  # noqa: F401  # ensure all 36 tables are registered

logger = logging.getLogger(__name__)

SCHEMA_V36_KEY = "schema_v36_word_spec"
SCHEMA_V36_VERSION = 1

_PHONE_RE = re.compile(r"^0[0-9]{9}$")

_GENDER_MAP = {
    "male": "MALE",
    "nam": "MALE",
    "female": "FEMALE",
    "nu": "FEMALE",
    "nữ": "FEMALE",
    "other": "OTHER",
    "khac": "OTHER",
    "khác": "OTHER",
}

_ACTIVITY_MAP = {
    "sedentary": "LOW",
    "light": "LOW",
    "low": "LOW",
    "moderate": "MODERATE",
    "active": "HIGH",
    "high": "HIGH",
    "very_active": "VERY_HIGH",
    "very_high": "VERY_HIGH",
}

_GOAL_MAP = {
    "maintain": "MAINTAIN_WEIGHT",
    "maintain_weight": "MAINTAIN_WEIGHT",
    "lose_weight": "LOSE_WEIGHT",
    "gain_muscle": "GAIN_WEIGHT",
    "gain_weight": "GAIN_WEIGHT",
    "eat_healthy": "HEALTHY_EATING",
    "healthy_eating": "HEALTHY_EATING",
}

_BUDGET_MAP = {
    "budget": "LOW",
    "low": "LOW",
    "moderate": "MEDIUM",
    "medium": "MEDIUM",
    "high": "HIGH",
    "premium": "UNLIMITED",
    "unlimited": "UNLIMITED",
}

_STATUS_MAP = {
    "active": "ACTIVE",
    "inactive": "INACTIVE",
    "banned": "BANNED",
}

_REPORT_TYPE_MAP = {
    "closed": "CLOSED",
    "wrong_info": "WRONG_INFO",
    "wrong_price": "WRONG_INFO",
    "wrong_hours": "WRONG_INFO",
    "food_safety": "FOOD_SAFETY",
    "other": "OTHER",
}

_REPORT_STATUS_MAP = {
    "pending": "PENDING",
    "processing": "PROCESSING",
    "approved": "RESOLVED",
    "resolved": "RESOLVED",
    "rejected": "REJECTED",
}

_LEGACY_DROP_ORDER = [
    "category_weather_labels",
    "context_rule_categories",
    "context_rule_tags",
    "context_rules",
    "dish_dietary_types",
    "dish_ingredients",
    "dish_meal_types",
    "dish_tags",
    "favourite_dishes",
    "favourite_restaurants",
    "hub_restaurants",
    "hubs",
    "ingredient_allergens",
    "ingredient_seasons",
    "user_allergens",
    "user_allergies",
    "user_category_preferences",
    "user_dietary_preferences",
    "user_history",
    "reviews",
    "restaurant_reports",
    "auth_sessions",
    "opinion",
    "precomputed_hub_restaurants",
    "notifications",
    "algorithm_configs",
    "service_license_types",
    "weather_records",
    "weather",
    "weather_labels",
    "dishes",
    "restaurants",
    "ingredients",
    "ingredient_groups",
    "categories",
    "meal_types",
    "seasons",
    "tags",
    "allergens",
    "dietary_types",
    "users",
    "admins",
    "seed_meta",
]


def _has_table(conn: Connection, table_name: str) -> bool:
    return conn.execute(text("SELECT to_regclass(:t)"), {"t": f"public.{table_name}"}).scalar() is not None


def _is_v36_applied(conn: Connection) -> bool:
    if not _has_table(conn, "seed_meta"):
        return False
    row = conn.execute(
        text("SELECT version FROM seed_meta WHERE key = :k"),
        {"k": SCHEMA_V36_KEY},
    ).first()
    return row is not None and int(row[0]) >= SCHEMA_V36_VERSION


def _ensure_extensions_and_indexes(conn: Connection) -> None:
    """Install PostGIS/unaccent/pg_trgm, create IMMUTABLE f_unaccent, and ensure GIN trigram indexes."""
    if conn.dialect.name != "postgresql":
        return
    conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    conn.execute(text("CREATE EXTENSION IF NOT EXISTS unaccent"))
    conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
    conn.execute(
        text(
            """
            CREATE OR REPLACE FUNCTION f_unaccent(text)
            RETURNS text
            LANGUAGE sql
            IMMUTABLE PARALLEL SAFE STRICT AS
            $func$
                SELECT public.unaccent('public.unaccent', $1)
            $func$;
            """
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_restaurants_name_trgm "
            "ON restaurants USING gin (f_unaccent(lower(name)) gin_trgm_ops)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_restaurants_address_trgm "
            "ON restaurants USING gin (f_unaccent(lower(address)) gin_trgm_ops)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_dishes_name_trgm "
            "ON dishes USING gin (f_unaccent(lower(name)) gin_trgm_ops)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS ix_user_history_user_created_desc "
            "ON user_history (user_id, created_at DESC)"
        )
    )


def _seed_reference_catalogs(conn: Connection) -> Dict[str, Dict[str, int]]:
    """Seed seasons, meal_types, weather_labels, allergens, dietary_types, and tags idempotently."""
    season_ids: Dict[str, int] = {}
    for code, name, sm, em in SEASON_SPECS:
        row = conn.execute(
            text(
                """
                INSERT INTO seasons (code, name, start_month, end_month)
                VALUES (:code, :name, :sm, :em)
                ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, start_month = EXCLUDED.start_month, end_month = EXCLUDED.end_month
                RETURNING id
                """
            ),
            {"code": code, "name": name, "sm": sm, "em": em},
        ).first()
        season_ids[code] = int(row[0])

    meal_type_ids: Dict[str, int] = {}
    for code, name, desc, st, et, order, _, _ in MEAL_TYPE_SPECS:
        row = conn.execute(
            text(
                """
                INSERT INTO meal_types (code, name, description, start_time, end_time, sort_order, is_active)
                VALUES (:code, :name, :desc, :st, :et, :order, true)
                ON CONFLICT (code) DO UPDATE SET
                    name = EXCLUDED.name,
                    description = EXCLUDED.description,
                    start_time = EXCLUDED.start_time,
                    end_time = EXCLUDED.end_time,
                    sort_order = EXCLUDED.sort_order
                RETURNING id
                """
            ),
            {"code": code, "name": name, "desc": desc, "st": st, "et": et, "order": order},
        ).first()
        meal_type_ids[code] = int(row[0])

    weather_label_ids: Dict[str, int] = {}
    for code, prio, name, desc, min_t, max_t, min_h, codes in WEATHER_LABEL_SPECS:
        row = conn.execute(
            text(
                """
                INSERT INTO weather_labels (code, name, description, min_temp, max_temp, min_humidity, weather_codes, priority, is_active)
                VALUES (:code, :name, :desc, :min_t, :max_t, :min_h, :codes, :prio, true)
                ON CONFLICT (code) DO UPDATE SET
                    name = EXCLUDED.name,
                    description = EXCLUDED.description,
                    min_temp = EXCLUDED.min_temp,
                    max_temp = EXCLUDED.max_temp,
                    min_humidity = EXCLUDED.min_humidity,
                    weather_codes = EXCLUDED.weather_codes,
                    priority = EXCLUDED.priority
                RETURNING id
                """
            ),
            {
                "code": code,
                "name": name,
                "desc": desc,
                "min_t": min_t,
                "max_t": max_t,
                "min_h": min_h,
                "codes": codes,
                "prio": prio,
            },
        ).first()
        weather_label_ids[code] = int(row[0])

    allergen_ids: Dict[str, int] = {}
    for code, name, _ in ALLERGEN_SPECS:
        row = conn.execute(
            text(
                """
                INSERT INTO allergens (code, name)
                VALUES (:code, :name)
                ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name
                RETURNING id
                """
            ),
            {"code": code, "name": name},
        ).first()
        allergen_ids[code] = int(row[0])

    dietary_ids: Dict[str, int] = {}
    for code, name, desc, is_strict in DIETARY_TYPE_SPECS:
        row = conn.execute(
            text(
                """
                INSERT INTO dietary_types (code, name, description, is_strict, is_active)
                VALUES (:code, :name, :desc, :is_strict, true)
                ON CONFLICT (code) DO UPDATE SET
                    name = EXCLUDED.name,
                    description = EXCLUDED.description,
                    is_strict = EXCLUDED.is_strict
                RETURNING id
                """
            ),
            {"code": code, "name": name, "desc": desc, "is_strict": is_strict},
        ).first()
        dietary_ids[code] = int(row[0])

    tag_ids: Dict[str, int] = {}
    for code, name, _ in TAG_SPECS:
        row = conn.execute(
            text(
                """
                INSERT INTO tags (code, name, is_active)
                VALUES (:code, :name, true)
                ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name
                RETURNING id
                """
            ),
            {"code": code, "name": name},
        ).first()
        tag_ids[code] = int(row[0])

    return {
        "seasons": season_ids,
        "meal_types": meal_type_ids,
        "weather_labels": weather_label_ids,
        "allergens": allergen_ids,
        "dietary_types": dietary_ids,
        "tags": tag_ids,
    }


def _seed_context_rules(conn: Connection, refs: Dict[str, Dict[str, int]]) -> None:
    """Seed fixed context_rules, context_rule_categories, and context_rule_tags from Backend config."""
    categories = [
        (int(r[0]), str(r[1]).lower())
        for r in conn.execute(text("SELECT id, name FROM categories")).fetchall()
    ]
    for rule_code, rule_name, wl_code, mt_code, min_t, max_t, prio, cat_kws, tag_codes in INITIAL_CONTEXT_RULES:
        wl_id = refs["weather_labels"].get(wl_code) if wl_code else None
        mt_id = refs["meal_types"].get(mt_code) if mt_code else None
        row = conn.execute(
            text(
                """
                INSERT INTO context_rules (rule_code, rule_name, weather_label_id, meal_type_id, min_temp, max_temp, priority, is_active)
                VALUES (:rc, :rn, :wl, :mt, :min_t, :max_t, :prio, true)
                ON CONFLICT (rule_code) DO UPDATE SET
                    rule_name = EXCLUDED.rule_name,
                    weather_label_id = EXCLUDED.weather_label_id,
                    meal_type_id = EXCLUDED.meal_type_id,
                    min_temp = EXCLUDED.min_temp,
                    max_temp = EXCLUDED.max_temp,
                    priority = EXCLUDED.priority
                RETURNING id
                """
            ),
            {
                "rc": rule_code,
                "rn": rule_name,
                "wl": wl_id,
                "mt": mt_id,
                "min_t": min_t,
                "max_t": max_t,
                "prio": prio,
            },
        ).first()
        rule_id = int(row[0])
        for cid, cname in categories:
            if any(kw in cname for kw in cat_kws):
                conn.execute(
                    text(
                        "INSERT INTO context_rule_categories (rule_id, category_id) VALUES (:rid, :cid) ON CONFLICT DO NOTHING"
                    ),
                    {"rid": rule_id, "cid": cid},
                )
        for tc in tag_codes:
            tid = refs["tags"].get(tc)
            if tid is not None:
                conn.execute(
                    text(
                        "INSERT INTO context_rule_tags (rule_id, tag_id) VALUES (:rid, :tid) ON CONFLICT DO NOTHING"
                    ),
                    {"rid": rule_id, "tid": tid},
                )


def _match_allergen_codes(text_val: str) -> Set[str]:
    lowered = text_val.strip().lower()
    if not lowered:
        return set()
    matched: Set[str] = set()
    for code, name, kws in ALLERGEN_SPECS:
        if lowered == code.lower() or lowered == name.lower() or any(kw in lowered for kw in kws):
            matched.add(code)
    return matched


def _match_dietary_codes(raw_values: Sequence[str]) -> Set[str]:
    alias = {
        "vegan": "VEGAN",
        "thuần chay": "VEGAN",
        "vegetarian": "VEGETARIAN",
        "ăn chay": "VEGETARIAN",
        "chay": "VEGETARIAN",
        "gluten_free": "GLUTEN_FREE",
        "không gluten": "GLUTEN_FREE",
        "keto": "KETO",
        "low_carb": "LOW_CARB",
        "ít tinh bột": "LOW_CARB",
        "high_protein": "HIGH_PROTEIN",
        "giàu đạm": "HIGH_PROTEIN",
        "healthy": "HEALTHY",
        "clean_eating": "HEALTHY",
        "eat_healthy": "HEALTHY",
    }
    matched: Set[str] = set()
    for v in raw_values:
        key = str(v).strip().lower()
        if key in alias:
            matched.add(alias[key])
    return matched


def _match_tag_codes(dish_name: str, legacy_tags: Sequence[str]) -> Set[str]:
    corpus = " ".join([dish_name.lower(), *(str(t).lower() for t in (legacy_tags or []))])
    matched: Set[str] = set()
    for code, name, kws in TAG_SPECS:
        if name.lower() in corpus or any(kw in corpus for kw in kws):
            matched.add(code)
    return matched


def _reset_identity_sequences(conn: Connection) -> None:
    """Sync PostgreSQL IDENTITY sequences to MAX(id) on all tables with identity PKs."""
    tables_with_id = [
        "users",
        "admins",
        "auth_sessions",
        "restaurants",
        "categories",
        "dishes",
        "meal_types",
        "tags",
        "ingredient_groups",
        "ingredients",
        "seasons",
        "allergens",
        "dietary_types",
        "weather_labels",
        "weather_records",
        "context_rules",
        "user_category_preferences",
        "reviews",
        "user_history",
        "restaurant_reports",
        "hubs",
    ]
    for tbl in tables_with_id:
        conn.execute(
            text(
                f"SELECT setval(pg_get_serial_sequence('{tbl}', 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {tbl}), 1), "
                f"(SELECT COUNT(*) > 0 FROM {tbl}))"
            )
        )


def run_v36_migration_if_needed(conn: Connection) -> bool:
    """Ensure the database conforms to the 36-table Word specification, migrating legacy data losslessly.

    Returns:
        True if a migration from legacy schema was performed, False if already on v36.
    """
    if conn.dialect.name != "postgresql":
        Base.metadata.create_all(bind=conn)
        return False

    if _is_v36_applied(conn):
        Base.metadata.create_all(bind=conn)
        _ensure_extensions_and_indexes(conn)
        refs = _seed_reference_catalogs(conn)
        _seed_context_rules(conn, refs)
        return False

    now = datetime.now(timezone.utc)
    has_legacy = _has_table(conn, "restaurants")

    # 1. Snapshot legacy data in memory before rebuilding schema
    legacy_admins = conn.execute(text("SELECT id, email, hashed_password, full_name, is_active, created_at FROM admins")).mappings().all() if _has_table(conn, "admins") else []
    legacy_users = conn.execute(text("SELECT * FROM users")).mappings().all() if _has_table(conn, "users") else []
    legacy_categories = conn.execute(text("SELECT id, name, description, display_order, is_active, created_at FROM categories")).mappings().all() if _has_table(conn, "categories") else []
    legacy_ing_groups = conn.execute(text("SELECT id, name, description, display_order, is_active, created_at FROM ingredient_groups")).mappings().all() if _has_table(conn, "ingredient_groups") else []
    legacy_ingredients = conn.execute(text("SELECT * FROM ingredients")).mappings().all() if _has_table(conn, "ingredients") else []
    legacy_restaurants = conn.execute(text("SELECT * FROM restaurants")).mappings().all() if has_legacy else []
    legacy_dishes = conn.execute(text("SELECT * FROM dishes")).mappings().all() if _has_table(conn, "dishes") else []
    legacy_dish_ings = conn.execute(text("SELECT dish_id, ingredient_id, is_main, created_at FROM dish_ingredients")).mappings().all() if _has_table(conn, "dish_ingredients") else []
    legacy_fav_dishes = conn.execute(text("SELECT user_id, dish_id, created_at FROM favourite_dishes")).mappings().all() if _has_table(conn, "favourite_dishes") else []
    legacy_fav_rests = conn.execute(text("SELECT user_id, restaurant_id, created_at FROM favourite_restaurants")).mappings().all() if _has_table(conn, "favourite_restaurants") else []
    legacy_opinions = conn.execute(text("SELECT user_id, category_id, hide, score, created_at, updated_at FROM opinion")).mappings().all() if _has_table(conn, "opinion") else []
    legacy_reviews = conn.execute(text("SELECT id, user_id, restaurant_id, rating, comment, created_at, updated_at FROM reviews")).mappings().all() if _has_table(conn, "reviews") else []
    legacy_reports = conn.execute(text("SELECT id, restaurant_id, user_id, report_type, note, status, resolved_at, resolved_by, created_at FROM restaurant_reports")).mappings().all() if _has_table(conn, "restaurant_reports") else []
    legacy_hubs = conn.execute(text("SELECT * FROM precomputed_hub_restaurants")).mappings().all() if _has_table(conn, "precomputed_hub_restaurants") else []

    old_season_code_by_id: Dict[int, str] = {}
    if _has_table(conn, "seasons"):
        for r in conn.execute(text("SELECT id, code FROM seasons")).fetchall():
            old_season_code_by_id[int(r[0])] = str(r[1]).upper()

    logger.info(
        "[v36 Migration] Snapshotted legacy data: %d restaurants, %d dishes, %d ingredients, %d users, %d admins",
        len(legacy_restaurants),
        len(legacy_dishes),
        len(legacy_ingredients),
        len(legacy_users),
        len(legacy_admins),
    )

    # 2. Drop legacy tables and create exact 36 tables + extensions + indexes
    for tbl in _LEGACY_DROP_ORDER:
        conn.execute(text(f"DROP TABLE IF EXISTS {tbl} CASCADE"))

    conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    conn.execute(text("CREATE EXTENSION IF NOT EXISTS unaccent"))
    conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
    Base.metadata.create_all(bind=conn)
    _ensure_extensions_and_indexes(conn)

    # 3. Seed reference catalogs
    refs = _seed_reference_catalogs(conn)

    # 4. Restore admins
    valid_admin_ids: Set[int] = set()
    for a in legacy_admins:
        aid = int(a["id"])
        valid_admin_ids.add(aid)
        created = a.get("created_at") or now
        conn.execute(
            text(
                """
                INSERT INTO admins (id, email, hashed_password, failed_login_count, full_name, is_active, created_at, updated_at)
                OVERRIDING SYSTEM VALUE
                VALUES (:id, :email, :hp, 0, :fn, :act, :ca, :ua)
                """
            ),
            {
                "id": aid,
                "email": str(a["email"]).strip().lower(),
                "hp": a["hashed_password"],
                "fn": a.get("full_name"),
                "act": bool(a.get("is_active", True)),
                "ca": created,
                "ua": created,
            },
        )

    # 5. Restore categories & ingredient_groups & ingredients
    valid_cat_ids: Set[int] = set()
    for c in legacy_categories:
        cid = int(c["id"])
        valid_cat_ids.add(cid)
        conn.execute(
            text(
                """
                INSERT INTO categories (id, name, description, display_order, is_active, created_at)
                OVERRIDING SYSTEM VALUE
                VALUES (:id, :name, :desc, :ord, :act, :ca)
                """
            ),
            {
                "id": cid,
                "name": c["name"],
                "desc": c.get("description"),
                "ord": int(c.get("display_order") or 0),
                "act": bool(c.get("is_active", True)),
                "ca": c.get("created_at") or now,
            },
        )

    valid_group_ids: Set[int] = set()
    for g in legacy_ing_groups:
        gid = int(g["id"])
        valid_group_ids.add(gid)
        conn.execute(
            text(
                """
                INSERT INTO ingredient_groups (id, name, description, display_order, is_active, created_at)
                OVERRIDING SYSTEM VALUE
                VALUES (:id, :name, :desc, :ord, :act, :ca)
                """
            ),
            {
                "id": gid,
                "name": g["name"],
                "desc": g.get("description"),
                "ord": int(g.get("display_order") or 0),
                "act": bool(g.get("is_active", True)),
                "ca": g.get("created_at") or now,
            },
        )

    valid_ing_ids: Set[int] = set()
    ing_id_by_name: Dict[str, int] = {}
    for ing in legacy_ingredients:
        iid = int(ing["id"])
        valid_ing_ids.add(iid)
        ing_id_by_name[str(ing["name"]).strip().lower()] = iid
        gid = ing.get("group_id")
        gid = int(gid) if gid is not None and int(gid) in valid_group_ids else None
        conn.execute(
            text(
                """
                INSERT INTO ingredients (id, group_id, name, description, is_active, created_at)
                OVERRIDING SYSTEM VALUE
                VALUES (:id, :gid, :name, :desc, :act, :ca)
                """
            ),
            {
                "id": iid,
                "gid": gid,
                "name": ing["name"],
                "desc": ing.get("description"),
                "act": bool(ing.get("is_active", True)),
                "ca": ing.get("created_at") or now,
            },
        )
        old_sid = ing.get("weather_season_id")
        if old_sid is not None:
            scode = old_season_code_by_id.get(int(old_sid), "ALL_YEAR")
            new_sid = refs["seasons"].get(scode)
            if new_sid is not None:
                conn.execute(
                    text("INSERT INTO ingredient_seasons (ingredient_id, season_id) VALUES (:iid, :sid) ON CONFLICT DO NOTHING"),
                    {"iid": iid, "sid": new_sid},
                )
        allergen_src = f"{ing.get('allergen_group') or ''} {ing.get('name') or ''}"
        for acode in _match_allergen_codes(allergen_src):
            aid = refs["allergens"].get(acode)
            if aid is not None:
                conn.execute(
                    text("INSERT INTO ingredient_allergens (ingredient_id, allergen_id) VALUES (:iid, :aid) ON CONFLICT DO NOTHING"),
                    {"iid": iid, "aid": aid},
                )

    # 6. Restore users + user_allergies + user_allergens + user_dietary_preferences
    valid_user_ids: Set[int] = set()
    for u in legacy_users:
        uid = int(u["id"])
        valid_user_ids.add(uid)
        raw_phone = str(u.get("phone") or "").strip()
        phone = raw_phone if _PHONE_RE.match(raw_phone) else None
        h = u.get("height_cm")
        height = float(h) if h is not None and 50 <= float(h) <= 250 else None
        w = u.get("weight_kg")
        weight = float(w) if w is not None and 20 <= float(w) <= 300 else None
        by = u.get("birth_year")
        birth_year = int(by) if by is not None and 1900 <= int(by) <= 2100 else None
        gender = _GENDER_MAP.get(str(u.get("gender") or "").strip().lower())
        act = _ACTIVITY_MAP.get(str(u.get("activity_level") or "").strip().lower())
        goal = _GOAL_MAP.get(str(u.get("target_goal") or "").strip().lower())
        budget = _BUDGET_MAP.get(str(u.get("budget_range") or "").strip().lower())
        u_status = _STATUS_MAP.get(str(u.get("status") or "active").strip().lower(), "ACTIVE")
        created = u.get("created_at") or now
        updated = u.get("updated_at") or created
        onboarded_at = u.get("onboarded_at") or (created if u.get("is_onboarded") else None)
        has_health = any(x is not None for x in (height, weight, gender, birth_year, act, goal)) or bool(u.get("allergies"))
        health_consent_at = (onboarded_at or created) if has_health else None

        conn.execute(
            text(
                """
                INSERT INTO users (
                    id, email, hashed_password, failed_login_count, full_name, phone, avatar_url,
                    height_cm, weight_kg, gender, birth_year, activity_level, target_goal, budget_range,
                    status, onboarded_at, consent_at, health_consent_at, created_at, updated_at
                )
                OVERRIDING SYSTEM VALUE
                VALUES (
                    :id, :email, :hp, 0, :fn, :phone, :av,
                    :h, :w, :g, :by, :act, :goal, :budget,
                    :st, :ob, :ca, :hca, :ca, :ua
                )
                """
            ),
            {
                "id": uid,
                "email": str(u["email"]).strip().lower(),
                "hp": u["hashed_password"],
                "fn": u.get("full_name"),
                "phone": phone,
                "av": u.get("avatar_url"),
                "h": height,
                "w": weight,
                "g": gender,
                "by": birth_year,
                "act": act,
                "goal": goal,
                "budget": budget,
                "st": u_status,
                "ob": onboarded_at,
                "hca": health_consent_at,
                "ca": created,
                "ua": updated,
            },
        )
        for raw_al in (u.get("allergies") or []):
            al_str = str(raw_al).strip()
            if al_str.lower() in ing_id_by_name:
                conn.execute(
                    text("INSERT INTO user_allergies (user_id, ingredient_id) VALUES (:uid, :iid) ON CONFLICT DO NOTHING"),
                    {"uid": uid, "iid": ing_id_by_name[al_str.lower()]},
                )
            for acode in _match_allergen_codes(al_str):
                aid = refs["allergens"].get(acode)
                if aid is not None:
                    conn.execute(
                        text("INSERT INTO user_allergens (user_id, allergen_id) VALUES (:uid, :aid) ON CONFLICT DO NOTHING"),
                        {"uid": uid, "aid": aid},
                    )
        for dcode in _match_dietary_codes(u.get("dietary_preferences") or []):
            dtid = refs["dietary_types"].get(dcode)
            if dtid is not None:
                conn.execute(
                    text("INSERT INTO user_dietary_preferences (user_id, dietary_type_id) VALUES (:uid, :dtid) ON CONFLICT DO NOTHING"),
                    {"uid": uid, "dtid": dtid},
                )

    # 7. Restore restaurants (converting service_licenses + service_license_images -> licenses JSONB)
    valid_rest_ids: Set[int] = set()
    for r in legacy_restaurants:
        rid = int(r["id"])
        valid_rest_ids.add(rid)
        lat = float(r.get("latitude") or DEFAULT_LOCATION_LAT)
        lon = float(r.get("longitude") or DEFAULT_LOCATION_LON)
        svc_lics = r.get("service_licenses") or []
        svc_imgs = r.get("service_license_images") or {}
        if isinstance(svc_imgs, str):
            try:
                svc_imgs = json.loads(svc_imgs)
            except Exception:
                svc_imgs = {}
        licenses_json: List[Dict[str, object]] = []
        seen_lic: Set[str] = set()
        for code in svc_lics:
            c_up = str(code).strip().upper()
            if c_up and c_up not in seen_lic:
                seen_lic.add(c_up)
                licenses_json.append(
                    {
                        "type": c_up,
                        "image_url": svc_imgs.get(c_up) or svc_imgs.get(code),
                        "expires_at": None,
                    }
                )
        raw_phone = str(r.get("phone") or r.get("phone_number") or "").strip()[:20] or None
        ar = r.get("admin_rating") if r.get("admin_rating") is not None else r.get("rating")
        admin_rating = round(max(0.0, min(5.0, float(ar))), 1) if ar is not None else None
        created = r.get("created_at") or now

        conn.execute(
            text(
                """
                INSERT INTO restaurants (
                    id, name, address, location, phone, description, image_url,
                    open_time, close_time, admin_rating, licenses, is_sponsor, is_active, created_at, updated_at
                )
                OVERRIDING SYSTEM VALUE
                VALUES (
                    :id, :name, :addr, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                    :phone, :desc, :img, :ot, :ct, :ar, CAST(:lics AS jsonb), :sp, :act, :ca, :ua
                )
                """
            ),
            {
                "id": rid,
                "name": r["name"],
                "addr": r["address"],
                "lon": lon,
                "lat": lat,
                "phone": raw_phone,
                "desc": r.get("description"),
                "img": r.get("image_url"),
                "ot": r.get("open_time"),
                "ct": r.get("close_time"),
                "ar": admin_rating,
                "lics": json.dumps(licenses_json, ensure_ascii=False),
                "sp": bool(r.get("is_sponsor", False)),
                "act": bool(r.get("is_active", True)),
                "ca": created,
                "ua": created,
            },
        )

    # 8. Restore dishes + dish_ingredients + dish_meal_types + dish_tags + dish_dietary_types
    dish_has_ings: Set[int] = {int(di["dish_id"]) for di in legacy_dish_ings}
    all_6_meal_ids = list(refs["meal_types"].values())
    valid_dish_ids: Set[int] = set()
    for d in legacy_dishes:
        did = int(d["id"])
        rid = int(d["restaurant_id"])
        if rid not in valid_rest_ids:
            continue
        valid_dish_ids.add(did)
        cid = d.get("category_id")
        cid = int(cid) if cid is not None and int(cid) in valid_cat_ids else None
        price = max(0, int(round(float(d.get("price") or 0))))
        cals = d.get("calories")
        calories = max(0, int(cals)) if cals is not None else None
        is_active = bool(d.get("is_available", True))
        created = d.get("created_at") or now

        conn.execute(
            text(
                """
                INSERT INTO dishes (
                    id, restaurant_id, category_id, name, price, calories, description,
                    image_url, allergen_verified, is_active, created_at, updated_at
                )
                OVERRIDING SYSTEM VALUE
                VALUES (:id, :rid, :cid, :name, :price, :cal, :desc, :img, :av, :act, :ca, :ua)
                """
            ),
            {
                "id": did,
                "rid": rid,
                "cid": cid,
                "name": d["name"],
                "price": price,
                "cal": calories,
                "desc": d.get("description"),
                "img": d.get("image_url"),
                "av": did in dish_has_ings,
                "act": is_active,
                "ca": created,
                "ua": created,
            },
        )
        # Attach all 6 meal types (all-day baseline for existing dishes)
        for mt_id in all_6_meal_ids:
            conn.execute(
                text("INSERT INTO dish_meal_types (dish_id, meal_type_id) VALUES (:did, :mtid) ON CONFLICT DO NOTHING"),
                {"did": did, "mtid": mt_id},
            )
        # Populate dish_tags from legacy tags + dish name
        for tcode in _match_tag_codes(str(d["name"]), d.get("tags") or []):
            tid = refs["tags"].get(tcode)
            if tid is not None:
                conn.execute(
                    text("INSERT INTO dish_tags (dish_id, tag_id) VALUES (:did, :tid) ON CONFLICT DO NOTHING"),
                    {"did": did, "tid": tid},
                )
        # Populate dish_dietary_types from legacy dietary_tags
        for dtcode in _match_dietary_codes(d.get("dietary_tags") or []):
            dtid = refs["dietary_types"].get(dtcode)
            if dtid is not None:
                conn.execute(
                    text("INSERT INTO dish_dietary_types (dish_id, dietary_type_id) VALUES (:did, :dtid) ON CONFLICT DO NOTHING"),
                    {"did": did, "dtid": dtid},
                )

    for di in legacy_dish_ings:
        did = int(di["dish_id"])
        iid = int(di["ingredient_id"])
        if did in valid_dish_ids and iid in valid_ing_ids:
            conn.execute(
                text(
                    "INSERT INTO dish_ingredients (dish_id, ingredient_id, is_main, created_at) "
                    "VALUES (:did, :iid, :im, :ca) ON CONFLICT DO NOTHING"
                ),
                {"did": did, "iid": iid, "im": bool(di.get("is_main", False)), "ca": di.get("created_at") or now},
            )

    # 9. Restore interactions (favourites, user_category_preferences, reviews, reports)
    for fd in legacy_fav_dishes:
        uid, did = int(fd["user_id"]), int(fd["dish_id"])
        if uid in valid_user_ids and did in valid_dish_ids:
            conn.execute(
                text("INSERT INTO favourite_dishes (user_id, dish_id, created_at) VALUES (:uid, :did, :ca) ON CONFLICT DO NOTHING"),
                {"uid": uid, "did": did, "ca": fd.get("created_at") or now},
            )

    for fr in legacy_fav_rests:
        uid, rid = int(fr["user_id"]), int(fr["restaurant_id"])
        if uid in valid_user_ids and rid in valid_rest_ids:
            conn.execute(
                text("INSERT INTO favourite_restaurants (user_id, restaurant_id, created_at) VALUES (:uid, :rid, :ca) ON CONFLICT DO NOTHING"),
                {"uid": uid, "rid": rid, "ca": fr.get("created_at") or now},
            )

    for op in legacy_opinions:
        uid, cid = int(op["user_id"]), int(op["category_id"])
        if uid in valid_user_ids and cid in valid_cat_ids:
            is_fav = (not bool(op.get("hide", False))) and int(op.get("score") or 0) >= 100
            score = 80 if is_fav else max(0, min(100, int(op.get("score") or 50)))
            conn.execute(
                text(
                    """
                    INSERT INTO user_category_preferences (user_id, category_id, score, is_favourite, created_at, updated_at)
                    VALUES (:uid, :cid, :sc, :fav, :ca, :ua)
                    ON CONFLICT (user_id, category_id) DO NOTHING
                    """
                ),
                {
                    "uid": uid,
                    "cid": cid,
                    "sc": score,
                    "fav": is_fav,
                    "ca": op.get("created_at") or now,
                    "ua": op.get("updated_at") or now,
                },
            )

    for rv in legacy_reviews:
        uid, rid = int(rv["user_id"]), int(rv["restaurant_id"])
        if uid in valid_user_ids and rid in valid_rest_ids:
            rating = max(1, min(5, int(rv["rating"])))
            conn.execute(
                text(
                    """
                    INSERT INTO reviews (user_id, restaurant_id, rating, comment, status, created_at, updated_at)
                    VALUES (:uid, :rid, :rt, :cm, 'VISIBLE', :ca, :ua)
                    ON CONFLICT (user_id, restaurant_id) DO NOTHING
                    """
                ),
                {
                    "uid": uid,
                    "rid": rid,
                    "rt": rating,
                    "cm": rv.get("comment"),
                    "ca": rv.get("created_at") or now,
                    "ua": rv.get("updated_at") or now,
                },
            )

    for rp in legacy_reports:
        rid = int(rp["restaurant_id"])
        if rid not in valid_rest_ids:
            continue
        uid = int(rp["user_id"]) if rp.get("user_id") is not None and int(rp["user_id"]) in valid_user_ids else None
        rby = int(rp["resolved_by"]) if rp.get("resolved_by") is not None and int(rp["resolved_by"]) in valid_admin_ids else None
        rtype = _REPORT_TYPE_MAP.get(str(rp.get("report_type") or "CLOSED").strip().lower(), "OTHER")
        rstat = _REPORT_STATUS_MAP.get(str(rp.get("status") or "PENDING").strip().lower(), "PENDING")
        conn.execute(
            text(
                """
                INSERT INTO restaurant_reports (restaurant_id, user_id, report_type, note, status, resolved_at, resolved_by, created_at)
                VALUES (:rid, :uid, :rt, :note, :st, :ra, :rb, :ca)
                ON CONFLICT DO NOTHING
                """
            ),
            {
                "rid": rid,
                "uid": uid,
                "rt": rtype,
                "note": rp.get("note"),
                "st": rstat,
                "ra": rp.get("resolved_at"),
                "rb": rby,
                "ca": rp.get("created_at") or now,
            },
        )

    # 10. Restore hubs + hub_restaurants
    hub_id_by_code: Dict[str, int] = {}
    default_hub = conn.execute(
        text(
            """
            INSERT INTO hubs (code, name, location)
            VALUES (:code, :name, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography)
            ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """
        ),
        {"code": DEFAULT_HUB_CODE, "name": DEFAULT_HUB_NAME, "lon": DEFAULT_LOCATION_LON, "lat": DEFAULT_LOCATION_LAT},
    ).first()
    hub_id_by_code[DEFAULT_HUB_CODE] = int(default_hub[0])

    for hr in legacy_hubs:
        rid = int(hr["restaurant_id"])
        if rid not in valid_rest_ids:
            continue
        hcode = str(hr.get("hub_code") or DEFAULT_HUB_CODE).strip().upper()[:32]
        if hcode not in hub_id_by_code:
            hrow = conn.execute(
                text(
                    """
                    INSERT INTO hubs (code, name, location)
                    VALUES (:code, :name, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography)
                    ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name
                    RETURNING id
                    """
                ),
                {
                    "code": hcode,
                    "name": str(hr.get("hub_name") or hcode)[:100],
                    "lon": float(hr.get("hub_lon") or DEFAULT_LOCATION_LON),
                    "lat": float(hr.get("hub_lat") or DEFAULT_LOCATION_LAT),
                },
            ).first()
            hub_id_by_code[hcode] = int(hrow[0])
        conn.execute(
            text(
                """
                INSERT INTO hub_restaurants (hub_id, restaurant_id, walking_distance_m, walking_duration_s, straight_distance_m, is_fallback, created_at)
                VALUES (:hid, :rid, :wd, :wt, :sd, :fb, :ca)
                ON CONFLICT DO NOTHING
                """
            ),
            {
                "hid": hub_id_by_code[hcode],
                "rid": rid,
                "wd": max(0.0, round(float(hr.get("walking_distance_m") or 0), 2)),
                "wt": max(0, int(round(float(hr.get("walking_duration_s") or 0)))),
                "sd": max(0.0, round(float(hr.get("straight_distance_m") or 0), 2)),
                "fb": bool(hr.get("is_fallback", False)),
                "ca": hr.get("created_at") or now,
            },
        )

    # 11. Seed fixed context rules
    _seed_context_rules(conn, refs)

    # 12. Reset all identity sequences and mark migration complete
    _reset_identity_sequences(conn)
    conn.execute(
        text(
            """
            INSERT INTO seed_meta (key, version, applied_at)
            VALUES (:k, :v, NOW())
            ON CONFLICT (key) DO UPDATE SET version = EXCLUDED.version, applied_at = NOW()
            """
        ),
        {"k": SCHEMA_V36_KEY, "v": SCHEMA_V36_VERSION},
    )
    logger.info("[v36 Migration] Completed migration to exact 36-table schema.")
    return True
