"""Data-driven OCP restaurant theme classifier & dish description builder (SRP/OCP)."""
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class ThemeRule:
    """Single ordered keyword-to-theme classification rule."""

    theme_key: str
    keywords: Tuple[str, ...]

    def matches(self, lowered_name: str) -> bool:
        return any(k in lowered_name for k in self.keywords)


DEFAULT_THEME_RULES: Tuple[ThemeRule, ...] = (
    # 1. Specialties
    ThemeRule("cha_ca_la_vong", ("chả cá", "vua cá lăng", "phùng gia")),
    ThemeRule("co_bat_trang_truyen_thong", ("bát tràng", "cỗ cổ truyền", "làng cổ")),
    ThemeRule("tay_bac", ("thắng cố", "tây bắc")),
    ThemeRule("thit_cho", ("thịt chó", "tiểu hổ")),
    ThemeRule("chay", ("chay", "belotus", "hali")),
    ThemeRule("sushi_nhat", ("sushi", "nhật bản", "meshinoya", "koi", "minori", "shio", "ryu sushi")),
    ThemeRule("han_quoc_my_cay", ("korea", "hàn quốc", "kimbap", "mỳ cay", "mì cay", "chukkumi")),
    ThemeRule("dimsum_trung_hoa", ("dimsum", "taiwan", "taipei", "vằn thắn", "trung hoa", "mu wu", "hong kong")),
    ThemeRule("thai", ("thai", "thái", "koh yam", "pai kin khao", "khrua baan")),
    # 2. Fast food, drinks, desserts
    ThemeRule("fast_food_pizza", ("pizza", "burger", "jollibee", "wallace", "lotteria", "fivestar", "gà rán")),
    ThemeRule("che_trang_mieng", ("kem", "chè", "tào phớ", "ngọc thạch quán", "soymel")),
    ThemeRule("tra_sua", ("trà sữa", "milktea", "yi he tang", "mixue", "bingxue", "oolo", "oolong", "tocotoco")),
    ThemeRule("cafe", ("cafe", "cà phê", "coffee", "kafa", "highlands", "tane")),
    ThemeRule("tra_sua", ("trà", "tea", "chickgarden")),
    ThemeRule("banh_trang_an_vat", ("bánh tráng", "ăn vặt", "tên lửa", "út mart", "mẹ sữa")),
    # 3. Seafood & snails
    ThemeRule("oc_hai_san", ("ốc", "hải sản", "cảng")),
    # 4. Main proteins
    ThemeRule("de", ("dê", "sơn dương")),
    ThemeRule("vit_ngan", ("ngan", "vịt")),
    ThemeRule("ga_chick", ("mạnh hoạch", "chicken", "gà tươi", "gà")),
    ThemeRule("chao", ("cháo ếch", "lẩu ếch")),
    ThemeRule("oc_hai_san", ("cá kèo",)),
    ThemeRule("lau_nuong", ("bò tơ", "bò nhúng dấm")),
    # 5. Pho & noodles
    ThemeRule("pho", ("phở bò", "phở gà", "phở cồ", "phở")),
    ThemeRule("bun_cha", ("bún chả",)),
    ThemeRule("bun_dau", ("bún đậu",)),
    ThemeRule("bun_bo", ("bún bò",)),
    ThemeRule("bun_ca", ("bún cá",)),
    ThemeRule("bun_rieu", ("bún riêu", "bánh đa cua")),
    ThemeRule("bun_tron_pho_tron", ("trộn",)),
    # 6. Rice, sticky rice, porridge
    ThemeRule("com_tam", ("cơm tấm", "sườn bì chả", "sài gòn nhỏ")),
    ThemeRule("com_ga", ("cơm gà",)),
    ThemeRule("com_nieu", ("cơm niêu", "cơm thố", "kombo", "meat24")),
    ThemeRule("com_binh_dan", ("cơm bình dân", "cơm mẹ nấu", "cơm ngon", "quán cơm", "cơm")),
    ThemeRule("xoi", ("xôi",)),
    ThemeRule("chao", ("cháo",)),
    # 7. Bread & traditional cakes
    ThemeRule("banh_mi", ("bánh mì",)),
    ThemeRule("banh_cuon", ("bánh cuốn",)),
    ThemeRule("banh_xeo", ("bánh xèo", "bánh khọt")),
    ThemeRule("nem_nuong", ("nem nướng",)),
    # 8. Hotpot, BBQ, Beer
    ThemeRule("bia_nhau", ("bia", "vườn bia")),
    ThemeRule("lau_nuong", ("lẩu", "nướng", "bbq", "hotpot", "gogi", "manwah", "nhắng nướng")),
)


class ThemeClassifier:
    """Table-driven restaurant theme classifier (OCP: extend via rules, not if/elif edits)."""

    def __init__(
        self,
        rules: Sequence[ThemeRule] = DEFAULT_THEME_RULES,
        default_theme: str = "nha_hang_viet",
    ) -> None:
        self._rules = tuple(rules)
        self._default_theme = default_theme

    def classify(self, name: Optional[str]) -> str:
        if not name or not str(name).strip():
            return self._default_theme
        lowered = str(name).lower()
        for rule in self._rules:
            if rule.matches(lowered):
                return rule.theme_key
        return self._default_theme


def build_dish_description(name: str, restaurant_name: str, ing_names: Optional[List[str]]) -> str:
    """Build a normalized dish description matching dish name, restaurant name, and ingredients."""
    clean_ings = [str(i).strip() for i in (ing_names or []) if str(i).strip()]
    if clean_ings:
        ing_preview = ", ".join(clean_ings[:4])
        desc = f"{name} tại {restaurant_name}, chế biến từ {ing_preview} tươi ngon chuẩn vị."
    else:
        desc = f"{name} đặc sản chuẩn vị tại {restaurant_name}, chế biến tươi ngon mỗi ngày."
    return desc[:1000]
