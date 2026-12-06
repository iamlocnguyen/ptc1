#!/usr/bin/env python3
"""Generate the PTC1 Food Platform 12-slide presentation (`PTC1_Presentation.pptx`).

100% Bright Light Theme — exact 12-slide defense/demo structure:
- Slide 1-4:  Đặt vấn đề, kiến trúc tổng thể & CSDL không gian PostGIS
- Slide 5-6:  Thuật toán gợi ý theo ngữ cảnh, bảng context_rules & Fallback
- Slide 7-8:  Luồng Mobile, Onboarding & Giả lập đổi thời tiết trực tiếp (+ Demo)
- Slide 9:    Bản đồ OpenStreetMap, chỉ đường OpenRouteService & Đánh giá (+ Demo)
- Slide 10-12: Quản trị VueJS, biểu đồ thống kê, đo hiệu năng & Kết luận (+ Demo)

Usage:
    evn/venv/Scripts/python.exe scripts/reports/generate_project_ppt.py
"""

from __future__ import annotations

import argparse
import json
import math
import os
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from PIL import Image, ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = REPO_ROOT / "docs" / "academic" / "PTC1_Presentation.pptx"
DEFAULT_BENCHMARK = REPO_ROOT / "docs" / "reports" / "recommendations_benchmark.json"
DEFAULT_FONT_DIR = REPO_ROOT / "mobile" / "assets" / "fonts"

# 16:9 widescreen dimensions in exact EMU (13.333 in x 7.5 in)
SLIDE_W = Emu(12192000)
SLIDE_H = Emu(6858000)
EMU_PER_INCH = 914400
EMU_PER_PT = 12700

# 100% Bright Light-Only Palette (zero dark backgrounds or dark boxes)
BG_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BG_WARM = RGBColor(0xFC, 0xFB, 0xF8)
CARD_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
BORDER_LIGHT = RGBColor(0xE2, 0xE8, 0xF0)
PHONE_FRAME_BG = RGBColor(0xF1, 0xF5, 0xF9)
PHONE_FRAME_BORDER = RGBColor(0xCB, 0xD5, 0xE1)

# Soft pastel tints for light cards, badges & headers
AMBER_SOFT = RGBColor(0xFF, 0xFB, 0xEB)
AMBER_PILL = RGBColor(0xFE, 0xF3, 0xC7)
AMBER_BORDER = RGBColor(0xFD, 0xE6, 0x8A)
BLUE_SOFT = RGBColor(0xEF, 0xF6, 0xFF)
BLUE_BORDER = RGBColor(0xBF, 0xDB, 0xFE)
EMERALD_SOFT = RGBColor(0xEC, 0xFD, 0xF5)
EMERALD_BORDER = RGBColor(0xA7, 0xF3, 0xD0)
ROSE_SOFT = RGBColor(0xFF, 0xF1, 0xF2)
ROSE_BORDER = RGBColor(0xFE, 0xCD, 0xD3)

# Readable ink colors (text, thin accent bars & chart bars only)
INK_PRIMARY = RGBColor(0x1E, 0x29, 0x3B)
INK_SECONDARY = RGBColor(0x47, 0x55, 0x69)
INK_MUTED = RGBColor(0x64, 0x74, 0x8B)

ACCENT_AMBER = RGBColor(0xF5, 0x9E, 0x0B)
ACCENT_AMBER_TEXT = RGBColor(0xB4, 0x53, 0x09)
ACCENT_BLUE_TEXT = RGBColor(0x1D, 0x4E, 0xD8)
ACCENT_EMERALD_TEXT = RGBColor(0x04, 0x78, 0x57)
ACCENT_ROSE_TEXT = RGBColor(0xBE, 0x12, 0x3C)

FONT_FAMILY = "Be Vietnam Pro"
MAX_IMAGE_LONG_EDGE = 2400
MIN_IMAGE_DPI = 150

# Verified project metrics (DEC-014)
VERIFIED_METRICS: Dict[str, object] = {
    "target_population": "30.000+",
    "restaurants": 204,
    "restaurants_with_photo": 131,
    "restaurants_without_photo": 73,
    "dishes": 768,
    "db_tables": 25,
    "weather_labels": 15,
    "history_penalty": -6.0,
    "hero_top_k": 8,
    "feed_top_k": 10,
    "target_ms": 500,
    "pytest_passed": "517+",
    "flutter_tests": "380+",
    "flutter_analyze_issues": 0,
    "web_tests": "5/5",
    "total_slides": 12,
}

DEFAULT_ASSETS: Dict[str, Path] = {
    "arch": REPO_ROOT / "docs" / "diagrams" / "architecture-diagram.png",
    "erd": REPO_ROOT / "docs" / "diagrams" / "erd-diagram.png",
    "web_admin": REPO_ROOT / "docs" / "diagrams" / "act-web-admin.png",
    "mob_home": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_2_home" / "frame_0050.jpg",
    "mob_explore": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_4_explore" / "frame_0060.jpg",
    "mob_detail": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_5_detail" / "frame_0060.jpg",
    "mob_map": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_7_map" / "frame_0120.jpg",
    "mob_onboarding": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_1_onboarding" / "frame_0200.jpg",
}


@dataclass(frozen=True)
class BenchmarkRow:
    """Single verified latency benchmark scenario."""

    scenario_id: str
    name: str
    elapsed_ms: float
    endpoint: str


@dataclass
class BuildContext:
    """Validated inputs shared across all 12 slide builders."""

    assets: Dict[str, Path]
    asset_sizes: Dict[str, Tuple[int, int]]
    benchmark: List[BenchmarkRow]
    font_regular: Path
    font_bold: Path
    temp_dir: Path
    warnings: List[str]


def nfc(text: str) -> str:
    """Normalize Vietnamese text to Unicode NFC form."""
    return unicodedata.normalize("NFC", text)


def emu(inches: float) -> int:
    """Convert inches to integer EMU."""
    return int(round(inches * EMU_PER_INCH))


# ==============================================================================
# PRE-FLIGHT VALIDATION
# ==============================================================================


def validate_output_path(out_path: Path) -> Path:
    """Validate that the output path is a writable `.pptx` file path."""
    if not str(out_path).strip():
        raise ValueError("Output path must not be empty.")
    resolved = out_path.resolve()
    if resolved.exists() and resolved.is_dir():
        raise ValueError(f"Output path is a directory, not a file: {resolved}")
    if resolved.suffix.lower() != ".pptx":
        raise ValueError(f"Output path must have a .pptx extension: {resolved}")
    if not resolved.parent.is_dir():
        raise FileNotFoundError(f"Output parent directory does not exist: {resolved.parent}")
    if not os.access(resolved.parent, os.W_OK):
        raise ValueError(f"Output parent directory is not writable: {resolved.parent}")
    return resolved


def require_fonts(font_dir: Path) -> Tuple[Path, Path]:
    """Ensure local BeVietnamPro TTF files exist for accurate text measurement."""
    regular = font_dir / "BeVietnamPro-Regular.ttf"
    bold = font_dir / "BeVietnamPro-Bold.ttf"
    missing = [str(p) for p in (regular, bold) if not p.is_file()]
    if missing:
        raise FileNotFoundError("Missing required font files:\n  " + "\n  ".join(missing))
    return regular, bold


def require_assets(assets: Dict[str, Path]) -> Dict[str, Tuple[int, int]]:
    """Verify every required image exists, is readable by Pillow, and has positive dimensions."""
    missing = [f"{k}: {p}" for k, p in assets.items() if not p.is_file()]
    if missing:
        raise FileNotFoundError("Missing required image assets:\n  " + "\n  ".join(missing))

    sizes: Dict[str, Tuple[int, int]] = {}
    for key, path in assets.items():
        if path.stat().st_size == 0:
            raise ValueError(f"Image asset is empty (0 bytes): {path}")
        try:
            with Image.open(path) as im:
                im.verify()
            with Image.open(path) as im:
                w, h = im.size
        except Exception as exc:
            raise ValueError(f"Corrupted or unreadable image asset '{key}': {path}") from exc
        if w <= 0 or h <= 0:
            raise ValueError(f"Image asset '{key}' has non-positive dimensions {(w, h)}: {path}")
        sizes[key] = (w, h)
    return sizes


def load_benchmark(path: Path, target_ms: float = 500.0) -> List[BenchmarkRow]:
    """Load and strictly validate benchmark scenarios from JSON."""
    if not path.is_file():
        raise FileNotFoundError(f"Missing benchmark JSON file: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Invalid benchmark JSON at {path}: {exc}") from exc

    items = raw.get("scenarios") if isinstance(raw, dict) else raw
    if not isinstance(items, list) or len(items) == 0:
        raise ValueError(f"Benchmark JSON must contain a non-empty list of scenarios: {path}")

    rows: List[BenchmarkRow] = []
    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            raise ValueError(f"Benchmark entry #{idx} must be a JSON object.")
        scenario_id = entry.get("id", f"KB-{idx + 1:02d}")
        name = entry.get("name")
        elapsed = entry.get("elapsed_ms")
        endpoint = entry.get("endpoint", "")

        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Benchmark entry #{idx} is missing a valid 'name'.")
        if (
            isinstance(elapsed, bool)
            or not isinstance(elapsed, (int, float))
            or not math.isfinite(elapsed)
            or elapsed <= 0
        ):
            raise ValueError(f"Benchmark '{name}' has invalid elapsed_ms: {elapsed!r}")
        if float(elapsed) > target_ms:
            raise ValueError(
                f"Benchmark '{name}' ({elapsed} ms) exceeds target threshold {target_ms} ms."
            )

        rows.append(
            BenchmarkRow(
                scenario_id=nfc(str(scenario_id).strip()),
                name=nfc(name.strip()),
                elapsed_ms=float(elapsed),
                endpoint=nfc(str(endpoint).strip()),
            )
        )
    return rows


# ==============================================================================
# GEOMETRY, TYPOGRAPHY & VISUAL HELPERS
# ==============================================================================


def fit_contain(
    src_w: int,
    src_h: int,
    left: int,
    top: int,
    box_w: int,
    box_h: int,
) -> Tuple[int, int, int, int]:
    """Compute centered `(left, top, width, height)` preserving exact aspect ratio."""
    if src_w <= 0 or src_h <= 0 or box_w <= 0 or box_h <= 0:
        raise ValueError(
            f"Dimensions must be positive: src=({src_w},{src_h}), box=({box_w},{box_h})"
        )
    scale = min(box_w / src_w, box_h / src_h)
    pw = max(1, int(round(src_w * scale)))
    ph = max(1, int(round(src_h * scale)))
    return left + (box_w - pw) // 2, top + (box_h - ph) // 2, pw, ph


def prepare_image_for_embed(path: Path, temp_dir: Path) -> Tuple[Path, Tuple[int, int]]:
    """Downscale oversized images cleanly to keep `.pptx` compact without distorting ratio."""
    with Image.open(path) as im:
        w, h = im.size
        long_edge = max(w, h)
        if long_edge <= MAX_IMAGE_LONG_EDGE:
            return path, (w, h)
        ratio = MAX_IMAGE_LONG_EDGE / float(long_edge)
        new_w = max(1, int(round(w * ratio)))
        new_h = max(1, int(round(h * ratio)))
        resized = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
        out_file = temp_dir / f"scaled_{path.stem}{path.suffix.lower()}"
        if path.suffix.lower() in (".jpg", ".jpeg"):
            resized.convert("RGB").save(out_file, format="JPEG", quality=90, optimize=True)
        else:
            resized.save(out_file, format="PNG", optimize=True)
        return out_file, (new_w, new_h)


def add_picture_contain(
    slide,
    ctx: BuildContext,
    asset_key: str,
    box: Tuple[int, int, int, int],
):
    """Embed an image inside `box` using aspect-preserving `fit_contain`."""
    raw_path = ctx.assets[asset_key]
    embed_path, (img_w, img_h) = prepare_image_for_embed(raw_path, ctx.temp_dir)
    l, t, w, h = fit_contain(img_w, img_h, *box)
    eff_dpi = img_w / (w / float(EMU_PER_INCH))
    if eff_dpi < MIN_IMAGE_DPI:
        ctx.warnings.append(f"{raw_path.name}: effective DPI {eff_dpi:.0f} < {MIN_IMAGE_DPI}")
    return slide.shapes.add_picture(str(embed_path), l, t, width=w, height=h)


def style_run(
    run,
    size_pt: float,
    color: RGBColor = INK_PRIMARY,
    bold: bool = False,
) -> None:
    """Apply Be Vietnam Pro styling and Vietnamese OpenXML language/font metadata."""
    font = run.font
    font.name = FONT_FAMILY
    font.size = Pt(size_pt)
    font.bold = bold
    font.color.rgb = color
    r_pr = run._r.get_or_add_rPr()
    r_pr.set("lang", "vi-VN")
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = r_pr.find(qn(tag))
        if el is None:
            el = r_pr.makeelement(qn(tag), {})
            r_pr.append(el)
        el.set("typeface", FONT_FAMILY)


def estimate_text_height(
    text: str,
    size_pt: float,
    box_w_emu: int,
    font_path: Path,
    line_spacing: float = 1.25,
) -> int:
    """Estimate wrapped text height in EMU using real Pillow TTF glyph metrics."""
    if not font_path.is_file():
        raise FileNotFoundError(f"Font file not found for text measurement: {font_path}")
    if box_w_emu <= 0 or size_pt <= 0:
        raise ValueError(f"Invalid measurement parameters: size_pt={size_pt}, box_w={box_w_emu}")

    scale = 10
    font = ImageFont.truetype(str(font_path), max(1, int(round(size_pt * scale))))
    max_w_px = (box_w_emu / float(EMU_PER_PT)) * scale
    total_lines = 0
    for para in nfc(text).split("\n"):
        if not para.strip():
            total_lines += 1
            continue
        cur = ""
        total_lines += 1
        for word in para.split(" "):
            trial = f"{cur} {word}".strip() if cur else word
            if font.getlength(trial) <= max_w_px or not cur:
                cur = trial
            else:
                total_lines += 1
                cur = word
    return int(math.ceil(total_lines * size_pt * line_spacing * 1.05 * EMU_PER_PT))


def add_textbox(
    slide,
    ctx: BuildContext,
    text: str,
    box: Tuple[int, int, int, int],
    size_pt: float,
    color: RGBColor = INK_PRIMARY,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.25,
    space_after_pt: float = 0.0,
    pad_lr: int = 54000,
    pad_tb: int = 32000,
):
    """Add a Vietnamese NFC textbox after verifying it fits within `box`."""
    l, t, w, h = box
    inner_w = w - 2 * pad_lr
    font_path = ctx.font_bold if bold else ctx.font_regular
    norm_text = nfc(text)
    para_count = max(1, norm_text.count("\n") + 1)
    needed_h = (
        estimate_text_height(norm_text, size_pt, inner_w, font_path, line_spacing=line_spacing)
        + 2 * pad_tb
        + int(round((para_count - 1) * space_after_pt * EMU_PER_PT))
    )
    if needed_h > h:
        raise ValueError(
            f"Text overflow ({needed_h} > {h} EMU) in box '{norm_text[:45]}...': "
            "shorten copy, reduce font size, or enlarge container."
        )

    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = pad_lr
    tf.margin_right = pad_lr
    tf.margin_top = pad_tb
    tf.margin_bottom = pad_tb

    for idx, line in enumerate(norm_text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        if space_after_pt > 0 and idx < para_count - 1:
            p.space_after = Pt(space_after_pt)
        run = p.add_run()
        run.text = line
        style_run(run, size_pt=size_pt, color=color, bold=bold)
    return tb


def add_rect(
    slide,
    box: Tuple[int, int, int, int],
    fill: Optional[RGBColor] = None,
    line: Optional[RGBColor] = None,
    line_pt: float = 1.0,
    rounded: bool = False,
):
    """Add a clean solid or outlined rectangle / rounded rectangle."""
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, *box)
    if rounded and shp.adjustments:
        shp.adjustments[0] = 0.08
    if fill is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    else:
        shp.fill.background()
    if line is not None:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_pt)
    else:
        shp.line.fill.background()
    return shp


def set_slide_bg(slide, color: RGBColor) -> None:
    """Set solid light background color on a blank slide."""
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def set_notes(slide, text: str) -> None:
    """Attach NFC-normalized Vietnamese speaker notes."""
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = nfc(text.strip())


def add_slide_chrome(
    slide,
    ctx: BuildContext,
    slide_num: int,
    section_label: str,
    title: str,
    demo_badge: Optional[str] = None,
) -> None:
    """Draw bright light-theme header, optional DEMO badge, and subtle footer."""
    set_slide_bg(slide, BG_WHITE)

    # Top thin amber accent bar
    add_rect(slide, (emu(0.0), emu(0.0), SLIDE_W, emu(0.07)), fill=ACCENT_AMBER)

    # Section kicker
    add_rect(slide, (emu(0.65), emu(0.28), emu(0.32), emu(0.06)), fill=ACCENT_AMBER)
    add_textbox(
        slide,
        ctx,
        section_label.upper(),
        (emu(1.08), emu(0.18), emu(8.2), emu(0.32)),
        size_pt=11,
        color=ACCENT_AMBER_TEXT,
        bold=True,
        pad_lr=0,
        pad_tb=0,
    )

    # Optional bright DEMO pill in top-right corner
    if demo_badge:
        add_rect(
            slide,
            (emu(10.18), emu(0.16), emu(2.50), emu(0.36)),
            fill=EMERALD_SOFT,
            line=EMERALD_BORDER,
            rounded=True,
        )
        add_textbox(
            slide,
            ctx,
            demo_badge,
            (emu(10.22), emu(0.20), emu(2.42), emu(0.28)),
            size_pt=11,
            color=ACCENT_EMERALD_TEXT,
            bold=True,
            align=PP_ALIGN.CENTER,
            pad_lr=0,
            pad_tb=0,
        )

    # Action title
    add_textbox(
        slide,
        ctx,
        title,
        (emu(0.65), emu(0.54), emu(12.03), emu(0.84)),
        size_pt=24,
        color=INK_PRIMARY,
        bold=True,
        line_spacing=1.18,
        pad_lr=0,
        pad_tb=0,
    )

    # Subtle light divider
    add_rect(slide, (emu(0.65), emu(1.42), emu(12.03), emu(0.015)), fill=BORDER_LIGHT)

    # Footer
    add_textbox(
        slide,
        ctx,
        "PTC1 Food Platform  ·  Hệ thống gợi ý ẩm thực thông minh theo ngữ cảnh",
        (emu(0.65), emu(7.05), emu(9.5), emu(0.30)),
        size_pt=11,
        color=INK_MUTED,
        pad_lr=0,
        pad_tb=0,
    )
    add_textbox(
        slide,
        ctx,
        f"{slide_num:02d} / {VERIFIED_METRICS['total_slides']}",
        (emu(11.30), emu(7.05), emu(1.38), emu(0.30)),
        size_pt=11,
        color=INK_MUTED,
        bold=True,
        align=PP_ALIGN.RIGHT,
        pad_lr=0,
        pad_tb=0,
    )


# ==============================================================================
# 12 BRIGHT LIGHT-THEME SLIDE BUILDERS (Exact Outline Mapping)
# ==============================================================================


# ---------- PART 1: SLIDE 1–4 (Đặt vấn đề, Kiến trúc tổng thể & PostGIS) ----------


def build_slide_01_cover(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 1: Bright light cover with real Mobile Home screenshot."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_slide_bg(slide, BG_WARM)

    add_rect(slide, (emu(8.35), emu(0.0), emu(4.983), SLIDE_H), fill=AMBER_SOFT)
    add_rect(slide, (emu(0.0), emu(0.0), SLIDE_W, emu(0.09)), fill=ACCENT_AMBER)

    add_rect(
        slide,
        (emu(0.75), emu(0.98), emu(3.85), emu(0.42)),
        fill=AMBER_PILL,
        line=AMBER_BORDER,
        rounded=True,
    )
    add_textbox(
        slide,
        ctx,
        "HỆ SINH THÁI PTC1 FOOD PLATFORM",
        (emu(0.82), emu(1.04), emu(3.71), emu(0.30)),
        size_pt=11,
        color=ACCENT_AMBER_TEXT,
        bold=True,
        align=PP_ALIGN.CENTER,
        pad_lr=0,
        pad_tb=0,
    )

    add_textbox(
        slide,
        ctx,
        "Hệ thống gợi ý địa điểm\nẩm thực thông minh\ntheo ngữ cảnh",
        (emu(0.75), emu(1.66), emu(7.25), emu(2.35)),
        size_pt=36,
        color=INK_PRIMARY,
        bold=True,
        line_spacing=1.18,
        pad_lr=0,
        pad_tb=0,
    )

    add_textbox(
        slide,
        ctx,
        "Ứng dụng dữ liệu không gian địa lý (GIS/PostGIS), thời tiết thời gian thực và hồ sơ cá nhân hóa người dùng tại khu vực Gia Lâm – VNUA.",
        (emu(0.75), emu(4.18), emu(7.10), emu(1.05)),
        size_pt=15.5,
        color=INK_SECONDARY,
        line_spacing=1.32,
        pad_lr=0,
        pad_tb=0,
    )

    pills = [
        (f"{VERIFIED_METRICS['restaurants']} quán ăn", "Khu vực Gia Lâm"),
        (f"{VERIFIED_METRICS['dishes']} món ăn", "Ảnh thực đơn sạch"),
        ("< 74 ms", "Phản hồi PostGIS"),
    ]
    pw = 2.22
    pgap = 0.22
    for i, (big, sub) in enumerate(pills):
        px = 0.75 + i * (pw + pgap)
        add_rect(slide, (emu(px), emu(5.52), emu(pw), emu(1.12)), fill=BG_WHITE, line=BORDER_LIGHT, rounded=True)
        add_textbox(
            slide,
            ctx,
            big,
            (emu(px + 0.18), emu(5.65), emu(pw - 0.36), emu(0.45)),
            size_pt=18,
            color=ACCENT_AMBER_TEXT,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            sub,
            (emu(px + 0.18), emu(6.13), emu(pw - 0.36), emu(0.36)),
            size_pt=12,
            color=INK_MUTED,
            pad_lr=0,
            pad_tb=0,
        )

    add_rect(
        slide,
        (emu(9.28), emu(0.92), emu(3.12), emu(5.66)),
        fill=BG_WHITE,
        line=PHONE_FRAME_BORDER,
        line_pt=1.5,
        rounded=True,
    )
    add_picture_contain(
        slide,
        ctx,
        "mob_home",
        (emu(9.40), emu(1.04), emu(2.88), emu(5.42)),
    )

    set_notes(
        slide,
        "Slide 1: Mở đầu giới thiệu dự án PTC1 Food Platform — hệ thống gợi ý địa điểm ẩm thực thông minh theo ngữ cảnh dựa trên GIS/PostGIS, thời tiết thời gian thực và cá nhân hóa người dùng tại Gia Lâm – VNUA.",
    )


def build_slide_02_problem(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 2: Đặt vấn đề & Mục tiêu dự án."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        2,
        "Phần 1 · Đặt vấn đề & Mục tiêu",
        "Sinh viên Gia Lâm thiếu công cụ chọn quán ăn tại chỗ theo ngữ cảnh",
    )

    # Left: Warm hero card
    add_rect(slide, (emu(0.65), emu(1.74), emu(4.55), emu(4.98)), fill=AMBER_SOFT, line=AMBER_BORDER, rounded=True)
    add_textbox(
        slide,
        ctx,
        str(VERIFIED_METRICS["target_population"]),
        (emu(0.98), emu(2.22), emu(3.90), emu(1.20)),
        size_pt=52,
        color=ACCENT_AMBER_TEXT,
        bold=True,
        pad_lr=0,
        pad_tb=0,
    )
    add_textbox(
        slide,
        ctx,
        "sinh viên, giảng viên & cư dân quanh VNUA – Gia Lâm",
        (emu(0.98), emu(3.55), emu(3.90), emu(0.92)),
        size_pt=16.5,
        color=INK_PRIMARY,
        bold=True,
        line_spacing=1.28,
        pad_lr=0,
        pad_tb=0,
    )
    add_textbox(
        slide,
        ctx,
        "Mục tiêu PTC1: Xây dựng hệ sinh thái 3 phân hệ (Mobile Flutter · Backend FastAPI/PostGIS · Web Admin VueJS) giải quyết bài toán “Hôm nay ăn gì, ở đâu?” theo thời gian thực.",
        (emu(0.98), emu(4.68), emu(3.90), emu(1.75)),
        size_pt=13,
        color=INK_SECONDARY,
        line_spacing=1.34,
        pad_lr=0,
        pad_tb=0,
    )

    # Right: 3 pain points
    pains = [
        (
            "01",
            AMBER_PILL,
            ACCENT_AMBER_TEXT,
            "Chiết khấu app giao đồ ăn cao (20–30%)",
            "Quán cơm bình dân sinh viên khó tham gia hoặc buộc tăng giá trên các nền tảng Delivery.",
        ),
        (
            "02",
            BLUE_SOFT,
            ACCENT_BLUE_TEXT,
            "Thiếu công cụ hỗ trợ ăn tại chỗ (Dine-in)",
            "Chưa có bản đồ trực quan định vị quán theo khoảng cách đi lại thực tế, giờ mở cửa và đơn giá.",
        ),
        (
            "03",
            EMERALD_SOFT,
            ACCENT_EMERALD_TEXT,
            "Thuật toán thương mại bỏ qua ngữ cảnh & sức khỏe",
            "Ưu tiên quảng cáo tài trợ, không xét thời tiết mưa nắng, BMI, calo, dị ứng hay ngân sách.",
        ),
    ]
    for i, (num, pill_bg, pill_fg, heading, body) in enumerate(pains):
        y = 1.74 + i * 1.72
        add_rect(slide, (emu(5.55), emu(y), emu(7.13), emu(1.52)), fill=CARD_LIGHT, line=BORDER_LIGHT, rounded=True)
        add_rect(slide, (emu(5.80), emu(y + 0.38), emu(0.68), emu(0.68)), fill=pill_bg, rounded=True)
        add_textbox(
            slide,
            ctx,
            num,
            (emu(5.80), emu(y + 0.50), emu(0.68), emu(0.45)),
            size_pt=16,
            color=pill_fg,
            bold=True,
            align=PP_ALIGN.CENTER,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            heading,
            (emu(6.68), emu(y + 0.18), emu(5.80), emu(0.42)),
            size_pt=16,
            color=INK_PRIMARY,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            body,
            (emu(6.68), emu(y + 0.65), emu(5.80), emu(0.76)),
            size_pt=13.5,
            color=INK_SECONDARY,
            line_spacing=1.28,
            pad_lr=0,
            pad_tb=0,
        )

    set_notes(
        slide,
        "Slide 2: Đặt vấn đề tại khu vực Gia Lâm – VNUA với hơn 30.000 sinh viên và cư dân. Ba hạn chế của nền tảng hiện hành là phí chiết khấu cao, thiếu trải nghiệm ăn tại chỗ và gợi ý bỏ qua thời tiết cũng như thể trạng sức khỏe.",
    )


def build_slide_03_architecture(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 3: Kiến trúc tổng thể & Nền tảng công nghệ."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        3,
        "Phần 1 · Kiến trúc tổng thể",
        "Kiến trúc 3 tầng tách biệt: Mobile Flutter · FastAPI · PostgreSQL/PostGIS",
    )

    add_rect(slide, (emu(0.65), emu(1.66), emu(12.03), emu(3.85)), fill=BG_WHITE, line=BORDER_LIGHT, rounded=True)
    add_picture_contain(slide, ctx, "arch", (emu(0.85), emu(1.80), emu(11.63), emu(3.56)))

    tiers = [
        ("Tầng Client (Đa nền tảng)", BLUE_SOFT, BLUE_BORDER, ACCENT_BLUE_TEXT, "Flutter 3.44 Mobile (OpenStreetMap/ORS) & Vue 3 TypeScript Admin (Chart.js)"),
        ("Tầng Backend & CARS", AMBER_SOFT, AMBER_BORDER, ACCENT_AMBER_TEXT, "FastAPI (Python 3.9), SQLAlchemy ORM, CARS Engine, Random Forest thời tiết"),
        ("Tầng Dữ liệu & Triển khai", EMERALD_SOFT, EMERALD_BORDER, ACCENT_EMERALD_TEXT, "PostgreSQL 14.15 + PostGIS 3.6.1, Cloudinary ảnh, Docker Compose & evn/"),
    ]
    w = 3.82
    gap = 0.285
    for i, (t, bg, bd, fg, desc) in enumerate(tiers):
        x = 0.65 + i * (w + gap)
        add_rect(slide, (emu(x), emu(5.68), emu(w), emu(1.16)), fill=bg, line=bd, rounded=True)
        add_textbox(
            slide,
            ctx,
            t,
            (emu(x + 0.18), emu(5.78), emu(w - 0.36), emu(0.32)),
            size_pt=13.5,
            color=fg,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            desc,
            (emu(x + 0.18), emu(6.12), emu(w - 0.36), emu(0.64)),
            size_pt=11.8,
            color=INK_PRIMARY,
            line_spacing=1.22,
            pad_lr=0,
            pad_tb=0,
        )

    set_notes(
        slide,
        "Slide 3: Kiến trúc tổng thể gồm 3 tầng độc lập giao tiếp qua REST API: Client gồm Flutter Mobile và Vue 3 Web Admin; Backend FastAPI xử lý thuật toán CARS và thời tiết; tầng dữ liệu sử dụng PostgreSQL/PostGIS, Cloudinary và đóng gói Docker/evn.",
    )


def build_slide_04_postgis_db(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 4: CSDL không gian PostGIS & Dữ liệu thực địa."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        4,
        "Phần 1 · CSDL không gian PostGIS",
        "CSDL chuẩn hóa 3NF (25 bảng) kết hợp chỉ mục không gian GiST",
    )

    add_rect(slide, (emu(0.65), emu(1.72), emu(7.80), emu(5.08)), fill=BG_WHITE, line=BORDER_LIGHT, rounded=True)
    add_picture_contain(slide, ctx, "erd", (emu(0.80), emu(1.86), emu(7.50), emu(4.80)))

    callouts = [
        (
            f"{VERIFIED_METRICS['db_tables']} bảng chuẩn 3NF",
            AMBER_SOFT,
            AMBER_BORDER,
            ACCENT_AMBER_TEXT,
            "Tách bạch Quán, Món, Nguyên liệu, 15 nhãn thời tiết, context_rules & Hồ sơ dinh dưỡng.",
        ),
        (
            "PostGIS GiST (WGS84)",
            BLUE_SOFT,
            BLUE_BORDER,
            ACCENT_BLUE_TEXT,
            "Tính khoảng cách mặt cầu ST_DWithin / ST_Distance, truy vấn bán kính < 500m chỉ 19.44 ms.",
        ),
        (
            f"{VERIFIED_METRICS['restaurants']} quán · {VERIFIED_METRICS['dishes']} món thật",
            EMERALD_SOFT,
            EMERALD_BORDER,
            ACCENT_EMERALD_TEXT,
            f"Dữ liệu thực địa Gia Lâm ({VERIFIED_METRICS['restaurants_with_photo']} ảnh mặt tiền thật); ràng buộc DB tách bạch ảnh quán & ảnh món.",
        ),
    ]
    for i, (metric, bg, bd, fg, desc) in enumerate(callouts):
        y = 1.72 + i * 1.76
        add_rect(slide, (emu(8.72), emu(y), emu(3.96), emu(1.58)), fill=bg, line=bd, rounded=True)
        add_textbox(
            slide,
            ctx,
            metric,
            (emu(8.96), emu(y + 0.14), emu(3.50), emu(0.42)),
            size_pt=17.5,
            color=fg,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            desc,
            (emu(8.96), emu(y + 0.60), emu(3.50), emu(0.88)),
            size_pt=12.2,
            color=INK_SECONDARY,
            line_spacing=1.24,
            pad_lr=0,
            pad_tb=0,
        )

    set_notes(
        slide,
        "Slide 4: Cơ sở dữ liệu PostgreSQL chuẩn hóa 3NF gồm 25 bảng tích hợp mở rộng không gian PostGIS và chỉ mục GiST trên hệ tọa độ WGS84, lưu trữ 204 quán ăn và 768 món ăn thực tế khu vực Gia Lâm.",
    )


# ---------- PART 2: SLIDE 5–6 (Thuật toán CARS, bảng context_rules & Fallback) ----------


def build_slide_05_cars_algorithm(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 5: Thuật toán gợi ý theo ngữ cảnh (CARS)."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        5,
        "Phần 2 · Thuật toán gợi ý theo ngữ cảnh (CARS)",
        "Pipeline 4 bước: Lọc an toàn → Chấm điểm đa chiều → Chống lặp → Softmax",
    )

    stages = [
        ("BƯỚC 1", BLUE_SOFT, BLUE_BORDER, ACCENT_BLUE_TEXT, "Lọc cứng & Không gian", "Truy vấn bán kính PostGIS và loại trừ tuyệt đối món chứa dị ứng của người dùng."),
        ("BƯỚC 2", AMBER_SOFT, AMBER_BORDER, ACCENT_AMBER_TEXT, "Chấm điểm đa chiều", "Kết hợp khoảng cách, thời tiết (15 nhãn Random Forest), mùa, BMI/Mifflin-St Jeor, ngân sách & độ cay."),
        ("BƯỚC 3", ROSE_SOFT, ROSE_BORDER, ACCENT_ROSE_TEXT, "Phạt lịch sử gần đây", f"Trừ {VERIFIED_METRICS['history_penalty']} điểm cho 10 quán vừa xem gần nhất trong user_history để tránh nhàm chán."),
        ("BƯỚC 4", EMERALD_SOFT, EMERALD_BORDER, ACCENT_EMERALD_TEXT, "Xoay vòng Softmax", f"Lấy mẫu Softmax cho Hero Top {VERIFIED_METRICS['hero_top_k']} và xáo trộn Top {VERIFIED_METRICS['feed_top_k']} danh sách gợi ý."),
    ]
    box_w = 2.72
    gap = 0.38
    for i, (step, bg, bd, fg, title, desc) in enumerate(stages):
        x = 0.65 + i * (box_w + gap)
        add_rect(slide, (emu(x), emu(1.94), emu(box_w), emu(3.92)), fill=bg, line=bd, line_pt=1.25, rounded=True)
        add_textbox(
            slide,
            ctx,
            step,
            (emu(x + 0.22), emu(2.16), emu(box_w - 0.44), emu(0.34)),
            size_pt=12,
            color=fg,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            title,
            (emu(x + 0.22), emu(2.58), emu(box_w - 0.44), emu(0.75)),
            size_pt=16.5,
            color=INK_PRIMARY,
            bold=True,
            line_spacing=1.22,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            desc,
            (emu(x + 0.22), emu(3.48), emu(box_w - 0.44), emu(2.20)),
            size_pt=12.8,
            color=INK_SECONDARY,
            line_spacing=1.30,
            pad_lr=0,
            pad_tb=0,
        )
        if i < len(stages) - 1:
            add_textbox(
                slide,
                ctx,
                "→",
                (emu(x + box_w + 0.02), emu(3.58), emu(0.34), emu(0.55)),
                size_pt=24,
                color=ACCENT_AMBER_TEXT,
                bold=True,
                align=PP_ALIGN.CENTER,
                pad_lr=0,
                pad_tb=0,
            )

    add_rect(slide, (emu(0.65), emu(6.14), emu(12.03), emu(0.64)), fill=AMBER_SOFT, line=AMBER_BORDER, rounded=True)
    add_textbox(
        slide,
        ctx,
        "Cấu hình động: Mọi trọng số chấm điểm lưu trong bảng algorithm_configs (cache TTL 30s), bảo vệ BMI < 18.5 không cắt giảm calo.",
        (emu(0.85), emu(6.24), emu(11.63), emu(0.44)),
        size_pt=12.5,
        color=ACCENT_AMBER_TEXT,
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        pad_lr=0,
        pad_tb=0,
    )

    set_notes(
        slide,
        "Slide 5: Trình bày quy trình 4 bước của thuật toán gợi ý CARS từ lọc cứng dị ứng và bán kính PostGIS, chấm điểm đa ngữ cảnh kết hợp Random Forest 15 nhãn thời tiết và BMI Mifflin-St Jeor, phạt lặp -6.0 điểm đến lấy mẫu Softmax Top 8/Top 10.",
    )


def build_slide_06_context_rules_and_fallback(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 6: Bảng context_rules & Cơ chế Fallback đa tầng."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        6,
        "Phần 2 · Bảng context_rules & Cơ chế Fallback",
        "Luật ngữ cảnh động trong DB và cơ chế Fallback bảo đảm luôn có gợi ý",
    )

    # Left half: context_rules & category_weather_labels
    add_rect(slide, (emu(0.65), emu(1.72), emu(5.85), emu(5.06)), fill=AMBER_SOFT, line=AMBER_BORDER, rounded=True)
    add_textbox(
        slide,
        ctx,
        "Bảng context_rules & category_weather_labels",
        (emu(0.90), emu(1.90), emu(5.35), emu(0.45)),
        size_pt=14.5,
        color=ACCENT_AMBER_TEXT,
        bold=True,
        pad_lr=0,
        pad_tb=0,
    )

    rules_items = [
        ("15 nhãn thời tiết (Random Forest)", "Ánh xạ điều kiện nhiệt độ, mưa, độ ẩm sang nhóm món nhận 100đ (hợp ngữ cảnh) vs 40đ."),
        ("Luật ngữ cảnh động (context_rules)", "Ghép dải nhiệt độ + thời tiết + buổi ăn (Sáng/Trưa/Tối) → nhóm món & active_context_tags."),
        ("Thưởng mùa nguyên liệu", "Nguyên liệu đúng mùa (+4.5đ), quanh năm (+1.5đ); Admin tự thêm/bật/tắt luật trên Web Admin."),
    ]
    for i, (h, d) in enumerate(rules_items):
        y = 2.52 + i * 1.38
        add_rect(slide, (emu(0.90), emu(y), emu(5.35), emu(1.22)), fill=BG_WHITE, line=BORDER_LIGHT, rounded=True)
        add_textbox(
            slide,
            ctx,
            h,
            (emu(1.10), emu(y + 0.12), emu(4.95), emu(0.34)),
            size_pt=13.5,
            color=INK_PRIMARY,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            d,
            (emu(1.10), emu(y + 0.48), emu(4.95), emu(0.66)),
            size_pt=12,
            color=INK_SECONDARY,
            line_spacing=1.24,
            pad_lr=0,
            pad_tb=0,
        )

    # Right half: Multi-layer Fallback
    add_rect(slide, (emu(6.80), emu(1.72), emu(5.88), emu(5.06)), fill=BLUE_SOFT, line=BLUE_BORDER, rounded=True)
    add_textbox(
        slide,
        ctx,
        "Cơ chế Fallback đa tầng (An toàn & Liên tục)",
        (emu(7.04), emu(1.90), emu(5.40), emu(0.45)),
        size_pt=14.5,
        color=ACCENT_BLUE_TEXT,
        bold=True,
        pad_lr=0,
        pad_tb=0,
    )

    fallbacks = [
        ("1. Fallback Thời tiết & Luật", "DB chưa cấu hình nhãn → fallback ma trận 7 trục; API OpenWeatherMap lỗi → dùng thời tiết dự phòng."),
        ("2. Fallback Mùa & Ngân sách", "Chưa gắn nguyên liệu → fallback mùa danh mục (+2.0đ); lọc ngân sách 3 tầng không vượt trần giá."),
        ("3. Fallback GPS (> 50 km) & Empty", "Ngoài vùng phủ → tự neo tọa độ HVNN (VNUA) kèm banner; ít quán → nút Mở rộng bán kính (+5 km)."),
    ]
    for i, (h, d) in enumerate(fallbacks):
        y = 2.52 + i * 1.38
        add_rect(slide, (emu(7.04), emu(y), emu(5.40), emu(1.22)), fill=BG_WHITE, line=BORDER_LIGHT, rounded=True)
        add_textbox(
            slide,
            ctx,
            h,
            (emu(7.24), emu(y + 0.12), emu(5.00), emu(0.34)),
            size_pt=13.5,
            color=INK_PRIMARY,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            d,
            (emu(7.24), emu(y + 0.48), emu(5.00), emu(0.66)),
            size_pt=12,
            color=INK_SECONDARY,
            line_spacing=1.24,
            pad_lr=0,
            pad_tb=0,
        )

    set_notes(
        slide,
        "Slide 6: Giải thích chi tiết bảng context_rules và category_weather_labels cho phép quản trị viên tùy chỉnh luật thời tiết và buổi ăn động, đồng thời trình bày cơ chế Fallback đa tầng từ thời tiết, mùa nguyên liệu, ngân sách 3 tầng cho đến GPS fallback về HVNN và mở rộng bán kính.",
    )


# ---------- PART 3: SLIDE 7–8 + DEMO (Luồng Mobile, Onboarding & Giả lập đổi thời tiết) ----------


def build_slide_07_mobile_onboarding(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 7: Luồng Mobile & Onboarding cá nhân hóa."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        7,
        "Phần 3 · Luồng Mobile & Onboarding",
        "Luồng trải nghiệm khép kín: Onboarding BMI → Gợi ý thời tiết → Khám phá",
        demo_badge="LIVE DEMO · MOBILE",
    )

    phones = [
        ("mob_onboarding", "1. Onboarding Thể chất", "Nhập chiều cao/cân nặng, tính BMI & chọn mục tiêu"),
        ("mob_home", "2. Trang chủ theo thời tiết", "Banner nhiệt độ thực & danh sách quán gợi ý CARS"),
        ("mob_explore", "3. Khám phá & AI Gacha", "Bốc quán ngẫu nhiên chuẩn gu, calo & bữa tiết kiệm"),
    ]
    card_w = 3.72
    gap = 0.435
    for i, (asset_key, caption, sub) in enumerate(phones):
        x = 0.65 + i * (card_w + gap)
        frame_w = 2.30
        frame_x = x + (card_w - frame_w) / 2.0
        add_rect(
            slide,
            (emu(frame_x - 0.08), emu(1.64), emu(frame_w + 0.16), emu(4.24)),
            fill=PHONE_FRAME_BG,
            line=PHONE_FRAME_BORDER,
            line_pt=1.25,
            rounded=True,
        )
        add_picture_contain(
            slide,
            ctx,
            asset_key,
            (emu(frame_x), emu(1.72), emu(frame_w), emu(4.08)),
        )
        add_textbox(
            slide,
            ctx,
            caption,
            (emu(x), emu(6.00), emu(card_w), emu(0.34)),
            size_pt=14.5,
            color=INK_PRIMARY,
            bold=True,
            align=PP_ALIGN.CENTER,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            sub,
            (emu(x), emu(6.36), emu(card_w), emu(0.54)),
            size_pt=12,
            color=INK_SECONDARY,
            align=PP_ALIGN.CENTER,
            pad_lr=0,
            pad_tb=0,
        )

    set_notes(
        slide,
        "Slide 7: Giới thiệu luồng ứng dụng Mobile Flutter từ đăng nhập hoặc dùng chế độ khách, khảo sát Onboarding tính BMI tức thì và chọn mục tiêu dinh dưỡng, đến Trang chủ gợi ý theo thời tiết và màn Khám phá có tính năng Gacha.",
    )


def build_slide_08_weather_simulation_demo(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 8 + Demo: Giả lập đổi thời tiết trực tiếp."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        8,
        "Phần 3 · Giả lập đổi thời tiết trực tiếp",
        "Demo thay đổi điều kiện thời tiết — Danh sách gợi ý thích ứng tức thời",
        demo_badge="LIVE DEMO · THỜI TIẾT",
    )

    scenarios = [
        (
            "KỊCH BẢN 1 · MƯA LẠNH",
            BLUE_SOFT,
            BLUE_BORDER,
            ACCENT_BLUE_TEXT,
            "16°C · Mưa 8.5 mm (Tối)",
            "Ưu tiên món nóng, nướng, lẩu & bún nước ấm bụng.\n•  Nem nướng Hải Anh\n•  Hong Kong BBQ Kitchen\n•  Bún cá Trâu Quỳ",
        ),
        (
            "KỊCH BẢN 2 · NẮNG GẮT",
            AMBER_SOFT,
            AMBER_BORDER,
            ACCENT_AMBER_TEXT,
            "36.5°C · Trời nắng nóng (Trưa)",
            "Ưu tiên món thanh mát, ăn nhẹ, hạn chế món quá dầu mỡ.\n•  Đặc sản Nem nướng Nha Trang\n•  Nhà hàng ABEO\n•  Mi Sushi & món mát",
        ),
        (
            "KỊCH BẢN 3 · SÁNG MÁT MẺ",
            EMERALD_SOFT,
            EMERALD_BORDER,
            ACCENT_EMERALD_TEXT,
            "22°C · Mát mẻ (Sáng sớm)",
            "Khớp luật buổi sáng trong context_rules, ưu tiên món ăn sáng tiện lợi.\n•  Phở, bún cá, cơm/bún trộn\n•  Quán mở cửa sớm gần HVNN",
        ),
    ]
    cw = 3.78
    cgap = 0.345
    for i, (tag, bg, bd, fg, cond, detail) in enumerate(scenarios):
        x = 0.65 + i * (cw + cgap)
        add_rect(slide, (emu(x), emu(1.74), emu(cw), emu(3.85)), fill=bg, line=bd, rounded=True)
        add_textbox(
            slide,
            ctx,
            tag,
            (emu(x + 0.24), emu(1.94), emu(cw - 0.48), emu(0.32)),
            size_pt=11.5,
            color=fg,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            cond,
            (emu(x + 0.24), emu(2.32), emu(cw - 0.48), emu(0.46)),
            size_pt=14.5,
            color=INK_PRIMARY,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_rect(slide, (emu(x + 0.24), emu(2.88), emu(cw - 0.48), emu(2.48)), fill=BG_WHITE, line=BORDER_LIGHT, rounded=True)
        add_textbox(
            slide,
            ctx,
            detail,
            (emu(x + 0.40), emu(3.04), emu(cw - 0.80), emu(2.18)),
            size_pt=12.5,
            color=INK_SECONDARY,
            line_spacing=1.32,
            space_after_pt=4,
            pad_lr=0,
            pad_tb=0,
        )

    # Bottom Live Demo guide box
    add_rect(slide, (emu(0.65), emu(5.84), emu(12.03), emu(0.96)), fill=CARD_LIGHT, line=EMERALD_BORDER, line_pt=1.5, rounded=True)
    add_textbox(
        slide,
        ctx,
        "Kịch bản Demo trực tiếp ngay sau slide này:",
        (emu(0.90), emu(5.96), emu(11.5), emu(0.32)),
        size_pt=13.5,
        color=ACCENT_EMERALD_TEXT,
        bold=True,
        pad_lr=0,
        pad_tb=0,
    )
    add_textbox(
        slide,
        ctx,
        "1) Chạy Onboarding BMI trên Mobile  →  2) Đổi thời tiết (Mưa lạnh ↔ Nắng gắt)  →  3) Quan sát banner & thứ hạng quán cập nhật tức thời.",
        (emu(0.90), emu(6.30), emu(11.55), emu(0.44)),
        size_pt=12.0,
        color=INK_PRIMARY,
        pad_lr=0,
        pad_tb=0,
    )

    set_notes(
        slide,
        "Slide 8 + Demo: Chuyển sang Demo trực tiếp luồng Onboarding trên Mobile và giả lập đổi thời tiết giữa mưa lạnh 16 độ và trưa nắng gắt 36.5 độ để chứng minh thuật toán CARS cập nhật thứ hạng quán ngay lập tức.",
    )


# ---------- PART 4: SLIDE 9 + DEMO (Bản đồ OSM, chỉ đường ORS & Đánh giá) ----------


def build_slide_09_map_ors_review(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 9 + Demo: Bản đồ OpenStreetMap, chỉ đường OpenRouteService & Đánh giá."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        9,
        "Phần 4 · Bản đồ OSM, Chỉ đường ORS & Đánh giá",
        "Định vị OpenStreetMap, vẽ lộ trình OpenRouteService & đồng bộ đánh giá",
        demo_badge="LIVE DEMO · BẢN ĐỒ",
    )

    # Left: 2 sleek light-framed real screens (Map + Restaurant Detail/Review)
    phones = [
        ("mob_map", "Bản đồ OpenStreetMap"),
        ("mob_detail", "Chi tiết · Chỉ đường · Đánh giá"),
    ]
    for i, (key, cap) in enumerate(phones):
        fx = 0.65 + i * 2.86
        add_rect(
            slide,
            (emu(fx), emu(1.70), emu(2.60), emu(4.56)),
            fill=PHONE_FRAME_BG,
            line=PHONE_FRAME_BORDER,
            line_pt=1.25,
            rounded=True,
        )
        add_picture_contain(
            slide,
            ctx,
            key,
            (emu(fx + 0.08), emu(1.78), emu(2.44), emu(4.40)),
        )
        add_textbox(
            slide,
            ctx,
            cap,
            (emu(fx), emu(6.34), emu(2.60), emu(0.42)),
            size_pt=12.5,
            color=INK_PRIMARY,
            bold=True,
            align=PP_ALIGN.CENTER,
            pad_lr=0,
            pad_tb=0,
        )

    # Right: 3 clear feature cards + Live Demo callout
    features = [
        (
            "Bản đồ tương tác OpenStreetMap",
            BLUE_SOFT,
            BLUE_BORDER,
            ACCENT_BLUE_TEXT,
            "Hiển thị ghim phân loại ẩm thực kèm điểm sao đánh giá quanh Gia Lâm, lọc tức thời theo tọa độ PostGIS.",
        ),
        (
            "Chỉ đường OpenRouteService (ORS)",
            AMBER_SOFT,
            AMBER_BORDER,
            ACCENT_AMBER_TEXT,
            "Vẽ lộ trình PolylineLayer trực tiếp trên bản đồ, hiển thị khoảng cách & thời gian di chuyển, kiểm tra giới hạn 50 km.",
        ),
        (
            "Đánh giá & Đồng bộ thời gian thực",
            EMERALD_SOFT,
            EMERALD_BORDER,
            ACCENT_EMERALD_TEXT,
            "Viết đánh giá & chấm sao tại Chi tiết quán; ApiService.ratingOverrides cập nhật ngay trên Trang chủ và Bản đồ.",
        ),
    ]
    for i, (heading, bg, bd, fg, desc) in enumerate(features):
        y = 1.70 + i * 1.44
        add_rect(slide, (emu(6.55), emu(y), emu(6.13), emu(1.28)), fill=bg, line=bd, rounded=True)
        add_textbox(
            slide,
            ctx,
            heading,
            (emu(6.80), emu(y + 0.14), emu(5.65), emu(0.36)),
            size_pt=15,
            color=fg,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            desc,
            (emu(6.80), emu(y + 0.50), emu(5.65), emu(0.72)),
            size_pt=12.0,
            color=INK_SECONDARY,
            line_spacing=1.24,
            pad_lr=0,
            pad_tb=0,
        )

    add_rect(slide, (emu(6.55), emu(6.02), emu(6.13), emu(0.76)), fill=CARD_LIGHT, line=EMERALD_BORDER, line_pt=1.5, rounded=True)
    add_textbox(
        slide,
        ctx,
        "Demo trực tiếp: Chọn 1 quán trên bản đồ → Bấm Chỉ đường (ORS) → Gửi đánh giá sao & xem điểm cập nhật ngay.",
        (emu(6.78), emu(6.12), emu(5.68), emu(0.56)),
        size_pt=12,
        color=ACCENT_EMERALD_TEXT,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
        line_spacing=1.22,
        pad_lr=0,
        pad_tb=0,
    )

    set_notes(
        slide,
        "Slide 9 + Demo: Trình diễn bản đồ OpenStreetMap hiển thị các quán ăn quanh Gia Lâm kèm điểm sao, gọi OpenRouteService để vẽ tuyến đường chỉ dẫn và thực hiện gửi đánh giá sao đồng bộ thời gian thực giữa các màn hình.",
    )


# ---------- PART 5: SLIDE 10–12 + DEMO (Web Admin VueJS, Hiệu năng & Kết luận) ----------


def build_slide_10_web_admin(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 10 + Demo: Quản trị VueJS & Biểu đồ thống kê."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        10,
        "Phần 5 · Cổng Quản trị VueJS & Thống kê",
        "Quản trị dữ liệu, cấu hình thuật toán CARS & Dashboard biểu đồ hành vi",
        demo_badge="LIVE DEMO · ADMIN",
    )

    add_rect(slide, (emu(0.65), emu(1.72), emu(5.20), emu(5.08)), fill=BG_WHITE, line=BORDER_LIGHT, rounded=True)
    add_picture_contain(slide, ctx, "web_admin", (emu(0.80), emu(1.86), emu(4.90), emu(4.80)))

    modules = [
        ("Dashboard Thống kê (vue-chartjs)", "4 thẻ KPI tổng quan và biểu đồ Bar/Doughnut: Top 5 quán xem/chỉ đường, phân bố khung giờ & thời tiết."),
        ("Quản lý Quán ăn & Thực đơn", "CRUD 204 quán, chọn tọa độ trên bản đồ Leaflet, gán đa khung bữa ăn & tải ảnh Cloudinary."),
        ("Cấu hình CARS & context_rules", "Tinh chỉnh trọng số thuật toán theo %, gán 15 nhãn thời tiết & chuẩn hóa từ điển dị ứng."),
        ("Kiểm duyệt cộng đồng", "Xử lý báo cáo quán ăn, quản lý đánh giá người dùng & thẻ món ăn động."),
    ]
    for i, (name, desc) in enumerate(modules):
        y = 1.72 + i * 1.29
        add_rect(slide, (emu(6.15), emu(y), emu(6.53), emu(1.14)), fill=CARD_LIGHT, line=BORDER_LIGHT, rounded=True)
        add_rect(slide, (emu(6.15), emu(y + 0.18), emu(0.07), emu(0.78)), fill=ACCENT_AMBER)
        add_textbox(
            slide,
            ctx,
            name,
            (emu(6.38), emu(y + 0.12), emu(6.15), emu(0.34)),
            size_pt=14.5,
            color=INK_PRIMARY,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            desc,
            (emu(6.38), emu(y + 0.50), emu(6.15), emu(0.56)),
            size_pt=12,
            color=INK_SECONDARY,
            line_spacing=1.24,
            pad_lr=0,
            pad_tb=0,
        )

    set_notes(
        slide,
        "Slide 10 + Demo: Trình diễn cổng quản trị Vue 3 gồm Dashboard KPI và biểu đồ hành vi vue-chartjs, quản lý quán và thực đơn có bản đồ Leaflet, cấu hình động trọng số CARS và bảng context_rules, cùng kiểm duyệt đánh giá.",
    )


def build_slide_11_benchmark(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 11: Đo hiệu năng thực nghiệm PostGIS & CARS."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    min_ms = min(r.elapsed_ms for r in ctx.benchmark)
    max_ms = max(r.elapsed_ms for r in ctx.benchmark)
    target_ms = int(VERIFIED_METRICS["target_ms"])

    add_slide_chrome(
        slide,
        ctx,
        11,
        "Phần 5 · Đo hiệu năng thực nghiệm",
        f"Phản hồi thực tế chỉ {min_ms:.2f}–{max_ms:.2f} ms trên PostGIS (ngưỡng < {target_ms} ms)",
    )

    add_rect(slide, (emu(0.65), emu(1.68), emu(12.03), emu(4.32)), fill=CARD_LIGHT, line=BORDER_LIGHT, rounded=True)

    cd = CategoryChartData()
    cd.categories = [f"{r.scenario_id}: {r.name}" for r in ctx.benchmark]
    cd.add_series(nfc("Độ trễ (ms)"), [round(r.elapsed_ms, 2) for r in ctx.benchmark])

    gf = slide.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED,
        emu(0.85),
        emu(1.80),
        emu(11.63),
        emu(4.06),
        cd,
    )
    chart = gf.chart
    chart.has_legend = False
    chart.value_axis.minimum_scale = 0
    chart.value_axis.maximum_scale = target_ms
    chart.value_axis.major_unit = 100
    chart.value_axis.tick_labels.font.name = FONT_FAMILY
    chart.value_axis.tick_labels.font.size = Pt(12)
    chart.value_axis.tick_labels.font.color.rgb = INK_MUTED

    chart.category_axis.reverse_order = True
    chart.category_axis.tick_labels.font.name = FONT_FAMILY
    chart.category_axis.tick_labels.font.size = Pt(12.5)
    chart.category_axis.tick_labels.font.color.rgb = INK_PRIMARY

    plot = chart.plots[0]
    plot.has_data_labels = True
    plot.data_labels.number_format = '0.00" ms"'
    plot.data_labels.number_format_is_linked = False
    plot.data_labels.font.name = FONT_FAMILY
    plot.data_labels.font.size = Pt(12.5)
    plot.data_labels.font.bold = True
    plot.data_labels.font.color.rgb = INK_PRIMARY

    series = plot.series[0]
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = ACCENT_AMBER

    add_rect(slide, (emu(0.65), emu(6.16), emu(12.03), emu(0.64)), fill=AMBER_SOFT, line=AMBER_BORDER, rounded=True)
    add_textbox(
        slide,
        ctx,
        f"6 kịch bản PostGIS (GiST + chống N+1)  ·  Min: {min_ms:.2f} ms  ·  Max: {max_ms:.2f} ms  ·  Mục tiêu: < {target_ms} ms",
        (emu(0.85), emu(6.24), emu(11.63), emu(0.48)),
        size_pt=12.0,
        color=ACCENT_AMBER_TEXT,
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        pad_lr=0,
        pad_tb=0,
    )

    set_notes(
        slide,
        f"Slide 11: Kết quả đo hiệu năng thực nghiệm qua 6 kịch bản ngữ cảnh đạt từ {min_ms:.2f} đến {max_ms:.2f} mili giây, nhanh hơn nhiều so với ngưỡng 500 ms nhờ chỉ mục không gian GiST và tối ưu truy vấn chống N+1 bằng selectinload và joinedload.",
    )


def build_slide_12_conclusion(prs: Presentation, ctx: BuildContext) -> None:
    """Slide 12: Kiểm thử, Kết luận & Hướng phát triển."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_chrome(
        slide,
        ctx,
        12,
        "Phần 5 · Kiểm thử, Kết luận & Hướng phát triển",
        "Hoàn thiện hệ sinh thái PTC1 — Kiểm thử toàn diện & sẵn sàng mở rộng",
    )

    # Top row: 3 bright QA KPI cards
    stats = [
        (str(VERIFIED_METRICS["pytest_passed"]), AMBER_SOFT, AMBER_BORDER, ACCENT_AMBER_TEXT, "Backend pytest", "API, CARS, ảnh & đồng bộ tài liệu"),
        (str(VERIFIED_METRICS["flutter_tests"]), BLUE_SOFT, BLUE_BORDER, ACCENT_BLUE_TEXT, "Flutter tests", "UI Editorial, tương tác & màn nhỏ"),
        (str(VERIFIED_METRICS["flutter_analyze_issues"]), EMERALD_SOFT, EMERALD_BORDER, ACCENT_EMERALD_TEXT, "Lỗi Analyze", f"Web Vitest {VERIFIED_METRICS['web_tests']} · Docker & evn/"),
    ]
    sw = 3.78
    sgap = 0.345
    for i, (num, bg, bd, fg, title, desc) in enumerate(stats):
        x = 0.65 + i * (sw + sgap)
        add_rect(slide, (emu(x), emu(1.68), emu(sw), emu(1.38)), fill=bg, line=bd, rounded=True)
        add_textbox(
            slide,
            ctx,
            num,
            (emu(x + 0.22), emu(1.86), emu(1.35), emu(0.96)),
            size_pt=32,
            color=fg,
            bold=True,
            valign=MSO_ANCHOR.MIDDLE,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            title,
            (emu(x + 1.62), emu(1.86), emu(2.02), emu(0.38)),
            size_pt=14.5,
            color=INK_PRIMARY,
            bold=True,
            pad_lr=0,
            pad_tb=0,
        )
        add_textbox(
            slide,
            ctx,
            desc,
            (emu(x + 1.62), emu(2.24), emu(2.02), emu(0.72)),
            size_pt=11.5,
            color=INK_SECONDARY,
            line_spacing=1.22,
            pad_lr=0,
            pad_tb=0,
        )

    # Middle row: Conclusion vs Future Work
    add_rect(slide, (emu(0.65), emu(3.30), emu(5.82), emu(2.60)), fill=CARD_LIGHT, line=EMERALD_BORDER, rounded=True)
    add_textbox(
        slide,
        ctx,
        "Kết luận dự án",
        (emu(0.92), emu(3.46), emu(5.28), emu(0.40)),
        size_pt=16,
        color=ACCENT_EMERALD_TEXT,
        bold=True,
        pad_lr=0,
        pad_tb=0,
    )
    achieved = "\n".join(
        [
            "•  Hoàn thiện trọn vẹn 3 phân hệ: Backend, Mobile & Web Admin.",
            "•  Gợi ý CARS đa ngữ cảnh + Fallback phản hồi dưới 74 ms.",
            "•  Đóng gói Docker Compose & môi trường evn/ dễ triển khai.",
        ]
    )
    add_textbox(
        slide,
        ctx,
        achieved,
        (emu(0.92), emu(3.94), emu(5.28), emu(1.85)),
        size_pt=13,
        color=INK_PRIMARY,
        line_spacing=1.30,
        space_after_pt=6,
        pad_lr=0,
        pad_tb=0,
    )

    add_rect(slide, (emu(6.86), emu(3.30), emu(5.82), emu(2.60)), fill=CARD_LIGHT, line=BLUE_BORDER, rounded=True)
    add_textbox(
        slide,
        ctx,
        "Hạn chế & Hướng phát triển",
        (emu(7.13), emu(3.46), emu(5.28), emu(0.40)),
        size_pt=16,
        color=ACCENT_BLUE_TEXT,
        bold=True,
        pad_lr=0,
        pad_tb=0,
    )
    future = "\n".join(
        [
            "•  Mở rộng dữ liệu quán ăn ra ngoài khu vực Gia Lâm – VNUA.",
            "•  Phát triển gợi ý cho nhóm nhiều người (Group Recommendation).",
            "•  Tích hợp Collaborative Filtering khai thác sâu user_history.",
        ]
    )
    add_textbox(
        slide,
        ctx,
        future,
        (emu(7.13), emu(3.94), emu(5.28), emu(1.85)),
        size_pt=13,
        color=INK_PRIMARY,
        line_spacing=1.30,
        space_after_pt=6,
        pad_lr=0,
        pad_tb=0,
    )

    # Closing Q&A bar
    add_rect(slide, (emu(0.65), emu(6.14), emu(12.03), emu(0.70)), fill=AMBER_PILL, line=AMBER_BORDER, rounded=True)
    add_textbox(
        slide,
        ctx,
        "Cảm ơn đã lắng nghe!  ·  Trân trọng mời đặt câu hỏi & trao đổi (Q&A)",
        (emu(0.85), emu(6.28), emu(11.63), emu(0.42)),
        size_pt=16.5,
        color=ACCENT_AMBER_TEXT,
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
        pad_lr=0,
        pad_tb=0,
    )

    set_notes(
        slide,
        "Slide 12: Tổng kết kết quả kiểm thử tự động hơn 517 pytest, 380 Flutter test và 0 lỗi analyze, khẳng định hệ sinh thái PTC1 hoàn thiện 3 phân hệ và sẵn sàng mở rộng địa bàn, gợi ý theo nhóm và Collaborative Filtering. Cảm ơn và mời đặt câu hỏi.",
    )


SLIDE_BUILDERS = (
    build_slide_01_cover,
    build_slide_02_problem,
    build_slide_03_architecture,
    build_slide_04_postgis_db,
    build_slide_05_cars_algorithm,
    build_slide_06_context_rules_and_fallback,
    build_slide_07_mobile_onboarding,
    build_slide_08_weather_simulation_demo,
    build_slide_09_map_ors_review,
    build_slide_10_web_admin,
    build_slide_11_benchmark,
    build_slide_12_conclusion,
)


# ==============================================================================
# ATOMIC SAVE & ORCHESTRATION
# ==============================================================================


def save_atomic(prs: Presentation, out_path: Path) -> None:
    """Write `.pptx` to a temp file in the target folder, verify it opens, then atomically swap."""
    fd, tmp_name = tempfile.mkstemp(dir=str(out_path.parent), prefix=".ptc1_", suffix=".pptx.tmp")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        prs.save(str(tmp_path))
        Presentation(str(tmp_path))
        os.replace(str(tmp_path), str(out_path))
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def generate_presentation(
    output_path: Path = DEFAULT_OUTPUT,
    benchmark_path: Path = DEFAULT_BENCHMARK,
    assets: Optional[Dict[str, Path]] = None,
    font_dir: Path = DEFAULT_FONT_DIR,
) -> Tuple[Path, List[str]]:
    """Validate all inputs, construct all 12 light-theme slides, and save atomically."""
    resolved_out = validate_output_path(output_path)
    font_regular, font_bold = require_fonts(font_dir)
    asset_map = dict(DEFAULT_ASSETS if assets is None else assets)
    asset_sizes = require_assets(asset_map)
    benchmark_rows = load_benchmark(benchmark_path, target_ms=float(VERIFIED_METRICS["target_ms"]))

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    warnings: List[str] = []
    with tempfile.TemporaryDirectory(prefix="ptc1_ppt_assets_") as tmp_dir:
        ctx = BuildContext(
            assets=asset_map,
            asset_sizes=asset_sizes,
            benchmark=benchmark_rows,
            font_regular=font_regular,
            font_bold=font_bold,
            temp_dir=Path(tmp_dir),
            warnings=warnings,
        )
        for builder in SLIDE_BUILDERS:
            builder(prs, ctx)

        save_atomic(prs, resolved_out)

    return resolved_out, warnings


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate PTC1_Presentation.pptx")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Target .pptx file path (default: docs/academic/PTC1_Presentation.pptx)",
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=DEFAULT_BENCHMARK,
        help="Path to recommendations_benchmark.json",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)
    out, warnings = generate_presentation(output_path=args.output, benchmark_path=args.benchmark)
    print(f"Generated presentation: {out} ({len(SLIDE_BUILDERS)} slides)")
    for w in warnings:
        print(f"WARNING: {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
