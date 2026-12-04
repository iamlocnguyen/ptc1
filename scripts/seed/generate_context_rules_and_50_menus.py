# -*- coding: utf-8 -*-
"""
Script tạo:
1. File Excel: docs/Thuc_Don_50_Quan_Va_Ma_Tran_Luat_Ngu_Canh.xlsx
   - Sheet 1: Ma_Tran_Luat_Ngu_Canh (16 luật ngữ cảnh Thời tiết + Dải nhiệt độ + Buổi -> suggested_tags)
   - Sheet 2: Bo_Tu_Khoa_Chuan_Hoa (Từ điển chuẩn hóa nhãn từ khóa)
   - Sheet 3: 50_Quan_An_Va_Thuc_Don (50 quán ăn mẫu kèm thực đơn 2-4 món đặc trưng, giá, tags chuẩn hóa)
2. File SQL: scripts/context_rules_and_dish_tags.sql
   - Tạo bảng context_rules
   - Nạp 16 luật ngữ cảnh vào context_rules
   - Cập nhật tags chuẩn hóa cho các món ăn trong bảng dishes
"""

import ast
import json
import os
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import REPORTS_DIR, SQL_DATA_DIR, ensure_repo_paths

ensure_repo_paths()

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# --- 1. ĐỊNH NGHĨA TỪ ĐIỂN TỪ KHÓA CHUẨN HÓA (TAG TAXONOMY) ---
STANDARDIZED_TAGS_INFO = [
    # (Nhóm, Từ khóa, Định nghĩa, Điều kiện thời tiết / Ngữ cảnh kích hoạt, Ví dụ món)
    ("Nhiệt độ / Tính nhiệt", "nóng", "Món ăn nóng sốt, bốc khói, giữ nhiệt tốt", "Trời lạnh, rét đậm, mưa, sáng sớm, đêm muộn", "Phở bò, Bún riêu, Lẩu thái, Cháo sườn"),
    ("Nhiệt độ / Tính nhiệt", "lạnh", "Món mát lạnh, ướp đá, kem hoặc sinh tố", "Trưa hè oi bức, chiều nắng nóng gắt (>30°C)", "Chè khúc bạch, Trà sữa trân châu, Cà phê đá"),
    ("Nhiệt độ / Tính nhiệt", "ấm", "Món có nhiệt độ vừa phải, dễ chịu, ấm cổ", "Chiều se lạnh, gió mùa nhẹ, nồm ẩm", "Bánh trôi tàu, Tào phớ gừng, Trà sữa nóng"),

    ("Dạng món / Chế biến", "nước", "Món có nước dùng/canh ngập tràn, dễ nuốt", "Bữa sáng, trời lạnh, trời hanh khô cần cấp nước", "Phở, Bún chả, Miến lươn, Bún ốc chuối đậu"),
    ("Dạng món / Chế biến", "khô", "Món dạng đĩa, cơm, bánh, không chan canh", "Trưa cần ăn nhanh, tiện lợi, không đổ mồ hôi", "Cơm tấm bì chả, Bánh mì kẹp, Xôi xéo"),
    ("Dạng món / Chế biến", "nướng", "Món nướng than hoa, chảo bơ xèo xèo thơm nức", "Tối cuối tuần se lạnh, liên hoan tụ tập gió mùa", "Bò nướng tảng, Nầm nướng chảo, Gà nướng lu"),
    ("Dạng món / Chế biến", "lẩu", "Món lẩu nghi ngút khói, nhúng thịt rau tại bàn", "Trời rét đậm (<18°C), mưa gió, tụ họp bạn bè", "Lẩu Thái Tomyum, Lẩu riêu cua bắp bò"),
    ("Dạng món / Chế biến", "cuốn", "Món cuốn bánh tráng kèm rau sống tươi mát", "Trời nồm ngấy bụng, trưa hè oi nóng", "Phở cuốn Hà Nội, Nem nướng Nha Trang"),
    ("Dạng món / Chế biến", "chiên rán", "Món chiên ngập dầu giòn rụm, vỏ vàng ươm", "Bữa xế chiều mưa lạnh, ăn vặt cùng bạn bè", "Nem rán Hà Nội, Bánh gối, Khoai lắc phô mai"),
    ("Dạng món / Chế biến", "xào", "Món xào đậm sốt mặn ngọt cay", "Lai rai bạn bè, bữa xế hoặc tối mát mẻ", "Ốc mít xào dừa, Mì xào bò, Ốc hương xào bơ tỏi"),

    ("Hương vị", "cay", "Món có vị ớt, tiêu cay nồng làm ấm người", "Trời rét, mưa lạnh, kích thích vị giác", "Bún bò Huế, Lẩu thái chua cay, Mì cay"),
    ("Hương vị", "chua cay", "Vị chua thanh kèm cay nhẹ kích thích ăn ngon", "Trời oi nóng ngấy miệng hoặc tối mưa lạnh", "Canh chua, Bún riêu cua, Lẩu tomyum"),
    ("Hương vị", "đậm đà", "Gia vị tẩm ướp đậm sâu, kho tộ, sốt sánh", "Bữa trưa/tối mùa đông, cần năng lượng", "Cơm niêu cá kho tộ, Cơm sườn BBQ"),
    ("Hương vị", "thanh đạm", "Vị ngọt tự nhiên của rau củ, nấm, ít dầu mỡ", "Trưa hè oi bức, ngày chay, giải ngấy nồm ẩm", "Phở nấm chay, Canh củ sen, Gỏi cuốn"),
    ("Hương vị", "ngọt", "Hương vị ngọt dịu thơm bùi của đường thốt nốt/sữa", "Bữa xế giải lao, tráng miệng sau bữa chính", "Chè bưởi, Trà sen vàng, Tào phớ"),
    ("Hương vị", "béo ngậy", "Độ ngậy béo từ nước cốt dừa, phô mai, trứng", "Trời se lạnh, ăn vặt cung cấp calo", "Cà phê trứng, Khoai lắc phô mai, Sữa chua dẻo"),

    ("Mùa phù hợp", "mùa đông", "Thích hợp nhất vào mùa đông miền Bắc (<19°C)", "Mùa đông rét buốt, gió mùa đông bắc", "Lẩu, Đồ nướng, Bún ốc nóng, Cháo niêu"),
    ("Mùa phù hợp", "mùa hè", "Thích hợp nhất vào mùa hè (>29°C)", "Mùa hè nắng gắt, oi bức, cần giải nhiệt", "Chè, Trà hoa quả, Bún ốc nguội, Bia hơi"),
    ("Mùa phù hợp", "mùa thu", "Thích hợp tiết trời thu se lạnh, hanh hao", "Mùa thu mát mẻ 20-27°C, nắng nhẹ", "Bánh cốm, Xôi xéo mỡ hành, Cà phê trứng"),
    ("Mùa phù hợp", "mùa xuân", "Thích hợp tiết xuân mưa phùn, ẩm ướt", "Mùa xuân ẩm nồm, cần món thanh nhiệt giải ngấy", "Phở cuốn, Bún thang, Canh măng mọc"),
    ("Mùa phù hợp", "quanh năm", "Món ăn quốc dân phù hợp bất kỳ thời tiết nào", "Mọi mùa trong năm", "Cơm đĩa, Bánh mì pate, Cà phê đen"),

    ("Phân khúc / Mục đích", "bình dân", "Mức giá học sinh, sinh viên, người lao động (15k-50k)", "Bữa ăn hàng ngày tiết kiệm", "Bánh mì que, Cơm bình dân, Bún cá"),
    ("Phân khúc / Mục đích", "no lâu", "Cung cấp nhiều tinh bột & protein giúp no cả buổi", "Bữa trưa đi làm/đi học nặng nhọc", "Cơm sườn tấm, Cơm niêu, Xôi xéo chả mực"),
    ("Phân khúc / Mục đích", "giải nhiệt", "Giúp làm mát cơ thể, hạ nhiệt, giảm háo nước", "Trưa hè nắng nóng, oi bức, mất nước", "Nước ép cam, Trà sen, Thạch dừa, Canh cua"),
    ("Phân khúc / Mục đích", "ăn vặt", "Món nhâm nhi nhanh gọn cho bữa xế hoặc tối tụ tập", "Bữa xế 14h-17h hoặc tối chém gió bạn bè", "Nem chua rán, Bánh tráng nướng, Trà sữa"),
    ("Phân khúc / Mục đích", "ấm bụng", "Làm ấm dạ dày, dễ tiêu hóa khi cơ thể nhiễm lạnh", "Sáng sớm rét buốt, đêm muộn gió lạnh", "Cháo gà tía tô, Bún riêu gừng, Phở bò sốt vang"),
    ("Phân khúc / Mục đích", "lai rai", "Món nhắm cùng đồ uống ngồi trò chuyện kéo dài", "Tối cuối tuần tụ tập bạn bè, nhâm nhi", "Ốc luộc lá chanh, Mực nướng, Nem nướng"),
    ("Phân khúc / Mục đích", "bổ dưỡng", "Giàu dinh dưỡng, phục hồi thể lực, lành mạnh", "Người cần bồi bổ, ngày mệt mỏi", "Gà tần thuốc bắc, Yến chưng, Canh gà lá é"),
]

# --- 2. ĐỊNH NGHĨA 16 MA TRẬN LUẬT NGỮ CẢNH (CONTEXT RULES) ---
CONTEXT_RULES = [
    {
        "rule_code": "RULE_01_RET_DAM_MUA_TRUA_TOI",
        "rule_name": "Rét đậm mưa gió bữa Trưa / Tối",
        "weather_condition": "Mưa rào / Mưa phùn / Rét buốt",
        "min_temp": 5.0,
        "max_temp": 14.0,
        "meal_period": "Bữa trưa, Bữa tối",
        "suggested_tags": ["nóng", "lẩu", "cay", "ấm bụng", "mùa đông", "đậm đà"],
        "suggested_categories": "Lẩu & Nướng, Phở & Bún",
        "user_intent": "Người dùng muốn ăn món nóng hổi, xì xụp ấm người, bù năng lượng và xua tan giá rét buốt mùa đông."
    },
    {
        "rule_code": "RULE_02_RET_DAM_SANG_SOM",
        "rule_name": "Sáng sớm mùa đông rét buốt",
        "weather_condition": "Trời lạnh khô / Sương mù / Gió bấc",
        "min_temp": 6.0,
        "max_temp": 15.0,
        "meal_period": "Bữa sáng",
        "suggested_tags": ["nóng", "nước", "ấm bụng", "bình dân", "mùa đông"],
        "suggested_categories": "Phở, Bún & Món nước, Cơm & Xôi",
        "user_intent": "Cần một bát phở/bún bò/cháo nóng hổi hoặc gói xôi ấm tay để khởi đầu ngày mới ấm bụng, nhanh gọn."
    },
    {
        "rule_code": "RULE_03_LANH_KHO_TRUA_CONG_SO",
        "rule_name": "Trưa đông hanh khô no bụng",
        "weather_condition": "Trời nhiều mây / Hanh khô se lạnh",
        "min_temp": 14.0,
        "max_temp": 19.0,
        "meal_period": "Bữa trưa",
        "suggested_tags": ["nóng", "đậm đà", "no lâu", "bình dân", "mùa đông"],
        "suggested_categories": "Cơm & Xôi, Phở, Bún & Món nước",
        "user_intent": "Nhu cầu nạp năng lượng chắc dạ cho buổi chiều làm việc: cơm niêu, cơm sườn đậm sốt hoặc bún bò Huế."
    },
    {
        "rule_code": "RULE_04_LANH_TOI_LAI_RAI",
        "rule_name": "Tối se lạnh tụ tập nướng lẩu",
        "weather_condition": "Gió mùa đông bắc / Se lạnh",
        "min_temp": 13.0,
        "max_temp": 19.0,
        "meal_period": "Bữa tối, Đêm",
        "suggested_tags": ["nóng", "nướng", "lai rai", "cay", "ấm bụng"],
        "suggested_categories": "Lẩu & Nướng, Ốc & Quán lai rai",
        "user_intent": "Hẹn bạn bè ăn đồ nướng chảo bơ, ốc xào cay nóng, lai rai ngắm phố phường mùa đông."
    },
    {
        "rule_code": "RULE_05_NOM_AM_MUA_XUAN_SANG",
        "rule_name": "Sáng xuân mưa phùn nồm ẩm",
        "weather_condition": "Mưa phùn / Nồm ẩm / Độ ẩm cao",
        "min_temp": 18.0,
        "max_temp": 24.0,
        "meal_period": "Bữa sáng",
        "suggested_tags": ["nóng", "nước", "thanh đạm", "bình dân", "mùa xuân"],
        "suggested_categories": "Phở, Bún & Món nước, Bánh mì",
        "user_intent": "Thời tiết dấp dính, người ẩm mệt, cần bát bún riêu thanh mát, bún thang hoặc bánh cuốn nóng dễ nuốt."
    },
    {
        "rule_code": "RULE_06_NOM_AM_TRUA_GIAI_NGAY",
        "rule_name": "Trưa nồm ẩm giải ngấy",
        "weather_condition": "Ẩm ướt / Trời âm u nồm",
        "min_temp": 20.0,
        "max_temp": 25.0,
        "meal_period": "Bữa trưa",
        "suggested_tags": ["chua cay", "thanh đạm", "cuốn", "mùa xuân"],
        "suggested_categories": "Bánh truyền thống & Món cuốn, Phở, Bún & Món nước",
        "user_intent": "Miệng đắng và chán ngấy dầu mỡ, ưu tiên món cuốn thanh đạm, bún đậu chua ngọt hoặc canh chua."
    },
    {
        "rule_code": "RULE_07_MAT_ME_DE_CHIU_SANG",
        "rule_name": "Sáng mùa thu mát mẻ khoan khoái",
        "weather_condition": "Trời mát / Nắng nhẹ / Dễ chịu",
        "min_temp": 20.0,
        "max_temp": 26.0,
        "meal_period": "Bữa sáng",
        "suggested_tags": ["nước", "thanh đạm", "bình dân", "quanh năm"],
        "suggested_categories": "Phở, Bún & Món nước, Cà phê & Thức uống giải khát",
        "user_intent": "Tâm trạng thảnh thơi, ăn bát phở gà thanh tao rồi nhâm nhi tách cà phê ngắm phố sáng."
    },
    {
        "rule_code": "RULE_08_MAT_ME_CHIEU_XE_AN_VAT",
        "rule_name": "Chiều thu se lạnh ăn vặt xế chiều",
        "weather_condition": "Trời mát / Gió hiu hiu / Nắng vàng hanh",
        "min_temp": 20.0,
        "max_temp": 26.0,
        "meal_period": "Bữa xế",
        "suggested_tags": ["ăn vặt", "ấm", "bình dân", "ngọt", "mùa thu"],
        "suggested_categories": "Đồ ăn vặt, Chè & Tráng miệng",
        "user_intent": "Sinh viên, dân văn phòng xế chiều đói bụng: bánh tráng nướng, tào phớ cốt dừa, nem rán nóng giòn."
    },
    {
        "rule_code": "RULE_09_NANG_NONG_TRUA_HE_OI_BUC",
        "rule_name": "Trưa hè nắng gắt oi ả (>33°C)",
        "weather_condition": "Nắng gắt / Nắng nóng cực độ / Nắng chói",
        "min_temp": 32.0,
        "max_temp": 42.0,
        "meal_period": "Bữa trưa",
        "suggested_tags": ["thanh đạm", "giải nhiệt", "chua cay", "bình dân", "mùa hè"],
        "suggested_categories": "Phở, Bún & Món nước, Cơm & Xôi",
        "user_intent": "Trời nóng bức không muốn ăn đồ nhiều dầu hay quá nóng; thèm bún riêu cua thanh mát, bún chả hoặc cơm canh chua giải nhiệt."
    },
    {
        "rule_code": "RULE_10_NANG_NONG_CHIEU_GIAI_KHAT",
        "rule_name": "Xế chiều hè nóng cần giải khát",
        "weather_condition": "Nắng nóng kéo dài / Oi ả",
        "min_temp": 31.0,
        "max_temp": 40.0,
        "meal_period": "Bữa xế",
        "suggested_tags": ["lạnh", "giải nhiệt", "ngọt", "ăn vặt", "mùa hè"],
        "suggested_categories": "Cà phê & Thức uống giải khát, Chè & Tráng miệng",
        "user_intent": "Mất nước, háo khát: tìm trà sen vàng, trà sữa nhiều đá, chè bưởi cốt dừa lạnh mát lịm sảng khoái."
    },
    {
        "rule_code": "RULE_11_MUA_RAO_HE_CHIEU_TOI",
        "rule_name": "Mưa rào dông chiều hè bất chợt",
        "weather_condition": "Mưa dông / Sấm chớp / Mưa to gió lớn",
        "min_temp": 25.0,
        "max_temp": 31.0,
        "meal_period": "Bữa tối",
        "suggested_tags": ["nóng", "đậm đà", "nước", "no lâu", "ấm bụng"],
        "suggested_categories": "Phở, Bún & Món nước, Cơm & Xôi",
        "user_intent": "Mưa dông làm trời mát dịu đột ngột, thèm ăn bát mì cay, bún cá rô chiên giòn thơm hoặc cơm thố nóng hổi."
    },
    {
        "rule_code": "RULE_12_OI_BUC_DEM_HE_LAI_RAI",
        "rule_name": "Tối đêm hè oi bức nhậu lai rai",
        "weather_condition": "Oi bức về đêm / Nóng ẩm",
        "min_temp": 28.0,
        "max_temp": 35.0,
        "meal_period": "Bữa tối, Đêm",
        "suggested_tags": ["thanh đạm", "lai rai", "lạnh", "giải nhiệt"],
        "suggested_categories": "Ốc & Quán lai rai, Cà phê & Thức uống giải khát",
        "user_intent": "Ngồi quán vỉa hè gió lộng ăn ốc luộc chấm mắm gừng lá chanh, uống nước mía/bia giải nhiệt đêm hè."
    },
    {
        "rule_code": "RULE_13_HANH_KHO_TRUA_THU",
        "rule_name": "Trưa thu hanh vàng cấp nước",
        "weather_condition": "Nắng hanh / Độ ẩm thấp / Khô ráo",
        "min_temp": 23.0,
        "max_temp": 29.0,
        "meal_period": "Bữa trưa",
        "suggested_tags": ["nước", "thanh đạm", "no lâu", "quanh năm"],
        "suggested_categories": "Phở, Bún & Món nước, Cơm & Xôi",
        "user_intent": "Cổ họng khô ráp do hanh hao, muốn ăn bún mọc dọc mùng nhiều nước dùng ngọt thanh hoặc cơm canh cua mồng tơi."
    },
    {
        "rule_code": "RULE_14_DEM_KHUYA_DOI_BUNG",
        "rule_name": "Đêm khuya đói bụng làm ấm người",
        "weather_condition": "Trời lạnh về đêm / Sương đêm",
        "min_temp": 14.0,
        "max_temp": 22.0,
        "meal_period": "Đêm",
        "suggested_tags": ["nóng", "nước", "ấm bụng", "bình dân", "no lâu"],
        "suggested_categories": "Phở, Bún & Món nước, Bánh mì",
        "user_intent": "Cú đêm học bài/tăng ca: bát phở bò sốt vang nóng hổi hoặc bánh mì chảo bơ xèo xèo ấm dạ dày."
    },
    {
        "rule_code": "RULE_15_CHAY_THANH_TINH_MUNG_1",
        "rule_name": "Mùng một / Ngày rằm ẩm thực thanh tịnh",
        "weather_condition": "Thời tiết ôn hòa / Bất kỳ",
        "min_temp": 16.0,
        "max_temp": 32.0,
        "meal_period": "Bữa sáng, Bữa trưa, Bữa tối",
        "suggested_tags": ["thanh đạm", "bổ dưỡng", "nước", "quanh năm"],
        "suggested_categories": "Ẩm thực Chay & Thực dưỡng",
        "user_intent": "Ăn chay dưỡng tâm, thanh lọc cơ thể: phở nấm hương chay ngọt thanh, cơm niêu nấm kho tiêu hoặc nem chay."
    },
    {
        "rule_code": "RULE_16_CUOI_TUAN_TU_TAP_TOI",
        "rule_name": "Tối cuối tuần tụ tập bạn bè xôm tụ",
        "weather_condition": "Trời mát / Dễ chịu / Khô ráo",
        "min_temp": 18.0,
        "max_temp": 27.0,
        "meal_period": "Bữa tối",
        "suggested_tags": ["nóng", "nướng", "lẩu", "lai rai", "đậm đà"],
        "suggested_categories": "Lẩu & Nướng, Ốc & Quán lai rai",
        "user_intent": "Cuối tuần xả hơi cùng gia đình, nhóm bạn thưởng thức set lẩu riêu cua bắp bò hoặc bò nướng tảng sốt me."
    }
]


def auto_tag_dish(dish_name: str, cat_name: str, spicy_level: int, price: float) -> list:
    """Tự động suy luận bộ từ khóa chuẩn hóa phù hợp cho món ăn."""
    dn = dish_name.lower()
    cn = cat_name.lower()
    tags = set()

    # 1. Nhiệt độ
    if any(k in dn for k in ["chè", "trà sữa", "kem", "sinh tố", "cà phê đá", "nước ép", "sữa chua", "bingsu", "thạch"]):
        tags.add("lạnh")
        tags.add("giải nhiệt")
    elif any(k in dn for k in ["tào phớ", "bánh trôi", "trà nóng", "cà phê sữa nóng", "sữa hạt"]):
        tags.add("ấm")
    else:
        tags.add("nóng")

    # 2. Dạng món
    if any(k in dn for k in ["lẩu", "hotpot"]):
        tags.add("lẩu")
        tags.add("nóng")
        tags.add("mùa đông")
    elif any(k in dn for k in ["nướng", "bbq", "quay"]):
        tags.add("nướng")
        tags.add("nóng")
        tags.add("lai rai")
    elif any(k in dn for k in ["phở", "bún", "miến", "mì", "canh", "cháo", "hủ tiếu", "bánh đa"]):
        tags.add("nước")
    elif any(k in dn for k in ["cuốn", "gỏi cuốn", "nem lụi", "phở cuốn"]):
        tags.add("cuốn")
    elif any(k in dn for k in ["rán", "chiên", "giòn"]):
        tags.add("chiên rán")
    elif any(k in dn for k in ["xào", "sốt me", "bơ tỏi"]):
        tags.add("xào")
    elif any(k in dn for k in ["cơm", "xôi", "bánh mì"]):
        tags.add("khô")

    # 3. Hương vị
    if spicy_level >= 2 or any(k in dn for k in ["cay", "sa tế", "ớt", "kim chi", "tomyum"]):
        tags.add("cay")
    if any(k in dn for k in ["chua cay", "thái", "tomyum", "sốt me", "me chua"]):
        tags.add("chua cay")
    if any(k in dn for k in ["chay", "thanh tịnh", "nấm", "rau củ", "gà luộc", "hấp", "hoa quả"]):
        tags.add("thanh đạm")
    elif any(k in dn for k in ["kho tộ", "sốt tiêu", "xá xíu", "nướng than", "mắm tôm", "bò sốt", "đậm đà", "bbq"]):
        tags.add("đậm đà")
    if any(k in dn for k in ["chè", "trà", "sữa", "đường đen", "ngọt", "mật ong"]):
        tags.add("ngọt")
    if any(k in dn for k in ["phô mai", "bơ tỏi", "kem béo", "cốt dừa", "trứng", "mỡ hành"]):
        tags.add("béo ngậy")

    # 4. Mùa phù hợp
    if "lẩu" in tags or "nướng" in tags or any(k in dn for k in ["bò sốt vang", "cháo niêu", "chè nóng"]):
        tags.add("mùa đông")
    elif "lạnh" in tags or "giải nhiệt" in tags:
        tags.add("mùa hè")
    elif any(k in dn for k in ["bánh cốm", "xôi xéo", "cà phê trứng"]):
        tags.add("mùa thu")
    elif any(k in dn for k in ["bánh cuốn", "bún thang", "nem nấm"]):
        tags.add("mùa xuân")
    else:
        tags.add("quanh năm")

    # 5. Phân khúc / Mục đích
    if price <= 45000:
        tags.add("bình dân")
    if any(k in dn for k in ["cơm", "xôi", "phở đặc biệt", "bò tảng", "sườn"]):
        tags.add("no lâu")
    if any(k in dn for k in ["ăn vặt", "khoai", "nem chua", "bánh tráng", "trà sữa", "chè"]):
        tags.add("ăn vặt")
    if any(k in dn for k in ["cháo", "phở gà", "gừng", "sốt vang", "nước gừng"]):
        tags.add("ấm bụng")
    if any(k in dn for k in ["ốc", "nem nướng", "chân gà", "mực", "lẩu", "nướng"]):
        tags.add("lai rai")
    if any(k in dn for k in ["yến", "gà tần", "hầm", "bổ dưỡng", "thực dưỡng"]):
        tags.add("bổ dưỡng")

    # Đảm bảo ít nhất 4-5 từ khóa chuẩn
    order_pref = ["nóng", "nước", "lạnh", "ấm", "khô", "lẩu", "nướng", "chiên rán", "cuốn", "xào",
                  "cay", "chua cay", "đậm đà", "thanh đạm", "ngọt", "béo ngậy",
                  "mùa đông", "mùa hè", "mùa thu", "mùa xuân", "quanh năm",
                  "bình dân", "no lâu", "giải nhiệt", "ăn vặt", "ấm bụng", "lai rai", "bổ dưỡng"]
    sorted_tags = [t for t in order_pref if t in tags]
    return sorted_tags[:5] if len(sorted_tags) >= 5 else sorted_tags


def main():
    sql_dump_path = SQL_DATA_DIR / "database_dump.sql"

    print("📖 Đang đọc database_dump.sql để trích xuất 50 quán ăn mẫu & thực đơn...")
    with open(sql_dump_path, encoding="utf-8") as f:
        sql_content = f.read()

    # Parse Categories
    cat_rows = re.findall(r'INSERT INTO public\.categories\s*\((.*?)\)\s*VALUES\s*\((.*?)\);', sql_content)
    categories = {}
    for cols_str, vals_str in cat_rows:
        vals = [v.strip().strip("'") for v in vals_str.split(",")]
        try:
            cid = int(vals[0])
            cname = vals[1]
            categories[cid] = cname
        except Exception:
            pass
    if not categories:
        categories = {
            1: "Phở, Bún & Món nước", 2: "Cơm & Xôi", 3: "Bánh mì", 4: "Bánh truyền thống & Món cuốn",
            5: "Lẩu & Nướng", 6: "Ốc & Quán lai rai", 7: "Đồ ăn vặt", 8: "Chè & Tráng miệng",
            9: "Cà phê & Thức uống giải khát", 10: "Ẩm thực Chay & Thực dưỡng"
        }

    # Parse Restaurants
    # id, name, address, latitude, longitude, phone, description, is_active, created_at, open_time, close_time, is_sponsor, service_licenses
    rest_pattern = re.compile(
        r"INSERT INTO public\.restaurants\s*\([^\)]+\)\s*VALUES\s*\(\s*(\d+)\s*,\s*'([^']+)'\s*,\s*'([^']+)'\s*,\s*([\d\.]+)\s*,\s*([\d\.]+)\s*,",
        re.MULTILINE
    )
    restaurants = {}
    for m in rest_pattern.finditer(sql_content):
        rid = int(m.group(1))
        rname = m.group(2)
        raddr = m.group(3)
        rlat = float(m.group(4))
        rlng = float(m.group(5))
        restaurants[rid] = {
            "id": rid,
            "name": rname,
            "address": raddr,
            "lat": rlat,
            "lng": rlng,
            "dishes": []
        }

    # Parse Dishes
    # id, restaurant_id, name, price, description, image_url, category_id, category, tag, tags, ingredients, is_available, created_at, spicy_level, dietary_tags, meal_types, allergens, calories
    dish_pattern = re.compile(
        r"INSERT INTO public\.dishes\s*\([^\)]+\)\s*VALUES\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*'([^']+)'\s*,\s*([\d\.]+)\s*,\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*(\d+|NULL)\s*,\s*'([^']*)'\s*,\s*(?:NULL|'[^']*')\s*,\s*'\{([^}]*)\}'\s*,\s*'\{([^}]*)\}'\s*,\s*(true|false)\s*,\s*'([^']+)'\s*,\s*(\d+)",
        re.MULTILINE
    )
    all_dishes = []
    for m in dish_pattern.finditer(sql_content):
        did = int(m.group(1))
        rid = int(m.group(2))
        dname = m.group(3)
        price = float(m.group(4))
        desc = m.group(5)
        cat_id_raw = m.group(7)
        cat_id = int(cat_id_raw) if cat_id_raw != "NULL" else 1
        cat_name = m.group(8) or categories.get(cat_id, "Ẩm thực")
        spicy = int(m.group(13))

        dish_obj = {
            "id": did,
            "restaurant_id": rid,
            "name": dname,
            "price": price,
            "description": desc,
            "category_id": cat_id,
            "category_name": cat_name,
            "spicy_level": spicy,
        }
        all_dishes.append(dish_obj)
        if rid in restaurants:
            restaurants[rid]["dishes"].append(dish_obj)

    print(f"✅ Đã parse được {len(restaurants)} quán ăn và {len(all_dishes)} món ăn.")

    # Lọc lấy đúng 50 quán ăn mẫu tiêu biểu (mỗi quán có 2-4 món đặc trưng)
    # Trải đều trên các danh mục ẩm thực để dữ liệu cực kỳ đa dạng
    selected_restaurants = []
    # Ưu tiên các quán có ít nhất 2 món ăn
    valid_rests = [r for r in restaurants.values() if len(r["dishes"]) >= 2]
    # Sắp xếp hoặc phân bổ theo danh mục
    for r in valid_rests:
        # Giới hạn mỗi quán lấy 2-4 món đặc trưng
        r["selected_dishes"] = r["dishes"][:4]
        selected_restaurants.append(r)
        if len(selected_restaurants) == 50:
            break

    print(f"🎯 Đã chọn lọc chính xác {len(selected_restaurants)} quán ăn mẫu tiêu biểu!")

    # Gán bộ tags chuẩn hóa cho từng món ăn của 50 quán
    total_sample_dishes = 0
    for r in selected_restaurants:
        for d in r["selected_dishes"]:
            d["tags"] = auto_tag_dish(d["name"], d["category_name"], d["spicy_level"], d["price"])
            total_sample_dishes += 1

    print(f"🏷️  Tổng số món ăn mẫu đã gắn tags chuẩn hóa: {total_sample_dishes} món.")

    # --- 3. TẠO WORKBOOK EXCEL CHUYÊN NGHIỆP ---
    wb = openpyxl.Workbook()
    # Xoá sheet mặc định
    wb.remove(wb.active)

    # Định dạng chung
    font_family = "Segoe UI"
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")  # Xanh navy sang trọng
    header_font = Font(name=font_family, size=11, bold=True, color="FFFFFF")
    
    sub_fill = PatternFill(start_color="2F5597", end_color="2F5597", fill_type="solid")
    sub_font = Font(name=font_family, size=10, bold=True, color="FFFFFF")

    zebra_fill = PatternFill(start_color="F2F5F9", end_color="F2F5F9", fill_type="solid")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    accent_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")  # Xanh lá dịu cho tags

    thin_border_side = Side(border_style="thin", color="D9D9D9")
    table_border = Border(left=thin_border_side, right=thin_border_side, top=thin_border_side, bottom=thin_border_side)

    center_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align = Alignment(horizontal="left", vertical="center", wrap_text=True)
    right_align = Alignment(horizontal="right", vertical="center", wrap_text=True)

    # =========================================================================
    # SHEET 1: MA TRẬN LUẬT NGỮ CẢNH (context_rules)
    # =========================================================================
    ws1 = wb.create_sheet(title="Ma_Tran_Luat_Ngu_Canh")
    ws1.views.sheetView[0].showGridLines = True

    # Title Banner
    ws1.merge_cells("A1:H1")
    ws1["A1"] = "BẢNG THIẾT KẾ MA TRẬN LUẬT NGỮ CẢNH ĂN UỐNG (CONTEXT RULES MATRIX)"
    ws1["A1"].font = Font(name=font_family, size=14, bold=True, color="1F4E79")
    ws1["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws1.row_dimensions[1].height = 32

    ws1.merge_cells("A2:H2")
    ws1["A2"] = "Chuẩn bị cho 'Bộ não' Gợi ý Hệ thống CARS Tuần 7 — Kết hợp: Thời tiết + Dải nhiệt độ + Buổi trong ngày -> Danh sách suggested_tags"
    ws1["A2"].font = Font(name=font_family, size=10, italic=True, color="595959")
    ws1.row_dimensions[2].height = 20

    ws1_headers = [
        "Mã luật (Rule Code)",
        "Tên luật ngữ cảnh",
        "Điều kiện Thời tiết",
        "Nhiệt độ Min (°C)",
        "Nhiệt độ Max (°C)",
        "Buổi trong ngày",
        "Danh sách Tags Gợi ý (suggested_tags)",
        "Mô tả Hành vi / Tâm lý Người dùng"
    ]
    
    ws1.row_dimensions[4].height = 28
    for col_idx, header in enumerate(ws1_headers, start=1):
        cell = ws1.cell(row=4, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align
        cell.border = table_border

    for row_idx, rule in enumerate(CONTEXT_RULES, start=5):
        fill = zebra_fill if row_idx % 2 == 0 else white_fill
        tags_display = ", ".join(f'"{t}"' for t in rule["suggested_tags"])

        row_data = [
            (rule["rule_code"], center_align),
            (rule["rule_name"], left_align),
            (rule["weather_condition"], left_align),
            (rule["min_temp"], center_align),
            (rule["max_temp"], center_align),
            (rule["meal_period"], center_align),
            (f"[{tags_display}]", left_align),
            (rule["user_intent"], left_align),
        ]

        ws1.row_dimensions[row_idx].height = 38
        for col_idx, (val, align) in enumerate(row_data, start=1):
            cell = ws1.cell(row=row_idx, column=col_idx, value=val)
            cell.fill = fill
            cell.font = Font(name=font_family, size=10)
            cell.alignment = align
            cell.border = table_border
            if col_idx == 7:  # Highlight tags column
                cell.font = Font(name="Consolas", size=9.5, bold=True, color="1E4620")
                cell.fill = accent_fill

    # =========================================================================
    # SHEET 2: TỪ ĐIỂN TỪ KHÓA CHUẨN HÓA (TAG TAXONOMY)
    # =========================================================================
    ws2 = wb.create_sheet(title="Bo_Tu_Khoa_Chuan_Hoa")
    ws2.views.sheetView[0].showGridLines = True

    ws2.merge_cells("A1:E1")
    ws2["A1"] = "BỘ TỪ ĐIỂN TỪ KHÓA CHUẨN HÓA CHO MÓN ĂN & HỆ THỐNG GỢI Ý"
    ws2["A1"].font = Font(name=font_family, size=14, bold=True, color="1F4E79")
    ws2.row_dimensions[1].height = 32

    ws2.merge_cells("A2:E2")
    ws2["A2"] = "Quy ước: 100% Chữ thường (lowercase), tiếng Việt chuẩn Unicode NFC, phân nhóm rõ ràng để chống lỗi chính tả và bất đồng nhất dữ liệu."
    ws2["A2"].font = Font(name=font_family, size=10, italic=True, color="595959")
    ws2.row_dimensions[2].height = 20

    ws2_headers = [
        "Phân nhóm đặc tính",
        "Từ khóa chuẩn hóa (tag)",
        "Định nghĩa & Bản chất món",
        "Điều kiện thời tiết / Ngữ cảnh kích hoạt",
        "Ví dụ món ăn thực tế áp dụng"
    ]
    ws2.row_dimensions[4].height = 28
    for col_idx, header in enumerate(ws2_headers, start=1):
        cell = ws2.cell(row=4, column=col_idx, value=header)
        cell.fill = sub_fill
        cell.font = header_font
        cell.alignment = center_align
        cell.border = table_border

    for row_idx, item in enumerate(STANDARDIZED_TAGS_INFO, start=5):
        fill = zebra_fill if row_idx % 2 == 0 else white_fill
        ws2.row_dimensions[row_idx].height = 26
        
        row_vals = [
            (item[0], center_align),
            (item[1], center_align),
            (item[2], left_align),
            (item[3], left_align),
            (item[4], left_align),
        ]
        for col_idx, (val, align) in enumerate(row_vals, start=1):
            cell = ws2.cell(row=row_idx, column=col_idx, value=val)
            cell.fill = fill
            cell.font = Font(name=font_family, size=10)
            cell.alignment = align
            cell.border = table_border
            if col_idx == 2:
                cell.font = Font(name="Consolas", size=10, bold=True, color="9C0006")

    # =========================================================================
    # SHEET 3: 50 QUÁN ĂN MẪU & THỰC ĐƠN ĐÃ GẮN BỘ TỪ KHÓA CHUẨN HÓA
    # =========================================================================
    ws3 = wb.create_sheet(title="50_Quan_An_Va_Thuc_Don")
    ws3.views.sheetView[0].showGridLines = True

    ws3.merge_cells("A1:I1")
    ws3["A1"] = "DANH SÁCH 50 QUÁN ĂN MẪU VÀ THỰC ĐƠN ĐẶC TRƯNG ĐÃ GẮN TỪ KHÓA CHUẨN HÓA"
    ws3["A1"].font = Font(name=font_family, size=14, bold=True, color="1F4E79")
    ws3.row_dimensions[1].height = 32

    ws3.merge_cells("A2:I2")
    ws3["A2"] = "Mỗi quán ăn từ 2-4 món đặc trưng kèm đơn giá VND, mức độ cay và bộ từ khóa [tags] chuẩn hóa phục vụ máy học & gợi ý ngữ cảnh."
    ws3["A2"].font = Font(name=font_family, size=10, italic=True, color="595959")
    ws3.row_dimensions[2].height = 20

    ws3_headers = [
        "STT Quán",
        "Tên Quán Ăn",
        "Địa chỉ Quán Ăn (Huyện Gia Lâm)",
        "Tên Món Ăn Đặc Trưng",
        "Danh mục Ẩm thực",
        "Đơn giá (VNĐ)",
        "Độ cay (0-3)",
        "Bộ Từ Khóa Chuẩn Hóa [tags]",
        "Khung giờ phục vụ đề xuất"
    ]
    ws3.row_dimensions[4].height = 28
    for col_idx, header in enumerate(ws3_headers, start=1):
        cell = ws3.cell(row=4, column=col_idx, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align
        cell.border = table_border

    current_row = 5
    for r_idx, rest in enumerate(selected_restaurants, start=1):
        r_start_row = current_row
        num_dishes = len(rest["selected_dishes"])

        for d_idx, dish in enumerate(rest["selected_dishes"]):
            fill = zebra_fill if r_idx % 2 == 0 else white_fill
            ws3.row_dimensions[current_row].height = 26

            tags_formatted = ", ".join(f'"{t}"' for t in dish["tags"])

            meal_time = "Bữa trưa, Bữa tối"
            if "Phở" in dish["category_name"] or "Bánh mì" in dish["category_name"] or "Xôi" in dish["name"]:
                meal_time = "Bữa sáng, Bữa trưa"
            elif "Đồ ăn vặt" in dish["category_name"] or "Chè" in dish["category_name"] or "Cà phê" in dish["category_name"]:
                meal_time = "Bữa xế, Bữa tối"

            row_data = [
                (r_idx, center_align),
                (rest["name"], left_align),
                (rest["address"], left_align),
                (dish["name"], left_align),
                (dish["category_name"], center_align),
                (f"{int(dish['price']):,} đ", right_align),
                (f"Cấp {dish['spicy_level']}", center_align),
                (f"[{tags_formatted}]", left_align),
                (meal_time, center_align),
            ]

            for col_idx, (val, align) in enumerate(row_data, start=1):
                cell = ws3.cell(row=current_row, column=col_idx, value=val)
                cell.fill = fill
                cell.font = Font(name=font_family, size=9.5)
                cell.alignment = align
                cell.border = table_border
                if col_idx == 8:
                    cell.font = Font(name="Consolas", size=9, bold=True, color="1E4620")
                    cell.fill = accent_fill

            current_row += 1

        # Merge các ô thông tin quán ăn nếu có từ 2 món trở lên
        if num_dishes > 1:
            ws3.merge_cells(start_row=r_start_row, start_column=1, end_row=current_row - 1, end_column=1)
            ws3.merge_cells(start_row=r_start_row, start_column=2, end_row=current_row - 1, end_column=2)
            ws3.merge_cells(start_row=r_start_row, start_column=3, end_row=current_row - 1, end_column=3)

    # Tự động canh chỉnh độ rộng cột (Auto column widths)
    for ws in [ws1, ws2, ws3]:
        for col in ws.columns:
            col_letter = get_column_letter(col[0].column)
            max_len = 0
            for cell in col:
                # Bỏ qua các ô merge header
                if cell.row in [1, 2]:
                    continue
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 48)

    # Đặt độ rộng đặc thù cho đẹp
    ws1.column_dimensions["A"].width = 28
    ws1.column_dimensions["B"].width = 30
    ws1.column_dimensions["C"].width = 25
    ws1.column_dimensions["D"].width = 16
    ws1.column_dimensions["E"].width = 16
    ws1.column_dimensions["F"].width = 20
    ws1.column_dimensions["G"].width = 38
    ws1.column_dimensions["H"].width = 46

    ws2.column_dimensions["A"].width = 24
    ws2.column_dimensions["B"].width = 26
    ws2.column_dimensions["C"].width = 35
    ws2.column_dimensions["D"].width = 35
    ws2.column_dimensions["E"].width = 35

    ws3.column_dimensions["A"].width = 10
    ws3.column_dimensions["B"].width = 28
    ws3.column_dimensions["C"].width = 35
    ws3.column_dimensions["D"].width = 32
    ws3.column_dimensions["E"].width = 24
    ws3.column_dimensions["F"].width = 16
    ws3.column_dimensions["G"].width = 14
    ws3.column_dimensions["H"].width = 38
    ws3.column_dimensions["I"].width = 22

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    excel_out_path = REPORTS_DIR / "Thuc_Don_50_Quan_Va_Ma_Tran_Luat_Ngu_Canh.xlsx"
    wb.save(str(excel_out_path))
    print(f"🎉 ĐÃ XUẤT FILE EXCEL THÀNH CÔNG TẠI: {excel_out_path}")

    # --- 4. TẠO FILE SQL SẴN SÀNG NẠP VÀO POSTGRES DATABASE ---
    SQL_DATA_DIR.mkdir(parents=True, exist_ok=True)
    sql_out_path = SQL_DATA_DIR / "context_rules_and_dish_tags.sql"
    with open(sql_out_path, "w", encoding="utf-8") as f:
        f.write("-- ============================================================================\n")
        f.write("-- KỊCH BẢN SQL: TẠO BẢNG CONTEXT_RULES & CẬP NHẬT TAGS CHUẨN HÓA CHO DISHES\n")
        f.write("-- Phục vụ cho bộ não gợi ý Context-Aware Recommender System (CARS) Tuần 7\n")
        f.write("-- ============================================================================\n\n")

        f.write("-- 1. TẠO BẢNG MA TRẬN LUẬT NGỮ CẢNH (context_rules)\n")
        f.write("CREATE TABLE IF NOT EXISTS public.context_rules (\n")
        f.write("    id SERIAL PRIMARY KEY,\n")
        f.write("    rule_code VARCHAR(100) UNIQUE NOT NULL,\n")
        f.write("    rule_name VARCHAR(255) NOT NULL,\n")
        f.write("    weather_condition VARCHAR(100) NOT NULL,\n")
        f.write("    min_temp DOUBLE PRECISION NOT NULL,\n")
        f.write("    max_temp DOUBLE PRECISION NOT NULL,\n")
        f.write("    meal_period VARCHAR(100) NOT NULL,\n")
        f.write("    suggested_tags TEXT[] NOT NULL DEFAULT '{}'::TEXT[],\n")
        f.write("    suggested_categories VARCHAR(255),\n")
        f.write("    user_intent TEXT,\n")
        f.write("    is_active BOOLEAN NOT NULL DEFAULT TRUE,\n")
        f.write("    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL\n")
        f.write(");\n\n")

        f.write("CREATE INDEX IF NOT EXISTS ix_context_rules_temp ON public.context_rules(min_temp, max_temp);\n")
        f.write("CREATE INDEX IF NOT EXISTS ix_context_rules_tags ON public.context_rules USING GIN (suggested_tags);\n\n")

        f.write("-- 2. NẠP 16 LUẬT NGỮ CẢNH VÀO BẢNG context_rules\n")
        f.write("INSERT INTO public.context_rules (rule_code, rule_name, weather_condition, min_temp, max_temp, meal_period, suggested_tags, suggested_categories, user_intent)\nVALUES\n")
        
        rule_values = []
        for r in CONTEXT_RULES:
            tags_sql = "ARRAY[" + ", ".join(f"'{t}'" for t in r["suggested_tags"]) + "]::TEXT[]"
            val_str = f"('{r['rule_code']}', '{r['rule_name']}', '{r['weather_condition']}', {r['min_temp']}, {r['max_temp']}, '{r['meal_period']}', {tags_sql}, '{r['suggested_categories']}', '{r['user_intent']}')"
            rule_values.append(val_str)
        
        f.write(",\n".join(rule_values))
        f.write("\nON CONFLICT (rule_code) DO UPDATE SET\n")
        f.write("    rule_name = EXCLUDED.rule_name,\n")
        f.write("    weather_condition = EXCLUDED.weather_condition,\n")
        f.write("    min_temp = EXCLUDED.min_temp,\n")
        f.write("    max_temp = EXCLUDED.max_temp,\n")
        f.write("    meal_period = EXCLUDED.meal_period,\n")
        f.write("    suggested_tags = EXCLUDED.suggested_tags,\n")
        f.write("    suggested_categories = EXCLUDED.suggested_categories,\n")
        f.write("    user_intent = EXCLUDED.user_intent;\n\n")

        f.write("-- 3. CẬP NHẬT TAGS CHUẨN HÓA CHO TỪNG MÓN ĂN (DISHES) TRONG DATABASE\n")
        for r in selected_restaurants:
            f.write(f"-- Quán {r['id']}: {r['name']}\n")
            for d in r["selected_dishes"]:
                tags_sql = "ARRAY[" + ", ".join(f"'{t}'" for t in d["tags"]) + "]::TEXT[]"
                escaped_name = d['name'].replace("'", "''")
                f.write(f"UPDATE public.dishes SET tags = {tags_sql} WHERE id = {d['id']}; -- {escaped_name}\n")
            f.write("\n")

        f.write("-- HOÀN TẤT NẠP DỮ LIỆU CONTEXT RULES & GẮN TAGS CHO MÓN ĂN\n")

    print(f"🎉 ĐÃ XUẤT FILE SQL THÀNH CÔNG TẠI: {sql_out_path}")


if __name__ == "__main__":
    main()
