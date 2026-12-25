import html
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import DIAGRAMS_DIR, ensure_repo_paths

ensure_repo_paths()

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from playwright.sync_api import sync_playwright


@dataclass
class Column:
    name: str
    dtype: str
    key: str = ""  # "", "PK", "FK", "UK"


@dataclass
class Table:
    name: str
    x: int
    y: int
    w: int
    cols: List[Column]

    @property
    def header_h(self) -> int:
        return 30

    @property
    def row_h(self) -> int:
        return 19

    @property
    def h(self) -> int:
        return self.header_h + len(self.cols) * self.row_h + 6

    def port(
        self,
        side: str,
        ratio: float = 0.5,
        col_name: Optional[str] = None,
        offset: float = 0.0,
    ) -> Tuple[float, float]:
        if col_name is not None:
            idx = next((i for i, c in enumerate(self.cols) if c.name == col_name), None)
            if idx is not None:
                cy = self.y + self.header_h + idx * self.row_h + self.row_h / 2 + 2 + offset
                if side == "L":
                    return (self.x, cy)
                if side == "R":
                    return (self.x + self.w, cy)
        if side == "L":
            return (self.x, self.y + self.h * ratio + offset)
        if side == "R":
            return (self.x + self.w, self.y + self.h * ratio + offset)
        if side == "T":
            return (self.x + self.w * ratio + offset, self.y)
        if side == "B":
            return (self.x + self.w * ratio + offset, self.y + self.h)
        raise ValueError(f"Invalid side: {side}")


@dataclass
class Relation:
    src: str
    dst: str
    src_card: str  # "1", "0..1", "0..N"
    dst_card: str  # "0..N", "1..N"
    src_side: str
    dst_side: str
    src_ratio: float = 0.5
    dst_ratio: float = 0.5
    src_col: Optional[str] = None
    dst_col: Optional[str] = None
    src_offset: float = 0.0
    dst_offset: float = 0.0
    waypoints: Optional[List[Tuple[float, float]]] = None


def build_tables() -> Dict[str, Table]:
    # 5 columns with wide corridors (160-180px) for clean 3NF FK routing
    C1, C2, C3, C4, C5 = 50, 500, 970, 1440, 1900
    W1, W2, W3, W4, W5 = 290, 290, 290, 290, 280

    tables = [
        # --- COLUMN 1: Admins, Users, Standalone ---
        Table(
            "ADMINS", C1, 50, W1,
            [
                Column("id", "int", "PK"),
                Column("email", "varchar", "UK"),
                Column("hashed_password", "varchar"),
                Column("full_name", "varchar"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "USERS", C1, 230, W1,
            [
                Column("id", "int", "PK"),
                Column("email", "varchar", "UK"),
                Column("hashed_password", "varchar"),
                Column("status", "varchar"),
                Column("full_name", "varchar"),
                Column("phone", "varchar"),
                Column("avatar_url", "varchar"),
                Column("height_cm", "float"),
                Column("weight_kg", "float"),
                Column("gender", "varchar"),
                Column("birth_year", "int"),
                Column("activity_level", "varchar"),
                Column("target_goal", "varchar"),
                Column("dietary_preferences", "text[]"),
                Column("spicy_tolerance", "varchar"),
                Column("allergies", "text[]"),
                Column("budget_range", "varchar"),
                Column("is_onboarded", "boolean"),
                Column("onboarded_at", "timestamptz"),
                Column("created_at", "timestamptz"),
                Column("updated_at", "timestamptz"),
            ],
        ),
        Table(
            "AUTH_SESSIONS", C1, 690, W1,
            [
                Column("id", "int", "PK"),
                Column("token_hash", "varchar", "UK"),
                Column("actor_type", "varchar"),
                Column("actor_id", "int"),
                Column("expires_at", "timestamptz"),
                Column("revoked_at", "timestamptz"),
                Column("created_at", "timestamptz"),
                Column("last_seen_at", "timestamptz"),
            ],
        ),
        Table(
            "SERVICE_LICENSE_TYPES", C1, 900, W1,
            [
                Column("id", "int", "PK"),
                Column("code", "varchar", "UK"),
                Column("label", "varchar", "UK"),
                Column("image_url", "varchar"),
                Column("sort_order", "smallint"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
                Column("updated_at", "timestamptz"),
            ],
        ),
        Table(
            "SEED_META", C1, 1110, W1,
            [
                Column("key", "varchar", "PK"),
                Column("version", "int"),
                Column("applied_at", "timestamptz"),
            ],
        ),
        Table(
            "ALGORITHM_CONFIGS", C1, 1225, W1,
            [
                Column("id", "int", "PK"),
                Column("config_key", "varchar", "UK"),
                Column("weights_personalized", "jsonb"),
                Column("weights_cold_start", "jsonb"),
                Column("weather_blend_category_pct", "float"),
                Column("budget_ceilings", "jsonb"),
                Column("bonuses", "jsonb"),
                Column("allergen_rules", "jsonb"),
                Column("tag_keyword_rules", "jsonb"),
                Column("updated_at", "timestamptz"),
            ],
        ),

        # --- COLUMN 2: Interaction & Bridge Tables ---
        Table(
            "RESTAURANT_REPORTS", C2, 50, W2,
            [
                Column("id", "int", "PK"),
                Column("restaurant_id", "int", "FK"),
                Column("user_id", "int", "FK"),
                Column("user_name", "varchar"),
                Column("device_id", "varchar"),
                Column("client_ip", "varchar"),
                Column("report_type", "varchar"),
                Column("note", "varchar"),
                Column("status", "varchar"),
                Column("created_at", "timestamptz"),
                Column("resolved_at", "timestamptz"),
                Column("resolved_by", "int", "FK"),
            ],
        ),
        Table(
            "OPINION", C2, 350, W2,
            [
                Column("id", "int", "PK"),
                Column("user_id", "int", "FK"),
                Column("category_id", "int", "FK"),
                Column("hide", "boolean"),
                Column("score", "int"),
                Column("created_at", "timestamptz"),
                Column("updated_at", "timestamptz"),
            ],
        ),
        Table(
            "FAVOURITE_DISHES", C2, 550, W2,
            [
                Column("id", "int", "PK"),
                Column("user_id", "int", "FK"),
                Column("dish_id", "int", "FK"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "REVIEWS", C2, 695, W2,
            [
                Column("id", "int", "PK"),
                Column("user_id", "int", "FK"),
                Column("restaurant_id", "int", "FK"),
                Column("rating", "int"),
                Column("comment", "text"),
                Column("created_at", "timestamptz"),
                Column("updated_at", "timestamptz"),
            ],
        ),
        Table(
            "FAVOURITE_RESTAURANTS", C2, 895, W2,
            [
                Column("id", "int", "PK"),
                Column("user_id", "int", "FK"),
                Column("restaurant_id", "int", "FK"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "USER_HISTORY", C2, 1040, W2,
            [
                Column("id", "int", "PK"),
                Column("user_id", "int", "FK"),
                Column("restaurant_id", "int", "FK"),
                Column("action_type", "varchar"),
                Column("weather_label", "varchar"),
                Column("created_at", "timestamptz"),
            ],
        ),

        # --- COLUMN 3: Restaurants, Hubs & Category-Weather Bridge ---
        Table(
            "CATEGORY_WEATHER_LABELS", C3, 50, W3,
            [
                Column("id", "int", "PK"),
                Column("category_id", "int", "FK"),
                Column("weather_label_id", "int", "FK"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "RESTAURANTS", C3, 455, W3,
            [
                Column("id", "int", "PK"),
                Column("name", "varchar"),
                Column("address", "varchar"),
                Column("latitude", "float"),
                Column("longitude", "float"),
                Column("phone", "varchar"),
                Column("description", "varchar"),
                Column("image_url", "varchar"),
                Column("open_time", "time"),
                Column("close_time", "time"),
                Column("service_licenses", "text[]"),
                Column("service_license_images", "jsonb"),
                Column("is_sponsor", "boolean"),
                Column("rating", "float"),
                Column("admin_rating", "float"),
                Column("seed_rating", "float"),
                Column("maps_url", "text"),
                Column("coords_source", "varchar"),
                Column("reviews_count", "int"),
                Column("seed_reviews_count", "int"),
                Column("closure_reports_count", "int"),
                Column("is_closure_highlighted", "boolean"),
                Column("is_open", "boolean"),
                Column("open_status", "varchar"),
                Column("open_status_raw", "text"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
                Column("location", "geography"),
            ],
        ),
        Table(
            "PRECOMPUTED_HUB_RESTAURANTS", C3, 1065, W3,
            [
                Column("id", "int", "PK"),
                Column("hub_code", "varchar"),
                Column("hub_name", "varchar"),
                Column("hub_lat", "float"),
                Column("hub_lon", "float"),
                Column("restaurant_id", "int", "FK"),
                Column("walking_distance_m", "float"),
                Column("walking_duration_s", "float"),
                Column("straight_distance_m", "float"),
                Column("rank_order", "int"),
                Column("is_fallback", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),

        # --- COLUMN 4: Categories, Dishes, Bridges & Meal Context ---
        Table(
            "CATEGORIES", C4, 50, W4,
            [
                Column("id", "int", "PK"),
                Column("name", "varchar", "UK"),
                Column("description", "varchar"),
                Column("display_order", "int"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "DISHES", C4, 240, W4,
            [
                Column("id", "int", "PK"),
                Column("restaurant_id", "int", "FK"),
                Column("category_id", "int", "FK"),
                Column("name", "varchar"),
                Column("price", "float"),
                Column("calories", "int"),
                Column("description", "varchar"),
                Column("image_url", "varchar"),
                Column("spicy_level", "int"),
                Column("tags", "text[]"),
                Column("dietary_tags", "text[]"),
                Column("allergens", "text[]"),
                Column("is_available", "boolean"),
                Column("best_seller", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "DISH_MEAL_TYPES", C4, 600, W4,
            [
                Column("id", "int", "PK"),
                Column("dish_id", "int", "FK"),
                Column("meal_type_id", "int", "FK"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "DISH_INGREDIENTS", C4, 750, W4,
            [
                Column("id", "int", "PK"),
                Column("dish_id", "int", "FK"),
                Column("ingredient_id", "int", "FK"),
                Column("is_main", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "MEAL_TYPES", C4, 925, W4,
            [
                Column("id", "int", "PK"),
                Column("code", "varchar", "UK"),
                Column("name", "varchar"),
                Column("description", "varchar"),
                Column("start_time", "time"),
                Column("end_time", "time"),
                Column("sort_order", "int"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "CONTEXT_RULES", C4, 1175, W4,
            [
                Column("id", "int", "PK"),
                Column("rule_code", "varchar", "UK"),
                Column("rule_name", "varchar"),
                Column("weather_condition", "varchar"),
                Column("min_temp", "float"),
                Column("max_temp", "float"),
                Column("meal_type_id", "int", "FK"),
                Column("suggested_tags", "text[]"),
                Column("suggested_categories", "varchar"),
                Column("user_intent", "varchar"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),

        # --- COLUMN 5: Weather Labels, Weather, Seasons, Ingredients & Groups ---
        Table(
            "WEATHER_LABELS", C5, 50, W5,
            [
                Column("id", "int", "PK"),
                Column("code", "varchar", "UK"),
                Column("name", "varchar"),
                Column("description", "text"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "WEATHER", C5, 235, W5,
            [
                Column("id", "int", "PK"),
                Column("season_id", "int", "FK"),
                Column("label", "int", "FK"),
                Column("code", "varchar", "UK"),
                Column("pattern_code", "varchar"),
                Column("hour", "int"),
                Column("name", "varchar"),
                Column("description", "varchar"),
                Column("temperature", "float"),
                Column("humidity", "float"),
                Column("precipitation", "float"),
                Column("weather_code", "int"),
                Column("condition", "varchar"),
                Column("icon", "varchar"),
                Column("sort_order", "int"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "SEASONS", C5, 640, W5,
            [
                Column("id", "int", "PK"),
                Column("code", "varchar", "UK"),
                Column("name", "varchar"),
                Column("description", "varchar"),
                Column("start_date", "varchar"),
                Column("end_date", "varchar"),
                Column("sort_order", "int"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "INGREDIENTS", C5, 895, W5,
            [
                Column("id", "int", "PK"),
                Column("group_id", "int", "FK"),
                Column("weather_season_id", "int", "FK"),
                Column("name", "varchar", "UK"),
                Column("description", "varchar"),
                Column("allergen_group", "varchar"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
        Table(
            "INGREDIENT_GROUPS", C5, 1130, W5,
            [
                Column("id", "int", "PK"),
                Column("name", "varchar", "UK"),
                Column("description", "varchar"),
                Column("display_order", "int"),
                Column("is_active", "boolean"),
                Column("created_at", "timestamptz"),
            ],
        ),
    ]
    return {t.name: t for t in tables}


def build_relations() -> List[Relation]:
    return [
        # --- C1 -> C2 (distinct lanes: 365, 466, 446, 426, 406, 386) ---
        Relation(
            "ADMINS", "RESTAURANT_REPORTS", "0..1", "0..N",
            "R", "L", src_col="id", dst_col="resolved_by",
            waypoints=[(365, 91), (365, 300)],
        ),
        Relation(
            "USERS", "RESTAURANT_REPORTS", "0..1", "0..N",
            "R", "L", src_col="id", dst_col="user_id", src_offset=-12,
            waypoints=[(466, 259.5), (466, 129)],
        ),
        Relation(
            "USERS", "OPINION", "1", "0..N",
            "R", "L", src_col="id", dst_col="user_id", src_offset=-5,
            waypoints=[(446, 266.5), (446, 410)],
        ),
        Relation(
            "USERS", "FAVOURITE_DISHES", "1", "0..N",
            "R", "L", src_col="id", dst_col="user_id", src_offset=2,
            waypoints=[(426, 273.5), (426, 610)],
        ),
        Relation(
            "USERS", "REVIEWS", "1", "0..N",
            "R", "L", src_col="id", dst_col="user_id", src_offset=9,
            waypoints=[(406, 280.5), (406, 755)],
        ),
        Relation(
            "USERS", "FAVOURITE_RESTAURANTS", "1", "0..N",
            "R", "L", src_col="id", dst_col="user_id", src_offset=16,
            waypoints=[(386, 287.5), (386, 955)],
        ),
        Relation(
            "USERS", "USER_HISTORY", "1", "0..N",
            "R", "L", src_col="id", dst_col="user_id", src_offset=35,
            waypoints=[(375, 306.5), (375, 1100)],
        ),

        # --- C2 <-> C3 (distinct lanes: 820, 850, 885, 910, 935) ---
        Relation(
            "CATEGORIES", "OPINION", "1", "0..N",
            "L", "R", src_col="id", dst_col="category_id", src_offset=-4,
            waypoints=[(1405, 87), (1405, 390), (820, 390), (820, 429)],
        ),
        Relation(
            "DISHES", "FAVOURITE_DISHES", "1", "0..N",
            "L", "R", src_col="id", dst_col="dish_id", src_offset=-4,
            waypoints=[(1370, 277), (1370, 345), (850, 345), (850, 629)],
        ),
        Relation(
            "RESTAURANTS", "RESTAURANT_REPORTS", "1", "0..N",
            "L", "R", src_col="id", dst_col="restaurant_id", src_offset=-8,
            waypoints=[(935, 488), (935, 110)],
        ),
        Relation(
            "RESTAURANTS", "REVIEWS", "1", "0..N",
            "L", "R", src_col="id", dst_col="restaurant_id", src_offset=2,
            waypoints=[(910, 498), (910, 774)],
        ),
        Relation(
            "RESTAURANTS", "FAVOURITE_RESTAURANTS", "1", "0..N",
            "L", "R", src_col="id", dst_col="restaurant_id", src_offset=12,
            waypoints=[(885, 508), (885, 974)],
        ),
        Relation(
            "RESTAURANTS", "USER_HISTORY", "1", "0..N",
            "L", "R", src_col="id", dst_col="restaurant_id", src_offset=22,
            waypoints=[(860, 518), (860, 1119)],
        ),

        # --- C3 vertical ---
        Relation(
            "RESTAURANTS", "PRECOMPUTED_HUB_RESTAURANTS", "1", "0..N",
            "B", "T", src_ratio=0.5, dst_ratio=0.5,
        ),

        # --- C3 <-> C4 ---
        Relation(
            "CATEGORIES", "CATEGORY_WEATHER_LABELS", "1", "0..N",
            "L", "R", src_col="id", dst_col="category_id", src_offset=6,
            waypoints=[(1335, 97), (1335, 110)],
        ),
        Relation(
            "RESTAURANTS", "DISHES", "1", "0..N",
            "R", "L", src_col="id", dst_col="restaurant_id",
            waypoints=[(1335, 496), (1335, 300)],
        ),

        # --- C4 vertical ---
        Relation(
            "CATEGORIES", "DISHES", "0..1", "0..N",
            "B", "T", src_ratio=0.5, dst_ratio=0.5,
        ),
        Relation(
            "DISHES", "DISH_MEAL_TYPES", "1", "0..N",
            "B", "T", src_ratio=0.5, dst_ratio=0.5,
        ),
        Relation(
            "MEAL_TYPES", "CONTEXT_RULES", "0..1", "0..N",
            "B", "T", src_ratio=0.5, dst_ratio=0.5,
        ),

        # --- C4 right-side bridges ---
        Relation(
            "DISHES", "DISH_INGREDIENTS", "1", "0..N",
            "R", "R", src_col="id", dst_col="dish_id",
            waypoints=[(1775, 281), (1775, 810)],
        ),
        Relation(
            "MEAL_TYPES", "DISH_MEAL_TYPES", "1", "0..N",
            "R", "R", src_col="id", dst_col="meal_type_id",
            waypoints=[(1810, 966), (1810, 679)],
        ),

        # --- C3 -> C5 (CATEGORY_WEATHER_LABELS -> WEATHER_LABELS via top corridor y=22) ---
        Relation(
            "WEATHER_LABELS", "CATEGORY_WEATHER_LABELS", "1", "0..N",
            "T", "T", src_ratio=0.5, dst_ratio=0.5,
            waypoints=[(2040, 22), (1115, 22)],
        ),

        # --- C4 <-> C5 ---
        Relation(
            "INGREDIENTS", "DISH_INGREDIENTS", "1", "0..N",
            "L", "R", src_col="id", dst_col="ingredient_id",
            waypoints=[(1855, 936), (1855, 829)],
        ),

        # --- C5 vertical & right-side ---
        Relation(
            "WEATHER_LABELS", "WEATHER", "0..1", "0..N",
            "B", "T", src_ratio=0.5, dst_ratio=0.5,
        ),
        Relation(
            "SEASONS", "WEATHER", "0..1", "0..N",
            "T", "B", src_ratio=0.5, dst_ratio=0.5,
        ),
        Relation(
            "SEASONS", "INGREDIENTS", "0..1", "0..N",
            "B", "T", src_ratio=0.5, dst_ratio=0.5,
        ),
        Relation(
            "INGREDIENT_GROUPS", "INGREDIENTS", "0..1", "0..N",
            "R", "R", src_col="id", dst_col="group_id",
            waypoints=[(2215, 1171), (2215, 955)],
        ),
    ]


def crow_foot_svg(x: float, y: float, side: str, card: str, color: str) -> str:
    dx, dy = {"L": (-1, 0), "R": (1, 0), "T": (0, -1), "B": (0, 1)}[side]
    px, py = -dy, dx

    parts = []
    x_end, y_end = x + dx * 14, y + dy * 14
    parts.append(f'<line x1="{x}" y1="{y}" x2="{x_end}" y2="{y_end}" stroke="{color}" stroke-width="1.3"/>')

    if card == "1":
        for d in (5, 9):
            cx, cy = x + dx * d, y + dy * d
            parts.append(
                f'<line x1="{cx - px*4.5}" y1="{cy - py*4.5}" x2="{cx + px*4.5}" y2="{cy + py*4.5}" '
                f'stroke="{color}" stroke-width="1.3"/>'
            )
    elif card == "0..1":
        cx, cy = x + dx * 5, y + dy * 5
        parts.append(
            f'<line x1="{cx - px*4.5}" y1="{cy - py*4.5}" x2="{cx + px*4.5}" y2="{cy + py*4.5}" '
            f'stroke="{color}" stroke-width="1.3"/>'
        )
        ox, oy = x + dx * 11, y + dy * 11
        parts.append(f'<circle cx="{ox}" cy="{oy}" r="3" fill="#FFFFFF" stroke="{color}" stroke-width="1.3"/>')
    elif card == "0..N":
        bx, by = x + dx * 9, y + dy * 9
        parts.append(f'<line x1="{bx}" y1="{by}" x2="{x + px*5.5}" y2="{y + py*5.5}" stroke="{color}" stroke-width="1.3"/>')
        parts.append(f'<line x1="{bx}" y1="{by}" x2="{x - px*5.5}" y2="{y - py*5.5}" stroke="{color}" stroke-width="1.3"/>')
        ox, oy = x + dx * 12, y + dy * 12
        parts.append(f'<circle cx="{ox}" cy="{oy}" r="3" fill="#FFFFFF" stroke="{color}" stroke-width="1.3"/>')
    return "\n".join(parts)


def compute_ortho_points(
    p1: Tuple[float, float],
    s1: str,
    p2: Tuple[float, float],
    s2: str,
    waypoints: Optional[List[Tuple[float, float]]],
) -> List[Tuple[float, float]]:
    d1 = {"L": (-14, 0), "R": (14, 0), "T": (0, -14), "B": (0, 14)}[s1]
    d2 = {"L": (-14, 0), "R": (14, 0), "T": (0, -14), "B": (0, 14)}[s2]
    start = (p1[0] + d1[0], p1[1] + d1[1])
    end = (p2[0] + d2[0], p2[1] + d2[1])

    pts = [start]
    if waypoints:
        pts.extend(waypoints)
    pts.append(end)

    ortho = [pts[0]]
    for nxt in pts[1:]:
        cur = ortho[-1]
        if abs(cur[0] - nxt[0]) > 0.5 and abs(cur[1] - nxt[1]) > 0.5:
            ortho.append((nxt[0], cur[1]))
        ortho.append(nxt)
    return ortho


def check_collinear_overlaps(all_polylines: List[Tuple[str, List[Tuple[float, float]]]]) -> None:
    v_segs = []
    h_segs = []
    for name, pts in all_polylines:
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            if abs(x1 - x2) < 1.0 and abs(y1 - y2) > 2.0:
                v_segs.append((round(x1, 1), min(y1, y2), max(y1, y2), name))
            elif abs(y1 - y2) < 1.0 and abs(x1 - x2) > 2.0:
                h_segs.append((round(y1, 1), min(x1, x2), max(x1, x2), name))

    for i in range(len(v_segs)):
        for j in range(i + 1, len(v_segs)):
            x1, a1, a2, n1 = v_segs[i]
            x2, b1, b2, n2 = v_segs[j]
            if abs(x1 - x2) < 6.0 and max(a1, b1) < min(a2, b2) - 2.0:
                raise AssertionError(f"Vertical overlap/too close at x={x1}/{x2}: {n1} vs {n2}")

    for i in range(len(h_segs)):
        for j in range(i + 1, len(h_segs)):
            y1, a1, a2, n1 = h_segs[i]
            y2, b1, b2, n2 = h_segs[j]
            if abs(y1 - y2) < 6.0 and max(a1, b1) < min(a2, b2) - 2.0:
                raise AssertionError(f"Horizontal overlap/too close at y={y1}/{y2}: {n1} vs {n2}")


def ortho_to_svg_path(ortho: List[Tuple[float, float]]) -> str:
    r = 5.0
    if len(ortho) < 2:
        return ""
    d_cmds = [f"M {ortho[0][0]:.1f} {ortho[0][1]:.1f}"]
    for i in range(1, len(ortho) - 1):
        p_prev, p_curr, p_next = ortho[i - 1], ortho[i], ortho[i + 1]
        v1 = (p_curr[0] - p_prev[0], p_curr[1] - p_prev[1])
        v2 = (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
        l1 = (v1[0] ** 2 + v1[1] ** 2) ** 0.5
        l2 = (v2[0] ** 2 + v2[1] ** 2) ** 0.5
        if l1 < 1 or l2 < 1:
            d_cmds.append(f"L {p_curr[0]:.1f} {p_curr[1]:.1f}")
            continue
        cr = min(r, l1 / 2, l2 / 2)
        q1 = (p_curr[0] - v1[0] / l1 * cr, p_curr[1] - v1[1] / l1 * cr)
        q2 = (p_curr[0] + v2[0] / l2 * cr, p_curr[1] + v2[1] / l2 * cr)
        d_cmds.append(f"L {q1[0]:.1f} {q1[1]:.1f}")
        d_cmds.append(f"Q {p_curr[0]:.1f} {p_curr[1]:.1f} {q2[0]:.1f} {q2[1]:.1f}")
    d_cmds.append(f"L {ortho[-1][0]:.1f} {ortho[-1][1]:.1f}")
    return " ".join(d_cmds)


def generate_svg() -> str:
    tables = build_tables()
    relations = build_relations()

    width = 2260
    height = 1480

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        """<defs>
  <style>
    .bg { fill: #FFFFFF; }
    .tbl-title { font-family: 'Segoe UI', Arial, sans-serif; font-size: 12.5px; font-weight: 700; fill: #0F172A; letter-spacing: 0.3px; }
    .col-name { font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 11px; fill: #1E293B; }
    .col-name-key { font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 11px; font-weight: 700; fill: #0F172A; }
    .col-type { font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 10px; fill: #64748B; }
    .key-tag { font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 9.5px; font-weight: 700; fill: #475569; }
    .legend-title { font-family: 'Segoe UI', Arial, sans-serif; font-size: 11.5px; font-weight: 700; fill: #0F172A; }
    .legend-txt { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5px; fill: #334155; }
  </style>
</defs>""",
        f'<rect x="0" y="0" width="{width}" height="{height}" class="bg"/>',
    ]

    all_polylines = []
    rel_svg = []
    for rel in relations:
        src_t = tables[rel.src]
        dst_t = tables[rel.dst]
        p1 = src_t.port(rel.src_side, rel.src_ratio, rel.src_col, rel.src_offset)
        p2 = dst_t.port(rel.dst_side, rel.dst_ratio, rel.dst_col, rel.dst_offset)
        color = "#334155"

        ortho = compute_ortho_points(p1, rel.src_side, p2, rel.dst_side, rel.waypoints)
        all_polylines.append((f"{rel.src}->{rel.dst}", ortho))
        path_d = ortho_to_svg_path(ortho)

        rel_svg.append(f'<path d="{path_d}" fill="none" stroke="{color}" stroke-width="1.25"/>')
        rel_svg.append(crow_foot_svg(p1[0], p1[1], rel.src_side, rel.src_card, color))
        rel_svg.append(crow_foot_svg(p2[0], p2[1], rel.dst_side, rel.dst_card, color))

    check_collinear_overlaps(all_polylines)

    svg_parts.append('<g id="relations">')
    svg_parts.extend(rel_svg)
    svg_parts.append("</g>")

    svg_parts.append('<g id="tables">')
    for t in tables.values():
        svg_parts.append(
            f'<rect x="{t.x}" y="{t.y}" width="{t.w}" height="{t.h}" rx="3" fill="#FFFFFF" stroke="#334155" stroke-width="1.2"/>'
        )
        svg_parts.append(
            f'<rect x="{t.x}" y="{t.y}" width="{t.w}" height="{t.header_h}" rx="3" fill="#F1F5F9" stroke="#334155" stroke-width="1.2"/>'
        )
        svg_parts.append(
            f'<line x1="{t.x}" y1="{t.y + t.header_h}" x2="{t.x + t.w}" y2="{t.y + t.header_h}" stroke="#334155" stroke-width="1.2"/>'
        )
        svg_parts.append(
            f'<text x="{t.x + 10}" y="{t.y + 20}" class="tbl-title">{html.escape(t.name)}</text>'
        )

        for idx, col in enumerate(t.cols):
            ry = t.y + t.header_h + idx * t.row_h + 2
            if col.key:
                svg_parts.append(
                    f'<text x="{t.x + 10}" y="{ry + 13.5}" class="key-tag">{col.key}</text>'
                )
            name_cls = "col-name-key" if col.key else "col-name"
            svg_parts.append(
                f'<text x="{t.x + 34}" y="{ry + 13.5}" class="{name_cls}">{html.escape(col.name)}</text>'
            )
            svg_parts.append(
                f'<text x="{t.x + t.w - 10}" y="{ry + 13.5}" text-anchor="end" class="col-type">{html.escape(col.dtype)}</text>'
            )
    svg_parts.append("</g>")

    lx, ly = 1900, 1295
    svg_parts.append(
        f'<g transform="translate({lx}, {ly})">'
        f'<rect x="0" y="0" width="280" height="145" rx="3" fill="#FFFFFF" stroke="#334155" stroke-width="1.1"/>'
        f'<rect x="0" y="0" width="280" height="28" rx="3" fill="#F1F5F9" stroke="#334155" stroke-width="1.1"/>'
        f'<text x="12" y="18.5" class="legend-title">CHÚ GIẢI ERD 3NF (26 BẢNG)</text>'
        f'<line x1="16" y1="50" x2="66" y2="50" stroke="#334155" stroke-width="1.3"/>'
        f'<text x="78" y="54" class="legend-txt">Khóa ngoại vật lý (100% FK)</text>'
        f'<text x="16" y="80" class="key-tag">PK</text><text x="48" y="80" class="legend-txt">Khóa chính (Primary Key)</text>'
        f'<text x="16" y="102" class="key-tag">FK</text><text x="48" y="102" class="legend-txt">Khóa ngoại (Foreign Key)</text>'
        f'<text x="16" y="124" class="key-tag">UK</text><text x="48" y="124" class="legend-txt">Giá trị duy nhất (Unique)</text>'
        f'</g>'
    )

    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def render_erd():
    """Kết xuất sơ đồ ERD thành file SVG và PNG tại `docs/diagrams/`."""
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    svg_path = str(DIAGRAMS_DIR / "erd-diagram.svg")
    png_path = str(DIAGRAMS_DIR / "erd-diagram.png")

    svg_content = generate_svg()
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg_content)
    print(f"  ✓ Đã lưu SVG: {svg_path} ({os.path.getsize(svg_path)} bytes)")

    html_doc = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /><style>body {{ margin: 0; padding: 0; background: #FFFFFF; display: inline-block; }}</style></head>
<body>{svg_content}</body>
</html>"""

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 2260, "height": 1480}, device_scale_factor=2)
        page.set_content(html_doc)
        page.wait_for_timeout(300)
        svg_el = page.locator("svg")
        png_bytes = svg_el.screenshot()
        with open(png_path, "wb") as f:
            f.write(png_bytes)
        browser.close()
    print(f"  ✓ Đã lưu PNG: {png_path} ({os.path.getsize(png_path)} bytes)")


if __name__ == "__main__":
    render_erd()
