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
class ClassBox:
    name: str
    stereotype: str  # "entity", "service", "DTO"
    x: int
    y: int
    w: int
    attrs: List[str]
    methods: List[str]

    @property
    def header_h(self) -> int:
        return 38

    @property
    def row_h(self) -> int:
        return 15

    @property
    def attrs_h(self) -> int:
        return max(1, len(self.attrs)) * self.row_h + 6

    @property
    def methods_h(self) -> int:
        return (len(self.methods) * self.row_h + 6) if self.methods else 0

    @property
    def h(self) -> int:
        return self.header_h + self.attrs_h + self.methods_h

    def port(self, side: str, ratio: float = 0.5, offset: float = 0.0) -> Tuple[float, float]:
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
class UmlRelation:
    src: str
    dst: str
    kind: str  # "comp" (*--), "aggr" (o--), "dep" (..>)
    src_side: str
    dst_side: str
    src_ratio: float = 0.5
    dst_ratio: float = 0.5
    src_offset: float = 0.0
    dst_offset: float = 0.0
    waypoints: Optional[List[Tuple[float, float]]] = None
    src_mult: str = ""
    dst_mult: str = ""


def _to_uml_attr(item: str) -> str:
    """Convert '+type name' -> '+name: type' per UML 2.5."""
    if ":" in item or "(" in item:
        return item
    vis = item[0] if item[0] in "+-#~" else "+"
    body = item[1:].strip() if item[0] in "+-#~" else item.strip()
    parts = body.split(None, 1)
    if len(parts) == 2:
        return f"{vis}{parts[1]}: {parts[0]}"
    return item


def build_classes() -> Dict[str, ClassBox]:
    C1, C2, C3, C4, C5, C6, C7 = 40, 380, 720, 1060, 1400, 1760, 2180
    W1, W2, W3, W4, W5, W6, W7 = 240, 240, 240, 240, 240, 330, 230

    classes = [
        # --- COL 1: Auth, Config & System ---
        ClassBox(
            "Admin", "entity", C1, 40, W1,
            ["+int id", "+str email", "+str hashed_password", "+str full_name", "+bool is_active", "+datetime created_at"],
            [],
        ),
        ClassBox(
            "User", "entity", C1, 200, W1,
            [
                "+int id", "+str email", "+str status", "+str full_name", "+str phone",
                "+float height_cm", "+float weight_kg", "+str gender", "+int birth_year",
                "+str activity_level", "+str target_goal", "+List<str> dietary_preferences",
                "+str spicy_tolerance", "+List<str> allergies", "+str budget_range",
                "+bool is_onboarded", "+datetime created_at",
            ],
            [],
        ),
        ClassBox(
            "Notification", "entity", C1, 515, W1,
            ["+int id", "+str title", "+str message", "+bool is_active", "+datetime created_at"],
            [],
        ),
        ClassBox(
            "SeedMeta", "entity", C1, 660, W1,
            ["+str key", "+int version", "+datetime applied_at"],
            [],
        ),
        ClassBox(
            "AlgorithmConfig", "entity", C1, 775, W1,
            [
                "+int id", "+str config_key", "+dict weights_personalized",
                "+dict weights_cold_start", "+float weather_blend_category_pct",
                "+dict budget_ceilings", "+dict bonuses",
                "+List<dict> allergen_rules", "+dict tag_keyword_rules",
            ],
            [],
        ),

        # --- COL 2: User Interactions ---
        ClassBox(
            "RestaurantReport", "entity", C2, 40, W2,
            [
                "+int id", "+int restaurant_id", "+int user_id", "+int resolved_by",
                "+str report_type", "+str status", "+str note", "+datetime created_at",
            ],
            [],
        ),
        ClassBox(
            "Opinion", "entity", C2, 240, W2,
            ["+int id", "+int user_id", "+int category_id", "+bool hide", "+int score", "+datetime updated_at"],
            [],
        ),
        ClassBox(
            "FavouriteDish", "entity", C2, 405, W2,
            ["+int id", "+int user_id", "+int dish_id", "+datetime created_at"],
            [],
        ),
        ClassBox(
            "Review", "entity", C2, 540, W2,
            ["+int id", "+int user_id", "+int restaurant_id", "+int rating", "+str comment", "+datetime updated_at"],
            [],
        ),
        ClassBox(
            "FavouriteRestaurant", "entity", C2, 705, W2,
            ["+int id", "+int user_id", "+int restaurant_id", "+datetime created_at"],
            [],
        ),
        ClassBox(
            "UserHistory", "entity", C2, 840, W2,
            ["+int id", "+int user_id", "+int restaurant_id", "+str action_type", "+datetime created_at"],
            [],
        ),

        # --- COL 3: Restaurants, Hubs & Category-Weather ---
        ClassBox(
            "CategoryWeatherLabel", "entity", C3, 40, W3,
            ["+int id", "+int category_id", "+int weather_label_id", "+datetime created_at"],
            [],
        ),
        ClassBox(
            "Restaurant", "entity", C3, 300, W3,
            [
                "+int id", "+str name", "+str address", "+float latitude", "+float longitude",
                "+Geography location", "+str phone", "+time open_time", "+time close_time",
                "+List<str> service_licenses", "+bool is_sponsor", "+float rating",
                "+float admin_rating", "+int reviews_count", "+bool is_open", "+bool is_active",
            ],
            [],
        ),
        ClassBox(
            "PrecomputedHubRestaurant", "entity", C3, 660, W3,
            [
                "+int id", "+str hub_code", "+str hub_name", "+int restaurant_id",
                "+float walking_distance_m", "+float walking_duration_s",
                "+int rank_order", "+bool is_fallback",
            ],
            [],
        ),

        # --- COL 4: Menu, Meals & Context ---
        ClassBox(
            "Category", "entity", C4, 40, W4,
            ["+int id", "+str name", "+str description", "+int display_order", "+bool is_active"],
            [],
        ),
        ClassBox(
            "Dish", "entity", C4, 190, W4,
            [
                "+int id", "+int restaurant_id", "+int category_id", "+str name",
                "+float price", "+int calories", "+int spicy_level",
                "+List<str> tags", "+List<str> dietary_tags", "+List<str> allergens",
                "+bool is_available", "+bool best_seller",
            ],
            [],
        ),
        ClassBox(
            "DishMealType", "entity", C4, 450, W4,
            ["+int id", "+int dish_id", "+int meal_type_id", "+datetime created_at"],
            [],
        ),
        ClassBox(
            "DishIngredient", "entity", C4, 585, W4,
            ["+int id", "+int dish_id", "+int ingredient_id", "+bool is_main"],
            [],
        ),
        ClassBox(
            "MealType", "entity", C4, 720, W4,
            ["+int id", "+str code", "+str name", "+time start_time", "+time end_time", "+int sort_order"],
            [],
        ),
        ClassBox(
            "ContextRule", "entity", C4, 885, W4,
            [
                "+int id", "+str rule_code", "+str weather_condition",
                "+float min_temp", "+float max_temp", "+int meal_type_id",
                "+List<str> suggested_tags", "+bool is_active",
            ],
            [],
        ),

        # --- COL 5: Weather, Seasons & Ingredients ---
        ClassBox(
            "WeatherLabel", "entity", C5, 40, W5,
            ["+int id", "+str code", "+str name", "+str description", "+bool is_active"],
            [],
        ),
        ClassBox(
            "Weather", "entity", C5, 190, W5,
            [
                "+int id", "+int season_id", "+int label", "+str code", "+str pattern_code",
                "+int hour", "+float temperature", "+float humidity",
                "+float precipitation", "+int weather_code", "+str condition",
            ],
            [],
        ),
        ClassBox(
            "Season", "entity", C5, 445, W5,
            ["+int id", "+str code", "+str name", "+str start_date", "+str end_date", "+int sort_order"],
            [],
        ),
        ClassBox(
            "Ingredient", "entity", C5, 610, W5,
            ["+int id", "+int group_id", "+int weather_season_id", "+str name", "+str allergen_group"],
            [],
        ),
        ClassBox(
            "IngredientGroup", "entity", C5, 760, W5,
            ["+int id", "+str name", "+str description", "+int display_order", "+bool is_active"],
            [],
        ),

        # --- COL 6: Service Layer ---
        ClassBox(
            "UserService", "service", C6, 40, W6,
            [],
            ["+create_user(db, user_in): User", "+authenticate_user(db, email, pw): User", "+get_user_by_email(db, email): User"],
        ),
        ClassBox(
            "AdminService", "service", C6, 155, W6,
            [],
            ["+authenticate_admin(db, email, pw): Admin", "+get_system_stats(db): dict"],
        ),
        ClassBox(
            "RestaurantService", "service", C6, 255, W6,
            [],
            ["+create_restaurant(db, data): Restaurant", "+get_nearby_restaurants(db, lat, lon, r): List", "+update_restaurant(db, id, data): Restaurant"],
        ),
        ClassBox(
            "DishService", "service", C6, 370, W6,
            [],
            ["+create_dish(db, rid, data): Dish", "+get_dishes_by_restaurant(db, rid): List", "+add_to_favourites(db, uid, did): FavouriteDish"],
        ),
        ClassBox(
            "CategoryService", "service", C6, 485, W6,
            [],
            ["+create_category(db, data): Category", "+get_categories(db): List", "+update_category(db, id, data): Category"],
        ),
        ClassBox(
            "RecommendationService", "service", C6, 600, W6,
            [],
            ["+get_contextual_recommendations(db, lat, lon)", "+get_curated_hub(db, lat, lon): CuratedHub"],
        ),
        ClassBox(
            "WeatherService", "service", C6, 700, W6,
            [],
            ["+fetch_current_weather(db, lat, lon)", "+get_all_weathers(db): List"],
        ),
        ClassBox(
            "HubPrecomputeService", "service", C6, 800, W6,
            [],
            ["+sync_hub_presets(db, force): dict", "+get_preset_restaurants(db, hub): List"],
        ),
        ClassBox(
            "MapService", "service", C6, 900, W6,
            [],
            ["+search(query, limit): MapSearchResponse", "+reverse(lat, lon): MapReverseResponse", "+get_walking_route_to_restaurant(...): Route"],
        ),

        # --- COL 7: Schemas / DTOs ---
        ClassBox(
            "RoleLoginResponse", "DTO", C7, 65, W7,
            ["+str message", "+str role", "+str session_id", "+dict data"],
            [],
        ),
        ClassBox(
            "RestaurantCreate", "DTO", C7, 215, W7,
            ["+str name", "+str address", "+float latitude", "+float longitude", "+bool is_sponsor"],
            [],
        ),
        ClassBox(
            "RestaurantResponse", "DTO", C7, 335, W7,
            ["+int id", "+str name", "+float rating", "+bool is_open", "+datetime created_at"],
            [],
        ),
        ClassBox(
            "DishCreate", "DTO", C7, 465, W7,
            ["+str name", "+float price", "+int category_id", "+int spicy_level", "+bool best_seller"],
            [],
        ),
        ClassBox(
            "DishResponse", "DTO", C7, 595, W7,
            ["+int id", "+int restaurant_id", "+str name", "+float price", "+bool is_available"],
            [],
        ),
        ClassBox(
            "CategoryCreate", "DTO", C7, 725, W7,
            ["+str name", "+str description", "+int display_order", "+bool is_active"],
            [],
        ),
        ClassBox(
            "CategoryResponse", "DTO", C7, 845, W7,
            ["+int id", "+str name", "+int display_order", "+int dish_count"],
            [],
        ),
    ]
    return {c.name: c for c in classes}


def build_relations() -> List[UmlRelation]:
    return [
        # --- COL 1 -> COL 2 ---
        UmlRelation("Admin", "RestaurantReport", "aggr", "R", "L", 0.5, 0.25, waypoints=[(300, 108), (300, 91)], src_mult="0..1", dst_mult="0..*"),
        UmlRelation("User", "RestaurantReport", "aggr", "R", "L", 0.2, 0.5, waypoints=[(365, 257), (365, 142)], src_mult="0..1", dst_mult="0..*"),
        UmlRelation("User", "Opinion", "comp", "R", "L", 0.35, 0.5, waypoints=[(355, 300), (355, 307)], src_mult="1", dst_mult="0..*"),
        UmlRelation("User", "FavouriteDish", "comp", "R", "L", 0.5, 0.5, waypoints=[(345, 343), (345, 458)], src_mult="1", dst_mult="0..*"),
        UmlRelation("User", "Review", "comp", "R", "L", 0.65, 0.5, waypoints=[(335, 386), (335, 607)], src_mult="1", dst_mult="0..*"),
        UmlRelation("User", "FavouriteRestaurant", "comp", "R", "L", 0.8, 0.5, waypoints=[(325, 428), (325, 758)], src_mult="1", dst_mult="0..*"),
        UmlRelation("User", "UserHistory", "comp", "R", "L", 0.92, 0.5, waypoints=[(315, 463), (315, 901)], src_mult="1", dst_mult="0..*"),

        # --- COL 2 <-> COL 3 ---
        UmlRelation("Category", "Opinion", "comp", "L", "R", 0.25, 0.5, waypoints=[(1025, 77), (1025, 265), (645, 265), (645, 307)], src_mult="1", dst_mult="0..*"),
        UmlRelation("Dish", "FavouriteDish", "comp", "L", "R", 0.25, 0.5, waypoints=[(1005, 246), (1005, 280), (660, 280), (660, 458)], src_mult="1", dst_mult="0..*"),
        UmlRelation("Restaurant", "RestaurantReport", "comp", "L", "R", 0.2, 0.5, waypoints=[(705, 357), (705, 142)], src_mult="1", dst_mult="0..*"),
        UmlRelation("Restaurant", "Review", "comp", "L", "R", 0.45, 0.5, waypoints=[(690, 428), (690, 607)], src_mult="1", dst_mult="0..*"),
        UmlRelation("Restaurant", "FavouriteRestaurant", "comp", "L", "R", 0.65, 0.5, waypoints=[(675, 485), (675, 758)], src_mult="1", dst_mult="0..*"),
        UmlRelation("Restaurant", "UserHistory", "comp", "L", "R", 0.85, 0.5, waypoints=[(645, 542), (645, 901)], src_mult="1", dst_mult="0..*"),

        # --- COL 3 vertical ---
        UmlRelation("Restaurant", "PrecomputedHubRestaurant", "comp", "B", "T", 0.5, 0.5, src_mult="1", dst_mult="0..*"),

        # --- COL 3 <-> COL 4 ---
        UmlRelation("Category", "CategoryWeatherLabel", "comp", "L", "R", 0.6, 0.5, waypoints=[(985, 128), (985, 93)], src_mult="1", dst_mult="0..*"),
        UmlRelation("Restaurant", "Dish", "comp", "R", "L", 0.35, 0.5, waypoints=[(985, 400), (985, 303)], src_mult="1", dst_mult="0..*"),

        # --- COL 4 vertical ---
        UmlRelation("Category", "Dish", "aggr", "B", "T", 0.5, 0.5, src_mult="0..1", dst_mult="0..*"),
        UmlRelation("Dish", "DishMealType", "comp", "B", "T", 0.5, 0.5, src_mult="1", dst_mult="0..*"),
        UmlRelation("MealType", "ContextRule", "aggr", "B", "T", 0.5, 0.5, src_mult="0..1", dst_mult="0..*"),

        # --- COL 4 right-side bridges ---
        UmlRelation("Dish", "DishIngredient", "comp", "R", "R", 0.75, 0.5, waypoints=[(1330, 359), (1330, 638)], src_mult="1", dst_mult="0..*"),
        UmlRelation("MealType", "DishMealType", "comp", "R", "R", 0.5, 0.5, waypoints=[(1350, 788), (1350, 503)], src_mult="1", dst_mult="0..*"),

        # --- COL 5 -> COL 3 top corridor (y=18) ---
        UmlRelation("WeatherLabel", "CategoryWeatherLabel", "comp", "T", "T", 0.5, 0.5, waypoints=[(1520, 18), (840, 18)], src_mult="1", dst_mult="0..*"),

        # --- COL 4 <-> COL 5 ---
        UmlRelation("Ingredient", "DishIngredient", "comp", "L", "R", 0.5, 0.3, waypoints=[(1375, 670), (1375, 620)], src_mult="1", dst_mult="0..*"),

        # --- COL 5 vertical & right ---
        UmlRelation("WeatherLabel", "Weather", "aggr", "B", "T", 0.5, 0.5, src_mult="0..1", dst_mult="0..*"),
        UmlRelation("Season", "Weather", "aggr", "T", "B", 0.5, 0.5, src_mult="0..1", dst_mult="0..*"),
        UmlRelation("Season", "Ingredient", "aggr", "B", "T", 0.5, 0.5, src_mult="0..1", dst_mult="0..*"),
        UmlRelation("IngredientGroup", "Ingredient", "aggr", "R", "R", 0.5, 0.5, waypoints=[(1675, 820), (1675, 670)], src_mult="0..1", dst_mult="0..*"),

        # --- COL 6 -> COL 7 (Services -> DTOs) ---
        UmlRelation("UserService", "RoleLoginResponse", "dep", "R", "L", 0.5, 0.35, waypoints=[(2130, 88), (2130, 102)]),
        UmlRelation("AdminService", "RoleLoginResponse", "dep", "R", "L", 0.5, 0.7, waypoints=[(2145, 195), (2145, 140)]),
        UmlRelation("RestaurantService", "RestaurantCreate", "dep", "R", "L", 0.35, 0.5, waypoints=[(2130, 290), (2130, 275)]),
        UmlRelation("RestaurantService", "RestaurantResponse", "dep", "R", "L", 0.7, 0.5, waypoints=[(2145, 325), (2145, 395)]),
        UmlRelation("DishService", "DishCreate", "dep", "R", "L", 0.35, 0.5, waypoints=[(2130, 405), (2130, 525)]),
        UmlRelation("DishService", "DishResponse", "dep", "R", "L", 0.7, 0.5, waypoints=[(2145, 440), (2145, 655)]),
        UmlRelation("CategoryService", "CategoryCreate", "dep", "R", "L", 0.35, 0.5, waypoints=[(2130, 520), (2130, 777)]),
        UmlRelation("CategoryService", "CategoryResponse", "dep", "R", "L", 0.7, 0.5, waypoints=[(2145, 555), (2145, 897)]),
    ]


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


def ortho_to_svg_path(ortho: List[Tuple[float, float]]) -> str:
    r = 4.0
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


def uml_marker_svg(
    x: float,
    y: float,
    side: str,
    kind: str,
    end: str,
    color: str,
    mult: str = "",
) -> str:
    dx, dy = {"L": (-1, 0), "R": (1, 0), "T": (0, -1), "B": (0, 1)}[side]
    px, py = -dy, dx
    parts = [f'<line x1="{x}" y1="{y}" x2="{x + dx * 14}" y2="{y + dy * 14}" stroke="{color}" stroke-width="1.2"/>']
    if end == "src" and kind in ("comp", "aggr"):
        fill = color if kind == "comp" else "#FFFFFF"
        pts = [
            f"{x:.1f},{y:.1f}",
            f"{x + dx * 6 + px * 4:.1f},{y + dy * 6 + py * 4:.1f}",
            f"{x + dx * 12:.1f},{y + dy * 12:.1f}",
            f"{x + dx * 6 - px * 4:.1f},{y + dy * 6 - py * 4:.1f}",
        ]
        parts.append(f'<polygon points="{" ".join(pts)}" fill="{fill}" stroke="{color}" stroke-width="1.2"/>')
    elif end == "dst":
        ax, ay = x + dx * 7, y + dy * 7
        parts.append(f'<line x1="{x}" y1="{y}" x2="{ax + px * 4}" y2="{ay + py * 4}" stroke="{color}" stroke-width="1.2"/>')
        parts.append(f'<line x1="{x}" y1="{y}" x2="{ax - px * 4}" y2="{ay - py * 4}" stroke="{color}" stroke-width="1.2"/>')

    if mult:
        if side in ("L", "R"):
            mx = x + dx * 9
            my = y - 6
            anchor = "end" if side == "L" else "start"
        else:
            mx = x + 6
            my = y + dy * 10 + (3 if side == "B" else 0)
            anchor = "start"
        parts.append(
            f'<text x="{mx:.1f}" y="{my:.1f}" text-anchor="{anchor}" class="mult-txt">{html.escape(mult)}</text>'
        )
    return "\n".join(parts)


def generate_svg() -> str:
    classes = build_classes()
    relations = build_relations()
    width, height = 2440, 1080

    palette = {
        "entity": ("#F8FAFC", "#334155", "#E2E8F0"),
        "service": ("#EFF6FF", "#1D4ED8", "#DBEAFE"),
        "DTO": ("#F0FDF4", "#15803D", "#DCFCE7"),
    }

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        """<defs>
  <style>
    .bg { fill: #FFFFFF; }
    .zone-lbl { font-family: 'Segoe UI', Arial, sans-serif; font-size: 13px; font-weight: 700; fill: #475569; letter-spacing: 0.6px; }
    .stereo { font-family: 'Segoe UI', Arial, sans-serif; font-size: 9.5px; font-style: italic; fill: #475569; }
    .cls-title { font-family: 'Segoe UI', Arial, sans-serif; font-size: 12px; font-weight: 700; fill: #0F172A; }
    .cls-item { font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 9.8px; fill: #1E293B; }
    .mult-txt { font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 8.8px; font-weight: 700; fill: #475569; }
    .legend-title { font-family: 'Segoe UI', Arial, sans-serif; font-size: 11px; font-weight: 700; fill: #0F172A; }
    .legend-txt { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10px; fill: #334155; }
  </style>
</defs>""",
        f'<rect x="0" y="0" width="{width}" height="{height}" class="bg"/>',
        '<rect x="20" y="10" width="1690" height="1055" rx="8" fill="#FAFAFA" stroke="#E2E8F0" stroke-dasharray="6 4"/>',
        '<text x="36" y="30" class="zone-lbl">DOMAIN MODELS (25 BẢNG CSDL - 3NF)</text>',
        '<rect x="1730" y="10" width="690" height="1055" rx="8" fill="#F8FAFF" stroke="#DBEAFE" stroke-dasharray="6 4"/>',
        '<text x="1750" y="30" class="zone-lbl">SERVICE LAYER &amp; SCHEMAS (DTOs)</text>',
    ]

    rel_svg = []
    for rel in relations:
        src_c = classes[rel.src]
        dst_c = classes[rel.dst]
        p1 = src_c.port(rel.src_side, rel.src_ratio, rel.src_offset)
        p2 = dst_c.port(rel.dst_side, rel.dst_ratio, rel.dst_offset)
        color = "#1D4ED8" if rel.kind == "dep" else "#334155"
        dash = ' stroke-dasharray="5 3"' if rel.kind == "dep" else ""
        ortho = compute_ortho_points(p1, rel.src_side, p2, rel.dst_side, rel.waypoints)
        path_d = ortho_to_svg_path(ortho)
        rel_svg.append(f'<path d="{path_d}" fill="none" stroke="{color}" stroke-width="1.2"{dash}/>')
        rel_svg.append(uml_marker_svg(p1[0], p1[1], rel.src_side, rel.kind, "src", color, rel.src_mult))
        rel_svg.append(uml_marker_svg(p2[0], p2[1], rel.dst_side, rel.kind, "dst", color, rel.dst_mult))

    svg_parts.append('<g id="relations">')
    svg_parts.extend(rel_svg)
    svg_parts.append("</g>")

    svg_parts.append('<g id="classes">')
    for c in classes.values():
        _, border, hdr_fill = palette[c.stereotype]
        svg_parts.append(f'<rect x="{c.x}" y="{c.y}" width="{c.w}" height="{c.h}" rx="3" fill="#FFFFFF" stroke="{border}" stroke-width="1.2"/>')
        svg_parts.append(f'<rect x="{c.x}" y="{c.y}" width="{c.w}" height="{c.header_h}" rx="3" fill="{hdr_fill}" stroke="{border}" stroke-width="1.2"/>')
        svg_parts.append(f'<text x="{c.x + c.w/2}" y="{c.y + 13}" text-anchor="middle" class="stereo">&lt;&lt;{c.stereotype}&gt;&gt;</text>')
        svg_parts.append(f'<text x="{c.x + c.w/2}" y="{c.y + 29}" text-anchor="middle" class="cls-title">{html.escape(c.name)}</text>')

        for i, attr in enumerate(c.attrs):
            ay = c.y + c.header_h + i * c.row_h + 14
            svg_parts.append(f'<text x="{c.x + 8}" y="{ay}" class="cls-item">{html.escape(_to_uml_attr(attr))}</text>')

        if c.methods:
            sep_y = c.y + c.header_h + c.attrs_h
            svg_parts.append(f'<line x1="{c.x}" y1="{sep_y}" x2="{c.x + c.w}" y2="{sep_y}" stroke="{border}" stroke-width="0.9"/>')
            for i, m in enumerate(c.methods):
                my = sep_y + i * c.row_h + 14
                svg_parts.append(f'<text x="{c.x + 8}" y="{my}" class="cls-item">{html.escape(m)}</text>')
    svg_parts.append("</g>")

    # Legend bottom-right
    svg_parts.append(
        '<g transform="translate(2180, 965)">'
        '<rect x="0" y="0" width="230" height="88" rx="3" fill="#FFFFFF" stroke="#334155" stroke-width="1.1"/>'
        '<rect x="0" y="0" width="230" height="24" rx="3" fill="#F1F5F9" stroke="#334155" stroke-width="1.1"/>'
        '<text x="10" y="16" class="legend-title">CHÚ GIẢI UML CLASS (41 LỚP)</text>'
        '<text x="10" y="42" class="legend-txt">◆──  Composition (1 - 0..*)</text>'
        '<text x="10" y="59" class="legend-txt">◇──  Aggregation (0..1 - 0..*)</text>'
        '<text x="10" y="76" class="legend-txt">- - &gt; Dependency (Service ..&gt; DTO)</text>'
        '</g>'
    )
    svg_parts.append("</svg>")
    return "\n".join(svg_parts)


def render_class_diagram():
    """Kết xuất sơ đồ Class Diagram thành file SVG và PNG tại `docs/diagrams/`."""
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    svg_path = str(DIAGRAMS_DIR / "class-diagram.svg")
    png_path = str(DIAGRAMS_DIR / "class-diagram.png")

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
        page = browser.new_page(viewport={"width": 2440, "height": 1080}, device_scale_factor=2)
        page.set_content(html_doc)
        page.wait_for_timeout(300)
        png_bytes = page.locator("svg").screenshot()
        with open(png_path, "wb") as f:
            f.write(png_bytes)
        browser.close()
    print(f"  ✓ Đã lưu PNG: {png_path} ({os.path.getsize(png_path)} bytes)")


if __name__ == "__main__":
    render_class_diagram()
