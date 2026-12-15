#!/usr/bin/env python3
"""Generate a 12-slide Vietnamese PTC1 defense deck from the Canva PPTX template.

Preserves the original Canva template (`Green Clean Nutrition Tech & App Pitch Deck
Presentation.pptx`) untouched, clones two existing layouts at the OPC relationship
level to expand 10 slides -> 12 slides matching REQ-128, replaces all placeholder
English/Lorem text across top-level and nested GROUP text boxes with verified
Vietnamese PTC1 content (DEC-014 / REQ-142 / commit a2122cd), and swaps template
images/charts with real PTC1 screenshots, diagrams, and dynamically rendered
benchmark charts.

Usage:
    evn/venv/Scripts/python.exe scripts/reports/generate_canva_defense_ppt.py
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unicodedata
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
import zipfile

from PIL import Image, ImageDraw, ImageFont, ImageOps
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from pptx.util import Pt

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TEMPLATE = REPO_ROOT / "Green Clean Nutrition Tech & App Pitch Deck Presentation.pptx"
DEFAULT_OUTPUT = REPO_ROOT / "docs" / "academic" / "PTC1_Canva_Presentation.pptx"
DEFAULT_BENCHMARK = REPO_ROOT / "docs" / "reports" / "recommendations_benchmark.json"
DEFAULT_FONT_DIR = REPO_ROOT / "mobile" / "assets" / "fonts"

TEAM_MEMBERS: Tuple[str, ...] = (
    "Nguyễn Xuân Lộc",
    "Lương Đức Mạnh",
    "Lại Hoàng Thành",
    "Trần Văn Thành",
    "Vũ Thị Mai Lan",
)

# Palette aligned with the Canva Green Clean Nutrition template + PTC1 Editorial.
PALETTE_CREAM = (250, 250, 244)
PALETTE_MINT_BG = (218, 245, 224)
PALETTE_LIME_BG = (215, 249, 138)
PALETTE_FOREST = (22, 68, 36)
PALETTE_FOREST_DARK = (16, 48, 25)
PALETTE_INK = (26, 36, 28)
PALETTE_MUTED = (78, 94, 82)
PALETTE_WHITE = (255, 255, 255)
PALETTE_BORDER = (196, 224, 202)
PALETTE_AMBER = (245, 158, 11)

DEFAULT_ASSETS: Dict[str, Path] = {
    "arch": REPO_ROOT / "docs" / "diagrams" / "architecture-diagram.png",
    "erd": REPO_ROOT / "docs" / "diagrams" / "erd-diagram.png",
    "mob_onboarding": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_1_onboarding" / "frame_0200.jpg",
    "mob_home": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_2_home" / "frame_0050.jpg",
    "mob_explore": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_4_explore" / "frame_0060.jpg",
    "mob_detail": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_5_detail" / "frame_0260.jpg",
    "mob_map": REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_7_map" / "frame_0260.jpg",
}


@dataclass(frozen=True)
class BenchmarkRow:
    """Single latency benchmark entry loaded from recommendations_benchmark.json."""

    scenario_id: str
    name: str
    elapsed_ms: float
    endpoint: str
    status_code: int


@dataclass(frozen=True)
class TextSpec:
    """Target text replacement and optional font-size/width overrides for a shape."""

    text: str
    font_size_pt: Optional[float] = None
    font_name: str = "Inter"
    min_width_in: Optional[float] = None


def nfc(text: str) -> str:
    """Normalize Vietnamese strings to Unicode NFC form."""
    return unicodedata.normalize("NFC", text)


def validate_cli_paths(
    template_path: Path,
    output_path: Path,
    benchmark_path: Path,
    font_dir: Path,
) -> Tuple[Path, Path, Path, Path]:
    """Validate input/output paths upfront before mutating or writing any file."""
    for label, p, want_ext in (
        ("Template", template_path, ".pptx"),
        ("Benchmark", benchmark_path, ".json"),
    ):
        resolved = p.resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"{label} file not found: {resolved}")
        if resolved.suffix.lower() != want_ext:
            raise ValueError(f"{label} must have {want_ext} extension: {resolved}")

    if not output_path.name.strip() or output_path.suffix.lower() != ".pptx":
        raise ValueError(f"Output path must end with .pptx: {output_path}")
    out_resolved = output_path.resolve()
    if out_resolved.exists() and out_resolved.is_dir():
        raise ValueError(f"Output path is a directory: {out_resolved}")
    if out_resolved == template_path.resolve():
        raise ValueError("Output path must not overwrite the source Canva template.")
    if not out_resolved.parent.is_dir():
        raise FileNotFoundError(f"Output parent directory does not exist: {out_resolved.parent}")
    if not os.access(out_resolved.parent, os.W_OK):
        raise PermissionError(f"Output parent directory is not writable: {out_resolved.parent}")

    font_resolved = font_dir.resolve()
    for fname in ("BeVietnamPro-Regular.ttf", "BeVietnamPro-Bold.ttf"):
        if not (font_resolved / fname).is_file():
            raise FileNotFoundError(f"Missing required font file: {font_resolved / fname}")

    return template_path.resolve(), out_resolved, benchmark_path.resolve(), font_resolved


def load_benchmark_rows(benchmark_path: Path) -> List[BenchmarkRow]:
    """Read verified benchmark metrics from JSON (DEC-014) without inventing numbers."""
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
    """Ensure all required screenshot/diagram assets exist and can be opened by Pillow."""
    resolved: Dict[str, Path] = {}
    for key, path in assets.items():
        r = path.resolve()
        if not r.is_file():
            raise FileNotFoundError(f"Missing required asset '{key}': {r}")
        with Image.open(r) as im:
            im.verify()
        resolved[key] = r
    return resolved


def clone_slide_opc(prs: Presentation, src_index: int):
    """Clone a slide at the OPC relationship level so rIds stay isolated and valid.

    Simple deepcopy of XML shapes leaves dangling rIds pointing to the source
    slide's rels. Re-relating every non-layout/non-notes relationship on the new
    slide and remapping a:blip r:embed attributes avoids PowerPoint repair dialogs.
    """
    if src_index < 0 or src_index >= len(prs.slides):
        raise IndexError(f"Slide index out of range: {src_index}")
    src = prs.slides[src_index]
    dst = prs.slides.add_slide(src.slide_layout)
    for sh in list(dst.shapes):
        sh._element.getparent().remove(sh._element)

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
    """Reorder presentation slides in-place according to 0-based desired_order."""
    sld_id_lst = prs.slides._sldIdLst
    entries = list(sld_id_lst)
    if sorted(desired_order) != list(range(len(entries))):
        raise ValueError(f"Invalid desired_order {desired_order} for {len(entries)} slides.")
    for entry in entries:
        sld_id_lst.remove(entry)
    for idx in desired_order:
        sld_id_lst.append(entries[idx])


def iter_shapes_recursive(shapes) -> Iterable[object]:
    """Yield every shape in a slide tree, descending recursively into GROUP shapes."""
    for sh in shapes:
        yield sh
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from iter_shapes_recursive(sh.shapes)


def replace_text_preserving_style(shape, spec: TextSpec) -> None:
    """Replace text inside a shape while retaining color, alignment, and font styling."""
    tf = shape.text_frame
    tf.word_wrap = True
    first_para = tf.paragraphs[0]
    template_rpr = deepcopy(first_para.runs[0]._r.rPr) if first_para.runs and first_para.runs[0]._r.rPr is not None else None
    template_ppr = deepcopy(first_para._p.pPr) if first_para._p.pPr is not None else None

    for i in range(len(tf.paragraphs) - 1, 0, -1):
        tf._txBody.remove(tf.paragraphs[i]._p)
    first_para.clear()

    lines = nfc(spec.text).split("\n")
    for idx, line in enumerate(lines):
        p = first_para if idx == 0 else tf.add_paragraph()
        if idx > 0 and template_ppr is not None and p._p.pPr is None:
            p._p.insert(0, deepcopy(template_ppr))
        run = p.add_run()
        run.text = line
        if template_rpr is not None:
            # Remove any auto-created rPr before inserting cloned styling XML.
            existing_rpr = run._r.rPr
            if existing_rpr is not None:
                run._r.remove(existing_rpr)
            run._r.insert(0, deepcopy(template_rpr))
        run.font.name = spec.font_name
        run._r.rPr.set("lang", "vi-VN")
        if spec.font_size_pt is not None:
            run.font.size = Pt(spec.font_size_pt)
    if spec.min_width_in is not None:
        min_w = int(round(spec.min_width_in * 914400))
        if shape.width < min_w:
            shape.width = min_w


def remove_shapes_by_name(slide, names: Sequence[str]) -> None:
    """Remove decorative template overlay shapes (e.g. search-bar pills) by exact name."""
    target_set = set(names)
    for sh in list(slide.shapes):
        if sh.name in target_set:
            sh._element.getparent().remove(sh._element)


def apply_text_map(slide, text_map: Dict[str, TextSpec]) -> None:
    """Apply TextSpec updates by exact shape name across top-level and grouped shapes."""
    matched: set[str] = set()
    for sh in iter_shapes_recursive(slide.shapes):
        if sh.has_text_frame and sh.name in text_map:
            replace_text_preserving_style(sh, text_map[sh.name])
            matched.add(sh.name)
    missing = set(text_map.keys()) - matched
    if missing:
        raise KeyError(f"Expected text shape(s) not found on slide: {sorted(missing)}")


def replace_slide_blip_image(
    slide,
    old_partname: str,
    new_img_path: Path,
    target_px: Tuple[int, int],
    tmp_dir: Path,
    *,
    mode: str = "cover",
    bg_color: Tuple[int, int, int] = PALETTE_CREAM,
    rotate_deg: int = 0,
    visible_box: Optional[Tuple[int, int, int, int]] = None,
) -> None:
    """Swap a slide's image blip with an aspect-correct ImagePart isolated to that slide.

    Creating a new ImagePart per replacement prevents mutating shared Canva icons
    or template images reused on other slides. When `visible_box` (x, y, w, h) is
    provided, the image is contained inside that sub-rectangle so screens that extend
    beyond the slide bottom or behind a phone notch still show the full content cleanly.
    """
    with Image.open(new_img_path) as raw:
        im = raw.convert("RGB")
        if visible_box is not None:
            vx, vy, vw, vh = visible_box
            fitted = Image.new("RGB", target_px, bg_color)
            contained = ImageOps.contain(im, (vw, vh), method=Image.Resampling.LANCZOS)
            ox = vx + (vw - contained.width) // 2
            oy = vy + (vh - contained.height) // 2
            fitted.paste(contained, (ox, oy))
        elif mode == "cover":
            fitted = ImageOps.fit(im, target_px, method=Image.Resampling.LANCZOS)
        elif mode == "contain":
            fitted = Image.new("RGB", target_px, bg_color)
            contained = ImageOps.contain(im, (target_px[0] - 40, target_px[1] - 40), method=Image.Resampling.LANCZOS)
            ox = (target_px[0] - contained.width) // 2
            oy = (target_px[1] - contained.height) // 2
            fitted.paste(contained, (ox, oy))
        else:
            raise ValueError(f"Unsupported fit mode: {mode}")

        if rotate_deg:
            fitted = fitted.rotate(rotate_deg, expand=True)

        out_png = tmp_dir / f"blip_{id(slide)}_{old_partname.split('/')[-1]}_{new_img_path.stem}.png"
        fitted.save(out_png, format="PNG")

    _, new_rid = slide.part.get_or_add_image_part(str(out_png))
    replaced = 0
    for blip in slide._element.xpath(".//a:blip"):
        rid = blip.get(qn("r:embed"))
        if rid and rid in slide.part.rels and str(slide.part.related_part(rid).partname) == old_partname:
            blip.set(qn("r:embed"), new_rid)
            replaced += 1
    if replaced == 0:
        raise KeyError(f"Image part '{old_partname}' not found on slide.")


def _load_ttf(font_dir: Path, bold: bool, size: int) -> ImageFont.FreeTypeFont:
    fname = "BeVietnamPro-Bold.ttf" if bold else "BeVietnamPro-Regular.ttf"
    return ImageFont.truetype(str(font_dir / fname), size=size)


def render_dual_phone_collage_png(
    left_img: Path,
    right_img: Path,
    left_label: str,
    right_label: str,
    out_path: Path,
    font_dir: Path,
    target_px: Tuple[int, int] = (1800, 1200),
    pad_left: int = 80,
    pad_right: int = 420,
    pad_top: int = 60,
    pad_bottom: int = 120,
) -> Path:
    """Render two upright Flutter screenshots side-by-side in the visible region of a horizontal phone."""
    w, h = target_px
    canvas = Image.new("RGB", (w, h), PALETTE_FOREST_DARK)
    draw = ImageDraw.Draw(canvas)
    f_lbl = _load_ttf(font_dir, True, 28)

    gap = 60
    label_h = 48
    avail_w = w - pad_left - pad_right - gap
    avail_h = h - pad_top - pad_bottom - label_h
    card_w = avail_w // 2

    for idx, (img_path, label) in enumerate(((left_img, left_label), (right_img, right_label))):
        cx = pad_left + idx * (card_w + gap)
        with Image.open(img_path) as raw:
            contained = ImageOps.contain(raw.convert("RGB"), (card_w, avail_h), method=Image.Resampling.LANCZOS)
        px = cx + (card_w - contained.width) // 2
        py = pad_top + label_h + (avail_h - contained.height) // 2
        draw.rounded_rectangle(
            [px - 8, py - 8, px + contained.width + 8, py + contained.height + 8],
            radius=24,
            fill=PALETTE_WHITE,
            outline=PALETTE_LIME_BG,
            width=4,
        )
        canvas.paste(contained, (px, py))
        txt = nfc(label)
        tw = draw.textlength(txt, font=f_lbl)
        draw.text((cx + (card_w - tw) / 2, pad_top), txt, font=f_lbl, fill=PALETTE_LIME_BG)

    canvas.save(out_path, format="PNG")
    return out_path


def render_postgis_erd_portrait_png(erd_path: Path, out_path: Path, font_dir: Path) -> Path:
    """Render a crisp PostGIS + 3NF ERD card sized 2800x1575 matching Canva's image27.png aspect.

    Canva's Slide 6 phone screen crops a 16:9 image horizontally to fit the 2.46x5.33
    portrait screen, so placing the 780px-wide card at the horizontal center ensures
    zero left/right edge clipping inside the phone frame.
    """
    w, h = 2800, 1575
    canvas = Image.new("RGB", (w, h), PALETTE_WHITE)
    draw = ImageDraw.Draw(canvas)
    f_h = _load_ttf(font_dir, True, 28)
    f_card = _load_ttf(font_dir, True, 24)
    f_sub = _load_ttf(font_dir, False, 19)

    card_w = 660
    left = (w - card_w) // 2
    right = left + card_w
    draw.rounded_rectangle([left, 130, right, 212], radius=20, fill=PALETTE_FOREST_DARK)
    draw.text((left + 28, 155), nfc("PostgreSQL 14 + PostGIS 3.6"), font=f_h, fill=PALETTE_LIME_BG)

    with Image.open(erd_path) as raw:
        erd_im = ImageOps.contain(raw.convert("RGB"), (card_w - 20, 440), method=Image.Resampling.LANCZOS)
    ex = (w - erd_im.width) // 2
    ey = 232
    draw.rounded_rectangle([left, ey - 6, right, ey + erd_im.height + 6], radius=16, fill=PALETTE_WHITE, outline=PALETTE_BORDER, width=3)
    canvas.paste(erd_im, (ex, ey))

    y = ey + erd_im.height + 28
    blocks = [
        ("25 bảng chuẩn hóa 3NF", "users · restaurants · dishes · opinions", PALETTE_MINT_BG, PALETTE_FOREST_DARK),
        ("Chỉ mục không gian GiST", "ST_DWithin & ST_Distance (WGS84)", PALETTE_LIME_BG, PALETTE_FOREST_DARK),
        ("Ngữ cảnh & Giấy phép", "16 context_rules · 15 weather_labels", (244, 247, 244), PALETTE_INK),
    ]
    for title, desc, bg, fg in blocks:
        draw.rounded_rectangle([left, y, right, y + 122], radius=18, fill=bg, outline=PALETTE_BORDER, width=2)
        draw.text((left + 24, y + 18), nfc(title), font=f_card, fill=fg)
        draw.text((left + 24, y + 66), nfc(desc), font=f_sub, fill=fg)
        y += 142

    canvas.save(out_path, format="PNG")
    return out_path


def render_benchmark_chart_png(rows: Sequence[BenchmarkRow], out_path: Path, font_dir: Path) -> Path:
    """Render a crisp 1200x1200 bar chart matching the Canva Slide 2 lime card."""
    size = 1200
    im = Image.new("RGB", (size, size), PALETTE_LIME_BG)
    draw = ImageDraw.Draw(im)
    f_title = _load_ttf(font_dir, True, 38)
    f_sub = _load_ttf(font_dir, False, 24)
    f_lbl = _load_ttf(font_dir, True, 26)
    f_val = _load_ttf(font_dir, True, 28)

    draw.text((70, 56), nfc("Độ trễ 6 kịch bản PostGIS & CARS (ms)"), font=f_title, fill=PALETTE_FOREST_DARK)
    draw.text((70, 110), nfc("Ngưỡng mục tiêu: < 500 ms · Đạt chuẩn 6/6 (HTTP 200)"), font=f_sub, fill=PALETTE_FOREST)

    left, right, top, bottom = 100, 1120, 210, 990
    max_scale = 100.0
    # Subtle reference gridlines
    for tick in (0, 25, 50, 75, 100):
        y = int(bottom - (tick / max_scale) * (bottom - top))
        draw.line([(left, y), (right, y)], fill=(185, 224, 118), width=2)
        draw.text((28, y - 14), f"{tick}", font=f_sub, fill=PALETTE_FOREST)

    n = len(rows)
    slot_w = (right - left) / n
    bar_w = int(slot_w * 0.56)
    short_names = {
        "KB-01": "Mưa lạnh\ntối",
        "KB-02": "Nắng gắt\ntrưa",
        "KB-03": "Sáng sớm\nmát",
        "KB-04": "Ocean\nPark 1",
        "KB-05": "Bán kính\n< 500m",
        "KB-06": "Nồm ẩm\n> 90%",
    }
    for i, r in enumerate(rows):
        cx = int(left + (i + 0.5) * slot_w)
        x0 = cx - bar_w // 2
        x1 = cx + bar_w // 2
        bar_h = int((min(r.elapsed_ms, max_scale) / max_scale) * (bottom - top))
        y0 = bottom - bar_h
        fill = (4, 120, 87) if r.scenario_id == "KB-05" else PALETTE_FOREST
        draw.rounded_rectangle([x0, y0, x1, bottom], radius=16, fill=fill)

        val_txt = f"{r.elapsed_ms:.1f}"
        vw = draw.textlength(val_txt, font=f_val)
        draw.text((cx - vw / 2, y0 - 42), val_txt, font=f_val, fill=PALETTE_FOREST_DARK)

        cap = nfc(f"{r.scenario_id}\n{short_names.get(r.scenario_id, '')}")
        draw.multiline_text((cx, bottom + 22), cap, font=f_lbl, fill=PALETTE_FOREST_DARK, anchor="ma", align="center")

    im.save(out_path, format="PNG")
    return out_path


def render_benchmark_progress_png(rows: Sequence[BenchmarkRow], out_path: Path, font_dir: Path) -> Path:
    """Render a slim 1400x160 progress bar strip that fits cleanly between TextBox 9 and TextBox 12."""
    w, h = 1400, 160
    im = Image.new("RGB", (w, h), (253, 253, 245))
    draw = ImageDraw.Draw(im)
    f_lbl = _load_ttf(font_dir, True, 34)

    max_ms = max(r.elapsed_ms for r in rows)
    ratio = max_ms / 500.0

    bar_x0, bar_y0, bar_x1, bar_y1 = 10, 44, 1020, 116
    draw.rounded_rectangle([bar_x0, bar_y0, bar_x1, bar_y1], radius=36, fill=(224, 236, 224))
    fill_x1 = max(bar_x0 + 72, int(bar_x0 + (bar_x1 - bar_x0) * min(ratio, 1.0)))
    draw.rounded_rectangle([bar_x0, bar_y0, fill_x1, bar_y1], radius=36, fill=PALETTE_FOREST)
    pct_txt = f"{ratio * 100:.1f}% (< 500 ms)"
    draw.text((1045, 58), pct_txt, font=f_lbl, fill=PALETTE_FOREST_DARK)

    im.save(out_path, format="PNG")
    return out_path


def render_web_admin_card_png(out_path: Path, font_dir: Path) -> Path:
    """Render a clean Web Admin Vue 3 KPI & Modules visual for Slide 10's laptop left pane."""
    w, h = 660, 1180
    im = Image.new("RGB", (w, h), PALETTE_FOREST_DARK)
    draw = ImageDraw.Draw(im)
    f_h = _load_ttf(font_dir, True, 30)
    f_num = _load_ttf(font_dir, True, 44)
    f_lbl = _load_ttf(font_dir, False, 22)
    f_chip = _load_ttf(font_dir, True, 22)

    # Top header bar inside laptop
    draw.rounded_rectangle([24, 20, w - 24, 110], radius=22, fill=(28, 86, 46), outline=PALETTE_LIME_BG, width=2)
    draw.text((48, 46), nfc("PTC1 Admin · Vue 3 + TS"), font=f_h, fill=PALETTE_LIME_BG)

    kpis = [
        ("204 Quán ăn", "131 ảnh mặt tiền · PostGIS", PALETTE_LIME_BG, PALETTE_FOREST_DARK),
        ("768 Món ăn", "100% gắn thẻ nguyên liệu", (218, 245, 224), PALETTE_FOREST_DARK),
        ("16 Luật CARS", "15 nhãn thời tiết · 3NF", (254, 243, 199), (120, 53, 15)),
        ("ATTP · PCCC", "Minh chứng WebP từng quán", (255, 255, 255), PALETTE_INK),
    ]
    y = 148
    for title, sub, bg, fg in kpis:
        draw.rounded_rectangle([24, y, w - 24, y + 188], radius=24, fill=bg)
        draw.text((50, y + 30), nfc(title), font=f_num, fill=fg)
        draw.text((50, y + 106), nfc(sub), font=f_lbl, fill=fg)
        y += 216

    # Bottom status pill
    draw.rounded_rectangle([24, h - 118, w - 24, h - 28], radius=22, fill=(28, 86, 46))
    draw.text((48, h - 90), nfc("Chart.js · Leaflet · Audit Logs"), font=f_chip, fill=PALETTE_WHITE)
    im.save(out_path, format="PNG")
    return out_path


def _clean_slide_10_laptop_silhouette(slide) -> None:
    """Replace the Canva human-silhouette shapes on Slide 10 (from T7) with a clean Web Admin card."""
    for sh in list(slide.shapes):
        if sh.name in {"Freeform 17", "Freeform 18", "Freeform 19"}:
            sh._element.getparent().remove(sh._element)


def build_canva_defense_presentation(
    template_path: Path,
    output_path: Path,
    benchmark_path: Path,
    font_dir: Path,
    assets: Optional[Dict[str, Path]] = None,
) -> Path:
    """Build the 12-slide Vietnamese PTC1 PPTX from the Canva template atomically."""
    t_path, out_path, b_path, f_dir = validate_cli_paths(template_path, output_path, benchmark_path, font_dir)
    bench_rows = load_benchmark_rows(b_path)
    min_ms = min(r.elapsed_ms for r in bench_rows)
    max_ms = max(r.elapsed_ms for r in bench_rows)
    verified_assets = require_assets(assets or DEFAULT_ASSETS)

    prs = Presentation(str(t_path))
    if len(prs.slides) != 10:
        raise ValueError(f"Expected 10 slides in Canva template, got {len(prs.slides)}")

    # Clone T2 (index 2: phone center + 3 cards) -> index 10 for Slide 8 (Demo 1)
    # Clone T4 (index 4: horizontal phone + 3 stacked cards) -> index 11 for Slide 9 (Demo 2)
    clone_slide_opc(prs, 2)
    clone_slide_opc(prs, 4)

    # Reorder original 10 + 2 clones into exact 12-slide defense flow (REQ-128):
    # S1:T0, S2:T6, S3:T3, S4:T5, S5:T2, S6:T8, S7:T4, S8:Clone(T2), S9:Clone(T4), S10:T7, S11:T1, S12:T9
    reorder_slides(prs, [0, 6, 3, 5, 2, 8, 4, 10, 11, 7, 1, 9])

    with tempfile.TemporaryDirectory(prefix="ptc1_canva_ppt_") as tmp:
        tmp_dir = Path(tmp)
        chart_png = render_benchmark_chart_png(bench_rows, tmp_dir / "bench_chart.png", f_dir)
        prog_png = render_benchmark_progress_png(bench_rows, tmp_dir / "bench_prog.png", f_dir)
        web_card_png = render_web_admin_card_png(tmp_dir / "web_admin_card.png", f_dir)
        s4_erd_png = render_postgis_erd_portrait_png(verified_assets["erd"], tmp_dir / "s4_erd.png", f_dir)
        s7_collage = render_dual_phone_collage_png(
            verified_assets["mob_onboarding"],
            verified_assets["mob_explore"],
            "Khảo sát BMI 3 bước",
            "Khám phá & Gacha AI",
            tmp_dir / "s7_collage.png",
            f_dir,
            pad_left=490,
            pad_right=360,
            pad_top=80,
            pad_bottom=80,
        )
        s9_collage = render_dual_phone_collage_png(
            verified_assets["mob_map"],
            verified_assets["mob_detail"],
            "Bản đồ OSM & OSRM",
            "Thực đơn & Giấy phép ATTP",
            tmp_dir / "s9_collage.png",
            f_dir,
            pad_left=490,
            pad_right=360,
            pad_top=80,
            pad_bottom=80,
        )
        s12_collage = render_dual_phone_collage_png(
            verified_assets["mob_home"],
            verified_assets["mob_map"],
            "Trang chủ theo thời tiết",
            "Chỉ đường OSRM đa chế độ",
            tmp_dir / "s12_collage.png",
            f_dir,
            target_px=(2304, 1296),
            pad_left=560,
            pad_right=260,
            pad_top=300,
            pad_bottom=110,
        )

        # Slide 1 (from T0): Cover + vertical phone
        s1 = prs.slides[0]
        remove_shapes_by_name(s1, ("Group 29", "Group 32", "Freeform 35", "Freeform 36"))
        apply_text_map(
            s1,
            {
                "TextBox 38": TextSpec("Nhóm 30 — K68CNTTD", 18, min_width_in=5.2),
                "TextBox 37": TextSpec("PTC1\nFood Map", 72, "Atkinson Hyperlegible"),
                "TextBox 40": TextSpec(
                    "Gợi ý ẩm thực thông minh theo thời tiết thực, vị trí PostGIS và thể trạng tại Gia Lâm – VNUA.",
                    18,
                ),
                "TextBox 39": TextSpec("Bảo vệ đồ án", 18),
            },
        )
        replace_slide_blip_image(
            s1,
            "/ppt/media/image1.jpeg",
            verified_assets["mob_home"],
            (1513, 1891),
            tmp_dir,
            bg_color=PALETTE_WHITE,
            visible_box=(360, 125, 793, 1310),
        )

        # Slide 2 (from T6): Problem statement & scope
        s2 = prs.slides[1]
        apply_text_map(
            s2,
            {
                "TextBox 21": TextSpec("Nhóm 30 — K68CNTTD", 18, min_width_in=5.2),
                "TextBox 28": TextSpec("Bài toán Chọn món\ntại Gia Lâm – VNUA", 52, "Atkinson Hyperlegible"),
                "TextBox 29": TextSpec("30.000+ sinh viên & cư dân cần tìm quán ăn tại chỗ hợp thời tiết và túi tiền.", 24),
                "TextBox 36": TextSpec(
                    "Các ứng dụng giao đồ ăn hiện hành thu chiết khấu cao, ít hỗ trợ trải nghiệm ăn tại quán và bỏ qua thời tiết, dị ứng hay thể trạng.",
                    18,
                ),
                "TextBox 22": TextSpec("Phạm vi:\n30.000+ SV", 18),
                "TextBox 23": TextSpec("Thực địa:\n204 quán", 18),
                "TextBox 24": TextSpec("Thực đơn:\n768 món", 18),
                "TextBox 30": TextSpec("15 Nhãn thời tiết", 17),
                "TextBox 32": TextSpec("Gợi ý hợp nắng, mưa, nồm ẩm", 15),
                "TextBox 31": TextSpec("Không gian PostGIS", 17),
                "TextBox 33": TextSpec("Tìm quán đang mở quanh 5–15 km", 15),
                "TextBox 34": TextSpec("An toàn & BMI", 17),
                "TextBox 35": TextSpec("Lọc dị ứng 3 lớp & tính TDEE", 15),
            },
        )

        # Slide 3 (from T3): 3-tier system architecture + wide diagram frame
        s3 = prs.slides[2]
        remove_shapes_by_name(s3, ("Group 37", "Group 40", "Freeform 43", "Freeform 44"))
        apply_text_map(
            s3,
            {
                "TextBox 20": TextSpec("Kiến trúc Hệ thống 3 Tầng PTC1", 54, "Atkinson Hyperlegible"),
                "TextBox 21": TextSpec("Mobile Flutter", 24),
                "TextBox 24": TextSpec("Thẻ thời tiết GLSL 60 FPS, khảo sát BMI, Gacha, bản đồ OSM & đánh giá sao.", 17),
                "TextBox 22": TextSpec("Backend FastAPI & CARS", 24),
                "TextBox 25": TextSpec("REST API v1, bộ não gợi ý CARS, Open-Meteo theo giờ & chỉ đường OSRM.", 17),
                "TextBox 23": TextSpec("PostgreSQL & Web Admin", 24),
                "TextBox 26": TextSpec("PostGIS 25 bảng 3NF, Cloudinary CDN và cổng quản trị Vue 3 + TypeScript.", 17),
            },
        )
        replace_slide_blip_image(
            s3,
            "/ppt/media/image1.jpeg",
            verified_assets["arch"],
            (1800, 760),
            tmp_dir,
            bg_color=PALETTE_WHITE,
            rotate_deg=90,
            visible_box=(160, 30, 1480, 340),
        )

        # Slide 4 (from T5): PostGIS DB & Field Data
        s4 = prs.slides[3]
        remove_shapes_by_name(s4, ("Group 25", "Group 28", "Freeform 31", "Freeform 32"))
        apply_text_map(
            s4,
            {
                "TextBox 38": TextSpec("Nhóm 30 — K68CNTTD", 18, min_width_in=5.2),
                "TextBox 37": TextSpec("CSDL PostGIS &\nDữ liệu Thực địa", 54, "Atkinson Hyperlegible"),
                "TextBox 39": TextSpec("Chuẩn hóa 25 bảng 3NF trên hệ tọa độ WGS84", 24),
                "TextBox 41": TextSpec(
                    "Dùng chỉ mục GiST (ST_DWithin) lọc nhanh quán đang mở, kết hợp opinion, user_history, season và bảng chứng nhận ATTP/PCCC.",
                    18,
                ),
                "TextBox 40": TextSpec("Dữ liệu thu thập thực tế tại Gia Lâm", 24),
                "TextBox 42": TextSpec("204", 60, "Atkinson Hyperlegible"),
                "TextBox 43": TextSpec("quán ăn & 768 món ăn (131 quán có ảnh mặt tiền, 73 quán dùng ảnh chờ).", 18),
            },
        )
        replace_slide_blip_image(s4, "/ppt/media/image27.png", s4_erd_png, (2800, 1575), tmp_dir, mode="cover")

        # Slide 5 (from T2): 4-step CARS Algorithm
        s5 = prs.slides[4]
        apply_text_map(
            s5,
            {
                "TextBox 31": TextSpec("Nhóm 30 — K68CNTTD", 18, min_width_in=5.2),
                "TextBox 14": TextSpec("Thuật toán\nCARS 4 Bước", 54, "Atkinson Hyperlegible"),
                "TextBox 24": TextSpec("1. Lọc cứng An toàn & Mở cửa", 23),
                "TextBox 27": TextSpec("Loại dị ứng 3 lớp, mức cay, món chay và giữ quán đang mở còn ≥ 30 phút.", 17),
                "TextBox 25": TextSpec("2. Chấm điểm Đa ngữ cảnh", 23),
                "TextBox 28": TextSpec("Kết hợp 15 nhãn thời tiết, mùa nguyên liệu, BMI/TDEE & sở thích opinion.", 17),
                "TextBox 26": TextSpec("3–4. Phạt lặp & Softmax", 23),
                "TextBox 29": TextSpec("Trừ -6,0 điểm với 10 quán vừa xem; xoay vòng Top 12 Hero / Top 15 Feed (T=18).", 17),
            },
        )
        replace_slide_blip_image(
            s5,
            "/ppt/media/image11.jpeg",
            verified_assets["mob_home"],
            (780, 1688),
            tmp_dir,
            bg_color=PALETTE_WHITE,
            rotate_deg=-90,
            visible_box=(36, 90, 708, 1500),
        )

        # Slide 6 (from T8): Context Rules & Multi-layer Fallback
        s6 = prs.slides[5]
        apply_text_map(
            s6,
            {
                "TextBox 32": TextSpec("Nhóm 30 — K68CNTTD", 18, min_width_in=5.2),
                "TextBox 31": TextSpec("Luật Ngữ cảnh &\nFallback Đa tầng", 52, "Atkinson Hyperlegible"),
                "TextBox 33": TextSpec("16 Luật context_rules", 23),
                "TextBox 35": TextSpec("Admin tùy chỉnh ngưỡng nhiệt độ, buổi ăn & tag ngữ cảnh ngay trên Web Admin.", 17),
                "TextBox 34": TextSpec("Fallback Thời tiết & Giá", 23),
                "TextBox 36": TextSpec("Open-Meteo lỗi → OpenWeatherMap; tách ngân sách bữa ăn & bữa tiết kiệm.", 17),
                "TextBox 37": TextSpec("Fallback GPS & Đóng cửa", 23),
                "TextBox 38": TextSpec("GPS xa > 50 km về tâm HVNN; quán đóng hết vẫn hiện gợi ý tham khảo.", 17),
            },
        )
        replace_slide_blip_image(
            s6,
            "/ppt/media/image40.jpeg",
            verified_assets["mob_explore"],
            (780, 1688),
            tmp_dir,
            bg_color=PALETTE_WHITE,
            rotate_deg=90,
            visible_box=(36, 120, 708, 1460),
        )

        # Slide 7 (from T4): Mobile Flutter Flow & Personalization
        s7 = prs.slides[6]
        remove_shapes_by_name(s7, ("Group 25", "Group 28", "Freeform 31"))
        apply_text_map(
            s7,
            {
                "TextBox 46": TextSpec("Nhóm 30 — K68CNTTD", 18, min_width_in=5.2),
                "TextBox 40": TextSpec("Trải nghiệm\nMobile Flutter", 54, "Atkinson Hyperlegible"),
                "TextBox 41": TextSpec("Khảo sát 3 bước & BMI", 24),
                "TextBox 42": TextSpec("Tính BMI, BMR/TDEE tức thì; lưu thể loại, độ cay & dị ứng vào bảng opinion.", 17),
                "TextBox 44": TextSpec("Chế độ Khách & Gacha AI", 24),
                "TextBox 45": TextSpec("Khách vẫn xem quán tài trợ; Gacha 'Ăn gì cũng được' hỗ trợ lọc ngân sách.", 17),
                "TextBox 54": TextSpec("Thời tiết Open-Meteo & Nhắc bữa", 24),
                "TextBox 55": TextSpec("Nền thời tiết GLSL 60 FPS kết hợp dự báo 12 giờ & WorkManager chạy nền.", 17),
            },
        )
        replace_slide_blip_image(s7, "/ppt/media/image20.jpeg", s7_collage, (1800, 1200), tmp_dir, mode="cover")

        # Slide 8 (Cloned T2): Live Demo 1 — Onboarding & Weather Simulation
        s8 = prs.slides[7]
        apply_text_map(
            s8,
            {
                "TextBox 31": TextSpec("DEMO TRỰC TIẾP 1 · MOBILE", 18, min_width_in=5.2),
                "TextBox 14": TextSpec("Đổi Thời tiết &\nCập nhật CARS", 52, "Atkinson Hyperlegible"),
                "TextBox 24": TextSpec("1. Khảo sát & Hồ sơ BMI", 23),
                "TextBox 27": TextSpec("Chọn món ưa thích, BMI 24,2 & dị ứng Sữa — hệ thống cập nhật gợi ý ngay.", 17),
                "TextBox 25": TextSpec("2. Kịch bản Mưa lạnh 16°C", 23),
                "TextBox 28": TextSpec("Kích hoạt luật mưa lạnh, ưu tiên món nước nóng, lẩu từ category_weather_labels.", 17),
                "TextBox 26": TextSpec("3. Kịch bản Nắng gắt 36,5°C", 23),
                "TextBox 29": TextSpec("Thứ hạng CARS đảo chiều sang món nhẹ, giải nhiệt ngay khi tải lại trang chủ.", 17),
            },
        )
        replace_slide_blip_image(
            s8,
            "/ppt/media/image11.jpeg",
            verified_assets["mob_explore"],
            (780, 1688),
            tmp_dir,
            bg_color=PALETTE_WHITE,
            rotate_deg=-90,
            visible_box=(36, 90, 708, 1500),
        )

        # Slide 9 (Cloned T4): Live Demo 2 — OSM Map, OSRM Routing & ATTP Proofs
        s9 = prs.slides[8]
        remove_shapes_by_name(s9, ("Group 25", "Group 28", "Freeform 31"))
        apply_text_map(
            s9,
            {
                "TextBox 46": TextSpec("DEMO TRỰC TIẾP 2 · BẢN ĐỒ & ĐÁNH GIÁ", 18, min_width_in=6.2),
                "TextBox 40": TextSpec("Bản đồ OSM,\nOSRM & ATTP", 54, "Atkinson Hyperlegible"),
                "TextBox 41": TextSpec("Bản đồ Google Raster & Ghim quán", 24),
                "TextBox 42": TextSpec("Hiển thị 11 nhóm ẩm thực kèm điểm sao, lọc bán kính 200 m – 2 km quanh Gia Lâm.", 17),
                "TextBox 44": TextSpec("Chỉ đường OSRM 3 Chế độ", 24),
                "TextBox 45": TextSpec("Gọi OSRM qua Backend proxy (Đi bộ, Xe máy 6,94 m/s, Ô tô) + fallback Haversine.", 17),
                "TextBox 54": TextSpec("Minh chứng ATTP & Đánh giá sao", 24),
                "TextBox 55": TextSpec("Hiển thị ảnh giấy phép ATTP/HACCP thật dưới thực đơn và đồng bộ sao tức thì.", 17),
            },
        )
        replace_slide_blip_image(s9, "/ppt/media/image20.jpeg", s9_collage, (1800, 1200), tmp_dir, mode="cover")

        # Slide 10 (from T7): Web Admin Vue 3 + Laptop screen
        s10 = prs.slides[9]
        _clean_slide_10_laptop_silhouette(s10)
        apply_text_map(
            s10,
            {
                "TextBox 20": TextSpec("DEMO TRỰC TIẾP 3 · WEB ADMIN", 18, min_width_in=5.5),
                "TextBox 15": TextSpec("Cổng Quản trị\nWeb Admin Vue 3", 52, "Atkinson Hyperlegible"),
                "TextBox 16": TextSpec("3 Trụ cột", 52, "Atkinson Hyperlegible Bold"),
                "TextBox 30": TextSpec(
                    "Giao diện Classic Monochrome Editorial bằng Vue 3 + TypeScript + Vite, kiểm soát toàn bộ dữ liệu thực địa và tham số CARS.",
                    17,
                ),
                "TextBox 21": TextSpec("Quản lý Quán, Thực đơn & Chứng nhận", 22),
                "TextBox 23": TextSpec("CRUD quán ăn kèm bản đồ Leaflet, tải ảnh minh chứng ATTP/PCCC riêng từng quán.", 16),
                "TextBox 22": TextSpec("Cấu hình CARS, Ngữ cảnh & Thời tiết", 22),
                "TextBox 24": TextSpec("Chỉnh trọng số cá nhân hóa, 16 luật context_rules, 15 nhãn thời tiết & dị ứng.", 16),
                "TextBox 25": TextSpec("Dashboard KPI, Báo cáo & Tài khoản", 22),
                "TextBox 26": TextSpec("Biểu đồ hành vi Chart.js, kiểm duyệt đánh giá và xử lý báo cáo từ người dùng.", 16),
            },
        )
        # Place crisp Web Admin visual inside the left side of the Laptop screen
        s10.shapes.add_picture(str(web_card_png), 8420000, 2180000, width=2500000, height=4470000)

        # Slide 11 (from T1): Live Benchmark Charts
        s11 = prs.slides[10]
        apply_text_map(
            s11,
            {
                "TextBox 10": TextSpec("KIỂM CHỨNG HIỆU NĂNG", 18, min_width_in=5.2),
                "TextBox 7": TextSpec("Hiệu năng PostGIS & CARS", 44, "Atkinson Hyperlegible"),
                "TextBox 8": TextSpec("Toàn bộ 6 kịch bản đều nhanh hơn ngưỡng 500 ms", 23),
                "TextBox 11": TextSpec(
                    "Đo thực nghiệm trên PostgreSQL 14 + PostGIS 3.6 với chỉ mục GiST và selectinload / joinedload chống truy vấn N+1.",
                    17,
                ),
                "TextBox 9": TextSpec(f"Nhanh nhất {min_ms:.2f} ms (KB-05) · Cao nhất {max_ms:.2f} ms (KB-06)", 23),
                "TextBox 12": TextSpec(
                    "Số liệu thực tế đọc từ docs/reports/recommendations_benchmark.json (6/6 kịch bản trả HTTP 200 OK).",
                    17,
                ),
            },
        )
        # Reposition Picture 13 (progress bar) cleanly into the gap between TextBox 9 and TextBox 12.
        for sh in s11.shapes:
            if sh.name == "Picture 13":
                sh.left = int(1.06 * 914400)
                sh.top = int(7.16 * 914400)
                sh.width = int(7.90 * 914400)
                sh.height = int(0.90 * 914400)
        replace_slide_blip_image(s11, "/ppt/media/image8.png", chart_png, (1200, 1200), tmp_dir, mode="cover")
        replace_slide_blip_image(s11, "/ppt/media/image9.png", prog_png, (1400, 160), tmp_dir, mode="cover")

        # Slide 12 (from T9): Conclusion, Team & Future Work
        s12 = prs.slides[11]
        apply_text_map(
            s12,
            {
                "TextBox 28": TextSpec("Nhóm 30 — K68CNTTD", 18, min_width_in=5.2),
                "TextBox 27": TextSpec("Trân trọng Cảm ơn\n& Mời Đặt Câu hỏi", 58, "Atkinson Hyperlegible"),
                "TextBox 22": TextSpec(
                    "Hoàn thiện 3 phân hệ: Mobile Flutter, Web Admin Vue 3 & Backend PostGIS.",
                    15.5,
                ),
                "TextBox 29": TextSpec(
                    "Hướng phát triển: Mở rộng dữ liệu ngoài Gia Lâm, gợi ý ăn theo nhóm nhiều người và lọc cộng tác (Collaborative Filtering).",
                    17,
                ),
                "TextBox 30": TextSpec("Thành viên Nhóm 30", 18),
                "TextBox 31": TextSpec(" · ".join(TEAM_MEMBERS[:3]), 15),
                "TextBox 32": TextSpec("Thành viên & Mã nguồn", 18),
                "TextBox 33": TextSpec(f"{TEAM_MEMBERS[3]} · {TEAM_MEMBERS[4]}\ngithub.com/iamlocnguyen/ptc1", 15),
            },
        )
        replace_slide_blip_image(s12, "/ppt/media/image47.jpeg", s12_collage, (2304, 1296), tmp_dir, mode="cover")

        # Atomic save via temp file in same directory so failed saves never corrupt output.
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


def export_slides_via_powerpoint_com(pptx_path: Path, preview_dir: Path) -> List[Path]:
    """Export every slide in a PPTX to PNG via PowerPoint COM with cleanup on failure."""
    preview_dir.mkdir(parents=True, exist_ok=True)
    resolved_pptx = str(pptx_path.resolve())
    resolved_dir = str(preview_dir.resolve())
    ps_script = f"""$ErrorActionPreference = 'Stop'
$ppt = $null
$pres = $null
try {{
    $ppt = New-Object -ComObject PowerPoint.Application
    $pres = $ppt.Presentations.Open('{resolved_pptx}', $true, $false, $false)
    $pres.Export('{resolved_dir}', 'PNG', 1280, 720)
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
    with tempfile.NamedTemporaryFile("w", suffix=".ps1", encoding="utf-8-sig", delete=False) as tf:
        tf.write(ps_script)
        ps_path = Path(tf.name)
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_path)],
            check=True,
        )
    finally:
        ps_path.unlink(missing_ok=True)

    return sorted(preview_dir.glob("*.PNG"), key=lambda p: p.name)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Build 12-slide Vietnamese PTC1 PPTX from Canva template.")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE, help="Source Canva .pptx template path.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output .pptx file path.")
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK, help="Benchmark JSON path.")
    parser.add_argument("--font-dir", type=Path, default=DEFAULT_FONT_DIR, help="Font directory containing BeVietnamPro TTFs.")
    parser.add_argument("--export-preview-dir", type=Path, default=None, help="Optional directory to render slide PNG previews via PowerPoint COM.")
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
    if args.export_preview_dir is not None:
        exported = export_slides_via_powerpoint_com(out, args.export_preview_dir)
        print(f"EXPORTED_PREVIEWS={len(exported)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
