#!/usr/bin/env python3
"""Generate a 13-slide Vietnamese PTC1 defense deck directly from the Canva template.

Clones the user's chosen Canva template (`Green Clean Nutrition Tech & App Pitch Deck
Presentation.pptx`, 10 slides, 20.0 x 11.25 in) at the OPC relationship level into
13 slides while keeping the original template file and `docs/academic/PTC1_Presentation.pptx`
completely untouched.

Preserves the authentic Canva Fresh Cream (#FDFDF1) / Mint (#DFF8E8) / Lime (#E8FFB1) /
Deep Forest (#1F5E37) visual identity (split backgrounds, concentric white rings,
floating cards, rounded icon badges, concentric scale circles, and laptop frame),
strips placeholder English copy and decorative search-bar overlays, standardizes
typography to Segoe UI (Unicode NFC, lang="vi-VN"), embeds fresh real Mobile captures
plus genuine Vue 3 Web Admin screenshots, updated 26-table ERD and architecture diagrams,
and inserts a native editable PowerPoint benchmark chart from JSON.

Usage:
    evn/venv/Scripts/python.exe scripts/reports/generate_canva_defense_ppt.py
    evn/venv/Scripts/python.exe scripts/reports/generate_canva_defense_ppt.py --export-pdf docs/academic/PTC1_Canva_Presentation.pdf
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unicodedata
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
import zipfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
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

SLIDE_W_IN = 20.0
SLIDE_H_IN = 11.25
TOTAL_SLIDES = 13
PPTX_FONT = "Segoe UI"

# Exact colors sampled from Green Clean Nutrition Tech & App Pitch Deck Presentation.pptx
RGB_CREAM = (253, 253, 241)       # #FDFDF1
RGB_MINT = (223, 248, 232)        # #DFF8E8
RGB_LIME = (232, 255, 177)        # #E8FFB1
RGB_LIME_DEEP = (195, 232, 108)
RGB_FOREST = (31, 94, 55)         # #1F5E37
RGB_FOREST_DARK = (18, 56, 33)
RGB_EMERALD = (16, 128, 86)
RGB_INK = (46, 46, 46)            # #2E2E2E
RGB_MUTED = (82, 98, 88)
RGB_WHITE = (255, 255, 255)
RGB_SAGE_LINE = (190, 222, 200)
RGB_SOFT_MINT = (238, 251, 242)

C_CREAM = RGBColor(*RGB_CREAM)
C_MINT = RGBColor(*RGB_MINT)
C_LIME = RGBColor(*RGB_LIME)
C_LIME_DEEP = RGBColor(*RGB_LIME_DEEP)
C_FOREST = RGBColor(*RGB_FOREST)
C_FOREST_DARK = RGBColor(*RGB_FOREST_DARK)
C_EMERALD = RGBColor(*RGB_EMERALD)
C_INK = RGBColor(*RGB_INK)
C_MUTED = RGBColor(*RGB_MUTED)
C_WHITE = RGBColor(*RGB_WHITE)
C_SAGE_LINE = RGBColor(*RGB_SAGE_LINE)
C_SOFT_MINT = RGBColor(*RGB_SOFT_MINT)

TEAM_MEMBERS: Tuple[Tuple[str, str], ...] = (
    ("Nguyễn Xuân Lộc (NT)", "Backend FastAPI · PostGIS · RBAC"),
    ("Lương Đức Mạnh", "AI/ML · CARS · Dữ liệu & GLSL"),
    ("Trần Văn Thành", "Mobile Flutter · Core, Map & Offline"),
    ("Vũ Thị Mai Lan", "Mobile Flutter · UI, Onboarding & Macro"),
    ("Lại Hoàng Thành", "Web Admin Vue 3 · QA & Tài liệu"),
)

TEAM_ASSIGNMENTS: Tuple[Tuple[str, str, str, str, Tuple[str, ...]], ...] = (
    (
        "01",
        "Nguyễn Xuân Lộc (NT)",
        "Leader · Backend Developer",
        "BE · PostGIS",
        (
            "Hạ tầng FastAPI, Git, Docker & bảo mật PBKDF2",
            "Thiết kế CSDL PostgreSQL + PostGIS (26 bảng)",
            "API Auth/RBAC, phiên auth_sessions & Cloudinary",
            "CRUD quán/món/hồ sơ, Geocoding, Review & Pytest",
        ),
    ),
    (
        "02",
        "Lương Đức Mạnh",
        "Data, Logic & AI/ML Developer",
        "AI/ML · CARS",
        (
            "Open-Meteo/OWM & Random Forest 15 nhãn (96k)",
            "Thuật toán CARS, 25 luật ngữ cảnh & opinion",
            "Dữ liệu Gia Lâm, mùa, nguyên liệu & Macro",
            "Auto-seed, algorithm_configs, Pytest & GLSL",
        ),
    ),
    (
        "03",
        "Trần Văn Thành",
        "Mobile Developer 1 (Flutter)",
        "Mobile · Core",
        (
            "Khung Flutter 4 tab, API client & khôi phục phiên",
            "Bản đồ số, định vị đa tầng GPS/IP & lộ trình",
            "Chế độ ngoại tuyến (cache/queue) & đa ngôn ngữ",
            "Màn hình Lịch sử, Yêu thích, Đánh giá & Báo cáo",
        ),
    ),
    (
        "04",
        "Vũ Thị Mai Lan",
        "Mobile Developer 2 (Flutter)",
        "Mobile · UI",
        (
            "Hệ thống UI chung, Welcome & luồng Khách",
            "Đăng nhập, đăng ký, Tài khoản, BMI & sửa hồ sơ",
            "Khảo sát Onboarding & dinh dưỡng (mục tiêu/dị ứng)",
            "Trang chủ, Khám phá, Tìm kiếm & Chi tiết (Macro)",
        ),
    ),
    (
        "05",
        "Lại Hoàng Thành",
        "Web Admin, QA & Tài liệu",
        "Web · QA · Docs",
        (
            "Web Admin Vue 3 + TS: KPI, quán, menu, người dùng",
            "Nguyên liệu/mùa, duyệt review, luật & trọng số",
            "Kiểm thử tự động & thủ công (Android/Web), Excel",
            "Đặc tả, sơ đồ ERD/UML, báo cáo, slide & video",
        ),
    ),
)

DEFAULT_ASSETS: Dict[str, Path] = {
    "arch": REPO_ROOT / "docs" / "diagrams" / "architecture-diagram.png",
    "erd": REPO_ROOT / "docs" / "diagrams" / "erd-diagram.png",
    "mob_onboarding": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_1_onboarding" / "frame_0180.jpg",
    "mob_home": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_2_home" / "frame_0050.jpg",
    "mob_search": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_3_search" / "frame_0180.jpg",
    "mob_explore": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_1_onboarding" / "frame_0350.jpg",
    "mob_gacha": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_4_explore" / "frame_0240.jpg",
    "mob_detail": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_5_detail" / "frame_0260.jpg",
    "mob_macro": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_5_detail" / "frame_0160.jpg",
    "mob_map_route": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_7_map" / "frame_0230.jpg",
    "mob_map_sat": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_7_map" / "frame_0330.jpg",
    "web_admin_rules": REPO_ROOT / "docs" / "media" / "demo-captures" / "web_admin" / "admin_weather_rules.png",
    "web_admin_rest": REPO_ROOT / "docs" / "media" / "demo-captures" / "web_admin" / "admin_restaurants.png",
}

FORBIDDEN_PLACEHOLDERS: Tuple[str, ...] = (
    "lorem ipsum",
    "salford",
    "reallygreatsite",
    "tam:",
    "sam:",
    "som:",
    "obesity",
    "bio-hacker",
    "seed round",
    "mail adress",
    "predictive glucose",
    "wearable sync",
    "auto-grocery",
)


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
    phone_home_clean: Path
    phone_home_cap: Path
    phone_onboarding: Path
    phone_explore: Path
    phone_gacha: Path
    phone_search: Path
    phone_detail: Path
    phone_macro_clean: Path
    phone_map_route: Path
    phone_map_sat_clean: Path
    card_arch: Path
    card_erd: Path
    screen_web_rules: Path
    card_web_rest_inset: Path


def nfc(text: str) -> str:
    """Normalize Vietnamese text to Unicode NFC form."""
    return unicodedata.normalize("NFC", text)


def _load_ttf(font_dir: Path, weight: str, size: int) -> ImageFont.FreeTypeFont:
    """Load a BeVietnamPro TTF font for Pillow caption pill rendering."""
    mapping = {
        "regular": "BeVietnamPro-Regular.ttf",
        "medium": "BeVietnamPro-Medium.ttf",
        "semibold": "BeVietnamPro-SemiBold.ttf",
        "bold": "BeVietnamPro-Bold.ttf",
    }
    return ImageFont.truetype(str(font_dir / mapping[weight]), size=size)


def validate_cli_paths(
    template_path: Path,
    output_path: Path,
    benchmark_path: Path,
    font_dir: Path,
) -> Tuple[Path, Path, Path, Path]:
    """Validate CLI paths upfront before mutating or creating any files.

    Raises:
        FileNotFoundError: When template, benchmark JSON, fonts, or output parent dir are missing.
        ValueError: When extensions are wrong or output tries to overwrite a protected PPTX.
        PermissionError: When output parent directory is not writable.
    """
    t_resolved = template_path.resolve()
    if not t_resolved.is_file():
        raise FileNotFoundError(f"Template PPTX not found: {t_resolved}")
    if t_resolved.suffix.lower() != ".pptx":
        raise ValueError(f"Template path must end with .pptx: {template_path}")

    if not str(output_path).strip() or output_path.suffix.lower() != ".pptx":
        raise ValueError(f"Output path must end with .pptx: {output_path}")
    out_resolved = output_path.resolve()
    if out_resolved.exists() and out_resolved.is_dir():
        raise ValueError(f"Output path is a directory: {out_resolved}")
    if out_resolved in (PROTECTED_CANVA_TEMPLATE.resolve(), PROTECTED_HANDOVER_PPTX.resolve(), t_resolved):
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
    for fname in ("BeVietnamPro-Regular.ttf", "BeVietnamPro-Bold.ttf"):
        if not (f_resolved / fname).is_file():
            raise FileNotFoundError(f"Missing required font file: {f_resolved / fname}")

    return t_resolved, out_resolved, b_resolved, f_resolved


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
    """Verify every required screenshot and diagram exists and decodes cleanly."""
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
# OPC CLONING & SHAPE HELPERS (PRESERVES ORIGINAL CANVA TEMPLATE MOTIFS)
# ==============================================================================


def clone_slide_opc(prs: Presentation, src_index: int):
    """Clone a Canva slide at the OPC relationship level so rIds stay isolated.

    Copies background XML and all non-notes/non-layout relationships and remaps
    `a:blip r:embed` attributes to avoid PowerPoint repair dialogs.
    """
    if src_index < 0 or src_index >= len(prs.slides):
        raise IndexError(f"Slide index out of range: {src_index}")
    src = prs.slides[src_index]
    dst = prs.slides.add_slide(src.slide_layout)
    for sh in list(dst.shapes):
        sh._element.getparent().remove(sh._element)

    # Copy exact background XML (e.g. #FDFDF1 Cream or #E8FFB1 Lime)
    src_bg = src._element.find(qn("p:cSld")).find(qn("p:bg"))
    dst_csld = dst._element.find(qn("p:cSld"))
    existing_bg = dst_csld.find(qn("p:bg"))
    if existing_bg is not None:
        dst_csld.remove(existing_bg)
    if src_bg is not None:
        dst_csld.insert(0, deepcopy(src_bg))

    rid_map: Dict[str, str] = {}
    for rel in src.part.rels.values():
        if "notesSlide" in rel.reltype or "slideLayout" in rel.reltype:
            continue
        rid_map[rel.rId] = dst.part.relate_to(rel.target_part, rel.reltype)

    for sh in src.shapes:
        cloned = deepcopy(sh._element)
        for blip in cloned.xpath(".//a:blip"):
            old_rid = blip.get(qn("r:embed"))
            if old_rid and old_rid in rid_map:
                blip.set(qn("r:embed"), rid_map[old_rid])
        dst.shapes._spTree.insert_element_before(cloned, "p:extLst")
    return dst


def reorder_slides(prs: Presentation, desired_order: Sequence[int]) -> None:
    """Reorder presentation slides in-place according to 0-based `desired_order`."""
    sld_id_lst = prs.slides._sldIdLst
    entries = list(sld_id_lst)
    if sorted(desired_order) != list(range(len(entries))):
        raise ValueError(f"Invalid desired_order {desired_order} for {len(entries)} slides.")
    for entry in entries:
        sld_id_lst.remove(entry)
    for idx in desired_order:
        sld_id_lst.append(entries[idx])


def remove_shapes_by_name(slide, names: Sequence[str]) -> None:
    """Remove top-level shapes matching exact names from a slide XML tree."""
    targets = set(names)
    for sh in list(slide.shapes):
        if sh.name in targets:
            sh._element.getparent().remove(sh._element)


def find_shape(slide, name: str):
    """Find a top-level shape by exact name or return None."""
    for sh in slide.shapes:
        if sh.name == name:
            return sh
    return None


def iter_shapes_recursive(shapes) -> Iterable[object]:
    """Yield every shape in a slide tree, descending recursively into GROUP shapes."""
    for sh in shapes:
        yield sh
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from iter_shapes_recursive(sh.shapes)


def _strip_shape_shadow(shape) -> None:
    spPr = getattr(shape._element, "spPr", None)
    if spPr is None:
        return
    eff = spPr.find(qn("a:effectLst"))
    if eff is not None:
        spPr.remove(eff)


def _disable_autofit_and_margins(tf, margin_in: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)) -> None:
    ml, mt, mr, mb = margin_in
    tf.margin_left = Inches(ml)
    tf.margin_top = Inches(mt)
    tf.margin_right = Inches(mr)
    tf.margin_bottom = Inches(mb)
    tf.word_wrap = True


def _apply_run_font(run, font_name: str, size_pt: float, color: RGBColor, bold: bool = False, italic: bool = False) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.italic = italic
    rPr = run._r.get_or_add_rPr()
    rPr.set("lang", "vi-VN")
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rPr.append(el)
        el.set("typeface", font_name)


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
    space_after_pt: float = 0.0,
):
    """Add a clean Segoe UI NFC textbox with zero extra margins."""
    tb = slide.shapes.add_textbox(Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    tf = tb.text_frame
    _disable_autofit_and_margins(tf)
    tf.vertical_anchor = valign
    lines = nfc(text).split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        if space_after_pt > 0:
            p.space_after = Pt(space_after_pt)
        r = p.add_run()
        r.text = line
        _apply_run_font(r, PPTX_FONT, size_pt, color, bold=bold, italic=italic)
    return tb


def add_card(
    slide,
    x_in: float,
    y_in: float,
    w_in: float,
    h_in: float,
    *,
    fill_color: RGBColor = C_WHITE,
    border_color: Optional[RGBColor] = C_SAGE_LINE,
    border_pt: float = 1.0,
    corner_adj: float = 0.08,
):
    """Add a rounded rectangle card styled in the Canva template palette."""
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    sh.adjustments[0] = corner_adj
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    if border_color is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border_color
        sh.line.width = Pt(border_pt)
    _strip_shape_shadow(sh)
    return sh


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
    size_pt: float = 13.5,
    bold: bool = True,
    border_color: Optional[RGBColor] = None,
):
    """Add a capsule pill badge matching the Canva template aesthetic."""
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x_in), Inches(y_in), Inches(w_in), Inches(h_in))
    sh.adjustments[0] = 0.5
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    if border_color is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border_color
        sh.line.width = Pt(1.0)
    _strip_shape_shadow(sh)
    tf = sh.text_frame
    _disable_autofit_and_margins(tf, (0.14, 0.0, 0.14, 0.0))
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = nfc(text)
    _apply_run_font(r, PPTX_FONT, size_pt, text_color, bold=bold)
    return sh


def add_badge_circle(
    slide,
    x_in: float,
    y_in: float,
    d_in: float,
    label: str,
    *,
    fill_color: RGBColor = C_FOREST,
    text_color: RGBColor = C_WHITE,
    size_pt: float = 16.0,
):
    """Add a circular number/code badge."""
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x_in), Inches(y_in), Inches(d_in), Inches(d_in))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    sh.line.fill.background()
    _strip_shape_shadow(sh)
    tf = sh.text_frame
    _disable_autofit_and_margins(tf)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = nfc(label)
    _apply_run_font(r, PPTX_FONT, size_pt, text_color, bold=True)
    return sh


def add_picture_fitted(slide, img_path: Path, x_in: float, y_in: float, *, w_in: Optional[float] = None, h_in: Optional[float] = None):
    """Insert an image preserving native aspect ratio."""
    with Image.open(img_path) as im:
        iw, ih = im.size
    if w_in is not None and h_in is None:
        return slide.shapes.add_picture(str(img_path), Inches(x_in), Inches(y_in), width=Inches(w_in), height=Inches(w_in * ih / iw))
    if h_in is not None and w_in is None:
        return slide.shapes.add_picture(str(img_path), Inches(x_in), Inches(y_in), width=Inches(h_in * iw / ih), height=Inches(h_in))
    if w_in is not None and h_in is not None:
        return slide.shapes.add_picture(str(img_path), Inches(x_in), Inches(y_in), width=Inches(w_in), height=Inches(h_in))
    raise ValueError("Provide at least one of w_in or h_in.")


def add_brand_header(slide, label_text: str, slide_num: int, *, x_in: float = 1.12, y_in: float = 0.56, show_logo: bool = True, light_bg: bool = True) -> None:
    """Place a subtle unified PTC1 brand header and slide number badge."""
    if show_logo:
        add_pill(
            slide,
            x_in,
            y_in,
            3.90,
            0.42,
            label_text,
            fill_color=C_LIME if light_bg else C_MINT,
            text_color=C_FOREST_DARK,
            size_pt=12.5,
        )
        add_textbox(
            slide,
            x_in + 4.18,
            y_in + 0.06,
            6.2,
            0.34,
            "PTC1 Food Map · Nhóm 30 — K68CNTTD · VNUA",
            size_pt=13.0,
            color=C_MUTED,
            bold=True,
        )
    add_pill(
        slide,
        17.95,
        y_in,
        1.15,
        0.42,
        f"{slide_num:02d} / {TOTAL_SLIDES}",
        fill_color=C_MINT if light_bg else C_WHITE,
        text_color=C_FOREST_DARK,
        size_pt=12.5,
        border_color=C_SAGE_LINE,
    )


def set_notes(slide, text: str) -> None:
    """Attach presenter speaker notes in NFC Vietnamese."""
    slide.notes_slide.notes_text_frame.text = nfc(text)


# ==============================================================================
# HIGH-DPI PILLOW MOCKUP RENDERERS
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
    """Render a crisp 2x-DPI upright smartphone bezel with soft drop shadow."""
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

    shadow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    fx0, fy0 = shadow_pad, shadow_pad - 8
    fx1, fy1 = fx0 + frame_w, fy0 + frame_h
    sd.rounded_rectangle([fx0 + 4, fy0 + 18, fx1 + 4, fy1 + 18], radius=72, fill=(18, 56, 33, 62))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=18))
    canvas = Image.alpha_composite(canvas, shadow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        [fx0, fy0, fx1, fy1],
        radius=70,
        fill=bezel_color + (255,),
        outline=(188, 218, 198, 255),
        width=4,
    )
    sx0, sy0 = fx0 + bezel_pad, fy0 + top_chin
    with Image.open(screenshot_path) as raw:
        scr = ImageOps.fit(raw.convert("RGBA"), (screen_w, screen_h), method=Image.Resampling.LANCZOS)
    canvas.paste(scr, (sx0, sy0), _rounded_mask((screen_w, screen_h), radius=48))

    draw = ImageDraw.Draw(canvas)
    pill_w, pill_h = 114, 18
    draw.rounded_rectangle(
        [fx0 + (frame_w - pill_w) // 2, fy0 + 11, fx0 + (frame_w + pill_w) // 2, fy0 + 11 + pill_h],
        radius=9,
        fill=(10, 26, 16, 255),
    )
    ind_w, ind_h = 140, 7
    draw.rounded_rectangle(
        [fx0 + (frame_w - ind_w) // 2, fy1 - 18, fx0 + (frame_w + ind_w) // 2, fy1 - 18 + ind_h],
        radius=4,
        fill=(218, 232, 222, 185),
    )

    if caption:
        f_cap = _load_ttf(font_dir, "bold", 26)
        txt = nfc(caption)
        tw = draw.textlength(txt, font=f_cap)
        bw, bh = int(tw) + 52, 52
        bx0, by0 = (canvas_w - bw) // 2, fy1 + 22
        draw.rounded_rectangle(
            [bx0, by0, bx0 + bw, by0 + bh],
            radius=26,
            fill=accent_color + (255,),
            outline=RGB_FOREST + (55,),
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
    pad: int = 28,
    bg_color: Tuple[int, int, int] = RGB_WHITE,
    border_color: Tuple[int, int, int] = RGB_SAGE_LINE,
) -> Path:
    """Render a diagram or screenshot inside a crisp rounded white card with drop shadow."""
    w, h = target_px
    margin = 22
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([margin, margin + 8, w - margin, h - margin + 8], radius=32, fill=(18, 56, 33, 40))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))
    canvas = Image.alpha_composite(canvas, shadow)

    card = Image.new("RGBA", (w - margin * 2, h - margin * 2), bg_color + (255,))
    with Image.open(img_path) as raw:
        im = raw.convert("RGBA")
        contained = ImageOps.contain(im, (card.width - pad * 2, card.height - pad * 2), method=Image.Resampling.LANCZOS)
        card.paste(
            contained,
            ((card.width - contained.width) // 2, (card.height - contained.height) // 2),
            contained if contained.mode == "RGBA" else None,
        )
    canvas.paste(card, (margin, margin), _rounded_mask(card.size, radius=28))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([margin, margin, w - margin - 1, h - margin - 1], radius=28, outline=border_color + (255,), width=3)
    canvas.save(out_path, format="PNG")
    return out_path


def render_browser_screen_png(screenshot_path: Path, out_path: Path, target_size: Tuple[int, int] = (1920, 1200)) -> Path:
    """Fit a real Vue 3 Web Admin screenshot cleanly into a subtle browser viewport."""
    w, h = target_size
    canvas = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    bar_h = 46
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, w, bar_h], fill=(244, 246, 244, 255))
    draw.line([0, bar_h, w, bar_h], fill=(220, 228, 222, 255), width=2)
    for i, col in enumerate(((239, 95, 86), (244, 190, 62), (62, 198, 92))):
        cx = 22 + i * 24
        draw.ellipse([cx - 6, bar_h // 2 - 6, cx + 6, bar_h // 2 + 6], fill=col + (255,))
    draw.rounded_rectangle([120, 9, w - 120, bar_h - 9], radius=12, fill=(255, 255, 255, 255), outline=(224, 232, 226, 255), width=1)
    with Image.open(screenshot_path) as raw:
        fitted = ImageOps.fit(raw.convert("RGBA"), (w, h - bar_h), method=Image.Resampling.LANCZOS, centering=(0.0, 0.0))
    canvas.paste(fitted, (0, bar_h))
    canvas.save(out_path, format="PNG")
    return out_path


# ==============================================================================
# SLIDE REFINERS (KEEP CANVA TEMPLATE MOTIFS, REPLACE WITH CLEAN PTC1 CONTENT)
# ==============================================================================


def _clear_non_bg_shapes(slide, keep_names: Sequence[str]) -> None:
    """Keep only named structural motif shapes (split panels, concentric rings, icons) from the template."""
    keep = set(keep_names)
    for sh in list(slide.shapes):
        if sh.name not in keep:
            sh._element.getparent().remove(sh._element)


def _scale_group_to(group_shape, left_in: float, top_in: float, width_in: float) -> Tuple[float, float, float, float]:
    """Reposition and uniformly scale a Canva GROUP shape and return its new box in inches."""
    old_w = group_shape.width / 914400.0
    old_h = group_shape.height / 914400.0
    new_h = width_in * (old_h / old_w)
    group_shape.left = Inches(left_in)
    group_shape.top = Inches(top_in)
    group_shape.width = Inches(width_in)
    group_shape.height = Inches(new_h)
    return left_in, top_in, width_in, new_h


def build_slide_01_cover(slide, assets: BuildAssets) -> None:
    """S01 (Template Slide 1): Mint/Cream split, concentric circles, big crisp Home phone."""
    # Keep split mint panel (Group 2), concentric white rings (Group 5, 8), logo mark (Freeform 21)
    _clear_non_bg_shapes(slide, ("Group 2", "Group 5", "Group 8", "Freeform 21"))
    # Slight nudge for the leaf brand mark to align nicely with text
    mark = find_shape(slide, "Freeform 21")
    if mark is not None:
        mark.left, mark.top = Inches(10.88), Inches(1.48)

    add_picture_fitted(slide, assets.phone_home_clean, 2.38, 0.72, h_in=9.82)

    add_textbox(slide, 11.48, 1.54, 6.20, 0.36, "PTC1 FOOD MAP · BẢO VỆ ĐỒ ÁN", size_pt=15.0, color=C_FOREST, bold=True)
    add_textbox(slide, 10.88, 2.26, 8.20, 2.60, "PTC1\nFood Map", size_pt=82.0, color=C_INK, bold=True, line_spacing=0.96)
    add_textbox(
        slide,
        10.88,
        5.08,
        8.05,
        1.20,
        "Hệ thống gợi ý ẩm thực thông minh theo thời tiết thực, vị trí không gian PostGIS và thể trạng dinh dưỡng tại Gia Lâm – VNUA.",
        size_pt=21.5,
        color=C_MUTED,
        line_spacing=1.28,
    )

    # 3 crisp metric tiles matching template palette
    for idx, (val, lbl) in enumerate((("205", "Quán thực địa"), ("768", "Món chuẩn hóa"), ("307", "Ảnh ATTP/HACCP"))):
        mx = 10.88 + idx * 2.75
        add_card(slide, mx, 6.56, 2.55, 1.38, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.14)
        add_textbox(slide, mx + 0.22, 6.72, 2.11, 0.62, val, size_pt=34.0, color=C_FOREST, bold=True)
        add_textbox(slide, mx + 0.22, 7.36, 2.11, 0.40, lbl, size_pt=14.0, color=C_MUTED, bold=True)

    # Signature Canva lime pill CTA
    add_pill(slide, 10.88, 8.40, 4.95, 0.72, "Nhóm 30 — K68CNTTD · VNUA", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=17.0)
    add_textbox(
        slide,
        10.88,
        9.38,
        8.10,
        0.72,
        "GV hướng dẫn & Hội đồng · Khoa CNTT — Học viện Nông nghiệp Việt Nam\nNguyễn Xuân Lộc (NT) · Lương Đức Mạnh · Lại Hoàng Thành · Trần Văn Thành · Vũ Thị Mai Lan",
        size_pt=13.5,
        color=C_MUTED,
        line_spacing=1.32,
    )
    set_notes(slide, "Slide 1 (Mở đầu): Xin chào Hội đồng. Nhóm 30 trình bày đề tài PTC1 Food Map — hệ thống gợi ý quán ăn thông minh theo thời tiết thực, vị trí PostGIS và thể trạng cá nhân tại Gia Lâm – VNUA.")


def build_slide_02_team(slide, assets: BuildAssets) -> None:
    """S02 (Cloned Template Slide 4 — clean Cream canvas): Team members & task division."""
    _ = assets
    _clear_non_bg_shapes(slide, ())
    add_brand_header(slide, "THÀNH VIÊN & PHÂN CÔNG", 2, x_in=1.12, y_in=0.46)

    add_textbox(
        slide,
        1.12,
        1.04,
        17.76,
        0.74,
        "Thành viên Nhóm 30 & Phân công Công việc",
        size_pt=40.0,
        color=C_INK,
        bold=True,
        align=PP_ALIGN.CENTER,
    )
    add_textbox(
        slide,
        1.12,
        1.78,
        17.76,
        0.44,
        "5 thành viên — phân tách rõ Backend, Data & AI/ML, Mobile (Core / UI), Web Admin, QA & Tài liệu",
        size_pt=17.5,
        color=C_MUTED,
        align=PP_ALIGN.CENTER,
    )

    card_styles = (
        (C_FOREST, C_WHITE, C_LIME, C_FOREST_DARK, C_WHITE, C_SAGE_LINE),
        (C_EMERALD, C_WHITE, C_MINT, C_FOREST_DARK, C_WHITE, C_SAGE_LINE),
        (C_FOREST_DARK, C_LIME, C_LIME, C_FOREST_DARK, C_WHITE, C_SAGE_LINE),
        (C_LIME, C_FOREST_DARK, C_FOREST, C_WHITE, C_WHITE, C_SAGE_LINE),
        (C_MINT, C_FOREST_DARK, C_FOREST, C_LIME, C_WHITE, C_SAGE_LINE),
    )

    card_w = 5.66
    card_h = 3.58
    gap_x = 0.39
    row_positions = (
        # Top row: 3 equal cards spanning 1.12 -> 18.88
        (1.12, 2.58),
        (1.12 + card_w + gap_x, 2.58),
        (1.12 + (card_w + gap_x) * 2, 2.58),
        # Bottom row: 2 centered cards
        (4.145, 6.50),
        (4.145 + card_w + gap_x, 6.50),
    )

    for (num, full_name, role_title, badge_txt, tasks), (cx, cy), style in zip(
        TEAM_ASSIGNMENTS, row_positions, card_styles
    ):
        badge_bg, badge_fg, pill_bg, pill_fg, card_bg, border_c = style
        add_card(slide, cx, cy, card_w, card_h, fill_color=card_bg, border_color=border_c, border_pt=1.2, corner_adj=0.07)
        # Thin top accent bar to visually differentiate each role
        bar = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Inches(cx + 0.28),
            Inches(cy + 0.20),
            Inches(card_w - 0.56),
            Inches(0.07),
        )
        bar.adjustments[0] = 0.5
        bar.fill.solid()
        bar.fill.fore_color.rgb = badge_bg
        bar.line.fill.background()
        _strip_shape_shadow(bar)

        add_badge_circle(slide, cx + 0.28, cy + 0.44, 0.72, num, fill_color=badge_bg, text_color=badge_fg, size_pt=17.5)
        add_textbox(slide, cx + 1.14, cy + 0.45, 2.66, 0.36, full_name, size_pt=16.8, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, cx + 1.14, cy + 0.83, 4.24, 0.32, role_title, size_pt=13.5, color=C_MUTED, bold=True)
        add_pill(slide, cx + card_w - 1.82, cy + 0.42, 1.54, 0.36, badge_txt, fill_color=pill_bg, text_color=pill_fg, size_pt=10.5)

        sep = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE,
            Inches(cx + 0.28),
            Inches(cy + 1.30),
            Inches(card_w - 0.56),
            Inches(0.015),
        )
        sep.fill.solid()
        sep.fill.fore_color.rgb = C_SAGE_LINE
        sep.line.fill.background()

        bullet_text = "\n".join(f"• {item}" for item in tasks)
        add_textbox(
            slide,
            cx + 0.28,
            cy + 1.48,
            card_w - 0.56,
            1.90,
            bullet_text,
            size_pt=14.2,
            color=C_INK,
            line_spacing=1.42,
            space_after_pt=4.0,
        )

    add_pill(
        slide,
        4.60,
        10.34,
        10.80,
        0.48,
        "Nguồn phân công: docs/academic/Phan_Cong_Chi_Tiet_Nhom_PTC1.docx · Đồng bộ bộ video hướng dẫn mã nguồn",
        fill_color=C_MINT,
        text_color=C_FOREST_DARK,
        size_pt=12.8,
        border_color=C_SAGE_LINE,
    )
    set_notes(
        slide,
        "Slide 2 (Thành viên & Phân công): Nhóm 30 gồm 5 sinh viên K68CNTTD — Lộc (Leader/Backend), Mạnh (Data/Logic/AI-ML), Trần Thành (Mobile Core/Map/Offline), Mai Lan (Mobile UI/Onboarding/Macro), và Hoàng Thành (Web Admin/QA/Tài liệu). Khớp 100% với Phan_Cong_Chi_Tiet_Nhom_PTC1.docx.",
    )


def build_slide_02_problem(slide, assets: BuildAssets) -> None:
    """S03 (Template Slide 7 — concentric scale circles): Problem & Gia Lâm – VNUA scope."""
    # Keep concentric Mint panel + Forest / Lime / White scale circles + logo + 3 icon shapes
    _clear_non_bg_shapes(
        slide,
        ("Group 2", "Group 5", "Group 8", "Group 11", "Group 14", "Group 17", "Freeform 20"),
    )
    mark = find_shape(slide, "Freeform 20")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.50)
    add_brand_header(slide, "ĐẶT VẤN ĐỀ & PHẠM VI", 3, x_in=1.12, y_in=0.52, show_logo=False)

    # Left Concentric Circles — real verified field scope
    add_textbox(slide, 1.72, 0.57, 7.20, 0.36, "QUY MÔ KHẢO SÁT GIA LÂM – VNUA", size_pt=14.5, color=C_FOREST_DARK, bold=True)
    add_textbox(slide, 2.95, 2.38, 4.60, 0.90, "205 Quán ăn\n192 có ảnh · 204 có giấy phép", size_pt=20.0, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER, line_spacing=1.15)
    add_textbox(slide, 3.05, 4.55, 4.40, 0.90, "768 Món ăn\n211 nguyên liệu · 10 nhóm", size_pt=19.5, color=C_FOREST_DARK, bold=True, align=PP_ALIGN.CENTER, line_spacing=1.15)
    add_textbox(slide, 3.55, 7.15, 3.40, 1.10, "307 Ảnh\nATTP · HACCP\nISO 22000", size_pt=20.0, color=C_FOREST, bold=True, align=PP_ALIGN.CENTER, line_spacing=1.15)

    # Right Cream Panel — problem statement + 3 solution pillars
    add_textbox(slide, 10.62, 1.65, 8.35, 1.85, "Chọn món ăn tại chỗ\ntheo đúng ngữ cảnh", size_pt=46.0, color=C_INK, bold=True, line_spacing=1.08)
    add_textbox(
        slide,
        10.62,
        3.62,
        8.25,
        0.92,
        "Hơn 30.000 sinh viên & cư dân Gia Lâm gặp khó khi chọn quán ăn tại chỗ: app giao hàng đẩy giá 20–30%, xếp hạng cứng và bỏ qua thời tiết, dị ứng.",
        size_pt=18.5,
        color=C_MUTED,
        line_spacing=1.3,
    )

    pillars = [
        ("01", "15 Nhãn thời tiết", "Kết nối Open-Meteo theo giờ & 25 luật context_rules thích ứng mưa, nắng, nồm ẩm.", C_LIME, C_FOREST_DARK),
        ("02", "Không gian PostGIS", "Lọc quán mở cửa >= 30 phút quanh 5–15 km bằng chỉ mục GiST siêu nhanh.", C_MINT, C_FOREST_DARK),
        ("03", "An toàn & BMI", "Loại cứng dị ứng 3 lớp, tính TDEE cá nhân & minh chứng ATTP/HACCP thật.", C_FOREST, C_WHITE),
    ]
    for idx, (num, title, body, bg, fg) in enumerate(pillars):
        py = 4.92 + idx * 1.72
        add_card(slide, 10.62, py, 8.30, 1.48, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.14)
        add_badge_circle(slide, 10.92, py + 0.34, 0.80, num, fill_color=bg, text_color=fg, size_pt=19.0)
        add_textbox(slide, 11.98, py + 0.24, 6.65, 0.40, title, size_pt=20.0, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, 11.98, py + 0.68, 6.65, 0.66, body, size_pt=15.0, color=C_MUTED, line_spacing=1.24)

    set_notes(slide, "Slide 3 (Đặt vấn đề): Sinh viên Gia Lâm – VNUA cần công cụ gợi ý quán ăn tại chỗ nhanh, đúng túi tiền, hợp thời tiết thực và an toàn dị ứng. Nhóm khảo sát thực địa 205 quán, 768 món, 211 nguyên liệu và 307 ảnh minh chứng giấy phép.")


def build_slide_03_architecture(slide, assets: BuildAssets) -> None:
    """S04 (Template Slide 4 — 3 icons top + clean bottom architecture diagram card)."""
    _clear_non_bg_shapes(slide, ("Group 2", "Group 5", "Group 8", "Group 11", "Group 14", "Freeform 17", "Freeform 18", "Freeform 19"))
    add_brand_header(slide, "KIẾN TRÚC HỆ THỐNG", 4, x_in=1.12, y_in=0.46)

    add_textbox(slide, 1.12, 1.08, 17.76, 0.86, "Kiến trúc 3 Tầng PTC1 · Đồng bộ REST API v1", size_pt=42.0, color=C_INK, bold=True, align=PP_ALIGN.CENTER)

    # Shift the 3 Canva icon badges slightly upward for clean spacing above the diagram
    for grp_name, icon_name, gx in (("Group 11", "Freeform 17", 3.40), ("Group 8", "Freeform 18", 9.40), ("Group 14", "Freeform 19", 15.40)):
        g = find_shape(slide, grp_name)
        ic = find_shape(slide, icon_name)
        if g is not None:
            g.top = Inches(2.12)
            g.left = Inches(gx)
        if ic is not None:
            ic.left = Inches(gx + (1.21 - ic.width / 914400.0) / 2.0)
            ic.top = Inches(2.12 + (1.21 - ic.height / 914400.0) / 2.0)

    cols = [
        (1.12, "Mobile Flutter (Thực khách)", "GLSL Weather 60 FPS · Khảo sát BMI\nBản đồ Google Raster · Cache ngoại tuyến"),
        (7.12, "FastAPI + Bộ não CARS", "82 paths (119 HTTP ops) · auth_sessions\nOpen-Meteo (+ OWM) · OSRM 3 chế độ"),
        (13.12, "PostGIS 26 Bảng & Web Admin", "PostgreSQL 14 + PostGIS 3.6 GiST\nWeb Admin Vue 3 + TypeScript (9 tab)"),
    ]
    for cx, title, body in cols:
        add_textbox(slide, cx, 3.48, 5.76, 0.44, title, size_pt=20.0, color=C_FOREST_DARK, bold=True, align=PP_ALIGN.CENTER)
        add_textbox(slide, cx, 3.96, 5.76, 0.88, body, size_pt=14.8, color=C_MUTED, align=PP_ALIGN.CENTER, line_spacing=1.28)

    add_picture_fitted(slide, assets.card_arch, 0.90, 5.04, w_in=18.20)
    add_pill(slide, 6.10, 10.30, 7.80, 0.48, "Tách lớp rõ ràng: Controller → Service → Repository · Static typing 0 any", fill_color=C_MINT, text_color=C_FOREST_DARK, size_pt=13.5)
    set_notes(slide, "Slide 4 (Kiến trúc): Ba tầng độc lập giao tiếp qua REST API v1 (82 paths / 119 HTTP operations), xác thực phiên auth_sessions & RBAC, dữ liệu lưu PostgreSQL 14 + PostGIS 3.6 (26 bảng 3NF).")


def build_slide_04_database(slide, assets: BuildAssets) -> None:
    """S05 (Template Slide 2 — Cream left KPIs / Lime right ERD card)."""
    _clear_non_bg_shapes(slide, ("Group 3", "Freeform 2"))
    mark = find_shape(slide, "Freeform 2")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.56)
    add_brand_header(slide, "CƠ SỞ DỮ LIỆU POSTGIS", 5, x_in=1.68, y_in=0.54, show_logo=False)
    add_pill(slide, 1.68, 0.54, 3.45, 0.42, "CƠ SỞ DỮ LIỆU POSTGIS", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=12.5)

    add_textbox(slide, 1.12, 1.48, 8.20, 1.60, "CSDL 26 Bảng 3NF\n& Chỉ mục PostGIS GiST", size_pt=42.0, color=C_INK, bold=True, line_spacing=1.08)
    add_textbox(
        slide,
        1.12,
        3.22,
        8.20,
        1.00,
        "Đã chuẩn hóa bỏ bảng thông báo cũ, bổ sung auth_sessions, service_license_types và cột service_license_images (JSONB) lưu minh chứng WebP.",
        size_pt=17.5,
        color=C_MUTED,
        line_spacing=1.3,
    )

    kpis = [
        (1.12, 4.55, "26", "Bảng chuẩn 3NF", "Kèm GiST & GIN index"),
        (5.28, 4.55, "205", "Quán Gia Lâm", "192 có ảnh · 204 có phép"),
        (1.12, 6.50, "768", "Món ăn chuẩn", "211 nguyên liệu · 10 nhóm"),
        (5.28, 6.50, "96.000", "Mẫu thời tiết", "15 nhãn · 5 mùa · 25 luật"),
    ]
    for kx, ky, big, title, sub in kpis:
        add_card(slide, kx, ky, 3.92, 1.68, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.14)
        add_textbox(slide, kx + 0.28, ky + 0.22, 3.36, 0.64, big, size_pt=38.0, color=C_FOREST, bold=True)
        add_textbox(slide, kx + 0.28, ky + 0.88, 3.36, 0.34, title, size_pt=16.5, color=C_INK, bold=True)
        add_textbox(slide, kx + 0.28, ky + 1.22, 3.36, 0.30, sub, size_pt=13.0, color=C_MUTED)

    add_card(slide, 1.12, 8.58, 8.08, 1.56, fill_color=C_FOREST, border_color=None, corner_adj=0.14)
    add_textbox(slide, 1.44, 8.80, 7.44, 0.36, "TRUY VẤN KHÔNG GIAN & HIỆU NĂNG CAO", size_pt=13.5, color=C_LIME, bold=True)
    add_textbox(
        slide,
        1.44,
        9.22,
        7.44,
        0.72,
        "ST_DWithin & ST_Distance trên WGS84 geography Point; selectinload / joinedload triệt tiêu truy vấn N+1.",
        size_pt=15.5,
        color=C_WHITE,
        line_spacing=1.26,
    )

    # Right Lime panel holds high-DPI crisp 26-table ERD card
    add_textbox(slide, 10.42, 1.22, 8.50, 0.42, "SƠ ĐỒ THỰC THỂ LIÊN KẾT (ERD 3NF — 26 BẢNG)", size_pt=15.0, color=C_FOREST_DARK, bold=True, align=PP_ALIGN.CENTER)
    add_picture_fitted(slide, assets.card_erd, 10.32, 1.78, w_in=9.36)
    add_pill(slide, 12.15, 8.56, 5.70, 0.50, "Cập nhật: +auth_sessions · +service_license_types · -notifications", fill_color=C_WHITE, text_color=C_FOREST_DARK, size_pt=12.5, border_color=C_SAGE_LINE)
    set_notes(slide, "Slide 5 (CSDL): Sơ đồ ERD mới 26 bảng 3NF khớp trực tiếp với models hiện tại — không còn bảng notifications, bổ sung auth_sessions, service_license_types và JSONB service_license_images (307 ảnh WebP).")


def build_slide_05_cars(slide, assets: BuildAssets) -> None:
    """S06 (Template Slide 3 — concentric circles + centered phone + 3 floating Canva cards)."""
    _clear_non_bg_shapes(slide, ("Group 2", "Group 5", "Group 8", "Group 15", "Group 18", "Group 21", "Freeform 30"))
    mark = find_shape(slide, "Freeform 30")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.56)
    add_pill(slide, 1.68, 0.54, 3.20, 0.42, "THUẬT TOÁN GỢI Ý CARS", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=12.5)
    add_brand_header(slide, "THUẬT TOÁN GỢI Ý CARS", 6, show_logo=False)

    # Centered upright phone mockup with fresh Home night capture (zero grey bowls, zero bell!)
    add_picture_fitted(slide, assets.phone_home_cap, 7.62, 0.92, h_in=9.68)

    add_textbox(slide, 1.12, 1.56, 6.20, 2.15, "Bộ não CARS\n4 Bước\nĐa ngữ cảnh", size_pt=46.0, color=C_INK, bold=True, line_spacing=1.04)

    # Left Lime card (Group 15: 1.65, 4.68, 6.48 x 2.42) — adjust left slightly to avoid phone overlap
    g15 = find_shape(slide, "Group 15")
    if g15 is not None:
        g15.left, g15.top, g15.width, g15.height = Inches(1.12), Inches(4.55), Inches(6.28), Inches(2.50)
    add_textbox(slide, 1.48, 4.86, 5.56, 0.42, "01 · Lọc cứng An toàn & Giờ mở", size_pt=19.5, color=C_FOREST_DARK, bold=True)
    add_textbox(
        slide,
        1.48,
        5.38,
        5.56,
        1.32,
        "Loại cứng dị ứng 3 lớp, vượt độ cay hoặc sai chế độ ăn; giữ quán đang mở còn >= 30 phút bằng SQL PostGIS.",
        size_pt=15.5,
        color=C_INK,
        line_spacing=1.28,
    )

    add_card(slide, 1.12, 7.45, 6.28, 2.25, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.12)
    add_textbox(slide, 1.48, 7.72, 5.56, 0.40, "04 · Softmax xoay vòng (T = 18)", size_pt=19.0, color=C_FOREST, bold=True)
    add_textbox(
        slide,
        1.48,
        8.22,
        5.56,
        1.18,
        "Chọn mẫu ngẫu nhiên có kiểm soát trên Top 12 Hero và Top 15 Feed để mỗi lần mở app đều tươi mới mà vẫn chuẩn gu.",
        size_pt=15.0,
        color=C_MUTED,
        line_spacing=1.28,
    )

    # Right Forest card (Group 18)
    g18 = find_shape(slide, "Group 18")
    if g18 is not None:
        g18.left, g18.top, g18.width, g18.height = Inches(12.60), Inches(2.20), Inches(6.30), Inches(2.60)
    add_textbox(slide, 12.98, 2.52, 5.54, 0.42, "02 · Chấm điểm 5 Trục + Mùa", size_pt=19.5, color=C_LIME, bold=True)
    add_textbox(
        slide,
        12.98,
        3.04,
        5.54,
        1.40,
        "Gộp Thời gian, Calo TDEE, Khoảng cách (mũ 1.8), Gu cá nhân (opinion) & 15 nhãn thời tiết + mùa nguyên liệu chính.",
        size_pt=15.5,
        color=C_WHITE,
        line_spacing=1.28,
    )

    # Right Mint card (Group 21)
    g21 = find_shape(slide, "Group 21")
    if g21 is not None:
        g21.left, g21.top, g21.width, g21.height = Inches(12.60), Inches(5.36), Inches(6.30), Inches(2.50)
    add_textbox(slide, 12.98, 5.68, 5.54, 0.42, "03 · Chống lặp & Đa dạng hóa", size_pt=19.5, color=C_FOREST_DARK, bold=True)
    add_textbox(
        slide,
        12.98,
        6.20,
        5.54,
        1.32,
        "Tách quán trùng danh mục / món chủ lực, áp dụng điểm phạt lặp lịch sử và chèn 1 quán khám phá mới ở vị trí #3.",
        size_pt=15.5,
        color=C_INK,
        line_spacing=1.28,
    )

    add_pill(slide, 12.60, 8.32, 6.30, 0.54, "Tách 4 module: repository · context_builder · ranking · curated_hub", fill_color=C_MINT, text_color=C_FOREST_DARK, size_pt=11.6, border_color=C_SAGE_LINE)
    set_notes(slide, "Slide 6 (CARS): Pipeline 4 bước kết hợp lọc cứng PostGIS, chấm điểm 5 trục + mùa nguyên liệu, chống lặp và xoay vòng Softmax T=18. Đã refactor thành 4 module sạch dễ bảo trì.")


def build_slide_06_rules_offline_rbac(slide, assets: BuildAssets) -> None:
    """S07 (Template Slide 5 — 3 iconic stacked cards right + upright Account/Offline phone left)."""
    _clear_non_bg_shapes(
        slide,
        ("Group 2", "Group 5", "Group 8", "Group 11", "Group 47", "Freeform 14"),
    )
    mark = find_shape(slide, "Freeform 14")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.56)
    add_pill(slide, 1.68, 0.54, 3.85, 0.42, "ĐỘ TIN CẬY · OFFLINE · RBAC", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=12.5)
    add_brand_header(slide, "ĐỘ TIN CẬY & BẢO MẬT", 7, show_logo=False)

    add_textbox(slide, 1.12, 1.24, 6.90, 1.38, "Luật động, Ngoại tuyến\n& Bảo mật RBAC", size_pt=38.0, color=C_INK, bold=True, line_spacing=1.08)

    # Crisp upright Account/Profile/Saved/History phone on left (zero grey placeholders)
    add_picture_fitted(slide, assets.phone_explore, 1.95, 2.86, h_in=7.65)

    # Keep the 3 iconic stacked Canva cards (Lime / Mint / Forest) aligned right cleanly with numbered badges
    cards_cfg = [
        ("Group 8", "01", C_FOREST, C_LIME, 8.62, 1.90, "25 Luật ngữ cảnh & Open-Meteo",
         "Admin chỉnh ngưỡng nhiệt/độ ẩm/tag trực tiếp trên Web. Open-Meteo lỗi tự fallback OpenWeatherMap; GPS lệch > 50 km quy về tâm HVNN.",
         C_FOREST_DARK, C_INK),
        ("Group 11", "02", C_FOREST, C_WHITE, 9.02, 4.46, "Cache Ngoại tuyến & Hàng đợi Yêu thích",
         "Lưu quán, thực đơn, đánh giá & mục đã lưu để xem khi mất mạng; offline_favorite_queue tự đồng bộ lại khi kết nối hồi phục.",
         C_FOREST_DARK, C_INK),
        ("Group 47", "03", C_LIME, C_FOREST_DARK, 8.62, 7.02, "Phiên auth_sessions & RBAC",
         "Lưu băm SHA-256 token trong PostgreSQL, kiểm soát quyền Admin/User đồng bộ trên toàn bộ 82 paths (119 API endpoints) & Web/Mobile.",
         C_LIME, C_WHITE),
    ]
    for grp_name, num_lbl, b_fill, b_fg, gx, gy, title, body, title_c, body_c in cards_cfg:
        g = find_shape(slide, grp_name)
        if g is not None:
            g.left, g.top, g.width, g.height = Inches(gx), Inches(gy), Inches(10.20), Inches(2.22)
        add_badge_circle(slide, gx + 0.56, gy + 0.60, 1.00, num_lbl, fill_color=b_fill, text_color=b_fg, size_pt=22.0)
        add_textbox(slide, gx + 1.92, gy + 0.42, 7.80, 0.42, title, size_pt=21.0, color=title_c, bold=True)
        add_textbox(slide, gx + 1.92, gy + 0.94, 7.80, 1.00, body, size_pt=15.5, color=body_c, line_spacing=1.30)

    set_notes(slide, "Slide 7 (Độ tin cậy, Offline & RBAC): Ngoài 25 luật động context_rules và fallback Open-Meteo/HVNN, phiên bản mới đã bổ sung cache xem ngoại tuyến từng tab + hàng đợi đồng bộ yêu thích + xác thực phiên auth_sessions.")


def build_slide_07_mobile(slide, assets: BuildAssets) -> None:
    """S08 (Template Slide 6 — Cream left + Lime right strip + dual upright phones)."""
    _clear_non_bg_shapes(slide, ("Group 2", "Group 5", "Group 8", "Freeform 21"))
    mark = find_shape(slide, "Freeform 21")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.56)
    add_pill(slide, 1.68, 0.54, 3.25, 0.42, "TRẢI NGHIỆM DI ĐỘNG", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=12.5)
    add_brand_header(slide, "TRẢI NGHIỆM DI ĐỘNG", 8, show_logo=False)

    add_textbox(slide, 1.12, 1.50, 7.90, 1.90, "Mobile Flutter\nCá nhân hóa Tức thì", size_pt=46.0, color=C_INK, bold=True, line_spacing=1.06)
    add_textbox(slide, 1.12, 3.55, 7.75, 0.78, "Thuần tiếng Việt trực tiếp ở tầng UI, hỗ trợ chế độ Khách vãng lai và mượt mà trên Android Emulator lẫn Flutter Web.", size_pt=17.5, color=C_MUTED, line_spacing=1.28)

    bullets = [
        ("Khảo sát thể chất 3 bước", "Tự tính BMI, BMR/TDEE tức thì (170cm · 70kg → BMI 24.2 · 1931 kcal/ngày), lưu độ cay & loại cứng Sữa."),
        ("Gacha AI “Ăn Gì Cũng Được”", "Lắc chọn quán ngẫu nhiên theo trần ngân sách & dị ứng, chốt quán mượt sang thực đơn 1 chạm."),
    ]
    for i, (t, b) in enumerate(bullets):
        by = 4.65 + i * 1.52
        add_card(slide, 1.12, by, 7.80, 1.32, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.14)
        add_textbox(slide, 1.44, by + 0.20, 7.16, 0.36, t, size_pt=18.5, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, 1.44, by + 0.60, 7.16, 0.60, b, size_pt=14.8, color=C_MUTED, line_spacing=1.24)

    # Signature Canva Mint stat pill at bottom left
    add_card(slide, 1.12, 8.00, 7.80, 2.02, fill_color=C_MINT, border_color=C_SAGE_LINE, corner_adj=0.16)
    add_textbox(slide, 1.56, 8.42, 2.85, 1.05, "60 FPS", size_pt=48.0, color=C_FOREST_DARK, bold=True)
    add_textbox(slide, 4.46, 8.44, 4.05, 1.12, "Nền thời tiết GLSL Shader\nphản ánh bầu trời ngày/đêm\ntheo Open-Meteo 12 giờ.", size_pt=16.5, color=C_INK, bold=True, line_spacing=1.26)

    # Right dual upright phones overlapping the Lime accent strip
    add_picture_fitted(slide, assets.phone_onboarding, 9.72, 1.34, h_in=8.95)
    add_picture_fitted(slide, assets.phone_gacha, 14.32, 1.34, h_in=8.95)
    set_notes(slide, "Slide 8 (Mobile): Trải nghiệm Onboarding 3 bước tự tính BMI 24.2 & 1931 kcal/ngày, Gacha AI chốt Dan Dan kèm quote đầy đủ, và thẻ thời tiết GLSL 60 FPS không còn chuông thông báo thừa.")


def build_slide_08_demo_weather(slide, assets: BuildAssets) -> None:
    """S09 (Cloned Template Slide 6 — Demo 1: Weather flip & Search)."""
    _clear_non_bg_shapes(slide, ("Group 2", "Group 5", "Group 8", "Freeform 21"))
    mark = find_shape(slide, "Freeform 21")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.56)
    add_pill(slide, 1.68, 0.54, 3.30, 0.42, "DEMO 1 · THỜI TIẾT & TÌM KIẾM", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=12.5)
    add_brand_header(slide, "DEMO 1 · THỜI TIẾT & CARS", 9, show_logo=False)

    add_textbox(slide, 1.12, 1.48, 9.60, 1.56, "Đổi Thời tiết Thực &\nTìm kiếm Tức thì", size_pt=44.0, color=C_INK, bold=True, line_spacing=1.06)

    steps = [
        ("BƯỚC 1", "Hồ sơ BMI 24.2 · Dị ứng Sữa", "Thiết lập mục tiêu giảm cân & chặn hoàn toàn món chứa Sữa (sạch trà sữa/kem).", C_LIME, C_FOREST_DARK),
        ("BƯỚC 2", "Đêm mát 16°C (Trời nhiều mây)", "Kích hoạt 25 luật context_rules — ưu tiên Cơm nóng, Bún/Phở và Lẩu nướng ấm bụng.", C_MINT, C_FOREST_DARK),
        ("BƯỚC 3", "Nắng gắt 36.5°C & Gõ “Bún”", "Tải lại đảo chiều sang món giải nhiệt/ít dầu mỡ; tìm kiếm “Bún” lọc 18 quán tức thì.", C_FOREST, C_WHITE),
    ]
    for i, (tag, title, body, bg, fg) in enumerate(steps):
        sy = 3.44 + i * 1.68
        add_card(slide, 1.12, sy, 10.05, 1.46, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.14)
        add_pill(slide, 1.44, sy + 0.24, 1.45, 0.42, tag, fill_color=bg, text_color=fg, size_pt=12.5)
        add_textbox(slide, 3.12, sy + 0.22, 7.70, 0.42, title, size_pt=19.5, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, 3.12, sy + 0.70, 7.70, 0.62, body, size_pt=15.0, color=C_MUTED, line_spacing=1.24)

    add_card(slide, 1.12, 8.64, 10.05, 1.42, fill_color=C_FOREST_DARK, border_color=None, corner_adj=0.14)
    add_textbox(slide, 1.50, 8.90, 2.30, 0.88, "25", size_pt=46.0, color=C_LIME, bold=True)
    add_textbox(
        slide,
        2.78,
        8.96,
        8.05,
        0.84,
        "luật ngữ cảnh động trong PostgreSQL\nMưa lạnh 16°C → Lẩu / Bún cá / Đồ nướng   |   Nắng gắt 36.5°C → Salad / Cơm trộn / Giải nhiệt",
        size_pt=14.8,
        color=C_WHITE,
        bold=True,
        line_spacing=1.32,
    )

    add_picture_fitted(slide, assets.phone_search, 12.68, 1.18, h_in=9.30)
    set_notes(slide, "Slide 9 (Demo 1): Minh họa kết quả đổi kịch bản thời tiết làm đảo chiều xếp hạng CARS dựa trên 25 luật context_rules và tìm kiếm 'Bún' trả 18 kết quả kèm khoảng cách & trạng thái mở cửa.")


def build_slide_09_demo_map(slide, assets: BuildAssets) -> None:
    """S10 (Template Slide 9 — 3 iconic bottom Forest/Mint/Lime cards + dual upright phones top right)."""
    _clear_non_bg_shapes(slide, ("Group 3", "Group 6", "Group 19", "Group 22", "Group 25", "Freeform 2"))
    mark = find_shape(slide, "Freeform 2")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.56)
    add_pill(slide, 1.68, 0.54, 3.85, 0.42, "DEMO 2 · BẢN ĐỒ & CHỨNG NHẬN", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=12.5)
    add_brand_header(slide, "DEMO 2 · BẢN ĐỒ & ATTP", 10, show_logo=False)

    add_textbox(slide, 1.12, 1.56, 8.20, 2.30, "Bản đồ OSRM,\nMinh chứng ATTP\n& Đánh giá sao", size_pt=46.0, color=C_INK, bold=True, line_spacing=1.06)
    add_textbox(slide, 1.12, 4.12, 8.05, 0.92, "Từ ghim bản đồ phân màu theo nhóm ẩm thực, dẫn đường xe máy 3 phút (1,1 km) đến đối chiếu ảnh giấy phép WebP thật ngay dưới thực đơn.", size_pt=17.5, color=C_MUTED, line_spacing=1.28)

    # Top-right dual crisp upright phones replacing the cropped fruit phone
    add_picture_fitted(slide, assets.phone_map_route, 10.75, 0.80, h_in=4.86)
    add_picture_fitted(slide, assets.phone_detail, 14.55, 0.80, h_in=4.86)

    # Keep the 3 iconic Canva bottom cards (Forest / Mint / Lime) aligned at y=5.90 with numbered badges
    b_cards = [
        ("Group 19", "01", C_LIME, C_FOREST_DARK, 1.12, "Bản đồ Google Raster", "11 nhóm ghim màu kèm sao, làm mờ quán đang đóng & lọc bán kính 200 m – 2 km.", C_LIME, C_WHITE),
        ("Group 22", "02", C_FOREST, C_WHITE, 7.25, "Chỉ đường OSRM 3 Chế độ", "Proxy đi bộ, xe máy, ô tô lưu cache 5 phút; mất mạng tự tính Haversine × 1.3.", C_FOREST_DARK, C_INK),
        ("Group 25", "03", C_FOREST, C_LIME, 13.38, "307 Ảnh ATTP / HACCP", "Ảnh WebP riêng cho 204/205 quán đặt dưới thực đơn, zoom 2 ngón & review 5★.", C_FOREST_DARK, C_INK),
    ]
    for grp_name, num_lbl, b_fill, b_fg, bx, title, body, t_col, b_col in b_cards:
        g = find_shape(slide, grp_name)
        if g is not None:
            g.left, g.top, g.width, g.height = Inches(bx), Inches(5.90), Inches(5.50), Inches(4.32)
        add_badge_circle(slide, bx + 0.62, 6.48, 0.86, num_lbl, fill_color=b_fill, text_color=b_fg, size_pt=20.0)
        add_textbox(slide, bx + 0.62, 7.58, 4.26, 0.44, title, size_pt=20.0, color=t_col, bold=True)
        add_textbox(slide, bx + 0.62, 8.16, 4.26, 1.48, body, size_pt=15.5, color=b_col, line_spacing=1.30)

    set_notes(slide, "Slide 10 (Demo 2): Bản đồ Google Raster ẩn POI rác, lộ trình OSRM 3 phút (1,1 km) tới Trạm Tea & Coffee, và ảnh minh chứng ATTP · HACCP thật của Dan Dan ngay dưới thực đơn.")


def build_slide_10_web_admin(slide, assets: BuildAssets) -> None:
    """S11 (Template Slide 8 — Iconic Canva laptop frame filled with REAL Vue 3 Web Admin)."""
    _clear_non_bg_shapes(slide, ("Group 3", "Group 6", "Group 9", "Freeform 2"))
    mark = find_shape(slide, "Freeform 2")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.56)
    add_pill(slide, 1.68, 0.54, 3.60, 0.42, "DEMO 3 · WEB ADMIN VUE 3", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=12.5)
    add_brand_header(slide, "DEMO 3 · WEB ADMIN", 11, show_logo=False)

    add_textbox(slide, 1.12, 1.48, 6.20, 1.85, "Cổng Quản trị\nWeb Admin\nVue 3 + TS", size_pt=40.0, color=C_INK, bold=True, line_spacing=1.08)

    items = [
        ("01", "Quản lý Quán & Chứng nhận", "CRUD 205 quán, ghim Leaflet, 768 món & tải ảnh ATTP/PCCC riêng từng quán."),
        ("02", "Cấu hình Luật CARS Động", "Bật/tắt 15 nhãn thời tiết, 25 luật context_rules & 211 nguyên liệu trên UI."),
        ("03", "Dashboard KPI & RBAC", "Biểu đồ thống kê, duyệt báo cáo quán & bảo vệ toàn bộ bằng auth_sessions."),
    ]
    for i, (num, title, body) in enumerate(items):
        iy = 3.84 + i * 1.66
        add_card(slide, 1.12, iy, 6.08, 1.42, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.14)
        add_badge_circle(slide, 1.38, iy + 0.36, 0.68, num, fill_color=C_FOREST, text_color=C_LIME, size_pt=16.5)
        add_textbox(slide, 2.24, iy + 0.22, 4.72, 0.38, title, size_pt=17.5, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, 2.24, iy + 0.64, 4.72, 0.64, body, size_pt=13.8, color=C_MUTED, line_spacing=1.24)

    add_pill(slide, 1.12, 9.02, 6.08, 0.56, "Ảnh chụp trực tiếp từ bản build Vue 3 + Vite thật", fill_color=C_MINT, text_color=C_FOREST_DARK, size_pt=13.0, border_color=C_SAGE_LINE)

    # Fit Canva's REAL laptop group cleanly without obstructing any toggle row
    laptop = find_shape(slide, "Group 9")
    if laptop is not None:
        lx, ly, lw, lh = _scale_group_to(laptop, 7.62, 1.72, 12.10)
        sx = lx + lw * (1.053 / 8.729)
        sy = ly + lh * (0.303 / 5.007)
        sw = lw * (6.622 / 8.729)
        sh = lh * (4.144 / 5.007)
        add_picture_fitted(slide, assets.screen_web_rules, sx, sy, w_in=sw, h_in=sh)
    else:
        add_picture_fitted(slide, assets.screen_web_rules, 8.20, 2.00, w_in=10.60)

    # Clean caption strip below laptop instead of covering bottom toggles
    add_pill(slide, 9.85, 8.98, 7.65, 0.54, "Tab Gợi ý & Thời tiết: 15 nhãn chính · Kho mẫu 96.000 · Bật/tắt thời gian thực", fill_color=C_FOREST, text_color=C_LIME, size_pt=13.0)
    set_notes(slide, "Slide 11 (Web Admin): Ảnh chụp thật giao diện Vue 3 + TypeScript quản trị 15 nhãn thời tiết, 96.000 mẫu thời tiết, 205 quán ăn kèm ghim Leaflet và 307 ảnh minh chứng ATTP/PCCC.")


def build_slide_11_benchmark(slide, assets: BuildAssets) -> None:
    """S12 (Cloned Template Slide 2 — Cream left KPIs / Lime right native PowerPoint chart)."""
    _clear_non_bg_shapes(slide, ("Group 3", "Freeform 2"))
    mark = find_shape(slide, "Freeform 2")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(0.56)
    add_pill(slide, 1.68, 0.54, 3.65, 0.42, "KIỂM CHỨNG HIỆU NĂNG & QA", fill_color=C_LIME, text_color=C_FOREST_DARK, size_pt=12.5)
    add_brand_header(slide, "BENCHMARK & QA", 12, show_logo=False)

    rows = assets.benchmark_rows
    fastest = min(rows, key=lambda r: r.elapsed_ms)
    slowest = max(rows, key=lambda r: r.elapsed_ms)
    avg_ms = sum(r.elapsed_ms for r in rows) / len(rows)

    add_textbox(slide, 1.12, 1.48, 8.20, 1.56, "Đạt chuẩn 6/6 kịch bản\ndưới ngưỡng 500 ms", size_pt=42.0, color=C_INK, bold=True, line_spacing=1.08)
    add_textbox(
        slide,
        1.12,
        3.18,
        8.20,
        0.72,
        f"Đo trực tiếp từ recommendations_benchmark.json trên PostgreSQL 14 + PostGIS 3.6 (trung bình {avg_ms:.2f} ms).",
        size_pt=17.0,
        color=C_MUTED,
        line_spacing=1.28,
    )

    add_card(slide, 1.12, 4.26, 3.92, 1.78, fill_color=C_MINT, border_color=C_SAGE_LINE, corner_adj=0.14)
    add_textbox(slide, 1.42, 4.48, 3.32, 0.70, f"{fastest.elapsed_ms:.2f} ms", size_pt=36.0, color=C_FOREST_DARK, bold=True)
    add_textbox(slide, 1.42, 5.20, 3.32, 0.60, f"Nhanh nhất ({fastest.scenario_id})\nTìm quán bán kính < 500 m", size_pt=14.0, color=C_INK, bold=True, line_spacing=1.2)

    add_card(slide, 5.28, 4.26, 3.92, 1.78, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.14)
    add_textbox(slide, 5.58, 4.48, 3.32, 0.70, f"{slowest.elapsed_ms:.2f} ms", size_pt=36.0, color=C_FOREST, bold=True)
    add_textbox(slide, 5.58, 5.20, 3.32, 0.60, f"Cao nhất ({slowest.scenario_id})\nChỉ bằng {slowest.elapsed_ms / 500.0 * 100.0:.1f}% ngưỡng 500 ms", size_pt=14.0, color=C_MUTED, bold=True, line_spacing=1.2)

    add_card(slide, 1.12, 6.40, 8.08, 1.80, fill_color=C_FOREST, border_color=None, corner_adj=0.14)
    add_textbox(slide, 1.44, 6.66, 7.44, 0.56, "44 / 44 PASS · Kiểm thử Đợt 2", size_pt=30.0, color=C_LIME, bold=True)
    add_textbox(slide, 1.44, 7.28, 7.44, 0.66, "Toàn bộ luồng Mobile, Web Admin & 82 API paths (119 HTTP ops) hoạt động ổn định, static typing 0 lỗi any.", size_pt=15.0, color=C_WHITE, line_spacing=1.26)

    add_card(slide, 1.12, 8.46, 8.08, 1.72, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.14)
    add_textbox(slide, 1.44, 8.70, 7.44, 0.34, "ĐIỂM TỐI ƯU KỸ THUẬT", size_pt=13.5, color=C_FOREST, bold=True)
    add_textbox(slide, 1.44, 9.10, 7.44, 0.88, "• Tách RecommendationService thành 4 module độc lập · Cache OSRM 5 phút\n• Cập nhật ERD 26 bảng đồng bộ · Preload 970/970 ảnh thực tế sắc nét", size_pt=13.6, color=C_MUTED, line_spacing=1.42)

    # Right Lime panel — NATIVE editable PowerPoint column chart
    add_textbox(slide, 10.62, 1.38, 8.60, 0.44, "Độ trễ phản hồi API thực nghiệm (ms)", size_pt=22.0, color=C_FOREST_DARK, bold=True, align=PP_ALIGN.CENTER)
    add_textbox(slide, 10.62, 1.84, 8.60, 0.36, "Thấp hơn = Nhanh hơn · Ngưỡng mục tiêu < 500 ms", size_pt=14.5, color=C_MUTED, align=PP_ALIGN.CENTER)

    short_labels = {
        "KB-01": "KB-01\nMưa lạnh",
        "KB-02": "KB-02\nNắng gắt",
        "KB-03": "KB-03\nSáng mát",
        "KB-04": "KB-04\nOcean Park",
        "KB-05": "KB-05\n< 500 m",
        "KB-06": "KB-06\nNồm ẩm",
    }
    chart_data = CategoryChartData()
    chart_data.categories = [short_labels.get(r.scenario_id, r.scenario_id) for r in rows]
    chart_data.add_series("Độ trễ (ms)", [round(r.elapsed_ms, 2) for r in rows])

    c_shape = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        Inches(10.55),
        Inches(2.45),
        Inches(8.85),
        Inches(7.35),
        chart_data,
    )
    chart = c_shape.chart
    chart.has_legend = False
    chart.has_title = False

    plot = chart.plots[0]
    plot.gap_width = 75
    series = plot.series[0]
    for idx, r in enumerate(rows):
        pt = series.points[idx]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = C_EMERALD if r.scenario_id == fastest.scenario_id else C_FOREST
        pt.format.line.fill.background()

    plot.has_data_labels = True
    dl = plot.data_labels
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.number_format = "0.00"
    dl.font.name = PPTX_FONT
    dl.font.size = Pt(14.5)
    dl.font.bold = True
    dl.font.color.rgb = C_FOREST_DARK

    val_ax = chart.value_axis
    val_ax.maximum_scale = max(90.0, round(slowest.elapsed_ms * 1.25, 0))
    val_ax.minimum_scale = 0.0
    val_ax.major_unit = 20.0
    val_ax.has_major_gridlines = True
    val_ax.major_gridlines.format.line.color.rgb = RGBColor(196, 224, 146)
    val_ax.major_gridlines.format.line.width = Pt(1.0)
    val_ax.format.line.fill.background()
    val_ax.tick_labels.font.name = PPTX_FONT
    val_ax.tick_labels.font.size = Pt(13)
    val_ax.tick_labels.font.color.rgb = C_FOREST_DARK

    cat_ax = chart.category_axis
    cat_ax.has_major_gridlines = False
    cat_ax.format.line.color.rgb = C_FOREST_DARK
    cat_ax.format.line.width = Pt(1.2)
    cat_ax.tick_labels.font.name = PPTX_FONT
    cat_ax.tick_labels.font.size = Pt(13)
    cat_ax.tick_labels.font.bold = True
    cat_ax.tick_labels.font.color.rgb = C_FOREST_DARK

    set_notes(slide, f"Slide 12 (Benchmark): Biểu đồ cột native đọc động từ recommendations_benchmark.json. Toàn bộ 6 kịch bản đều phản hồi {fastest.elapsed_ms:.2f}–{slowest.elapsed_ms:.2f} ms (< 500 ms).")


def build_slide_12_conclusion(slide, assets: BuildAssets) -> None:
    """S13 (Template Slide 10 — Iconic full Lime outro with 3-phone hero fan & team roster)."""
    _clear_non_bg_shapes(slide, ("Group 3", "Group 6", "Freeform 2"))
    mark = find_shape(slide, "Freeform 2")
    if mark is not None:
        mark.left, mark.top = Inches(1.12), Inches(6.18)

    # Top hero trio matching the product demo video Hero Outro!
    add_picture_fitted(slide, assets.phone_macro_clean, 4.75, 0.54, h_in=5.00)
    add_picture_fitted(slide, assets.phone_home_clean, 8.80, 0.30, h_in=5.46)
    add_picture_fitted(slide, assets.phone_map_sat_clean, 12.88, 0.54, h_in=5.00)

    # Floating Mint highlight pill (Canva Slide 10 signature)
    add_pill(slide, 1.12, 1.65, 3.30, 0.64, "3 Phân hệ · 100% Hoàn thiện", fill_color=C_MINT, text_color=C_FOREST_DARK, size_pt=14.0, border_color=C_SAGE_LINE)
    add_pill(slide, 15.88, 1.65, 3.15, 0.64, "82 paths · 119 HTTP ops", fill_color=C_FOREST, text_color=C_LIME, size_pt=14.0)

    # Bottom left headline (matching Slide 10 position)
    add_textbox(slide, 1.68, 6.24, 6.20, 0.34, "TỔNG KẾT ĐỀ TÀI · NHÓM 30 — K68CNTTD · VNUA", size_pt=14.0, color=C_FOREST_DARK, bold=True)
    add_textbox(slide, 1.12, 6.82, 8.95, 2.20, "Trân trọng Cảm ơn\n& Mời Đặt Câu hỏi", size_pt=50.0, color=C_INK, bold=True, line_spacing=1.06)
    add_textbox(
        slide,
        1.12,
        9.16,
        8.60,
        1.10,
        "Hướng phát triển: Mở rộng dữ liệu nội thành Hà Nội · Gợi ý ăn nhóm (Group Dining) · Collaborative Filtering từ lịch sử tương tác thực.\nMã nguồn: github.com/iamlocnguyen/ptc1",
        size_pt=14.5,
        color=C_FOREST_DARK,
        bold=True,
        line_spacing=1.34,
    )

    # Bottom right clean team roster card
    add_card(slide, 10.65, 6.28, 8.25, 4.18, fill_color=C_WHITE, border_color=C_SAGE_LINE, corner_adj=0.08)
    add_pill(slide, 10.98, 6.56, 3.30, 0.42, "THÀNH VIÊN NHÓM 30 (5 SV)", fill_color=C_MINT, text_color=C_FOREST_DARK, size_pt=12.5)
    for idx, (name, role) in enumerate(TEAM_MEMBERS):
        ry = 7.16 + idx * 0.62
        add_textbox(slide, 11.02, ry, 3.45, 0.38, name, size_pt=15.5, color=C_FOREST_DARK, bold=True)
        add_textbox(slide, 14.52, ry + 0.02, 4.10, 0.36, role, size_pt=13.5, color=C_MUTED, align=PP_ALIGN.RIGHT)
        if idx < len(TEAM_MEMBERS) - 1:
            sep = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(11.02), Inches(ry + 0.48), Inches(7.52), Inches(0.015))
            sep.fill.solid()
            sep.fill.fore_color.rgb = C_MINT
            sep.line.fill.background()

    set_notes(slide, "Slide 13 (Kết luận): Cảm ơn Hội đồng đã lắng nghe. Nhóm 30 sẵn sàng trình diễn demo trực tiếp Mobile & Web Admin hoặc phát video demo 3D dự phòng.")


def assert_no_placeholders(prs: Presentation) -> None:
    """Verify no leftover English Canva placeholder text exists anywhere in the output deck."""
    found: List[str] = []
    for i, slide in enumerate(prs.slides, 1):
        for sh in iter_shapes_recursive(slide.shapes):
            if getattr(sh, "has_text_frame", False):
                low = sh.text_frame.text.lower()
                for token in FORBIDDEN_PLACEHOLDERS:
                    if token in low:
                        found.append(f"Slide {i}: contains '{token}'")
    if found:
        raise RuntimeError("Leftover Canva placeholder text detected:\n  " + "\n  ".join(found))


def build_canva_defense_presentation(
    template_path: Path,
    output_path: Path,
    benchmark_path: Path,
    font_dir: Path,
    assets: Optional[Dict[str, Path]] = None,
) -> Path:
    """Build the 12-slide PTC1 deck by OPC-cloning the chosen Canva template atomically."""
    t_path, out_path, b_path, f_dir = validate_cli_paths(template_path, output_path, benchmark_path, font_dir)
    bench_rows = load_benchmark_rows(b_path)
    verified = require_assets(assets or DEFAULT_ASSETS)

    prs = Presentation(str(t_path))
    if len(prs.slides) != 10:
        raise ValueError(f"Expected 10-slide Canva template, got {len(prs.slides)} slides.")

    # Clone Slide 6 (index 5) -> index 10, Slide 2 (index 1) -> index 11, Slide 4 (index 3) -> index 12
    clone_slide_opc(prs, 5)  # new idx 10 -> S09 (demo weather)
    clone_slide_opc(prs, 1)  # new idx 11 -> S12 (benchmark)
    clone_slide_opc(prs, 3)  # new idx 12 -> S02 (team & task assignment)

    # Reorder 13 slides to preserve Canva alternating visual rhythm:
    # S01<-T1(0), S02<-T4'(12), S03<-T7(6), S04<-T4(3), S05<-T2(1), S06<-T3(2), S07<-T5(4),
    # S08<-T6(5), S09<-T6'(10), S10<-T9(8), S11<-T8(7), S12<-T2'(11), S13<-T10(9)
    reorder_slides(prs, [0, 12, 6, 3, 1, 2, 4, 5, 10, 8, 7, 11, 9])

    with tempfile.TemporaryDirectory(prefix="ptc1_canva_opc_") as tmp:
        tmp_dir = Path(tmp)
        build_assets = BuildAssets(
            benchmark_rows=bench_rows,
            phone_home_clean=render_phone_mockup_png(verified["mob_home"], tmp_dir / "p_home_clean.png", f_dir),
            phone_home_cap=render_phone_mockup_png(verified["mob_home"], tmp_dir / "p_home_cap.png", f_dir, caption="Trang chủ 16°C · Đêm"),
            phone_onboarding=render_phone_mockup_png(verified["mob_onboarding"], tmp_dir / "p_onb.png", f_dir, caption="Khảo sát BMI 3 bước"),
            phone_explore=render_phone_mockup_png(verified["mob_explore"], tmp_dir / "p_exp.png", f_dir, caption="Hồ sơ · Sổ tay Ngoại tuyến"),
            phone_gacha=render_phone_mockup_png(verified["mob_gacha"], tmp_dir / "p_gacha.png", f_dir, caption="Gacha · Dan Dan 45k"),
            phone_search=render_phone_mockup_png(verified["mob_search"], tmp_dir / "p_search.png", f_dir, caption="Tìm 'Bún' · 18 quán"),
            phone_detail=render_phone_mockup_png(verified["mob_detail"], tmp_dir / "p_detail.png", f_dir, caption="ATTP · HACCP thật"),
            phone_macro_clean=render_phone_mockup_png(verified["mob_macro"], tmp_dir / "p_macro_clean.png", f_dir),
            phone_map_route=render_phone_mockup_png(verified["mob_map_route"], tmp_dir / "p_map_route.png", f_dir, caption="OSRM · 3 phút (1,1 km)"),
            phone_map_sat_clean=render_phone_mockup_png(verified["mob_map_sat"], tmp_dir / "p_map_sat_clean.png", f_dir),
            card_arch=render_diagram_card_png(verified["arch"], tmp_dir / "card_arch.png", (3000, 820), pad=24),
            card_erd=render_diagram_card_png(verified["erd"], tmp_dir / "card_erd.png", (2400, 1620), pad=28),
            screen_web_rules=render_browser_screen_png(verified["web_admin_rules"], tmp_dir / "web_rules.png", (1920, 1200)),
            card_web_rest_inset=render_diagram_card_png(verified["web_admin_rest"], tmp_dir / "web_rest_inset.png", (1440, 900), pad=10, border_color=RGB_FOREST),
        )

        builders = (
            build_slide_01_cover,
            build_slide_02_team,
            build_slide_02_problem,
            build_slide_03_architecture,
            build_slide_04_database,
            build_slide_05_cars,
            build_slide_06_rules_offline_rbac,
            build_slide_07_mobile,
            build_slide_08_demo_weather,
            build_slide_09_demo_map,
            build_slide_10_web_admin,
            build_slide_11_benchmark,
            build_slide_12_conclusion,
        )
        for slide, builder in zip(prs.slides, builders):
            builder(slide, build_assets)

        assert_no_placeholders(prs)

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
            timeout=150,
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
    parser = argparse.ArgumentParser(description="Build 12-slide PTC1 deck from the chosen Canva PPTX template.")
    parser.add_argument("--template", type=Path, default=PROTECTED_CANVA_TEMPLATE, help="Source Canva .pptx template.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output .pptx file path.")
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK, help="Benchmark JSON path.")
    parser.add_argument("--font-dir", type=Path, default=DEFAULT_FONT_DIR, help="Font directory containing BeVietnamPro TTFs.")
    parser.add_argument("--export-pdf", type=Path, default=None, help="Optional .pdf path to export via PowerPoint COM.")
    parser.add_argument("--export-preview-dir", type=Path, default=None, help="Optional directory to render PNG previews via PowerPoint COM.")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    out = build_canva_defense_presentation(
        template_path=args.template,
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
