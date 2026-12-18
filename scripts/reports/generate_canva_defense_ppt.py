#!/usr/bin/env python3
"""Generate a redesigned 12-slide Canva-editorial Vietnamese PTC1 defense deck.

Builds `docs/academic/PTC1_Canva_Presentation.pptx` (20.0 x 11.25 in, 16:9) from
scratch using a Canva Fresh Forest / Mint / Lime / Cream editorial design system,
high-DPI Pillow device mockups (upright phones, landscape diagram cards, and a
laptop Web Admin dashboard preview), and native editable PowerPoint charts driven
by `docs/reports/recommendations_benchmark.json`.

Preserves `Green Clean Nutrition Tech & App Pitch Deck Presentation.pptx` and
`docs/academic/PTC1_Presentation.pptx` untouched.

Usage:
    evn/venv/Scripts/python.exe scripts/reports/generate_canva_defense_ppt.py
    evn/venv/Scripts/python.exe scripts/reports/generate_canva_defense_ppt.py --export-pdf docs/academic/PTC1_Canva_Presentation.pdf
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unicodedata
from typing import Dict, List, Optional, Sequence, Tuple
import zipfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Emu, Inches, Pt

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTECTED_CANVA_TEMPLATE = REPO_ROOT / "Green Clean Nutrition Tech & App Pitch Deck Presentation.pptx"
PROTECTED_HANDOVER_PPTX = REPO_ROOT / "docs" / "academic" / "PTC1_Presentation.pptx"
DEFAULT_OUTPUT = REPO_ROOT / "docs" / "academic" / "PTC1_Canva_Presentation.pptx"
DEFAULT_BENCHMARK = REPO_ROOT / "docs" / "reports" / "recommendations_benchmark.json"
DEFAULT_FONT_DIR = REPO_ROOT / "mobile" / "assets" / "fonts"

# 16:9 widescreen dimensions matching the Canva deck proportions (20.0 x 11.25 in)
SLIDE_W_IN = 20.0
SLIDE_H_IN = 11.25
TOTAL_SLIDES = 12
PPTX_FONT = "Segoe UI"

TEAM_MEMBERS: Tuple[Tuple[str, str], ...] = (
    ("Nguyễn Xuân Lộc (NT)", "Backend FastAPI · PostGIS · RBAC"),
    ("Lương Đức Mạnh", "Thuật toán CARS · Benchmark"),
    ("Lại Hoàng Thành", "Mobile Flutter · GLSL · Map"),
    ("Trần Văn Thành", "Web Admin Vue 3 · Dashboard"),
    ("Vũ Thị Mai Lan", "Dữ liệu thực địa · Kiểm thử QA"),
)

# Canva-inspired Fresh Forest / Mint / Lime / Cream editorial palette
RGB_CREAM = (250, 250, 244)
RGB_WHITE = (255, 255, 255)
RGB_MINT = (218, 245, 224)
RGB_MINT_SOFT = (236, 249, 239)
RGB_SAGE_LINE = (200, 226, 206)
RGB_LIME = (215, 249, 138)
RGB_LIME_DEEP = (182, 226, 88)
RGB_FOREST = (22, 68, 36)
RGB_FOREST_MID = (32, 94, 52)
RGB_FOREST_DARK = (16, 48, 25)
RGB_EMERALD = (4, 120, 87)
RGB_INK = (24, 34, 27)
RGB_MUTED = (78, 94, 82)
RGB_AMBER_BG = (254, 243, 199)
RGB_AMBER_INK = (146, 64, 14)
RGB_ROSE_BG = (255, 228, 230)
RGB_ROSE_INK = (159, 18, 57)

C_CREAM = RGBColor(*RGB_CREAM)
C_WHITE = RGBColor(*RGB_WHITE)
C_MINT = RGBColor(*RGB_MINT)
C_MINT_SOFT = RGBColor(*RGB_MINT_SOFT)
C_SAGE_LINE = RGBColor(*RGB_SAGE_LINE)
C_LIME = RGBColor(*RGB_LIME)
C_LIME_DEEP = RGBColor(*RGB_LIME_DEEP)
C_FOREST = RGBColor(*RGB_FOREST)
C_FOREST_MID = RGBColor(*RGB_FOREST_MID)
C_FOREST_DARK = RGBColor(*RGB_FOREST_DARK)
C_EMERALD = RGBColor(*RGB_EMERALD)
C_INK = RGBColor(*RGB_INK)
C_MUTED = RGBColor(*RGB_MUTED)
C_AMBER_BG = RGBColor(*RGB_AMBER_BG)
C_AMBER_INK = RGBColor(*RGB_AMBER_INK)
C_ROSE_BG = RGBColor(*RGB_ROSE_BG)
C_ROSE_INK = RGBColor(*RGB_ROSE_INK)

DEFAULT_ASSETS: Dict[str, Path] = {
    "arch": REPO_ROOT / "docs" / "diagrams" / "architecture-diagram.png",
    "erd": REPO_ROOT / "docs" / "diagrams" / "erd-diagram.png",
    "mob_onboarding": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_1_onboarding" / "frame_0180.jpg",
    "mob_home": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_2_home" / "frame_0050.jpg",
    "mob_search": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_3_search" / "frame_0180.jpg",
    "mob_explore": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_4_explore" / "frame_0060.jpg",
    "mob_gacha": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_4_explore" / "frame_0240.jpg",
    "mob_detail": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_5_detail" / "frame_0260.jpg",
    "mob_map_pins": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_7_map" / "frame_0120.jpg",
    "mob_map_route": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_7_map" / "frame_0230.jpg",
}


@dataclass(frozen=True)
class BenchmarkRow:
    """Single verified latency benchmark scenario loaded from JSON."""

    scenario_id: str
    name: str
    elapsed_ms: float
    endpoint: str
    status_code: int


@dataclass
class BuildAssets:
    """Pre-rendered high-DPI mockups and verified inputs for all 12 slides."""

    benchmark_rows: List[BenchmarkRow]
    font_dir: Path
    tmp_dir: Path
    phone_home: Path
    phone_home_clean: Path
    phone_onboarding: Path
    phone_explore: Path
    phone_gacha: Path
    phone_search: Path
    phone_detail: Path
    phone_map_pins: Path
    phone_map_route: Path
    phone_map_clean: Path
    card_arch: Path
    card_erd: Path
    laptop_web_admin: Path


def nfc(text: str) -> str:
    """Normalize Vietnamese text to Unicode NFC form."""
    return unicodedata.normalize("NFC", text)


def _load_ttf(font_dir: Path, weight: str, size: int) -> ImageFont.FreeTypeFont:
    """Load a BeVietnamPro TTF font for Pillow rendering."""
    mapping = {
        "regular": "BeVietnamPro-Regular.ttf",
        "medium": "BeVietnamPro-Medium.ttf",
        "semibold": "BeVietnamPro-SemiBold.ttf",
        "bold": "BeVietnamPro-Bold.ttf",
    }
    return ImageFont.truetype(str(font_dir / mapping[weight]), size=size)


def validate_cli_paths(
    output_path: Path,
    benchmark_path: Path,
    font_dir: Path,
) -> Tuple[Path, Path, Path]:
    """Validate CLI paths upfront before creating or mutating any files."""
    if not str(output_path).strip() or output_path.suffix.lower() != ".pptx":
        raise ValueError(f"Output path must end with .pptx: {output_path}")
    out_resolved = output_path.resolve()
    if out_resolved.exists() and out_resolved.is_dir():
        raise ValueError(f"Output path is a directory: {out_resolved}")
    if out_resolved in (PROTECTED_CANVA_TEMPLATE.resolve(), PROTECTED_HANDOVER_PPTX.resolve()):
        raise ValueError(f"Output path must not overwrite protected file: {out_resolved}")
    if not out_resolved.parent.is_dir():
        raise FileNotFoundError(f"Output parent directory does not exist: {out_resolved.parent}")
    if not os.access(out_resolved.parent, os.W_OK):
        raise PermissionError(f"Output parent directory is not writable: {out_resolved.parent}")

    b_resolved = benchmark_path.resolve()
    if not b_resolved.is_file():
        raise FileNotFoundError(f"Benchmark file not found: {b_resolved}")
    if b_resolved.suffix.lower() != ".json":
        raise ValueError(f"Benchmark file must have .json extension: {b_resolved}")

    f_resolved = font_dir.resolve()
    if not f_resolved.is_dir():
        raise FileNotFoundError(f"Font directory not found: {f_resolved}")
    for fname in (
        "BeVietnamPro-Regular.ttf",
        "BeVietnamPro-Medium.ttf",
        "BeVietnamPro-SemiBold.ttf",
        "BeVietnamPro-Bold.ttf",
    ):
        if not (f_resolved / fname).is_file():
            raise FileNotFoundError(f"Missing required font file: {f_resolved / fname}")

    return out_resolved, b_resolved, f_resolved


def load_benchmark_rows(benchmark_path: Path) -> List[BenchmarkRow]:
    """Load and validate verified latency benchmark entries from JSON."""
    raw = json.loads(benchmark_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"Benchmark JSON must be a non-empty list: {benchmark_path}")
    rows: List[BenchmarkRow] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Invalid benchmark entry format.")
        rows.append(
            BenchmarkRow(
                scenario_id=nfc(str(item["id"])),
                name=nfc(str(item["name"])),
                elapsed_ms=float(item["elapsed_ms"]),
                endpoint=str(item["endpoint"]),
                status_code=int(item["status_code"]),
            )
        )
    return rows


def require_assets(assets: Dict[str, Path]) -> Dict[str, Path]:
    """Verify all source screenshots and diagrams exist and decode cleanly."""
    resolved: Dict[str, Path] = {}
    for key, path in assets.items():
        r = path.resolve()
        if not r.is_file():
            raise FileNotFoundError(f"Missing required asset '{key}': {r}")
        with Image.open(r) as im:
            im.verify()
        resolved[key] = r
    return resolved


# ==============================================================================
# HIGH-DPI PILLOW DEVICE & DIAGRAM MOCKUP RENDERERS
# ==============================================================================


def _rounded_mask(size: Tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return mask


def render_phone_mockup_png(
    screenshot_path: Path,
    out_path: Path,
    font_dir: Path,
    *,
    caption: str = "",
    bezel_color: Tuple[int, int, int] = RGB_FOREST_DARK,
    accent_color: Tuple[int, int, int] = RGB_LIME,
) -> Path:
    """Render a crisp 2x-DPI upright smartphone bezel around a Flutter screenshot."""
    # Canvas includes shadow margin + optional bottom pill caption
    screen_w, screen_h = 540, 1168
    bezel_pad = 22
    top_chin = 34
    bot_chin = 32
    frame_w = screen_w + bezel_pad * 2
    frame_h = screen_h + top_chin + bot_chin
    shadow_pad = 36
    cap_space = 86 if caption else 12

    canvas_w = frame_w + shadow_pad * 2
    canvas_h = frame_h + shadow_pad * 2 + cap_space
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    # Soft drop shadow
    shadow_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_layer)
    fx0, fy0 = shadow_pad, shadow_pad - 8
    fx1, fy1 = fx0 + frame_w, fy0 + frame_h
    s_draw.rounded_rectangle(
        [fx0 + 4, fy0 + 18, fx1 + 4, fy1 + 18],
        radius=72,
        fill=(16, 48, 25, 58),
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=18))
    canvas = Image.alpha_composite(canvas, shadow_layer)

    draw = ImageDraw.Draw(canvas)
    # Outer metallic rim + body
    draw.rounded_rectangle(
        [fx0, fy0, fx1, fy1],
        radius=70,
        fill=bezel_color + (255,),
        outline=(180, 210, 186, 255),
        width=4,
    )
    # Inner screen border
    sx0, sy0 = fx0 + bezel_pad, fy0 + top_chin
    with Image.open(screenshot_path) as raw:
        scr = ImageOps.fit(raw.convert("RGBA"), (screen_w, screen_h), method=Image.Resampling.LANCZOS)

    mask = _rounded_mask((screen_w, screen_h), radius=48)
    canvas.paste(scr, (sx0, sy0), mask)

    # Subtle speaker / camera pill & home indicator
    draw = ImageDraw.Draw(canvas)
    pill_w, pill_h = 116, 18
    px0 = fx0 + (frame_w - pill_w) // 2
    py0 = fy0 + 12
    draw.rounded_rectangle([px0, py0, px0 + pill_w, py0 + pill_h], radius=9, fill=(10, 28, 15, 255))

    ind_w, ind_h = 140, 7
    ix0 = fx0 + (frame_w - ind_w) // 2
    iy0 = fy1 - 18
    draw.rounded_rectangle([ix0, iy0, ix0 + ind_w, iy0 + ind_h], radius=4, fill=(210, 226, 214, 180))

    if caption:
        f_cap = _load_ttf(font_dir, "bold", 26)
        txt = nfc(caption)
        tw = draw.textlength(txt, font=f_cap)
        pill_bw = int(tw) + 52
        pill_bh = 52
        bx0 = (canvas_w - pill_bw) // 2
        by0 = fy1 + 24
        draw.rounded_rectangle(
            [bx0, by0, bx0 + pill_bw, by0 + pill_bh],
            radius=26,
            fill=accent_color + (255,),
            outline=RGB_FOREST + (45,),
            width=2,
        )
        draw.text((bx0 + 26, by0 + 10), txt, font=f_cap, fill=RGB_FOREST_DARK + (255,))

    canvas.save(out_path, format="PNG")
    return out_path


def render_diagram_card_png(
    img_path: Path,
    out_path: Path,
    target_px: Tuple[int, int],
    *,
    pad: int = 36,
    bg_color: Tuple[int, int, int] = RGB_WHITE,
    border_color: Tuple[int, int, int] = RGB_SAGE_LINE,
) -> Path:
    """Render an upright diagram cleanly inside a rounded white card with drop shadow."""
    w, h = target_px
    margin = 24
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([margin, margin + 8, w - margin, h - margin + 8], radius=34, fill=(16, 48, 25, 36))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))
    canvas = Image.alpha_composite(canvas, shadow)

    card = Image.new("RGBA", (w - margin * 2, h - margin * 2), bg_color + (255,))
    with Image.open(img_path) as raw:
        im = raw.convert("RGBA")
        contained = ImageOps.contain(
            im,
            (card.width - pad * 2, card.height - pad * 2),
            method=Image.Resampling.LANCZOS,
        )
        ox = (card.width - contained.width) // 2
        oy = (card.height - contained.height) // 2
        card.paste(contained, (ox, oy), contained if contained.mode == "RGBA" else None)

    card_mask = _rounded_mask(card.size, radius=32)
    canvas.paste(card, (margin, margin), card_mask)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [margin, margin, w - margin - 1, h - margin - 1],
        radius=32,
        outline=border_color + (255,),
        width=3,
    )
    canvas.save(out_path, format="PNG")
    return out_path


def render_laptop_web_admin_png(out_path: Path, font_dir: Path) -> Path:
    """Render a crisp 2x MacBook/Browser UI preview of PTC1 Web Admin Vue 3 + TypeScript."""
    cw, ch = 1660, 1080
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))

    # Laptop shadow
    shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([90, 40, cw - 90, ch - 96], radius=40, fill=(16, 48, 25, 65))
    sd.rounded_rectangle([24, ch - 110, cw - 24, ch - 46], radius=22, fill=(16, 48, 25, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=18))
    canvas = Image.alpha_composite(canvas, shadow)

    draw = ImageDraw.Draw(canvas)
    # Screen chassis
    lx0, ly0, lx1, ly1 = 92, 32, cw - 92, ch - 108
    draw.rounded_rectangle([lx0, ly0, lx1, ly1], radius=36, fill=(22, 30, 24, 255), outline=(140, 168, 146, 255), width=3)
    # Webcam dot
    draw.ellipse([cw // 2 - 7, ly0 + 14, cw // 2 + 7, ly0 + 28], fill=(64, 84, 70, 255))

    # Inner browser viewport
    vx0, vy0, vx1, vy1 = lx0 + 28, ly0 + 40, lx1 - 28, ly1 - 26
    vw, vh = vx1 - vx0, vy1 - vy0
    screen = Image.new("RGBA", (vw, vh), (249, 250, 246, 255))
    sd_scr = ImageDraw.Draw(screen)

    f_brand = _load_ttf(font_dir, "bold", 24)
    f_nav = _load_ttf(font_dir, "medium", 19)
    f_nav_b = _load_ttf(font_dir, "bold", 19)
    f_h1 = _load_ttf(font_dir, "bold", 28)
    f_sub = _load_ttf(font_dir, "regular", 18)
    f_kpi_num = _load_ttf(font_dir, "bold", 40)
    f_kpi_lbl = _load_ttf(font_dir, "semibold", 18)
    f_chip = _load_ttf(font_dir, "bold", 16)

    # Browser Chrome Bar
    sd_scr.rectangle([0, 0, vw, 48], fill=(238, 244, 239, 255))
    for i, dot_col in enumerate(((239, 68, 68), (245, 158, 11), (34, 197, 94))):
        dx = 24 + i * 24
        sd_scr.ellipse([dx, 17, dx + 14, 31], fill=dot_col + (255,))
    sd_scr.rounded_rectangle([120, 9, vw - 180, 39], radius=14, fill=(255, 255, 255, 255), outline=(210, 224, 212, 255), width=1)
    sd_scr.text((140, 14), nfc("localhost:5174/admin · PTC1 Classic Monochrome Editorial"), font=f_chip, fill=RGB_MUTED + (255,))
    sd_scr.rounded_rectangle([vw - 160, 9, vw - 20, 39], radius=14, fill=RGB_FOREST + (255,))
    sd_scr.text((vw - 144, 14), nfc("RBAC Admin"), font=f_chip, fill=RGB_LIME + (255,))

    # Left Sidebar (Obsidian Deep Pine)
    side_w = 276
    sd_scr.rectangle([0, 48, side_w, vh], fill=RGB_FOREST_DARK + (255,))
    sd_scr.text((26, 74), nfc("PTC1 ADMIN"), font=f_brand, fill=RGB_LIME + (255,))
    sd_scr.text((26, 108), nfc("Vue 3 + TypeScript"), font=f_chip, fill=(170, 206, 180, 255))

    nav_items = [
        ("Tổng quan KPI", True),
        ("Quán ăn · 205", False),
        ("Thực đơn · 768", False),
        ("Nguyên liệu · 211", False),
        ("Luật CARS · 16", False),
        ("Thời tiết · 15", False),
        ("Chứng nhận · 307", False),
        ("Đánh giá & Báo cáo", False),
        ("Tài khoản · RBAC", False),
    ]
    ny = 158
    for label, active in nav_items:
        if active:
            sd_scr.rounded_rectangle([16, ny, side_w - 16, ny + 48], radius=12, fill=RGB_LIME + (255,))
            sd_scr.text((34, ny + 12), nfc(label), font=f_nav_b, fill=RGB_FOREST_DARK + (255,))
        else:
            sd_scr.text((34, ny + 12), nfc(label), font=f_nav, fill=(225, 240, 228, 255))
        ny += 56

    # Main Content Area
    mx = side_w + 32
    sd_scr.text((mx, 72), nfc("Bảng điều khiển Quản trị Hệ sinh thái PTC1"), font=f_h1, fill=RGB_INK + (255,))
    sd_scr.text((mx, 110), nfc("Dữ liệu thực địa Gia Lâm · Đồng bộ phiên auth_session & 82 API endpoints"), font=f_sub, fill=RGB_MUTED + (255,))

    # 4 KPI Cards Row
    kpis = [
        ("205", "Quán ăn Gia Lâm", RGB_MINT_SOFT, RGB_FOREST_DARK),
        ("768", "Món ăn chuẩn hóa", RGB_WHITE, RGB_INK),
        ("211", "Nguyên liệu & Dị ứng", RGB_AMBER_BG, RGB_AMBER_INK),
        ("307", "Ảnh ATTP / HACCP", RGB_LIME, RGB_FOREST_DARK),
    ]
    kw = (vw - mx - 32 - 3 * 20) // 4
    ky = 160
    for idx, (num, lbl, bg, fg) in enumerate(kpis):
        kx0 = mx + idx * (kw + 20)
        sd_scr.rounded_rectangle([kx0, ky, kx0 + kw, ky + 132], radius=18, fill=bg + (255,), outline=RGB_SAGE_LINE + (255,), width=2)
        sd_scr.text((kx0 + 22, ky + 20), num, font=f_kpi_num, fill=fg + (255,))
        sd_scr.text((kx0 + 22, ky + 82), nfc(lbl), font=f_kpi_lbl, fill=fg + (255,))

    # Bottom 2 Panels: Chart.js Distribution (left) & Leaflet + Context Rules (right)
    py = 318
    pw = (vw - mx - 32 - 24) // 2
    ph = vh - py - 28
    # Left panel: Chart.js bar preview
    sd_scr.rounded_rectangle([mx, py, mx + pw, py + ph], radius=20, fill=RGB_WHITE + (255,), outline=RGB_SAGE_LINE + (255,), width=2)
    sd_scr.text((mx + 24, py + 22), nfc("Phân bố Nhóm món & Độ phủ Minh chứng"), font=f_nav_b, fill=RGB_INK + (255,))
    sd_scr.text((mx + 24, py + 52), nfc("Chart.js · 11 danh mục · 204/205 quán có chứng nhận"), font=f_chip, fill=RGB_MUTED + (255,))

    bars = [
        ("Cơm & Bún", 0.86, RGB_FOREST),
        ("Lẩu & Nướng", 0.72, RGB_FOREST_MID),
        ("Đồ uống", 0.64, RGB_EMERALD),
        ("Ăn vặt", 0.58, RGB_LIME_DEEP),
        ("Chay / Healthy", 0.44, RGB_FOREST),
    ]
    by = py + 106
    for b_lbl, frac, col in bars:
        sd_scr.text((mx + 24, by + 6), nfc(b_lbl), font=f_chip, fill=RGB_INK + (255,))
        bar_left = mx + 175
        bar_max = pw - 215
        sd_scr.rounded_rectangle([bar_left, by + 4, bar_left + bar_max, by + 32], radius=12, fill=(235, 244, 237, 255))
        sd_scr.rounded_rectangle([bar_left, by + 4, bar_left + int(bar_max * frac), by + 32], radius=12, fill=col + (255,))
        by += 62

    # Right panel: Leaflet + Context Rules status
    rx0 = mx + pw + 24
    sd_scr.rounded_rectangle([rx0, py, rx0 + pw, py + ph], radius=20, fill=RGB_WHITE + (255,), outline=RGB_SAGE_LINE + (255,), width=2)
    sd_scr.text((rx0 + 24, py + 22), nfc("Bản đồ Leaflet & Ma trận 16 Luật CARS"), font=f_nav_b, fill=RGB_INK + (255,))
    sd_scr.text((rx0 + 24, py + 52), nfc("Tọa độ WGS84 · Tinh chỉnh ngưỡng nhiệt độ trực tiếp"), font=f_chip, fill=RGB_MUTED + (255,))

    # Stylized Leaflet mini map inside right panel
    map_y0 = py + 94
    map_y1 = py + 270
    sd_scr.rounded_rectangle([rx0 + 24, map_y0, rx0 + pw - 24, map_y1], radius=16, fill=(224, 240, 228, 255), outline=RGB_SAGE_LINE + (255,), width=2)
    # Road grid lines
    sd_scr.line([(rx0 + 40, map_y0 + 50), (rx0 + pw - 40, map_y0 + 120)], fill=(255, 255, 255, 255), width=8)
    sd_scr.line([(rx0 + 140, map_y0 + 16), (rx0 + 240, map_y1 - 12)], fill=(255, 255, 255, 255), width=6)
    for px, py_dot, pin_col in ((110, 48, RGB_FOREST), (220, 96, RGB_EMERALD), (330, 62, (220, 38, 38)), (410, 128, RGB_FOREST)):
        sd_scr.ellipse([rx0 + px - 10, map_y0 + py_dot - 10, rx0 + px + 10, map_y0 + py_dot + 10], fill=pin_col + (255,), outline=(255, 255, 255, 255), width=3)

    # Active context rules list
    rules = [
        ("Mưa lạnh < 18°C", "Ưu tiên món nước nóng, lẩu", RGB_MINT_SOFT),
        ("Nắng gắt >= 34°C", "Tăng điểm giải nhiệt, ít dầu", RGB_AMBER_BG),
        ("Nồm ẩm > 88%", "Giảm đồ chiên rán nhiều mỡ", RGB_MINT_SOFT),
    ]
    ry = map_y1 + 20
    for r_name, r_desc, r_bg in rules:
        sd_scr.rounded_rectangle([rx0 + 24, ry, rx0 + pw - 24, ry + 48], radius=12, fill=r_bg + (255,))
        sd_scr.text((rx0 + 40, ry + 13), nfc(f"{r_name}  ·  {r_desc}"), font=f_chip, fill=RGB_FOREST_DARK + (255,))
        ry += 58

    scr_mask = _rounded_mask((vw, vh), radius=18)
    canvas.paste(screen, (vx0, vy0), scr_mask)

    # Laptop Base Lip
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([24, ch - 106, cw - 24, ch - 62], radius=18, fill=(214, 224, 217, 255), outline=(170, 186, 174, 255), width=2)
    draw.rounded_rectangle([cw // 2 - 120, ch - 106, cw // 2 + 120, ch - 88], radius=8, fill=(170, 186, 174, 255))

    canvas.save(out_path, format="PNG")
    return out_path


# ==============================================================================
# PYTHON-PPTX VECTOR & TYPOGRAPHY PRIMITIVES
# ==============================================================================


def _disable_shadow(shape) -> None:
    """Remove PowerPoint default shape shadow so cards render flat and modern."""
    sp_pr = shape._element.spPr
    for child in list(sp_pr):
        if child.tag.endswith("effectLst"):
            sp_pr.remove(child)
    sp_pr.append(OxmlElement("a:effectLst"))


def set_slide_bg(slide, color: RGBColor) -> None:
    """Fill the entire slide background with a solid RGB color."""
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_oval(slide, x_in: float, y_in: float, w_in: float, h_in: float, fill_color: RGBColor, line_color: Optional[RGBColor] = None, line_pt: float = 1.0):
    """Add a clean geometric oval/circle shape without shadow."""
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    if line_color is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line_color
        sh.line.width = Pt(line_pt)
    _disable_shadow(sh)
    return sh


def add_card(
    slide,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    *,
    fill_color: RGBColor = C_WHITE,
    border_color: Optional[RGBColor] = C_SAGE_LINE,
    border_pt: float = 1.25,
    rounded: bool = True,
    corner_adj: float = 0.06,
):
    """Add a Canva-style rounded card or crisp flat rectangle."""
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(shape_type, Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    if rounded and len(sh.adjustments) > 0:
        sh.adjustments[0] = corner_adj
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    if border_color is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border_color
        sh.line.width = Pt(border_pt)
    _disable_shadow(sh)
    return sh


def add_textbox(
    slide,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    text: str,
    *,
    size_pt: float = 18.0,
    color: RGBColor = C_INK,
    bold: bool = False,
    italic: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.18,
    margin_lr_in: float = 0.04,
    margin_tb_in: float = 0.02,
    font_name: str = PPTX_FONT,
):
    """Add an NFC-normalized Vietnamese textbox with explicit typography and margins."""
    tb = slide.shapes.add_textbox(Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(margin_lr_in)
    tf.margin_right = Inches(margin_lr_in)
    tf.margin_top = Inches(margin_tb_in)
    tf.margin_bottom = Inches(margin_tb_in)

    lines = nfc(text).split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line
        run.font.name = font_name
        run.font.size = Pt(size_pt)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
        if run._r.rPr is not None:
            run._r.rPr.set("lang", "vi-VN")
    return tb


def add_pill(
    slide,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    text: str,
    *,
    fill_color: RGBColor = C_LIME,
    text_color: RGBColor = C_FOREST_DARK,
    border_color: Optional[RGBColor] = None,
    size_pt: float = 14.5,
    bold: bool = True,
):
    """Add a rounded Canva pill badge with centered single-line label."""
    sh = add_card(
        slide,
        x_in,
        y_in,
        w_in,
        h_in,
        fill_color=fill_color,
        border_color=border_color,
        border_pt=1.0,
        rounded=True,
        corner_adj=0.5,
    )
    add_textbox(
        slide,
        x_in + 0.08,
        y_in,
        w_in - 0.16,
        h_in,
        text,
        size_pt=size_pt,
        color=text_color,
        bold=bold,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        margin_lr_in=0.0,
        margin_tb_in=0.0,
    )
    return sh


def add_slide_chrome(
    slide,
    slide_num: int,
    kicker: str,
    title: str,
    subtitle: str = "",
    *,
    bg_color: RGBColor = C_CREAM,
) -> float:
    """Apply consistent Canva background, subtle organic circles, header bar, and title.

    Returns the recommended Y coordinate (in inches) where main slide content begins.
    """
    set_slide_bg(slide, bg_color)
    # Subtle off-canvas organic circles in Canva style (clipped safely by slide viewport)
    add_oval(slide, 17.6, -1.4, 4.2, 4.2, C_MINT_SOFT)
    add_oval(slide, -1.6, 8.9, 3.8, 3.8, C_MINT_SOFT)

    # Top bar: Kicker pill (auto-sized to fit 1 line) + Team badge + Slide number
    kicker_txt = nfc(kicker.upper())
    kicker_w = max(3.25, min(5.40, 0.75 + len(kicker_txt) * 0.115))
    add_pill(
        slide,
        0.95,
        0.58,
        kicker_w,
        0.44,
        kicker_txt,
        fill_color=C_LIME,
        text_color=C_FOREST_DARK,
        size_pt=13.5,
    )
    add_textbox(
        slide,
        0.95 + kicker_w + 0.25,
        0.60,
        5.50,
        0.40,
        "PTC1 · Nhóm 30 — K68CNTTD · VNUA",
        size_pt=14.5,
        color=C_MUTED,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_pill(
        slide,
        17.85,
        0.58,
        1.20,
        0.44,
        f"{slide_num:02d} / {TOTAL_SLIDES:02d}",
        fill_color=C_MINT,
        text_color=C_FOREST_DARK,
        size_pt=13.5,
    )

    add_textbox(
        slide,
        0.95,
        1.16,
        18.10,
        0.82,
        title,
        size_pt=38.0,
        color=C_FOREST_DARK,
        bold=True,
        line_spacing=1.08,
    )
    if subtitle:
        add_textbox(
            slide,
            0.95,
            1.96,
            17.60,
            0.48,
            subtitle,
            size_pt=18.5,
            color=C_MUTED,
            line_spacing=1.18,
        )
        return 2.62
    return 2.18


def add_numbered_card(
    slide,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    num_label: str,
    heading: str,
    body: str,
    *,
    card_fill: RGBColor = C_WHITE,
    badge_fill: RGBColor = C_FOREST,
    badge_text: RGBColor = C_LIME,
    border_color: Optional[RGBColor] = C_SAGE_LINE,
) -> None:
    """Render a clean Canva feature/step card with a circular/pill number badge."""
    add_card(slide, x_in, y_in, w_in, h_in, fill_color=card_fill, border_color=border_color, corner_adj=0.08)
    badge_sz = 0.56
    add_oval(slide, x_in + 0.28, y_in + 0.28, badge_sz, badge_sz, badge_fill)
    add_textbox(
        slide,
        x_in + 0.28,
        y_in + 0.28,
        badge_sz,
        badge_sz,
        num_label,
        size_pt=16.5,
        color=badge_text,
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        margin_lr_in=0.0,
        margin_tb_in=0.0,
    )
    add_textbox(
        slide,
        x_in + 1.00,
        y_in + 0.25,
        w_in - 1.28,
        0.46,
        heading,
        size_pt=21.0,
        color=C_FOREST_DARK,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_textbox(
        slide,
        x_in + 1.00,
        y_in + 0.74,
        w_in - 1.28,
        h_in - 0.94,
        body,
        size_pt=16.5,
        color=C_MUTED,
        line_spacing=1.22,
    )


def add_stat_card(
    slide,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    value: str,
    title: str,
    detail: str,
    *,
    fill_color: RGBColor = C_WHITE,
    value_color: RGBColor = C_FOREST,
    title_color: RGBColor = C_INK,
    detail_color: RGBColor = C_MUTED,
    border_color: Optional[RGBColor] = C_SAGE_LINE,
) -> None:
    """Render a bold metric KPI card."""
    add_card(slide, x_in, y_in, w_in, h_in, fill_color=fill_color, border_color=border_color, corner_adj=0.10)
    add_textbox(
        slide,
        x_in + 0.28,
        y_in + 0.20,
        w_in - 0.56,
        0.74,
        value,
        size_pt=40.0,
        color=value_color,
        bold=True,
        line_spacing=1.0,
    )
    add_textbox(
        slide,
        x_in + 0.28,
        y_in + 0.96,
        w_in - 0.56,
        0.38,
        title,
        size_pt=18.5,
        color=title_color,
        bold=True,
    )
    add_textbox(
        slide,
        x_in + 0.28,
        y_in + 1.34,
        w_in - 0.56,
        h_in - 1.50,
        detail,
        size_pt=15.0,
        color=detail_color,
        line_spacing=1.18,
    )


def add_picture_fitted(slide, img_path: Path, x_in: float, y_in: float, w_in: Optional[float] = None, h_in: Optional[float] = None):
    """Insert an image preserving exact aspect ratio when one dimension is specified."""
    with Image.open(img_path) as im:
        iw, ih = im.size
    if w_in is not None and h_in is None:
        calc_h = w_in * (ih / iw)
        return slide.shapes.add_picture(str(img_path), Inches(x_in), Inches(y_in), width=Inches(w_in), height=Inches(calc_h))
    if h_in is not None and w_in is None:
        calc_w = h_in * (iw / ih)
        return slide.shapes.add_picture(str(img_path), Inches(x_in), Inches(y_in), width=Inches(calc_w), height=Inches(h_in))
    if w_in is not None and h_in is not None:
        return slide.shapes.add_picture(str(img_path), Inches(x_in), Inches(y_in), width=Inches(w_in), height=Inches(h_in))
    raise ValueError("Provide at least one of w_in or h_in.")


def set_notes(slide, text: str) -> None:
    """Attach presenter speaker notes in NFC Vietnamese."""
    slide.notes_slide.notes_text_frame.text = nfc(text)


# ==============================================================================
# 12 SLIDE BUILDERS (APPROACH A: CANVA EDITORIAL VECTOR + MOCKUPS)
# ==============================================================================


def build_slide_01_cover(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 1: Asymmetric Canva pitch-deck cover with hero metrics and upright dual phones."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_CREAM)

    # Organic decorative circles on left canvas
    add_oval(slide, -1.8, -1.6, 5.2, 5.2, C_MINT_SOFT)
    add_oval(slide, 0.7, 9.1, 3.0, 3.0, C_MINT)

    # Right hero panel (Deep Forest)
    add_card(slide, 11.45, 0.45, 8.10, 10.35, fill_color=C_FOREST_DARK, border_color=None, corner_adj=0.05)
    add_oval(slide, 12.25, 1.35, 6.50, 6.50, C_FOREST)
    add_oval(slide, 14.30, 3.60, 4.40, 4.40, C_FOREST_MID)

    # Dual upright phone mockups inside right hero panel
    add_picture_fitted(slide, assets.phone_map_clean, 15.20, 2.05, h_in=7.55)
    add_picture_fitted(slide, assets.phone_home_clean, 12.15, 1.05, h_in=8.70)

    # Left Hero Copy
    add_pill(slide, 1.05, 1.00, 4.75, 0.52, "BẢO VỆ ĐỒ ÁN · NHÓM 30 — K68CNTTD", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=14.5)
    add_textbox(
        slide,
        1.05,
        1.78,
        9.80,
        2.50,
        "PTC1\nFood Map",
        size_pt=78.0,
        color=C_FOREST_DARK,
        bold=True,
        line_spacing=0.98,
    )
    add_textbox(
        slide,
        1.05,
        4.60,
        9.60,
        1.30,
        "Hệ thống gợi ý ẩm thực thông minh theo thời tiết thực, vị trí không gian PostGIS và thể trạng dinh dưỡng tại Gia Lâm – VNUA.",
        size_pt=22.5,
        color=C_MUTED,
        line_spacing=1.25,
    )

    # 3 Hero Metric Pills
    metrics = [
        ("205", "Quán ăn thực địa"),
        ("768", "Món ăn chuẩn hóa"),
        ("15", "Nhãn thời tiết CARS"),
    ]
    for idx, (num, lbl) in enumerate(metrics):
        mx = 1.05 + idx * 3.25
        add_card(slide, mx, 6.20, 3.00, 1.65, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.12)
        add_textbox(slide, mx + 0.24, 6.36, 2.52, 0.72, num, size_pt=38.0, color=C_FOREST, bold=True)
        add_textbox(slide, mx + 0.24, 7.12, 2.52, 0.55, lbl, size_pt=16.5, color=C_MUTED, bold=True)

    # Bottom Presenter Strip
    add_card(slide, 1.05, 8.45, 9.60, 1.45, fill_color=C_MINT_SOFT, border_color=C_SAGE_LINE, corner_adj=0.14)
    add_textbox(
        slide,
        1.35,
        8.64,
        9.00,
        0.42,
        "Khoa Công nghệ Thông tin · Học viện Nông nghiệp Việt Nam (VNUA)",
        size_pt=17.5,
        color=C_FOREST_DARK,
        bold=True,
    )
    add_textbox(
        slide,
        1.35,
        9.10,
        9.00,
        0.60,
        "Thành viên: Nguyễn Xuân Lộc (NT) · Lương Đức Mạnh · Lại Hoàng Thành · Trần Văn Thành · Vũ Thị Mai Lan",
        size_pt=15.5,
        color=C_MUTED,
    )
    set_notes(
        slide,
        "Slide 1 (Mở đầu - TV1): Xin chào Hội đồng. Nhóm 30 trình bày đề tài PTC1 Food Map — hệ thống gợi ý quán ăn thông minh tại Gia Lâm – VNUA theo thời tiết thực, vị trí PostGIS và thể trạng cá nhân.",
    )


def build_slide_02_problem(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 2: Problem statement & Gia Lâm – VNUA field scope."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        2,
        "Đặt vấn đề & Phạm vi",
        "Bài toán Chọn món tại Gia Lâm – VNUA",
        "Hơn 30.000 sinh viên và cư dân cần tìm quán ăn tại chỗ nhanh, hợp túi tiền, thời tiết và an toàn sức khỏe.",
    )

    # Left Forest Panel with 3 stacked field-scope rings/cards
    add_card(slide, 0.95, y0, 6.45, 7.95, fill_color=C_FOREST_DARK, border_color=None, corner_adj=0.06)
    add_textbox(slide, 1.35, y0 + 0.38, 5.65, 0.48, "QUY MÔ THỰC ĐỊA GIA LÂM", size_pt=15.5, color=C_LIME, bold=True)
    scope_cards = [
        ("30.000+", "Sinh viên & cư dân VNUA", "Nhu cầu ăn tại quán mỗi ngày cao quanh Trâu Quỳ – Gia Lâm.", C_FOREST),
        ("205", "Cơ sở quán ăn khảo sát", "131 quán có ảnh mặt tiền thật · 204 quán có minh chứng ATTP/PCCC.", C_FOREST_MID),
        ("768", "Món ăn & 211 nguyên liệu", "100% gắn thẻ nguyên liệu, độ cay, mức giá và chỉ số calo.", C_FOREST),
    ]
    for idx, (num, title, desc, fill_c) in enumerate(scope_cards):
        cy = y0 + 1.05 + idx * 2.20
        add_card(slide, 1.32, cy, 5.70, 1.92, fill_color=fill_c, border_color=C_FOREST_MID, corner_adj=0.10)
        add_textbox(slide, 1.60, cy + 0.18, 2.30, 0.78, num, size_pt=40.0, color=C_LIME, bold=True)
        add_textbox(slide, 1.60, cy + 0.96, 5.10, 0.38, title, size_pt=19.0, color=C_WHITE, bold=True)
        add_textbox(slide, 1.60, cy + 1.34, 5.10, 0.48, desc, size_pt=14.5, color=C_MINT)

    # Right Top: Pain Point Banner
    add_card(slide, 7.80, y0, 11.25, 2.75, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.08)
    add_pill(slide, 8.15, y0 + 0.28, 3.80, 0.42, "HẠN CHẾ ỨNG DỤNG HIỆN HÀNH", fill_color=C_ROSE_BG, text_color=C_ROSE_INK, size_pt=13.0)
    add_textbox(
        slide,
        8.15,
        y0 + 0.84,
        10.55,
        0.50,
        "Nền tảng giao đồ ăn chưa tối ưu trải nghiệm ăn tại quán",
        size_pt=22.5,
        color=C_FOREST_DARK,
        bold=True,
    )
    add_textbox(
        slide,
        8.15,
        y0 + 1.46,
        10.55,
        1.10,
        "• Chiết khấu & phí ship cao (20–30%), đẩy giá bữa ăn của sinh viên.\n"
        "• Xếp hạng cứng theo lượt bán, bỏ qua thời tiết (nắng gắt, mưa lạnh, nồm ẩm), dị ứng và mục tiêu BMI.",
        size_pt=17.2,
        color=C_MUTED,
        line_spacing=1.28,
    )

    # Right Bottom: 3 Solution Pillars
    pillars = [
        ("01", "15 Nhãn thời tiết", "Kết nối Open-Meteo theo giờ & 16 luật ngữ cảnh ưu tiên món hợp nắng, mưa, nồm ẩm.", C_MINT_SOFT, C_FOREST),
        ("02", "Không gian PostGIS", "Lọc quán đang mở còn >= 30 phút quanh bán kính 5–15 km với chỉ mục GiST tốc độ cao.", C_WHITE, C_EMERALD),
        ("03", "An toàn & BMI", "Lọc cứng dị ứng 3 lớp, tính TDEE cá nhân và hiển thị minh chứng ATTP/HACCP từng quán.", C_AMBER_BG, C_AMBER_INK),
    ]
    pw = 3.55
    for idx, (num, heading, desc, card_bg, badge_bg) in enumerate(pillars):
        px = 7.80 + idx * (pw + 0.30)
        py = y0 + 3.05
        add_card(slide, px, py, pw, 4.90, fill_color=card_bg, border_color=C_SAGE_LINE, corner_adj=0.08)
        add_oval(slide, px + 0.30, py + 0.35, 0.72, 0.72, badge_bg)
        add_textbox(
            slide,
            px + 0.30,
            py + 0.35,
            0.72,
            0.72,
            num,
            size_pt=18.5,
            color=C_WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.MIDDLE,
            margin_lr_in=0.0,
            margin_tb_in=0.0,
        )
        add_textbox(slide, px + 0.30, py + 1.32, pw - 0.60, 0.65, heading, size_pt=22.0, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, px + 0.30, py + 2.05, pw - 0.60, 2.50, desc, size_pt=17.5, color=C_INK, line_spacing=1.28)

    set_notes(
        slide,
        "Slide 2 (TV1): Tại khu vực Gia Lâm – VNUA có hơn 30.000 sinh viên nhưng các app giao đồ ăn thu phí cao và gợi ý thiếu ngữ cảnh. PTC1 giải quyết bằng 3 trụ cột: 15 nhãn thời tiết, truy vấn không gian PostGIS và lọc dị ứng/BMI.",
    )


def build_slide_03_architecture(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 3: 3-Tier System Architecture with full-width upright diagram."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        3,
        "Kiến trúc Hệ thống",
        "Kiến trúc 3 Tầng PTC1 · Đồng bộ REST API v1",
        "Tách biệt rõ tầng trình diễn Mobile/Web, tầng nghiệp vụ FastAPI + CARS và tầng lưu trữ không gian PostGIS.",
    )

    # Full-width upright Architecture Diagram Card sized cleanly above the 3 tier cards
    add_picture_fitted(slide, assets.card_arch, 1.13, y0, h_in=4.56)

    # 3 Bottom Tier Cards
    tiers = [
        (
            "TẦNG 1",
            "Mobile Flutter (Thực khách)",
            "• Nền thời tiết GLSL 60 FPS & dự báo 12 giờ\n• Khảo sát BMI/TDEE 3 bước & Gacha AI\n• Bản đồ Google Raster/OSM & đánh giá sao",
            C_MINT_SOFT,
            C_FOREST,
        ),
        (
            "TẦNG 2",
            "Backend FastAPI & Bộ não CARS",
            "• 82 REST API endpoints chuẩn hóa (/api/v1)\n• Xác thực phiên auth_session & phân quyền RBAC\n• Tích hợp Open-Meteo & chỉ đường OSRM proxy",
            C_WHITE,
            C_EMERALD,
        ),
        (
            "TẦNG 3",
            "PostGIS & Web Admin Vue 3",
            "• PostgreSQL 14 + PostGIS 3.6 (25 bảng 3NF)\n• Cổng quản trị Vue 3 + TypeScript (10 màn hình)\n• Lưu trữ ảnh Cloudinary CDN (+ fallback /uploads)",
            C_WHITE,
            C_FOREST_DARK,
        ),
    ]
    cw = 5.80
    for idx, (tag, heading, body, fill_c, badge_c) in enumerate(tiers):
        cx = 0.95 + idx * (cw + 0.35)
        cy = 7.42
        add_card(slide, cx, cy, cw, 3.25, fill_color=fill_c, border_color=C_SAGE_LINE, corner_adj=0.08)
        add_pill(slide, cx + 0.30, cy + 0.28, 1.35, 0.38, tag, fill_color=badge_c, text_color=C_WHITE, size_pt=13.0)
        add_textbox(slide, cx + 0.30, cy + 0.78, cw - 0.60, 0.48, heading, size_pt=21.0, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, cx + 0.30, cy + 1.32, cw - 0.60, 1.72, body, size_pt=16.0, color=C_MUTED, line_spacing=1.28)

    set_notes(
        slide,
        "Slide 3 (TV2): Hệ thống vận hành theo kiến trúc 3 tầng: Mobile Flutter ở tầng khách hàng, Backend FastAPI với 82 API và RBAC ở tầng xử lý trung tâm, cùng PostgreSQL/PostGIS và cổng quản trị Vue 3 ở tầng dữ liệu.",
    )


def build_slide_04_database(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 4: PostGIS 3NF Database & Field Data with crisp upright ERD."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        4,
        "Cơ sở dữ liệu & Thực địa",
        "CSDL PostGIS 25 Bảng 3NF & Dữ liệu Thực địa",
        "Chuẩn hóa hệ tọa độ WGS84 với chỉ mục không gian GiST (ST_DWithin) và bộ dữ liệu khảo sát trực tiếp tại Gia Lâm.",
    )

    # Left: Upright large ERD Diagram Card
    add_picture_fitted(slide, assets.card_erd, 0.95, y0, w_in=10.60)
    add_pill(
        slide,
        1.15,
        9.96,
        10.20,
        0.54,
        "Chỉ mục GiST · ST_DWithin / ST_Distance (WGS84) · Selectinload / Joinedload chống truy vấn N+1",
        fill_color=C_FOREST_DARK,
        text_color=C_LIME,
        size_pt=15.0,
    )

    # Right: 2x2 Field Data KPI Cards + Bottom Security/Schema Highlight
    kpis = [
        ("205", "Quán ăn Gia Lâm", "131 ảnh mặt tiền thật\n204 quán có giấy phép", C_MINT_SOFT, C_FOREST),
        ("768", "Món ăn chuẩn hóa", "100% gắn thẻ nguyên liệu\nvà nhóm dị ứng", C_WHITE, C_EMERALD),
        ("211", "Nguyên liệu & Dị ứng", "Lọc cứng 3 lớp tránh\nthực phẩm kiêng kỵ", C_WHITE, C_FOREST_DARK),
        ("307", "Ảnh ATTP / HACCP", "Lưu WebP riêng từng quán\nđồng bộ ngay lên Mobile", C_LIME, C_FOREST_DARK),
    ]
    kw = 3.58
    kh = 2.58
    for idx, (val, title, desc, fill_c, val_c) in enumerate(kpis):
        col = idx % 2
        row = idx // 2
        kx = 11.80 + col * (kw + 0.30)
        ky = y0 + row * (kh + 0.26)
        add_stat_card(slide, kx, ky, kw, kh, val, title, desc, fill_color=fill_c, value_color=val_c)

    # Bottom Right Summary Card
    add_card(slide, 11.80, y0 + 5.68, 7.46, 2.26, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.08)
    add_textbox(slide, 12.10, y0 + 5.84, 6.86, 0.42, "Các bảng trọng tâm & Dữ liệu thời tiết", size_pt=19.5, color=C_FOREST_DARK, bold=True)
    add_textbox(
        slide,
        12.10,
        y0 + 6.30,
        6.86,
        1.48,
        "• Cốt lõi: users, auth_session, restaurants, dishes, opinions, user_history\n"
        "• Ngữ cảnh: 16 context_rules, 15 weather_labels, 96.000 mẫu thời tiết lịch sử",
        size_pt=15.5,
        color=C_MUTED,
        line_spacing=1.22,
    )

    set_notes(
        slide,
        "Slide 4 (TV2): CSDL gồm 25 bảng chuẩn hóa 3NF tích hợp PostGIS 3.6 với chỉ mục GiST. Bộ dữ liệu thực địa đạt 205 quán ăn, 768 món, 211 nguyên liệu và 307 ảnh minh chứng ATTP/HACCP.",
    )


def build_slide_05_cars(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 5: 4-Step CARS Recommendation Algorithm."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        5,
        "Thuật toán Gợi ý",
        "Bộ não CARS 4 Bước · Cá nhân hóa Theo Ngữ cảnh",
        "Kiến trúc module hóa (repository · context_builder · ranking · curated_hub) cân bằng độ chính xác và sự đa dạng.",
    )

    steps = [
        (
            "01",
            "Lọc cứng An toàn & Giờ mở cửa",
            "Loại tuyệt đối món chứa dị ứng 3 lớp, vượt độ cay hoặc sai chế độ ăn; giữ quán đang mở còn tối thiểu 30 phút.",
            C_WHITE,
            C_FOREST,
            C_LIME,
        ),
        (
            "02",
            "Chấm điểm Đa ngữ cảnh (Multi-Context)",
            "Tổng hợp trọng số từ 15 nhãn thời tiết, mùa nguyên liệu chính/phụ, mục tiêu BMI/TDEE và sở thích opinion.",
            C_MINT_SOFT,
            C_EMERALD,
            C_WHITE,
        ),
        (
            "03",
            "Phạt lặp lịch sử (Diversity Penalty)",
            "Áp dụng điểm phạt -6,0 đối với 10 quán người dùng vừa xem hoặc vừa chọn gần đây để tránh nhàm chán.",
            C_WHITE,
            C_FOREST_MID,
            C_WHITE,
        ),
        (
            "04",
            "Xoay vòng Xác suất Softmax (T = 18)",
            "Lấy mẫu ngẫu nhiên có kiểm soát trên Top 12 Hero và Top 15 Feed để mỗi lần tải lại đều tươi mới nhưng vẫn chuẩn gu.",
            C_LIME,
            C_FOREST_DARK,
            C_LIME,
        ),
    ]
    for idx, (num, heading, body, card_bg, badge_bg, badge_fg) in enumerate(steps):
        sy = y0 + idx * 1.98
        add_numbered_card(
            slide,
            0.95,
            sy,
            11.85,
            1.74,
            num,
            heading,
            body,
            card_fill=card_bg,
            badge_fill=badge_bg,
            badge_text=badge_fg,
        )

    # Right showcase panel with upright Home screen
    add_card(slide, 13.25, y0, 5.80, 7.95, fill_color=C_FOREST_DARK, border_color=None, corner_adj=0.06)
    add_oval(slide, 13.85, y0 + 1.00, 4.60, 4.60, C_FOREST)
    add_picture_fitted(slide, assets.phone_home, 14.35, y0 + 0.35, h_in=7.25)

    set_notes(
        slide,
        "Slide 5 (TV3): Thuật toán CARS chạy qua 4 bước tuần tự: lọc cứng an toàn dị ứng và giờ mở cửa, chấm điểm đa ngữ cảnh thời tiết/mùa/BMI, phạt lặp -6,0 điểm với 10 quán gần nhất và xoay vòng Softmax Top 12/15 ở nhiệt độ T=18.",
    )


def build_slide_06_rules_fallback(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 6: Context Rules, Multi-Layer Fallback & Session RBAC Security."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        6,
        "Độ tin cậy & Bảo mật",
        "Luật Ngữ cảnh, Fallback Đa tầng & Bảo mật RBAC",
        "Đảm bảo hệ thống luôn trả về kết quả hợp lệ ngay cả khi API ngoài gián đoạn hoặc GPS lệch vùng.",
    )

    # Right upright Explore phone panel
    add_card(slide, 13.25, y0, 5.80, 7.95, fill_color=C_MINT, border_color=C_SAGE_LINE, corner_adj=0.06)
    add_oval(slide, 13.95, y0 + 1.15, 4.40, 4.40, C_LIME)
    add_picture_fitted(slide, assets.phone_explore, 14.35, y0 + 0.35, h_in=7.25)

    # Left 2x2 Matrix Cards
    cards = [
        (
            "LUẬT ĐỘNG",
            "16 Luật context_rules trên Web",
            "Admin tùy chỉnh ngưỡng nhiệt độ, độ ẩm, buổi ăn và tag món ăn trực tiếp qua giao diện Web Admin mà không cần sửa mã nguồn.",
            C_WHITE,
            C_FOREST,
            C_LIME,
        ),
        (
            "DỰ PHÒNG THỜI TIẾT & GIÁ",
            "Fallback Open-Meteo & Ngân sách",
            "Lỗi Open-Meteo tự chuyển sang OpenWeatherMap; tách riêng ngân sách mỗi bữa và trần giá Bữa ăn tiết kiệm (20k–30k).",
            C_MINT_SOFT,
            C_EMERALD,
            C_WHITE,
        ),
        (
            "DỰ PHÒNG GPS & GIỜ MỞ",
            "Fallback Tâm HVNN & Quán đóng",
            "Tọa độ GPS lệch > 50 km tự quy về tâm Học viện Nông nghiệp; khi quán quanh đây đóng hết vẫn trả gợi ý tham khảo kèm nhãn.",
            C_WHITE,
            C_AMBER_BG,
            C_AMBER_INK,
        ),
        (
            "BẢO MẬT PHIÊN & PHÂN QUYỀN",
            "auth_session & RBAC (f0336f6)",
            "Lưu phiên đăng nhập bền vững trong PostgreSQL, kiểm soát quyền Admin/User đồng bộ trên 82 API, Web Admin và Mobile.",
            C_FOREST_DARK,
            C_LIME,
            C_FOREST_DARK,
        ),
    ]
    cw = 5.75
    ch = 3.82
    for idx, (pill_txt, heading, body, card_bg, pill_bg, pill_fg) in enumerate(cards):
        col = idx % 2
        row = idx // 2
        cx = 0.95 + col * (cw + 0.35)
        cy = y0 + row * (ch + 0.30)
        is_dark = card_bg == C_FOREST_DARK
        add_card(slide, cx, cy, cw, ch, fill_color=card_bg, border_color=None if is_dark else C_SAGE_LINE, corner_adj=0.08)
        add_pill(slide, cx + 0.30, cy + 0.32, 3.10, 0.40, pill_txt, fill_color=pill_bg, text_color=pill_fg, size_pt=12.5)
        add_textbox(
            slide,
            cx + 0.30,
            cy + 0.90,
            cw - 0.60,
            0.52,
            heading,
            size_pt=21.5,
            color=C_WHITE if is_dark else C_FOREST_DARK,
            bold=True,
        )
        add_textbox(
            slide,
            cx + 0.30,
            cy + 1.50,
            cw - 0.60,
            2.10,
            body,
            size_pt=16.8,
            color=C_MINT if is_dark else C_MUTED,
            line_spacing=1.28,
        )

    set_notes(
        slide,
        "Slide 6 (TV3): Ngoài 16 luật ngữ cảnh tùy biến, hệ thống có fallback đa tầng cho thời tiết, GPS và quán đóng cửa, đồng thời khóa chặt phân quyền RBAC và lưu phiên auth_session bền vững trong CSDL.",
    )


def build_slide_07_mobile(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 7: Mobile Flutter Flow, Onboarding BMI & Gacha AI."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        7,
        "Trải nghiệm Di động",
        "Ứng dụng Mobile Flutter · Cá nhân hóa Tức thì",
        "Thuần Tiếng Việt trực tiếp tại tầng UI, tối ưu hiệu năng APK profile trên Android và đầy đủ chế độ Khách.",
    )

    # Left Dual Upright Phones Panel
    add_card(slide, 0.95, y0, 9.55, 7.95, fill_color=C_MINT_SOFT, border_color=C_SAGE_LINE, corner_adj=0.06)
    add_oval(slide, 1.85, y0 + 1.15, 7.75, 5.60, C_MINT)
    add_picture_fitted(slide, assets.phone_onboarding, 1.65, y0 + 0.38, h_in=7.20)
    add_picture_fitted(slide, assets.phone_gacha, 5.85, y0 + 0.38, h_in=7.20)

    # Right 3 Feature Cards
    features = [
        (
            "01",
            "Khảo sát Thể chất 3 Bước & BMI/TDEE",
            "Người dùng chọn món ưa thích, nhập chiều cao/cân nặng/mục tiêu để tính BMI, BMR/TDEE tức thì; lưu độ cay và dị ứng vào bảng opinion.",
            C_WHITE,
            C_FOREST,
            C_LIME,
        ),
        (
            "02",
            "Chế độ Khách & Gacha 'Ăn gì cũng được'",
            "Khách vãng lai vẫn xem được gợi ý tài trợ và bản đồ; tính năng Gacha lắc chọn quán ngẫu nhiên có lọc ngân sách và dị ứng.",
            C_WHITE,
            C_EMERALD,
            C_WHITE,
        ),
        (
            "03",
            "Thẻ thời tiết GLSL 60 FPS & Nhắc bữa nền",
            "Shader bầu trời phản ánh mưa/nắng trực tiếp theo Open-Meteo 12 giờ, kết hợp WorkManager gửi thông báo nhắc bữa ngoài app.",
            C_LIME,
            C_FOREST_DARK,
            C_LIME,
        ),
    ]
    for idx, (num, heading, body, card_bg, badge_bg, badge_fg) in enumerate(features):
        fy = y0 + idx * 2.68
        add_numbered_card(slide, 10.90, fy, 8.15, 2.42, num, heading, body, card_fill=card_bg, badge_fill=badge_bg, badge_text=badge_fg)

    set_notes(
        slide,
        "Slide 7 (TV4): Trên Mobile Flutter, người dùng hoàn tất khảo sát 3 bước để tính BMI/TDEE, sử dụng Gacha chọn nhanh theo ngân sách, và nhận cảnh báo thời tiết 60 FPS kèm thông báo nhắc bữa chạy nền.",
    )


def build_slide_08_demo_weather(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 8: Live Demo 1 — Weather Switching & Real-Time CARS Re-Ranking."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        8,
        "Demo Trực tiếp 1 · Mobile",
        "Đổi Thời tiết Thực & Đảo chiều Xếp hạng CARS",
        "Minh họa trực tiếp sự thay đổi thứ hạng gợi ý khi thay đổi hồ sơ BMI và kịch bản thời tiết cực đoan.",
    )

    # Left 3-Step Storyboard
    steps = [
        (
            "BƯỚC 1",
            "Khảo sát Hồ sơ BMI 24,2 & Dị ứng Sữa",
            "• Thiết lập mục tiêu giảm cân & loại bỏ hoàn toàn món chứa Sữa.\n• Bảng opinion cập nhật ngay, hệ thống loại sạch trà sữa/kem.",
            C_WHITE,
            C_FOREST,
            C_LIME,
        ),
        (
            "BƯỚC 2",
            "Kịch bản Mưa lạnh 16°C (Buổi tối)",
            "• Kích hoạt luật mưa lạnh trong context_rules & category_weather_labels.\n• Top gợi ý ưu tiên lẩu, bún nóng, cháo và món nướng ấm bụng.",
            C_MINT_SOFT,
            C_EMERALD,
            C_WHITE,
        ),
        (
            "BƯỚC 3",
            "Kịch bản Nắng gắt 36,5°C (Buổi trưa)",
            "• Tải lại trang chủ — điểm CARS đảo chiều tức thì sang món nhẹ, giải nhiệt, ít dầu mỡ.\n• Thời gian phản hồi API duy trì dưới 75 ms.",
            C_AMBER_BG,
            C_AMBER_INK,
            C_WHITE,
        ),
    ]
    for idx, (tag, heading, body, card_bg, pill_bg, pill_fg) in enumerate(steps):
        sy = y0 + idx * 2.15
        add_card(slide, 0.95, sy, 11.80, 1.92, fill_color=card_bg, border_color=C_SAGE_LINE, corner_adj=0.08)
        add_pill(slide, 1.28, sy + 0.24, 1.45, 0.40, tag, fill_color=pill_bg, text_color=pill_fg, size_pt=13.0)
        add_textbox(slide, 2.92, sy + 0.22, 9.50, 0.46, heading, size_pt=21.0, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, 1.28, sy + 0.78, 11.15, 1.00, body, size_pt=16.5, color=C_INK, line_spacing=1.24)

    # Bottom Live Comparison Strip
    add_card(slide, 0.95, y0 + 6.55, 11.80, 1.40, fill_color=C_FOREST_DARK, border_color=None, corner_adj=0.10)
    add_textbox(
        slide,
        1.30,
        y0 + 6.72,
        11.10,
        0.38,
        "KIỂM CHỨNG THỰC NGHIỆM TRÊN MOBILE & API /api/v1/recommendations/contextual",
        size_pt=14.0,
        color=C_LIME,
        bold=True,
    )
    add_textbox(
        slide,
        1.30,
        y0 + 7.16,
        11.10,
        0.58,
        "Mưa lạnh 16°C  ➜  Lẩu / Bún cá / Đồ nướng   |   Nắng gắt 36,5°C  ➜  Cơm trộn / Salad / Giải nhiệt",
        size_pt=17.0,
        color=C_WHITE,
        bold=True,
    )

    # Right Upright Phone Showcase (Search + Home)
    add_card(slide, 13.15, y0, 5.90, 7.95, fill_color=C_FOREST, border_color=None, corner_adj=0.06)
    add_oval(slide, 13.85, y0 + 1.15, 4.50, 4.50, C_FOREST_MID)
    add_picture_fitted(slide, assets.phone_search, 14.30, y0 + 0.35, h_in=7.25)

    set_notes(
        slide,
        "Slide 8 (TV4 - Demo 1): Khi thao tác trực tiếp trên app, việc chọn dị ứng Sữa loại bỏ ngay đồ uống sữa; đổi thời tiết giả lập từ mưa lạnh 16 độ sang nắng gắt 36,5 độ làm thứ hạng gợi ý đảo chiều rõ rệt ngay khi tải lại.",
    )


def build_slide_09_demo_map(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 9: Live Demo 2 — Google Raster/OSM Map, OSRM Routing & ATTP Proofs."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        9,
        "Demo Trực tiếp 2 · Bản đồ & Chứng nhận",
        "Bản đồ Trực quan, Chỉ đường OSRM & ATTP",
        "Tích hợp lớp bản đồ sạch, proxy định tuyến 3 phương tiện qua Backend và minh chứng giấy phép từng quán.",
    )

    # Left 3 Feature Cards
    items = [
        (
            "01",
            "Bản đồ Google Raster & 11 Nhóm ghim",
            "Hiển thị ghim phân màu theo 11 nhóm ẩm thực kèm điểm sao, phân biệt quán đang đóng cửa (màu xám) và lọc bán kính 200 m – 2 km.",
            C_WHITE,
            C_FOREST,
            C_LIME,
        ),
        (
            "02",
            "Chỉ đường OSRM 3 Chế độ + Fallback",
            "Backend proxy gọi OSRM (Đi bộ, Xe máy 6,94 m/s, Ô tô) lưu cache 5 phút; mất mạng tự tính tuyến thẳng Haversine × 1,3 không treo UI.",
            C_MINT_SOFT,
            C_EMERALD,
            C_WHITE,
        ),
        (
            "03",
            "Minh chứng ATTP/HACCP & Đánh giá sao",
            "Ảnh giấy chứng nhận WebP riêng từng quán nằm ngay dưới thực đơn, hỗ trợ phóng to 2 ngón và đồng bộ sao đánh giá tức thì.",
            C_WHITE,
            C_FOREST_DARK,
            C_LIME,
        ),
    ]
    for idx, (num, heading, body, card_bg, badge_bg, badge_fg) in enumerate(items):
        iy = y0 + idx * 2.68
        add_numbered_card(slide, 0.95, iy, 8.20, 2.42, num, heading, body, card_fill=card_bg, badge_fill=badge_bg, badge_text=badge_fg)

    # Right Dual Upright Phones (Map OSRM Route + Detail ATTP Proofs)
    add_card(slide, 9.55, y0, 9.50, 7.95, fill_color=C_FOREST_DARK, border_color=None, corner_adj=0.06)
    add_oval(slide, 10.45, y0 + 1.05, 7.70, 5.80, C_FOREST)
    add_picture_fitted(slide, assets.phone_map_route, 10.20, y0 + 0.35, h_in=7.25)
    add_picture_fitted(slide, assets.phone_detail, 14.40, y0 + 0.35, h_in=7.25)

    set_notes(
        slide,
        "Slide 9 (TV4 - Demo 2): Trên tab Bản đồ, người dùng lọc bán kính quanh Trâu Quỳ, xem chỉ đường OSRM bằng xe máy với lộ trình rõ nét và kiểm tra trực tiếp ảnh chứng nhận ATTP/HACCP dưới thực đơn quán.",
    )


def build_slide_10_web_admin(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 10: Live Demo 3 — Web Admin Vue 3 + TypeScript with full Laptop UI mockup."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    y0 = add_slide_chrome(
        slide,
        10,
        "Demo Trực tiếp 3 · Web Admin",
        "Cổng Quản trị Web Admin Vue 3 + TypeScript",
        "Phong cách Classic Monochrome Editorial với 10 màn hình nghiệp vụ kiểm soát toàn bộ dữ liệu thực địa và tham số CARS.",
    )

    # Left Laptop Mockup
    add_picture_fitted(slide, assets.laptop_web_admin, 0.85, y0 + 0.15, w_in=11.35)

    # Right 3 Admin Pillar Cards
    pillars = [
        (
            "01",
            "Quản lý Quán, Món & Chứng nhận",
            "CRUD 205 quán ăn kèm ghim bản đồ Leaflet, quản lý 768 món ăn và tải ảnh minh chứng ATTP/PCCC riêng từng cơ sở.",
            C_WHITE,
            C_FOREST,
            C_LIME,
        ),
        (
            "02",
            "Cấu hình CARS, Ngữ cảnh & Thời tiết",
            "Tinh chỉnh trọng số cá nhân hóa, 16 luật context_rules, 15 nhãn thời tiết và 211 nguyên liệu / nhóm dị ứng theo thời gian thực.",
            C_MINT_SOFT,
            C_EMERALD,
            C_WHITE,
        ),
        (
            "03",
            "Dashboard KPI, Kiểm duyệt & RBAC",
            "Biểu đồ hành vi Chart.js trực quan, xử lý báo cáo quán ăn từ thực khách và khóa quyền Admin qua phiên auth_session.",
            C_WHITE,
            C_FOREST_DARK,
            C_LIME,
        ),
    ]
    for idx, (num, heading, body, card_bg, badge_bg, badge_fg) in enumerate(pillars):
        py = y0 + idx * 2.68
        add_numbered_card(slide, 12.50, py, 6.55, 2.42, num, heading, body, card_fill=card_bg, badge_fill=badge_bg, badge_text=badge_fg)

    set_notes(
        slide,
        "Slide 10 (TV5 - Demo 3): Web Admin xây dựng bằng Vue 3 và TypeScript cho phép quản trị toàn diện 205 quán ăn, 768 món, ảnh minh chứng ATTP/PCCC, cấu hình 16 luật CARS và giám sát Dashboard thống kê qua Chart.js.",
    )


def build_slide_11_benchmark(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 11: Live Benchmark Chart (native editable PowerPoint chart) & QA results."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    rows = assets.benchmark_rows
    min_row = min(rows, key=lambda r: r.elapsed_ms)
    max_row = max(rows, key=lambda r: r.elapsed_ms)
    avg_ms = sum(r.elapsed_ms for r in rows) / len(rows)

    y0 = add_slide_chrome(
        slide,
        11,
        "Kiểm chứng Hiệu năng & QA",
        "Hiệu năng PostGIS & CARS Đạt Chuẩn 6/6 Kịch bản",
        f"Đo thực nghiệm trực tiếp từ recommendations_benchmark.json · Toàn bộ 6 kịch bản đều nhanh hơn ngưỡng 500 ms (trung bình {avg_ms:.2f} ms).",
    )

    # Left: Crisp white card containing editable native PowerPoint column chart
    add_card(slide, 0.95, y0, 11.15, 7.95, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.06)
    add_textbox(slide, 1.35, y0 + 0.28, 10.35, 0.45, "Độ trễ phản hồi API thực nghiệm trên 6 kịch bản (ms)", size_pt=21.0, color=C_FOREST_DARK, bold=True)
    add_textbox(
        slide,
        1.35,
        y0 + 0.72,
        10.35,
        0.38,
        "PostgreSQL 14 + PostGIS 3.6 · Chỉ mục GiST + selectinload / joinedload · Ngưỡng mục tiêu < 500 ms",
        size_pt=14.5,
        color=C_MUTED,
    )

    short_labels = {
        "KB-01": "Mưa lạnh tối",
        "KB-02": "Nắng gắt trưa",
        "KB-03": "Sáng sớm mát",
        "KB-04": "Ocean Park 1",
        "KB-05": "Bán kính <500m",
        "KB-06": "Nồm ẩm >90%",
    }
    chart_data = CategoryChartData()
    chart_data.categories = [f"{r.scenario_id}\n{short_labels.get(r.scenario_id, r.name)}" for r in rows]
    chart_data.add_series("Độ trễ (ms)", [round(r.elapsed_ms, 2) for r in rows])

    chart_frame = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        Inches(1.25),
        Inches(y0 + 1.25),
        Inches(10.55),
        Inches(6.35),
        chart_data,
    )
    chart = chart_frame.chart
    chart.has_title = False
    chart.has_legend = False
    plot = chart.plots[0]
    plot.gap_width = 75
    plot.has_data_labels = True
    data_labels = plot.data_labels
    data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    data_labels.number_format = "0.00"
    data_labels.font.name = PPTX_FONT
    data_labels.font.size = Pt(14.5)
    data_labels.font.bold = True
    data_labels.font.color.rgb = C_FOREST_DARK

    for idx, point in enumerate(chart.series[0].points):
        point.format.fill.solid()
        if rows[idx].scenario_id == min_row.scenario_id:
            point.format.fill.fore_color.rgb = C_EMERALD
        elif rows[idx].scenario_id == max_row.scenario_id:
            point.format.fill.fore_color.rgb = C_FOREST_DARK
        else:
            point.format.fill.fore_color.rgb = C_FOREST

    val_axis = chart.value_axis
    val_axis.minimum_scale = 0.0
    val_axis.maximum_scale = 95.0
    val_axis.major_unit = 20.0
    val_axis.has_major_gridlines = True
    val_axis.major_gridlines.format.line.color.rgb = C_MINT
    val_axis.tick_labels.font.name = PPTX_FONT
    val_axis.tick_labels.font.size = Pt(13)
    val_axis.tick_labels.font.color.rgb = C_MUTED

    cat_axis = chart.category_axis
    cat_axis.tick_labels.font.name = PPTX_FONT
    cat_axis.tick_labels.font.size = Pt(13)
    cat_axis.tick_labels.font.bold = True
    cat_axis.tick_labels.font.color.rgb = C_INK

    # Right: 3 Bold KPI Cards + Optimization Note
    add_stat_card(
        slide,
        12.45,
        y0,
        3.15,
        2.65,
        f"{min_row.elapsed_ms:.2f} ms",
        f"Nhanh nhất ({min_row.scenario_id})",
        "Tìm quán bán kính < 500 m qua PostGIS GiST.",
        fill_color=C_LIME,
        value_color=C_FOREST_DARK,
    )
    add_stat_card(
        slide,
        15.90,
        y0,
        3.15,
        2.65,
        f"{max_row.elapsed_ms:.2f} ms",
        f"Cao nhất ({max_row.scenario_id})",
        f"Chỉ bằng {max_row.elapsed_ms / 500.0 * 100:.1f}% ngưỡng 500 ms.",
        fill_color=C_MINT_SOFT,
        value_color=C_FOREST,
    )
    add_stat_card(
        slide,
        12.45,
        y0 + 2.95,
        6.60,
        2.45,
        "44 / 44 PASS",
        "Kiểm thử Đợt 2 Toàn Hệ thống (09/12/2026)",
        "Mobile, Web Admin & 82 REST API endpoints đều đạt chuẩn · 0 lỗi crash · Tối ưu APK profile trên Android.",
        fill_color=C_FOREST_DARK,
        value_color=C_LIME,
        title_color=C_WHITE,
        detail_color=C_MINT,
        border_color=None,
    )
    add_card(slide, 12.45, y0 + 5.70, 6.60, 2.25, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.08)
    add_textbox(slide, 12.75, y0 + 5.90, 6.00, 0.42, "Điểm tối ưu Kỹ thuật", size_pt=19.5, color=C_FOREST_DARK, bold=True)
    add_textbox(
        slide,
        12.75,
        y0 + 6.38,
        6.00,
        1.40,
        "• Tách RecommendationService thành 4 module sạch\n"
        "• Chuẩn hóa kiểu tĩnh 0 lỗi any (Backend & Web TS)\n"
        "• Cache tuyến OSRM 5 phút + fallback Haversine tức thì",
        size_pt=15.5,
        color=C_MUTED,
        line_spacing=1.25,
    )

    set_notes(
        slide,
        f"Slide 11 (TV5): Kết quả benchmark thực nghiệm cho thấy 6/6 kịch bản trả HTTP 200 với độ trễ từ {min_row.elapsed_ms:.2f} ms đến {max_row.elapsed_ms:.2f} ms, nhanh hơn ngưỡng 500 ms tới 6–25 lần; đồng thời kiểm thử Đợt 2 đạt 44/44 PASS.",
    )


def build_slide_12_conclusion(prs: Presentation, assets: BuildAssets) -> None:
    """Slide 12: Conclusion, Future Roadmap, Team 30 Roster & Q&A."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, C_CREAM)

    # Organic circles
    add_oval(slide, 16.9, -1.3, 4.6, 4.6, C_MINT_SOFT)
    add_oval(slide, 10.6, 8.6, 3.2, 3.2, C_MINT)

    # Left Deep Forest Closing Card
    add_card(slide, 0.85, 0.65, 9.55, 9.95, fill_color=C_FOREST_DARK, border_color=None, corner_adj=0.05)
    add_oval(slide, 5.20, 0.90, 4.60, 4.60, C_FOREST)
    add_pill(slide, 1.35, 1.15, 3.80, 0.48, "TỔNG KẾT ĐỀ TÀI · NHÓM 30", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=14.0)

    add_textbox(
        slide,
        1.35,
        1.95,
        8.55,
        1.85,
        "Trân trọng Cảm ơn\n& Mời Đặt Câu hỏi",
        size_pt=48.0,
        color=C_WHITE,
        bold=True,
        line_spacing=1.08,
    )
    add_textbox(
        slide,
        1.35,
        3.95,
        8.55,
        1.35,
        "Hệ sinh thái PTC1 Food Map đã hoàn thiện đồng bộ cả 3 phân hệ Mobile Flutter, Web Admin Vue 3 và Backend FastAPI + PostGIS với đầy đủ xác thực RBAC.",
        size_pt=19.5,
        color=C_MINT,
        line_spacing=1.28,
    )

    # 3 Compact Summary Badges inside Left Card
    summary_pills = [
        ("82 API Endpoints", "Chuẩn hóa REST v1 + RBAC"),
        ("205 Quán · 768 Món", "307 Ảnh minh chứng ATTP"),
        ("19.44 – 73.66 ms", "6/6 Kịch bản dưới 500 ms"),
    ]
    for idx, (p_title, p_sub) in enumerate(summary_pills):
        py = 5.65 + idx * 1.18
        add_card(slide, 1.35, py, 8.55, 0.98, fill_color=C_FOREST, border_color=C_FOREST_MID, corner_adj=0.14)
        add_textbox(slide, 1.65, py + 0.14, 3.30, 0.68, p_title, size_pt=20.5, color=C_LIME, bold=True, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, 5.05, py + 0.14, 4.60, 0.68, p_sub, size_pt=17.0, color=C_WHITE, valign=MSO_ANCHOR.MIDDLE)

    add_textbox(
        slide,
        1.35,
        9.45,
        8.55,
        0.55,
        "Mã nguồn: github.com/iamlocnguyen/ptc1   ·   Lớp K68CNTTD — VNUA",
        size_pt=16.0,
        color=C_LIME,
        bold=True,
    )

    # Right Top: Future Roadmap
    add_card(slide, 10.80, 0.65, 8.35, 3.55, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.06)
    add_pill(slide, 11.15, 0.95, 2.85, 0.42, "HƯỚNG PHÁT TRIỂN", fill_color=C_MINT, text_color=C_FOREST_DARK, size_pt=13.5)
    roadmap = [
        ("1.", "Mở rộng dữ liệu địa bàn nội thành Hà Nội & cụm đại học lân cận"),
        ("2.", "Gợi ý thực đơn ăn theo nhóm (Group Dining) dung hòa sở thích"),
        ("3.", "Lọc cộng tác (Collaborative Filtering) từ lịch sử tương tác thực"),
    ]
    for idx, (r_num, r_txt) in enumerate(roadmap):
        ry = 1.56 + idx * 0.80
        add_card(slide, 11.15, ry, 7.65, 0.66, fill_color=C_MINT_SOFT, border_color=None, corner_adj=0.18)
        add_textbox(slide, 11.35, ry + 0.08, 0.48, 0.50, r_num, size_pt=17.5, color=C_FOREST, bold=True, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, 11.82, ry + 0.08, 6.80, 0.50, r_txt, size_pt=15.5, color=C_INK, valign=MSO_ANCHOR.MIDDLE)

    # Right Bottom: Team 30 5-Member Roster
    add_card(slide, 10.80, 4.50, 8.35, 6.10, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.06)
    add_pill(slide, 11.15, 4.80, 3.60, 0.42, "THÀNH VIÊN NHÓM 30 (5 SV)", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=13.5)
    for idx, (m_name, m_role) in enumerate(TEAM_MEMBERS):
        my = 5.42 + idx * 0.98
        add_card(slide, 11.15, my, 7.65, 0.82, fill_color=C_CREAM, border_color=C_SAGE_LINE, corner_adj=0.14)
        add_textbox(slide, 11.40, my + 0.08, 3.45, 0.64, m_name, size_pt=17.5, color=C_FOREST_DARK, bold=True, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, 14.90, my + 0.08, 3.70, 0.64, m_role, size_pt=15.0, color=C_MUTED, valign=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.RIGHT)

    set_notes(
        slide,
        "Slide 12 (Kết luận - TV5): Nhóm 30 đã hoàn thiện đồng bộ cả 3 phân hệ Mobile, Web Admin và Backend PostGIS/RBAC. Xin trân trọng cảm ơn quý thầy cô trong Hội đồng và rất mong nhận được ý kiến đóng góp.",
    )


SLIDE_BUILDERS = (
    build_slide_01_cover,
    build_slide_02_problem,
    build_slide_03_architecture,
    build_slide_04_database,
    build_slide_05_cars,
    build_slide_06_rules_fallback,
    build_slide_07_mobile,
    build_slide_08_demo_weather,
    build_slide_09_demo_map,
    build_slide_10_web_admin,
    build_slide_11_benchmark,
    build_slide_12_conclusion,
)


def build_canva_defense_presentation(
    output_path: Path,
    benchmark_path: Path,
    font_dir: Path,
    assets: Optional[Dict[str, Path]] = None,
) -> Path:
    """Build the redesigned 12-slide Canva-editorial PTC1 PPTX atomically."""
    out_path, b_path, f_dir = validate_cli_paths(output_path, benchmark_path, font_dir)
    bench_rows = load_benchmark_rows(b_path)
    verified = require_assets(assets or DEFAULT_ASSETS)

    prs = Presentation()
    prs.slide_width = Emu(int(round(SLIDE_W_IN * 914400)))
    prs.slide_height = Emu(int(round(SLIDE_H_IN * 914400)))

    with tempfile.TemporaryDirectory(prefix="ptc1_canva_v2_") as tmp:
        tmp_dir = Path(tmp)
        build_assets = BuildAssets(
            benchmark_rows=bench_rows,
            font_dir=f_dir,
            tmp_dir=tmp_dir,
            phone_home=render_phone_mockup_png(verified["mob_home"], tmp_dir / "p_home.png", f_dir, caption="Trang chủ Thời tiết"),
            phone_home_clean=render_phone_mockup_png(verified["mob_home"], tmp_dir / "p_home_clean.png", f_dir),
            phone_onboarding=render_phone_mockup_png(verified["mob_onboarding"], tmp_dir / "p_onb.png", f_dir, caption="Khảo sát BMI 3 bước"),
            phone_explore=render_phone_mockup_png(verified["mob_explore"], tmp_dir / "p_exp.png", f_dir, caption="Khám phá & Ngữ cảnh"),
            phone_gacha=render_phone_mockup_png(verified["mob_gacha"], tmp_dir / "p_gacha.png", f_dir, caption="Gacha AI Ăn gì cũng được"),
            phone_search=render_phone_mockup_png(verified["mob_search"], tmp_dir / "p_search.png", f_dir, caption="Tìm kiếm & Trạng thái mở"),
            phone_detail=render_phone_mockup_png(verified["mob_detail"], tmp_dir / "p_detail.png", f_dir, caption="Thực đơn & ATTP/HACCP"),
            phone_map_pins=render_phone_mockup_png(verified["mob_map_pins"], tmp_dir / "p_map_pins.png", f_dir, caption="Bản đồ 11 nhóm quán"),
            phone_map_route=render_phone_mockup_png(verified["mob_map_route"], tmp_dir / "p_map_route.png", f_dir, caption="Chỉ đường OSRM"),
            phone_map_clean=render_phone_mockup_png(verified["mob_map_route"], tmp_dir / "p_map_clean.png", f_dir),
            card_arch=render_diagram_card_png(verified["arch"], tmp_dir / "card_arch.png", (2800, 720), pad=28),
            card_erd=render_diagram_card_png(verified["erd"], tmp_dir / "card_erd.png", (2200, 1490), pad=34),
            laptop_web_admin=render_laptop_web_admin_png(tmp_dir / "laptop_web_admin.png", f_dir),
        )

        for builder in SLIDE_BUILDERS:
            builder(prs, build_assets)

        # Atomic save via temp file in destination directory
        fd, tmp_pptx_name = tempfile.mkstemp(prefix=".ptc1_canva_", suffix=".pptx", dir=str(out_path.parent))
        os.close(fd)
        tmp_pptx = Path(tmp_pptx_name)
        try:
            prs.save(str(tmp_pptx))
            with zipfile.ZipFile(tmp_pptx, "r") as zf:
                bad = zf.testzip()
                if bad is not None:
                    raise zipfile.BadZipFile(f"Corrupted ZIP entry in generated PPTX: {bad}")
            os.replace(str(tmp_pptx), str(out_path))
        finally:
            if tmp_pptx.exists():
                tmp_pptx.unlink(missing_ok=True)

    return out_path


def _run_powerpoint_com_ps(ps_script: str) -> None:
    """Execute a temporary UTF-8-BOM PowerPoint COM script and remove it safely."""
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", encoding="utf-8-sig", delete=False) as tf:
        tf.write(ps_script)
        ps_path = Path(tf.name)
    try:
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_path)],
            check=True,
            timeout=120,
        )
    finally:
        ps_path.unlink(missing_ok=True)


def export_slides_via_powerpoint_com(pptx_path: Path, preview_dir: Path) -> List[Path]:
    """Export every slide in a PPTX to PNG via PowerPoint COM with guaranteed cleanup."""
    preview_dir.mkdir(parents=True, exist_ok=True)
    resolved_pptx = str(pptx_path.resolve()).replace("'", "''")
    resolved_dir = str(preview_dir.resolve()).replace("'", "''")
    ps_script = f"""$ErrorActionPreference = 'Stop'
$ppt = $null
$pres = $null
try {{
    $ppt = New-Object -ComObject PowerPoint.Application
    $pres = $ppt.Presentations.Open('{resolved_pptx}', $true, $false, $false)
    $pres.Export('{resolved_dir}', 'PNG', 1600, 900)
}} finally {{
    if ($pres -ne $null) {{
        try {{ $pres.Close() }} catch {{}}
        try {{ [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($pres) }} catch {{}}
    }}
    if ($ppt -ne $null) {{
        try {{ $ppt.Quit() }} catch {{}}
        try {{ [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($ppt) }} catch {{}}
    }}
    [System.GC]::Collect()
    [System.GC]::WaitForPendingFinalizers()
    Start-Sleep -Milliseconds 600
}}
"""
    _run_powerpoint_com_ps(ps_script)
    return sorted(preview_dir.glob("*.PNG"), key=lambda p: p.name)


def export_pdf_via_powerpoint_com(pptx_path: Path, pdf_path: Path) -> Path:
    """Export a PPTX to PDF atomically via PowerPoint COM (`SaveAs(..., 32)`)."""
    resolved_pdf = pdf_path.resolve()
    if not resolved_pdf.name.strip() or resolved_pdf.suffix.lower() != ".pdf":
        raise ValueError(f"PDF output path must end with .pdf: {pdf_path}")
    if not resolved_pdf.parent.is_dir():
        raise FileNotFoundError(f"PDF output parent directory does not exist: {resolved_pdf.parent}")

    fd, tmp_pdf_name = tempfile.mkstemp(prefix=".ptc1_pdf_", suffix=".pdf", dir=str(resolved_pdf.parent))
    os.close(fd)
    tmp_pdf = Path(tmp_pdf_name)
    src_str = str(pptx_path.resolve()).replace("'", "''")
    dst_str = str(tmp_pdf).replace("'", "''")
    ps_script = f"""$ErrorActionPreference = 'Stop'
$ppt = $null
$pres = $null
try {{
    $ppt = New-Object -ComObject PowerPoint.Application
    $pres = $ppt.Presentations.Open('{src_str}', $true, $false, $false)
    $pres.SaveAs('{dst_str}', 32)
}} finally {{
    if ($pres -ne $null) {{
        try {{ $pres.Close() }} catch {{}}
        try {{ [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($pres) }} catch {{}}
    }}
    if ($ppt -ne $null) {{
        try {{ $ppt.Quit() }} catch {{}}
        try {{ [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($ppt) }} catch {{}}
    }}
    [System.GC]::Collect()
    [System.GC]::WaitForPendingFinalizers()
    Start-Sleep -Milliseconds 600
}}
"""
    try:
        _run_powerpoint_com_ps(ps_script)
        if not tmp_pdf.is_file() or tmp_pdf.stat().st_size == 0:
            raise RuntimeError(f"PowerPoint COM failed to produce PDF: {resolved_pdf}")
        os.replace(str(tmp_pdf), str(resolved_pdf))
    finally:
        if tmp_pdf.exists():
            tmp_pdf.unlink(missing_ok=True)
    return resolved_pdf


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Build redesigned 12-slide Canva-editorial PTC1 PPTX.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output .pptx file path.")
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK, help="Benchmark JSON path.")
    parser.add_argument("--font-dir", type=Path, default=DEFAULT_FONT_DIR, help="Font directory containing BeVietnamPro TTFs.")
    parser.add_argument("--export-pdf", type=Path, default=None, help="Optional .pdf path to export via PowerPoint COM.")
    parser.add_argument("--export-preview-dir", type=Path, default=None, help="Optional directory to render slide PNG previews via PowerPoint COM.")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    out = build_canva_defense_presentation(
        output_path=args.output,
        benchmark_path=args.benchmark,
        font_dir=args.font_dir,
    )
    print(f"GENERATED_PPTX={out}")
    if args.export_pdf is not None:
        pdf_out = export_pdf_via_powerpoint_com(out, args.export_pdf)
        print(f"EXPORTED_PDF={pdf_out}")
    if args.export_preview_dir is not None:
        exported = export_slides_via_powerpoint_com(out, args.export_preview_dir)
        print(f"EXPORTED_PREVIEWS={len(exported)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
