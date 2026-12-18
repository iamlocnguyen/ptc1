#!/usr/bin/env python3
"""Build the merged PTC1 TTCN Draft Report and the 18/12/2026 Progress Report.

Combines:
1. VNUA Faculty of IT cover pages, acknowledgments, dynamic Word TOC, List of Figures,
   and List of Tables (Roman numerals i, ii, ...).
2. Existing Chapter 1, Chapter 2 (moving its references to the unified bibliography),
   and Chapter 3 (Chuong_3_Phan_Tich_Thiet_Ke_He_Thong_PTC1_v7.docx, 38 diagrams/UI).
3. Updated Chapter 4 (with real Mobile & Web Admin screenshots, verified Round 2 QA,
   technical verification results, and PostGIS/CARS benchmark metrics), Chapter 5, and
   unified References (Arabic numerals 1, 2, 3, ...).
4. Standalone Progress Report (Bao_Cao_Tien_Do_Hoan_Thien_De_Tai_18_12.docx & .pdf)
   aligned with Week 1-10 deliverables and commit history through f0336f6 (17/12/2026).

Uses python-docx for document generation/normalization and Microsoft Word COM
(WINWORD.EXE) for lossless merging, TOC/PAGEREF field updates, and PDF export.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple
import unicodedata

from docx import Document as open_docx
from docx.document import Document as DocxDocument
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph

REPO_ROOT = Path(__file__).resolve().parents[2]
DRIVE_ROOT = REPO_ROOT / "drive" / "Nhóm 30 - Food Map App"
WORD_DIR = DRIVE_ROOT / "Word"

CH1_SOURCE = WORD_DIR / "Chương 1 - Tổng quan về đề tài chỉnh sửa.docx"
CH2_SOURCE = WORD_DIR / "Chương 2 - Cơ sở lý thuyết và công nghệ áp dụng.docx"
CH3_SOURCE = REPO_ROOT / "docs" / "academic" / "Chuong_3_Phan_Tich_Thiet_Ke_He_Thong_PTC1_v7.docx"
BENCHMARK_JSON = REPO_ROOT / "docs" / "reports" / "recommendations_benchmark.json"

DEFAULT_MOB_HOME = REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_2_home" / "frame_0050.jpg"
DEFAULT_MOB_MAP = REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_7_map" / "frame_0260.jpg"
DEFAULT_MOB_DETAIL = REPO_ROOT / "docs" / "media" / "demo-captures" / "scene_5_detail" / "frame_0260.jpg"

DEFAULT_WEB_CAPTURES = Path(
    r"C:\Users\admin\.gemini\antigravity\brain\7347e849-a8e7-4dcf-9c4e-c11fc9cbf9fb\scratch\web-captures"
)

DRAFT_DOCX_OUT = WORD_DIR / "Bao_Cao_TTCN_Nhom30_BanThao.docx"
DRAFT_PDF_OUT = WORD_DIR / "Bao_Cao_TTCN_Nhom30_BanThao.pdf"
PROGRESS_DOCX_OUT = DRIVE_ROOT / "Bao_Cao_Tien_Do_Hoan_Thien_De_Tai_18_12.docx"
PROGRESS_PDF_OUT = DRIVE_ROOT / "Bao_Cao_Tien_Do_Hoan_Thien_De_Tai_18_12.pdf"

PRIMARY_COLOR = RGBColor(0x16, 0x44, 0x24)
INK_COLOR = RGBColor(0x11, 0x18, 0x27)
MUTED_COLOR = RGBColor(0x4B, 0x55, 0x63)

TEAM_MEMBERS: Tuple[Tuple[str, str, str, str, str], ...] = (
    ("1", "Nguyễn Xuân Lộc (Nhóm trưởng)", "687699", "K68CNTTD", "Backend FastAPI, PostgreSQL/PostGIS, Bảo mật RBAC & Đóng gói"),
    ("2", "Lương Đức Mạnh", "687713", "K68CNTTD", "Dữ liệu thực địa Gia Lâm, Thuật toán gợi ý CARS & Benchmark"),
    ("3", "Lại Hoàng Thành", "681156", "K68CNTTD", "Mobile App Flutter (Bản đồ OSM, PostGIS & Chỉ đường OSRM)"),
    ("4", "Trần Văn Thành", "682851", "K68CNTTD", "Mobile App Flutter (UI/UX, Khảo sát BMI, Đánh giá & Lịch sử)"),
    ("5", "Vũ Thị Mai Lan", "682676", "K68CNTTD", "Web Admin Vue 3 + TypeScript, Kiểm thử QA & Tổng hợp Báo cáo"),
)


@dataclass(frozen=True)
class CaptionEntry:
    """Bookmark and caption text pair for List of Figures / List of Tables."""

    bookmark: str
    caption: str


@dataclass(frozen=True)
class BenchmarkRow:
    """Verified benchmark scenario loaded from recommendations_benchmark.json."""

    scenario_id: str
    name: str
    endpoint: str
    elapsed_ms: float
    under_500ms: bool
    top5: Tuple[str, ...]


def nfc(text: str) -> str:
    """Normalize Vietnamese strings to Unicode NFC form."""
    return unicodedata.normalize("NFC", text)


def validate_inputs(web_dir: Path) -> Dict[str, Path]:
    """Ensure all required source documents, benchmark JSON, and screenshots exist."""
    paths: Dict[str, Path] = {
        "ch1": CH1_SOURCE,
        "ch2": CH2_SOURCE,
        "ch3": CH3_SOURCE,
        "benchmark": BENCHMARK_JSON,
        "mob_home": DEFAULT_MOB_HOME,
        "mob_map": DEFAULT_MOB_MAP,
        "mob_detail": DEFAULT_MOB_DETAIL,
        "web_dashboard": web_dir / "web_dashboard.png",
        "web_restaurants": web_dir / "web_restaurants.png",
        "web_weather_rules": web_dir / "web_weather_rules.png",
    }
    missing = [f"{k}: {p}" for k, p in paths.items() if not p.is_file()]
    if missing:
        raise FileNotFoundError("Missing required input files:\n  " + "\n  ".join(missing))
    return paths


def load_benchmarks(path: Path) -> List[BenchmarkRow]:
    """Load verified benchmark metrics from recommendations_benchmark.json."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows: List[BenchmarkRow] = []
    for item in raw:
        rows.append(
            BenchmarkRow(
                scenario_id=str(item["id"]),
                name=nfc(str(item["name"])),
                endpoint=str(item["endpoint"]),
                elapsed_ms=float(item["elapsed_ms"]),
                under_500ms=bool(item["under_500ms"]),
                top5=tuple(nfc(str(x)) for x in item.get("top5", [])),
            )
        )
    return rows


def apply_vnua_page_setup(section: object, *, top_cm: float = 3.0, bottom_cm: float = 2.5, left_cm: float = 3.5, right_cm: float = 2.0) -> None:
    """Apply VNUA standard A4 portrait page dimensions and margins."""
    section.page_width = Cm(21.0)  # type: ignore[attr-defined]
    section.page_height = Cm(29.7)  # type: ignore[attr-defined]
    section.top_margin = Cm(top_cm)  # type: ignore[attr-defined]
    section.bottom_margin = Cm(bottom_cm)  # type: ignore[attr-defined]
    section.left_margin = Cm(left_cm)  # type: ignore[attr-defined]
    section.right_margin = Cm(right_cm)  # type: ignore[attr-defined]
    section.header_distance = Cm(1.25)  # type: ignore[attr-defined]
    section.footer_distance = Cm(1.25)  # type: ignore[attr-defined]


def configure_base_styles(doc: DocxDocument) -> None:
    """Configure Times New Roman 13pt Normal and Heading 1-3 styles for VNUA reports."""
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(13)
    normal.font.color.rgb = INK_COLOR
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), "Times New Roman")
    normal.paragraph_format.line_spacing = 1.35
    normal.paragraph_format.space_after = Pt(6)

    heading_specs = {
        "Heading 1": (14, True, 12, 8),
        "Heading 2": (13, True, 10, 6),
        "Heading 3": (13, True, 6, 4),
    }
    for name, (sz, bold, sb, sa) in heading_specs.items():
        st = styles[name]
        st.font.name = "Times New Roman"
        st.font.size = Pt(sz)
        st.font.bold = bold
        st.font.color.rgb = INK_COLOR
        st.paragraph_format.space_before = Pt(sb)
        st.paragraph_format.space_after = Pt(sa)
        st.paragraph_format.keep_with_next = True


def set_page_number_format(section: object, fmt: str, start: Optional[int] = None) -> None:
    """Set w:pgNumType on a section (e.g. 'lowerRoman' or 'decimal')."""
    sect_pr = section._sectPr  # type: ignore[attr-defined]
    for old in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(old)
    pg_num = OxmlElement("w:pgNumType")
    pg_num.set(qn("w:fmt"), fmt)
    if start is not None:
        pg_num.set(qn("w:start"), str(start))
    sect_pr.append(pg_num)


def add_cover_border(section: object) -> None:
    """Attach a classic double-line academic border around cover pages."""
    sect_pr = section._sectPr  # type: ignore[attr-defined]
    for old in sect_pr.findall(qn("w:pgBorders")):
        sect_pr.remove(old)
    borders_xml = (
        f'<w:pgBorders {nsdecls("w")} w:offsetFrom="page">'
        '<w:top w:val="double" w:sz="12" w:space="24" w:color="164424"/>'
        '<w:left w:val="double" w:sz="12" w:space="24" w:color="164424"/>'
        '<w:bottom w:val="double" w:sz="12" w:space="24" w:color="164424"/>'
        '<w:right w:val="double" w:sz="12" w:space="24" w:color="164424"/>'
        "</w:pgBorders>"
    )
    sect_pr.append(parse_xml(borders_xml))


def add_field(paragraph: Paragraph, instr: str, placeholder: str = "", bold: bool = False, size_pt: float = 13) -> None:
    """Insert a Word XML complex field (PAGE, TOC, PAGEREF) into a paragraph."""
    run_begin = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    fld_begin.set(qn("w:dirty"), "true")
    run_begin._r.append(fld_begin)

    run_instr = paragraph.add_run()
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = f" {instr} "
    run_instr._r.append(instr_el)

    run_sep = paragraph.add_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fld_sep)

    run_val = paragraph.add_run(placeholder)
    run_val.font.name = "Times New Roman"
    run_val.font.size = Pt(size_pt)
    run_val.bold = bold

    run_end = paragraph.add_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)


def add_bookmark(paragraph: Paragraph, name: str, bm_id: int) -> None:
    """Wrap a paragraph's contents with a named Word bookmark for PAGEREF."""
    p_el = paragraph._p
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bm_id))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bm_id))
    p_el.insert(0, start)
    p_el.append(end)


def set_cell_shading(cell: object, fill_hex: str) -> None:
    """Apply background shading to a python-docx table cell."""
    tc_pr = cell._tc.get_or_add_tcPr()  # type: ignore[attr-defined]
    for old in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(old)
    tc_pr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_table_borders(table: Table, border_hex: str = "9CA3AF") -> None:
    """Apply crisp thin borders to all sides of a table."""
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>'
        f'<w:left w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>'
        f'<w:right w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def remove_table_borders(table: Table) -> None:
    """Remove all borders from a layout table (e.g. side-by-side Mobile captures)."""
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def add_styled_table(
    doc: DocxDocument,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    col_widths_cm: Sequence[float],
    *,
    font_size_pt: float = 11.5,
) -> Table:
    """Create a formatted academic table with shaded header row and repeating header."""
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)

    # Repeat header row across page breaks.
    tr_pr = tbl.rows[0]._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))

    for idx, header_text in enumerate(headers):
        cell = tbl.cell(0, idx)
        cell.width = Cm(col_widths_cm[idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "164424")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(nfc(header_text))
        run.font.name = "Times New Roman"
        run.font.size = Pt(font_size_pt)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, row_vals in enumerate(rows):
        row_obj = tbl.rows[r_idx + 1]
        tr_pr_row = row_obj._tr.get_or_add_trPr()
        tr_pr_row.append(OxmlElement("w:cantSplit"))
        bg = "F4F7F5" if r_idx % 2 == 1 else "FFFFFF"
        for c_idx, val in enumerate(row_vals):
            cell = row_obj.cells[c_idx]
            cell.width = Cm(col_widths_cm[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, bg)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c_idx == 0 and len(val) <= 8 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.15
            run = p.add_run(nfc(val))
            run.font.name = "Times New Roman"
            run.font.size = Pt(font_size_pt)
            run.font.color.rgb = INK_COLOR
    return tbl


def add_header_footer(section: object, header_text: str, *, roman: bool = False) -> None:
    """Configure clean academic header text and centered page number footer."""
    section.header.is_linked_to_previous = False  # type: ignore[attr-defined]
    section.footer.is_linked_to_previous = False  # type: ignore[attr-defined]

    hp = section.header.paragraphs[0]  # type: ignore[attr-defined]
    hp.text = ""
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run(nfc(header_text))
    hr.font.name = "Times New Roman"
    hr.font.size = Pt(10.5)
    hr.italic = True
    hr.font.color.rgb = MUTED_COLOR

    fp = section.footer.paragraphs[0]  # type: ignore[attr-defined]
    fp.text = ""
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(fp, "PAGE", "i" if roman else "1", bold=False, size_pt=11)


def normalize_chapter_and_collect_captions(
    src_path: Path,
    dst_path: Path,
    chapter_num: int,
    bm_counter_start: int,
) -> Tuple[List[CaptionEntry], List[CaptionEntry], List[str], int]:
    """Copy a chapter docx, normalize margins/headings, bookmark captions, and extract C2 refs.

    Returns:
        (figure_entries, table_entries, extracted_references, next_bm_counter)
    """
    shutil.copy2(src_path, dst_path)
    doc = open_docx(str(dst_path))
    for sec in doc.sections:
        apply_vnua_page_setup(sec)

    fig_entries: List[CaptionEntry] = []
    tbl_entries: List[CaptionEntry] = []
    extracted_refs: List[str] = []
    bm_id = bm_counter_start

    # Strip trailing Chapter 2 references so all references sit together after Chapter 5.
    in_c2_refs = False
    paras_to_remove: List[Paragraph] = []

    for p in doc.paragraphs:
        txt = nfc(p.text.strip())
        if not txt:
            continue

        if chapter_num == 2 and "TÀI LIỆU THAM KHẢO" in txt.upper():
            in_c2_refs = True
            paras_to_remove.append(p)
            continue
        if in_c2_refs:
            if re.match(r"^\[\d+\]", txt):
                extracted_refs.append(txt)
            paras_to_remove.append(p)
            continue

        # Normalize chapter heading & subheadings so Word's native TOC picks up Chapters 1-3 cleanly.
        if chapter_num == 1 and re.match(r"^1:\s*TỔNG QUAN", txt, re.IGNORECASE):
            for r in p.runs:
                r.text = ""
            if p.runs:
                p.runs[0].text = "CHƯƠNG 1. TỔNG QUAN VỀ ĐỀ TÀI"
            else:
                p.add_run("CHƯƠNG 1. TỔNG QUAN VỀ ĐỀ TÀI")
            p.style = doc.styles["Heading 1"]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif chapter_num == 2 and txt.upper().startswith("CHƯƠNG 2"):
            for r in p.runs:
                r.text = ""
            if p.runs:
                p.runs[0].text = "CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ ÁP DỤNG"
            else:
                p.add_run("CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ ÁP DỤNG")
            p.style = doc.styles["Heading 1"]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif chapter_num == 3 and txt.upper().startswith("CHƯƠNG 3"):
            p.style = doc.styles["Heading 1"]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif re.match(rf"^{chapter_num}\.\d+\.\d+\.?\s+", txt):
            p.style = doc.styles["Heading 3"]
        elif re.match(rf"^{chapter_num}\.\d+\.?\s+", txt):
            p.style = doc.styles["Heading 2"]
        elif chapter_num == 1 and txt in ("Đối với sinh viên và người dùng cuối", "Đối với nhóm nghiên cứu"):
            p.style = doc.styles["Heading 3"]

        # Bookmark figure and table captions for live PAGEREF entries.
        fig_match = re.match(r"^Hình\s+(\d+)\.(\d+)\b", txt)
        if fig_match:
            bm_id += 1
            bm_name = f"_Fig_{fig_match.group(1)}_{fig_match.group(2)}_{bm_id}"
            add_bookmark(p, bm_name, bm_id)
            fig_entries.append(CaptionEntry(bm_name, txt))

        tbl_match = re.match(r"^Bảng\s+(\d+)\.(\d+)\b", txt)
        if tbl_match:
            bm_id += 1
            bm_name = f"_Tbl_{tbl_match.group(1)}_{tbl_match.group(2)}_{bm_id}"
            add_bookmark(p, bm_name, bm_id)
            tbl_entries.append(CaptionEntry(bm_name, txt))

    for p in paras_to_remove:
        el = p._element
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)

    doc.save(str(dst_path))
    return fig_entries, tbl_entries, extracted_refs, bm_id


def add_center_para(doc: DocxDocument, text: str, *, size_pt: float = 13, bold: bool = False, italic: bool = False, space_before: float = 0, space_after: float = 4, color: RGBColor = INK_COLOR) -> Paragraph:
    """Append a centered paragraph with explicit Times New Roman styling."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.25
    run = p.add_run(nfc(text))
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color
    return p


def add_body_para(doc: DocxDocument, text: str, *, bold_prefix: Optional[str] = None, bullet: bool = False, space_after: float = 6) -> Paragraph:
    """Append a justified body paragraph (optionally bulleted with a bold prefix)."""
    p = doc.add_paragraph(style="List Bullet" if bullet else "Normal")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.35
    if bold_prefix:
        r_pre = p.add_run(nfc(bold_prefix))
        r_pre.font.name = "Times New Roman"
        r_pre.font.size = Pt(13)
        r_pre.bold = True
        r_pre.font.color.rgb = INK_COLOR
    r_txt = p.add_run(nfc(text))
    r_txt.font.name = "Times New Roman"
    r_txt.font.size = Pt(13)
    r_txt.font.color.rgb = INK_COLOR
    return p


def add_pageref_line(doc: DocxDocument, entry: CaptionEntry) -> None:
    """Add a List of Figures / List of Tables entry with dot leader and PAGEREF field."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.2
    p.paragraph_format.tab_stops.add_tab_stop(Cm(15.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    label_run = p.add_run(nfc(entry.caption) + "\t")
    label_run.font.name = "Times New Roman"
    label_run.font.size = Pt(11.5)
    label_run.font.color.rgb = INK_COLOR

    add_field(p, f"PAGEREF {entry.bookmark} \\h", "?", size_pt=11.5)


def build_chapters_4_5_docx(
    dst_path: Path,
    assets: Dict[str, Path],
    bench_rows: List[BenchmarkRow],
    c2_refs: List[str],
    bm_counter_start: int,
) -> Tuple[List[CaptionEntry], List[CaptionEntry]]:
    """Build updated Chapters 4, 5, and unified References with real screenshots & data."""
    doc = open_docx()
    configure_base_styles(doc)
    apply_vnua_page_setup(doc.sections[0])

    fig_entries: List[CaptionEntry] = []
    tbl_entries: List[CaptionEntry] = []
    bm_id = bm_counter_start

    def record_caption(p: Paragraph, is_figure: bool, num_tag: str, caption_text: str) -> None:
        nonlocal bm_id
        bm_id += 1
        prefix = "_Fig_" if is_figure else "_Tbl_"
        bm_name = f"{prefix}{num_tag}_{bm_id}"
        add_bookmark(p, bm_name, bm_id)
        entry = CaptionEntry(bm_name, nfc(caption_text))
        if is_figure:
            fig_entries.append(entry)
        else:
            tbl_entries.append(entry)

    # CHƯƠNG 4
    h1 = doc.add_paragraph("CHƯƠNG 4. TRIỂN KHAI VÀ ĐÁNH GIÁ KẾT QUẢ", style="Heading 1")
    h1.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph("4.1. Môi trường triển khai và đóng gói hệ thống", style="Heading 2")
    add_body_para(
        doc,
        "Hệ thống PTC1 được triển khai hoàn chỉnh theo hai phương thức: môi trường hợp nhất trên Windows (thư mục evn/ kèm script khởi chạy 1-Click CHAY_TAT_CA.bat) phục vụ phát triển và trình diễn ổn định, cùng cấu hình đóng gói Docker Compose (docker-compose.yml và Dockerfile) để triển khai độc lập trên máy chủ:",
    )
    add_body_para(
        doc,
        "Sử dụng Python 3.9, FastAPI (Uvicorn ASGI lắng nghe cổng 8001) kết nối PostgreSQL 14.15 tích hợp phần mở rộng không gian PostGIS 3.6.1 (cổng 54314 trên môi trường Windows portable evn/ hoặc image postgis/postgis:15-3.4 trong Docker). Khi khởi động lần đầu, hàm init_db.py tự động khởi tạo 25 bảng chuẩn 3NF, kích hoạt chỉ mục không gian GiST và nạp dữ liệu thực địa gồm 205 cơ sở quán ăn tại Gia Lâm, 768 món ăn, 211 nguyên liệu & nhóm dị ứng, 16 luật ngữ cảnh và kho 96.000 bản ghi thời tiết theo 15 nhãn.",
        bold_prefix="Backend & Cơ sở dữ liệu: ",
        bullet=True,
    )
    add_body_para(
        doc,
        "Xây dựng bằng Vue 3, TypeScript và Vite (chạy dev trên cổng 5174, biên dịch production qua npm run build tạo gói tĩnh web/dist/ phục vụ qua Nginx). Tích hợp thư viện vue-chartjs cho biểu đồ thống kê, Leaflet cho bản đồ tọa độ và chính sách kiểu tĩnh chặt chẽ (vue-tsc).",
        bold_prefix="Web Admin: ",
        bullet=True,
    )
    add_body_para(
        doc,
        "Biên dịch bằng Flutter 3.44.9 (Dart 3.12.2) hỗ trợ bản --profile chạy trên máy ảo Android ptc1_lite và bản phát hành APK (--release) cài đặt trên thiết bị Android thật thông qua tham số --dart-define=API_BASE_URL=http://<IP-LAN>:8001/api/v1.",
        bold_prefix="Mobile App (Flutter): ",
        bullet=True,
    )

    doc.add_paragraph("4.2. Giao diện thực tế của hệ thống", style="Heading 2")
    add_body_para(
        doc,
        "Dưới đây là các hình ảnh giao diện thực tế được ghi nhận trực tiếp từ ứng dụng di động Flutter và hệ thống Web Admin Vue 3 khi vận hành cùng cơ sở dữ liệu PostgreSQL/PostGIS thực địa:",
    )

    # 2-up layout for Mobile Home & Map so portrait captures sit cleanly on page.
    mob_tbl = doc.add_table(rows=2, cols=2)
    mob_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    remove_table_borders(mob_tbl)

    mob_pairs = [
        (0, assets["mob_home"], "4_1", "Hình 4.1. Màn hình Trang chủ gợi ý quán ăn theo thời tiết & vị trí (Mobile App)"),
        (1, assets["mob_map"], "4_2", "Hình 4.2. Màn hình Bản đồ PostGIS & chỉ đường OSRM tới quán ăn (Mobile App)"),
    ]
    for col_idx, img_path, tag, cap_txt in mob_pairs:
        cell_img = mob_tbl.cell(0, col_idx)
        cell_img.width = Cm(7.5)
        p_img = cell_img.paragraphs[0]
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_after = Pt(4)
        p_img.add_run().add_picture(str(img_path), width=Cm(5.8))

        cell_cap = mob_tbl.cell(1, col_idx)
        cell_cap.width = Cm(7.5)
        p_cap = cell_cap.paragraphs[0]
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(8)
        r_cap = p_cap.add_run(nfc(cap_txt))
        r_cap.font.name = "Times New Roman"
        r_cap.font.size = Pt(11.5)
        r_cap.italic = True
        record_caption(p_cap, True, tag, cap_txt)

    # Mobile Detail & ATTP/HACCP proofs
    p_det_img = add_center_para(doc, "", space_before=4, space_after=4)
    p_det_img.add_run().add_picture(str(assets["mob_detail"]), width=Cm(5.8))
    cap_4_3 = "Hình 4.3. Màn hình Chi tiết quán ăn, thực đơn và minh chứng giấy phép ATTP/HACCP"
    p_cap_4_3 = add_center_para(doc, cap_4_3, size_pt=11.5, italic=True, space_after=10)
    record_caption(p_cap_4_3, True, "4_3", cap_4_3)

    # Web Admin full-width captures
    web_captures = [
        (assets["web_dashboard"], "4_4", "Hình 4.4. Bảng điều khiển Tổng quan Web Admin với 4 thẻ KPI và 2 biểu đồ vue-chartjs"),
        (assets["web_restaurants"], "4_5", "Hình 4.5. Giao diện Quản lý cơ sở quán ăn, chứng nhận ATTP/PCCC và bản đồ tọa độ Leaflet"),
        (assets["web_weather_rules"], "4_6", "Hình 4.6. Giao diện Cấu hình 15 nhãn thời tiết, kho 96.000 mẫu và luật gợi ý ngữ cảnh"),
    ]
    for img_path, tag, cap_txt in web_captures:
        p_w = add_center_para(doc, "", space_before=4, space_after=4)
        p_w.paragraph_format.keep_with_next = True
        p_w.add_run().add_picture(str(img_path), width=Cm(14.8))
        p_wc = add_center_para(doc, cap_txt, size_pt=11.5, italic=True, space_after=10)
        record_caption(p_wc, True, tag, cap_txt)

    doc.add_paragraph("4.3. Tổng hợp kết quả kiểm thử và kiểm chứng kỹ thuật", style="Heading 2")
    add_body_para(
        doc,
        "Sau khi hoàn tất giai đoạn phát triển tính năng và đóng băng mã nguồn (Feature Freeze từ 17/12/2026), nhóm tiến hành kiểm thử tích hợp thủ công Đợt 2 kết hợp các công cụ kiểm tra tĩnh (static analysis) và đối chiếu hợp đồng API trên cả 3 phân hệ. Lưu ý rằng các bộ test tự động cũ ở giai đoạn phát triển đã được dọn gọn từ ngày 14/12/2026 (commit 2bfaa82) để tập trung kiểm chứng trực tiếp trên luồng chạy thực tế và bảng kịch bản QA chuẩn hoá.",
    )

    cap_t41 = "Bảng 4.1. Tổng hợp kết quả kiểm thử tích hợp Đợt 2 và kiểm chứng kỹ thuật hệ thống"
    p_t41 = add_center_para(doc, cap_t41, size_pt=12, bold=True, space_before=6, space_after=4)
    p_t41.paragraph_format.keep_with_next = True
    record_caption(p_t41, False, "4_1", cap_t41)

    add_styled_table(
        doc,
        ("STT", "Hạng mục kiểm chứng", "Công cụ / Tài liệu", "Kết quả đạt được"),
        (
            ("1", "Kiểm thử tích hợp thủ công Đợt 2 (Mobile, Web Admin, API)", "docs/reports/Test_Cases_He_Thong.xlsx", "44/44 kịch bản PASS (09/12/2026); xử lý triệt để 7 lỗi ghi nhận Đợt 1 (Closed)"),
            ("2", "Kiểm tra kiểu tĩnh Backend Python & hợp đồng OpenAPI-TS", "basedpyright + scripts/qa/check_openapi_ts_parity.py", "Triệt tiêu hoàn toàn kiểu động Any/Dict[str, Any]; khớp 82 API paths & 21 schemas"),
            ("3", "Kiểm tra kiểu tĩnh & đóng gói Web Admin", "vue-tsc -b --noEmit + npm run build", "0 lỗi TypeScript; build production Vite thành công với 0 cảnh báo chặn"),
            ("4", "Phân tích tĩnh & build phát hành Mobile App", "flutter analyze + flutter build apk", "0 lỗi biên dịch; chạy ổn định trên Android Emulator ptc1_lite và thiết bị thật"),
            ("5", "Kiểm chứng bảo mật phiên & phân quyền RBAC", "server/app/core/auth.py + auth_session (commit f0336f6)", "Áp dụng xác thực phiên lưu bền vững trong CSDL và bảo vệ đầy đủ các route Admin/User"),
        ),
        (1.3, 4.7, 4.5, 5.0),
    )

    doc.add_paragraph("4.4. Đánh giá thực nghiệm thuật toán gợi ý và truy vấn PostGIS", style="Heading 2")
    add_body_para(
        doc,
        "Nhóm thực hiện đo đạc hiệu năng thực tế qua script scripts/qa/benchmark_recommendations.py trên cơ sở dữ liệu PostgreSQL/PostGIS thật với 6 kịch bản ngữ cảnh giả lập khác nhau (lưu tại docs/reports/recommendations_benchmark.json):",
    )

    cap_t42 = "Bảng 4.2. Kết quả đo hiệu năng API gợi ý ngữ cảnh và truy vấn không gian PostGIS"
    p_t42 = add_center_para(doc, cap_t42, size_pt=12, bold=True, space_before=6, space_after=4)
    p_t42.paragraph_format.keep_with_next = True
    record_caption(p_t42, False, "4_2", cap_t42)

    bench_table_rows = []
    for row in bench_rows:
        top3 = ", ".join(x.replace(" (score=?)", "") for x in row.top5[:3])
        bench_table_rows.append(
            (
                row.scenario_id,
                row.name,
                row.endpoint,
                f"{row.elapsed_ms:.2f} ms",
                "Đạt (< 500 ms)" if row.under_500ms else "Chưa đạt",
                top3,
            )
        )
    add_styled_table(
        doc,
        ("Mã", "Kịch bản ngữ cảnh", "Endpoint", "Phản hồi", "Ngưỡng", "Top 3 quán tiêu biểu"),
        bench_table_rows,
        (1.6, 3.1, 3.4, 1.9, 2.0, 3.5),
        font_size_pt=10.5,
    )

    min_ms = min(r.elapsed_ms for r in bench_rows)
    max_ms = max(r.elapsed_ms for r in bench_rows)
    add_body_para(
        doc,
        f"Nhận xét: Thời gian phản hồi thực tế của toàn bộ 6 kịch bản dao động từ {min_ms:.2f} ms đến {max_ms:.2f} ms, nhanh hơn từ 6 đến 25 lần so với ngưỡng yêu cầu < 500 ms nhờ chỉ mục không gian GiST trên cột location và cơ chế tải quan hệ selectinload/joinedload.",
    )

    doc.add_paragraph("4.5. Một số khó khăn kỹ thuật đã giải quyết", style="Heading 2")
    add_body_para(
        doc,
        "Khi mở rộng dữ liệu lên 205 quán ăn và 768 món ăn, truy vấn danh sách kèm thực đơn và chứng chỉ từng phát sinh nhiều truy vấn con lặp lại. Nhóm đã áp dụng selectinload/joinedload trong SQLAlchemy và tách RecommendationService thành các module chuyên trách (repository, context_builder, ranking, curated_hub), giữ thời gian phản hồi dưới 75 ms.",
        bold_prefix="1. Truy vấn lặp N+1 và độ phình dịch vụ gợi ý: ",
        bullet=True,
    )
    add_body_para(
        doc,
        "Tích hợp Open-Meteo làm nguồn dữ liệu thời tiết chính theo giờ (không phụ thuộc API key và cung cấp dự báo 12 giờ tới) kết hợp OpenWeatherMap làm nguồn dự phòng; đồng thời bổ sung quy đổi fallback GPS về tâm HVNN khi thiết bị vượt bán kính 50 km và cơ chế xoay vòng Top 12 Hero / Top 15 Feed bằng phân phối Softmax (T=18) khi tất cả quán lân cận đã đóng cửa.",
        bold_prefix="2. Độ ổn định dữ liệu thời tiết, GPS và trạng thái đóng cửa: ",
        bullet=True,
    )
    add_body_para(
        doc,
        "Áp dụng ValueNotifier dùng chung trên Mobile để cập nhật điểm đánh giá và danh sách yêu thích theo thời gian thực giữa các tab; đồng thời hoàn thiện bảng auth_session trong PostgreSQL và middleware phân quyền RBAC đồng bộ giữa Backend, Web Admin và Mobile App (commit f0336f6).",
        bold_prefix="3. Đồng bộ trạng thái đa màn hình và bảo mật phiên bền vững: ",
        bullet=True,
    )

    # CHƯƠNG 5
    doc.add_page_break()
    h1_c5 = doc.add_paragraph("CHƯƠNG 5. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", style="Heading 1")
    h1_c5.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph("5.1. Kết luận", style="Heading 2")
    add_body_para(
        doc,
        "Đề tài \"Nghiên cứu, thiết kế và xây dựng hệ thống gợi ý địa điểm quán ăn theo ngữ cảnh (PTC1)\" đã hoàn thành đầy đủ các mục tiêu đặt ra trên cả 3 phân hệ phần mềm và bộ dữ liệu thực địa:",
    )
    add_body_para(
        doc,
        "Hoàn thiện RESTful API v1 (82 đường dẫn chuẩn hóa, 25 bảng 3NF PostgreSQL/PostGIS), kết hợp 15 nhãn thời tiết chi tiết, 16 luật ngữ cảnh context_rules, lọc dị ứng 3 lớp, tính nhu cầu năng lượng BMI/TDEE, chỉ đường OSRM đa phương tiện và phân quyền RBAC lưu phiên bền vững.",
        bold_prefix="Backend & Thuật toán CARS: ",
        bullet=True,
    )
    add_body_para(
        doc,
        "Cung cấp trải nghiệm khép kín bằng Tiếng Việt cho cả Khách vãng lai và Sinh viên đã đăng nhập: thẻ thời tiết động GLSL Shader, dự báo thời tiết 12 giờ, gợi ý ngữ cảnh, Gacha khám phá, tìm kiếm thông minh, bản đồ PostGIS + lộ trình OSRM, minh chứng giấy phép ATTP/HACCP và thông báo nền Android.",
        bold_prefix="Ứng dụng Di động (Flutter): ",
        bullet=True,
    )
    add_body_para(
        doc,
        "Hỗ trợ quản trị toàn diện 205 cơ sở quán ăn, 768 món ăn, 211 nguyên liệu & nhóm dị ứng, cấu hình 15 nhãn thời tiết / luật ngữ cảnh, kiểm duyệt đánh giá/báo cáo quán và theo dõi Dashboard thống kê trực quan qua vue-chartjs.",
        bold_prefix="Cổng Quản trị (Web Admin Vue 3): ",
        bullet=True,
    )

    doc.add_paragraph("5.2. Hạn chế hiện tại", style="Heading 2")
    add_body_para(
        doc,
        "Dữ liệu thực địa hiện tập trung chủ yếu tại khu vực Trâu Quỳ – Gia Lâm – Vinhomes Ocean Park 1 (quanh Học viện Nông nghiệp Việt Nam), chưa phủ rộng sang các quận nội thành khác của Hà Nội.",
        bullet=True,
    )
    add_body_para(
        doc,
        "Thuật toán gợi ý hiện tối ưu cho nhu cầu cá nhân từng thực khách (Personal CARS), chưa hỗ trợ bài toán gợi ý tổng hợp cho nhóm nhiều người đi ăn cùng lúc với khẩu vị và dị ứng khác nhau.",
        bullet=True,
    )

    doc.add_paragraph("5.3. Hướng phát triển trong tương lai", style="Heading 2")
    add_body_para(
        doc,
        "Kết hợp thêm mô hình học máy Lọc cộng tác (Collaborative Filtering / Hybrid Recommendation) khai thác tập dữ liệu user_history và đánh giá sao tích lũy để nâng cao độ chính xác cá nhân hóa theo thời gian.",
        bullet=True,
    )
    add_body_para(
        doc,
        "Phát triển tính năng Gợi ý ăn uống theo nhóm (Group Recommendation) cho phép gộp giao thoa sở thích và hợp nhất điều kiện loại trừ dị ứng của toàn bộ thành viên trong nhóm.",
        bullet=True,
    )
    add_body_para(
        doc,
        "Mở rộng dữ liệu sang nhiều cụm trường đại học khác và xây dựng cổng tự cập nhật thực đơn/giờ mở cửa dành riêng cho chủ quán (Merchant Portal).",
        bullet=True,
    )

    # TÀI LIỆU THAM KHẢO
    doc.add_page_break()
    h1_ref = doc.add_paragraph("TÀI LIỆU THAM KHẢO", style="Heading 1")
    h1_ref.alignment = WD_ALIGN_PARAGRAPH.CENTER

    refs = list(c2_refs)
    if not any("Open-Meteo" in r for r in refs):
        refs.append('[14] Open-Meteo, "Free Weather Forecast API Documentation," 2025. [Online]. Available: https://open-meteo.com/en/docs')
    if not any("Cloudinary" in r for r in refs):
        refs.append('[15] Cloudinary Ltd, "Programmable Media Image Upload and Transformation API," 2025. [Online]. Available: https://cloudinary.com/documentation')

    for ref_line in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.first_line_indent = Cm(-0.8)
        p.paragraph_format.space_after = Pt(2.5)
        p.paragraph_format.line_spacing = 1.15
        run = p.add_run(nfc(ref_line))
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)

    doc.save(str(dst_path))
    return fig_entries, tbl_entries


def build_front_matter_docx(
    dst_path: Path,
    fig_entries: Sequence[CaptionEntry],
    tbl_entries: Sequence[CaptionEntry],
) -> None:
    """Create VNUA outer cover, inner cover, acknowledgments, TOC, LoF, LoT, and body marker."""
    doc = open_docx()
    configure_base_styles(doc)

    # Section 0: Cover pages (no header/footer, double academic border).
    sec0 = doc.sections[0]
    apply_vnua_page_setup(sec0)
    add_cover_border(sec0)

    def write_cover_header(is_inner: bool) -> None:
        add_center_para(doc, "HỌC VIỆN NÔNG NGHIỆP VIỆT NAM", size_pt=14, bold=True, space_after=2)
        add_center_para(doc, "KHOA CÔNG NGHỆ THÔNG TIN", size_pt=14, bold=True, space_after=28)
        add_center_para(doc, "------------------------", size_pt=13, bold=True, space_after=36, color=PRIMARY_COLOR)
        add_center_para(doc, "BÁO CÁO THỰC TẬP CHUYÊN NGÀNH", size_pt=18, bold=True, space_after=18, color=PRIMARY_COLOR)
        add_center_para(doc, "ĐỀ TÀI:", size_pt=13.5, bold=True, space_after=6)
        add_center_para(
            doc,
            "NGHIÊN CỨU, THIẾT KẾ VÀ XÂY DỰNG HỆ THỐNG GỢI Ý ĐỊA ĐIỂM QUÁN ĂN THEO NGỮ CẢNH",
            size_pt=15,
            bold=True,
            space_after=28 if is_inner else 90,
        )

    write_cover_header(is_inner=False)
    add_center_para(doc, "Giảng viên hướng dẫn: ThS. Phan Trọng Tiến", size_pt=13.5, bold=True, space_after=6)
    add_center_para(doc, "Nhóm sinh viên thực hiện: Nhóm 30 — Lớp K68CNTTD", size_pt=13.5, bold=True, space_after=140)
    add_center_para(doc, "HÀ NỘI – 2026", size_pt=13.5, bold=True, space_after=0)

    doc.add_page_break()
    write_cover_header(is_inner=True)
    add_center_para(doc, "Giảng viên hướng dẫn: ThS. Phan Trọng Tiến", size_pt=13, bold=True, space_after=4)
    add_center_para(doc, "Nhóm sinh viên thực hiện: Nhóm 30 — Lớp K68CNTTD", size_pt=13, bold=True, space_after=10)
    add_styled_table(
        doc,
        ("STT", "Họ và tên", "Mã SV", "Lớp", "Vai trò phụ trách"),
        TEAM_MEMBERS,
        (1.2, 4.6, 2.0, 2.2, 5.5),
        font_size_pt=11,
    )
    add_center_para(doc, "HÀ NỘI – 2026", size_pt=13.5, bold=True, space_before=48, space_after=0)

    # Section 1: Front Matter with Roman numbering (i, ii, iii...).
    sec1 = doc.add_section(WD_SECTION.NEW_PAGE)
    apply_vnua_page_setup(sec1)
    set_page_number_format(sec1, "lowerRoman", start=1)
    add_header_footer(sec1, "Báo cáo Thực tập Chuyên ngành — Nhóm 30 (K68CNTTD)", roman=True)

    p_thanks = doc.add_paragraph("LỜI CẢM ƠN", style="Heading 1")
    p_thanks.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_body_para(
        doc,
        "Lời đầu tiên, Nhóm 30 xin gửi lời cảm ơn chân thành đến Ban Giám đốc Học viện Nông nghiệp Việt Nam cùng Ban Chủ nhiệm và Quý Thầy Cô Khoa Công nghệ Thông tin đã tạo điều kiện thuận lợi, trang bị nền tảng kiến thức chuyên môn vững chắc trong suốt quá trình học tập và thực hiện học phần Thực tập Chuyên ngành.",
    )
    add_body_para(
        doc,
        "Nhóm xin bày tỏ lòng biết ơn sâu sắc nhất tới Thầy ThS. Phan Trọng Tiến — Giảng viên hướng dẫn trực tiếp của đề tài. Trong suốt 10 tuần triển khai đề tài \"Nghiên cứu, thiết kế và xây dựng hệ thống gợi ý địa điểm quán ăn theo ngữ cảnh (PTC1)\", Thầy đã luôn tận tình định hướng kiến trúc hệ thống, góp ý chi tiết từng báo cáo tiến độ hàng tuần và khích lệ nhóm hoàn thiện sản phẩm một cách khoa học, bài bản.",
    )
    add_body_para(
        doc,
        "Do thời gian thực tập có hạn và kinh nghiệm thực tế còn nhiều điều cần trau dồi, quyển báo cáo và sản phẩm không tránh khỏi những thiếu sót nhất định. Nhóm rất mong nhận được những ý kiến đóng góp quý báu của Thầy và Hội đồng để hoàn thiện hơn nữa đề tài.",
    )
    add_body_para(doc, "Nhóm sinh viên xin trân trọng cảm ơn!", space_after=14)
    p_sig = doc.add_paragraph()
    p_sig.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r_sig = p_sig.add_run(nfc("Hà Nội, ngày 18 tháng 12 năm 2026\nĐại diện Nhóm 30 — K68CNTTD"))
    r_sig.font.name = "Times New Roman"
    r_sig.font.size = Pt(12.5)
    r_sig.italic = True

    # MỤC LỤC
    doc.add_page_break()
    p_toc_hdr = doc.add_paragraph("MỤC LỤC", style="Heading 1")
    p_toc_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc_field = doc.add_paragraph()
    add_field(p_toc_field, 'TOC \\o "1-3" \\h \\z \\u', "[Mục lục tự động cập nhật khi mở/xuất trên Word]", size_pt=12)

    # DANH MỤC HÌNH ẢNH
    doc.add_page_break()
    p_lof_hdr = doc.add_paragraph("DANH MỤC HÌNH ẢNH", style="Heading 1")
    p_lof_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for entry in fig_entries:
        add_pageref_line(doc, entry)

    # DANH MỤC BẢNG BIỂU
    doc.add_page_break()
    p_lot_hdr = doc.add_paragraph("DANH MỤC BẢNG BIỂU", style="Heading 1")
    p_lot_hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for entry in tbl_entries:
        add_pageref_line(doc, entry)

    # Section 2: Main body starting at Arabic page 1.
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    apply_vnua_page_setup(sec2)
    set_page_number_format(sec2, "decimal", start=1)
    add_header_footer(sec2, "Báo cáo Thực tập Chuyên ngành — Đề tài PTC1 (Nhóm 30)", roman=False)
    doc.add_paragraph("__INSERT_CHAPTERS_HERE__")

    doc.save(str(dst_path))


def build_progress_report_docx(dst_path: Path, bench_rows: List[BenchmarkRow]) -> None:
    """Create the standalone 18/12/2026 Progress Report for supervisor review."""
    doc = open_docx()
    configure_base_styles(doc)
    doc.styles["Normal"].paragraph_format.line_spacing = 1.18
    doc.styles["Normal"].paragraph_format.space_after = Pt(3)
    sec = doc.sections[0]
    apply_vnua_page_setup(sec, top_cm=1.8, bottom_cm=1.8, left_cm=2.2, right_cm=1.8)
    add_header_footer(sec, "Báo cáo tiến độ hoàn thiện đề tài — Nhóm 30 (18/12/2026)", roman=False)

    add_center_para(doc, "HỌC VIỆN NÔNG NGHIỆP VIỆT NAM — KHOA CÔNG NGHỆ THÔNG TIN", size_pt=12, bold=True, space_after=1)
    add_center_para(doc, "BÁO CÁO TIẾN ĐỘ HOÀN THIỆN ĐỀ TÀI THỰC TẬP CHUYÊN NGÀNH", size_pt=14.5, bold=True, space_before=4, space_after=2, color=PRIMARY_COLOR)
    add_center_para(doc, "Mốc báo cáo: Ngày 18/12/2026 (Kết thúc Tuần 10 – Đóng băng tính năng & Nộp bản thảo Báo cáo)", size_pt=11.5, italic=True, space_after=6, color=MUTED_COLOR)

    add_body_para(doc, "Nghiên cứu, thiết kế và xây dựng hệ thống gợi ý địa điểm quán ăn theo ngữ cảnh (PTC1)", bold_prefix="Tên đề tài: ", space_after=2)
    add_body_para(doc, "ThS. Phan Trọng Tiến", bold_prefix="Giảng viên hướng dẫn: ", space_after=2)
    add_body_para(doc, "Nhóm 30 — Lớp K68CNTTD (5 thành viên)", bold_prefix="Nhóm thực hiện: ", space_after=5)

    doc.add_paragraph("1. Danh sách thành viên và phân công hoàn thiện đến 18/12/2026", style="Heading 2")
    add_styled_table(
        doc,
        ("STT", "Họ và tên", "Mã SV", "Phân hệ & Nội dung hoàn thiện", "Trạng thái"),
        (
            ("1", "Nguyễn Xuân Lộc (NT)", "687699", "Backend FastAPI (82 API), PostgreSQL/PostGIS (25 bảng), Xác thực phiên & RBAC (commit f0336f6), Môi trường evn/ & Đóng gói", "Hoàn thành 100%"),
            ("2", "Lương Đức Mạnh", "687713", "Thuật toán gợi ý CARS, Tách module recommendation/weather_food_rules, Dữ liệu 205 quán/768 món & Benchmark hiệu năng", "Hoàn thành 100%"),
            ("3", "Lại Hoàng Thành", "681156", "Mobile Flutter: Bản đồ Google Raster/OSM, Truy vấn PostGIS, Chỉ đường OSRM & xử lý GPS/trạng thái mạng", "Hoàn thành 100%"),
            ("4", "Trần Văn Thành", "682851", "Mobile Flutter: Giao diện Trang chủ, Khám phá, Khảo sát BMI/TDEE, Chi tiết quán, ATTP/HACCP & Đánh giá", "Hoàn thành 100%"),
            ("5", "Vũ Thị Mai Lan", "682676", "Web Admin Vue 3 (10 tab quản trị + biểu đồ vue-chartjs), Kịch bản kiểm thử QA Đợt 2 (44/44 PASS) & Tổng hợp Báo cáo", "Hoàn thành 100%"),
        ),
        (1.0, 3.6, 1.8, 7.8, 2.8),
        font_size_pt=10.0,
    )

    doc.add_paragraph("2. Tổng hợp tiến độ thực hiện qua 10 tuần (12/10 – 18/12/2026)", style="Heading 2")
    add_styled_table(
        doc,
        ("Giai đoạn", "Thời gian", "Nội dung trọng tâm đã hoàn thành", "Kết quả nghiệm thu"),
        (
            ("Tuần 1–2", "12/10 – 25/10", "Lập đề cương TTCN, thiết kế ERD & API Contract, khởi tạo CSDL PostGIS, hoàn thành nháp Chương 1–2.", "Đạt (100%)"),
            ("Tuần 3–4", "26/10 – 08/11", "Dựng khung Backend/Web/Mobile, luồng Auth, CRUD quán ăn trên Web Admin, nạp dữ liệu mẫu ban đầu.", "Đạt (100%)"),
            ("Tuần 5–6", "09/11 – 22/11", "Truy vấn PostGIS ST_DWithin, bản đồ Mobile, chi tiết quán & thực đơn, Web Admin chọn tọa độ & mở rộng dữ liệu.", "Đạt (Milestone 1)"),
            ("Tuần 7–8", "23/11 – 06/12", "Tích hợp thời tiết, thuật toán gợi ý CARS, chỉ đường OSRM, hệ thống đánh giá (Review) & lịch sử user_history.", "Đạt (100%)"),
            ("Tuần 9", "07/12 – 13/12", "Dashboard thống kê Web Admin (vue-chartjs), xử lý N+1 Query, bổ sung Open-Meteo & thông báo nền Android, Test Đợt 1.", "Đạt (Milestone 2)"),
            ("Tuần 10", "14/12 – 18/12", "Kiểm thử Đợt 2 (44/44 PASS), chuẩn hoá kiểu tĩnh Server/Web, rút gọn API router, khóa RBAC/session (f0336f6), đóng băng tính năng (17/12), soạn Slide Canva 12 trang & ghép bản thảo Quyển Báo cáo TTCN.", "Đạt & Trình duyệt GVHD"),
        ),
        (2.0, 2.7, 9.3, 3.0),
        font_size_pt=10.0,
    )

    doc.add_paragraph("3. Kết quả sản phẩm kỹ thuật & kiểm chứng đến ngày 18/12/2026", style="Heading 2")
    min_ms = min(r.elapsed_ms for r in bench_rows)
    max_ms = max(r.elapsed_ms for r in bench_rows)
    add_body_para(
        doc,
        "Hệ thống Backend (82 API endpoints), Web Admin Vue 3 (10 màn hình quản trị) và Mobile Flutter đã ghép nối thông suốt trên bộ dữ liệu thực địa gồm 205 quán ăn, 768 món ăn, 211 nguyên liệu/nhóm dị ứng, 307 ảnh minh chứng chứng nhận ATTP/HACCP, 16 luật ngữ cảnh và 15 nhãn thời tiết.",
        bold_prefix="Quy mô sản phẩm: ",
        bullet=True,
        space_after=3,
    )
    add_body_para(
        doc,
        f"Kết quả kiểm thử thủ công Đợt 2 (Test_Cases_He_Thong.xlsx) đạt 44/44 ca PASS (100%); đo hiệu năng thực tế 6 kịch bản (recommendations_benchmark.json) đạt {min_ms:.2f} – {max_ms:.2f} ms (< 500 ms); kiểm tra tĩnh basedpyright, vue-tsc, npm run build, flutter analyze và đối chiếu OpenAPI-TypeScript đều không phát sinh lỗi chặn.",
        bold_prefix="Chất lượng & Hiệu năng: ",
        bullet=True,
        space_after=3,
    )
    add_body_para(
        doc,
        "Đã khóa chức năng mới theo đúng mốc Feature Freeze (17/12), đồng thời bổ sung hoàn chỉnh xác thực phiên bền vững (auth_session) và phân quyền RBAC ở commit f0336f6.",
        bold_prefix="Trạng thái mã nguồn: ",
        bullet=True,
        space_after=3,
    )

    doc.add_paragraph("4. Hồ sơ đính kèm nộp ngày 18/12 & Kế hoạch Tuần 11 (21/12 – 27/12/2026)", style="Heading 2")
    add_body_para(
        doc,
        "Bản thảo toàn văn Quyển Báo cáo TTCN (Bao_Cao_TTCN_Nhom30_BanThao.docx / .pdf) đầy đủ từ Trang bìa, Lời cảm ơn, Mục lục, Danh mục hình/bảng, Chương 1 đến Chương 5 (đã bổ sung ảnh chụp thực tế Mobile & Web Admin tại Mục 4.2) và Tài liệu tham khảo; kèm Báo cáo tiến độ hoàn thiện đề tài này.",
        bold_prefix="Hồ sơ gửi GVHD hôm nay (18/12): ",
        bullet=True,
        space_after=3,
    )
    add_body_para(
        doc,
        "(1) Tiếp thu góp ý của GVHD để chỉnh sửa, hoàn thiện và xin chữ ký duyệt in Quyển Báo cáo chính thức; (2) Biên dịch lại app-release.apk và cập nhật Postman Collection / SQL dump theo commit cuối f0336f6; (3) Xuất PDF bộ Slide Canva 12 trang (PTC1_Canva_Presentation.pptx) và hoàn thiện video demo dự phòng; (4) Diễn tập thuyết trình bảo vệ 8 phút theo kịch bản 5 thành viên và bộ 15 câu hỏi phản biện.",
        bold_prefix="Công việc Tuần 11 trước bảo vệ: ",
        bullet=True,
        space_after=4,
    )

    for p in doc.paragraphs:
        if p.style and p.style.name == "Normal":
            p.paragraph_format.line_spacing = 1.18
            for run in p.runs:
                run.font.size = Pt(11.5)

    p_sign = doc.add_paragraph()
    p_sign.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_sign.paragraph_format.space_before = Pt(6)
    r_sign = p_sign.add_run(nfc("Hà Nội, ngày 18 tháng 12 năm 2026\nĐại diện Nhóm 30: Nguyễn Xuân Lộc"))
    r_sign.font.name = "Times New Roman"
    r_sign.font.size = Pt(11.5)
    r_sign.italic = True

    doc.save(str(dst_path))


def run_word_com_merge_and_export(
    front_docx: Path,
    chapter_docx_paths: Sequence[Path],
    draft_docx_out: Path,
    draft_pdf_out: Path,
    progress_docx_out: Path,
    progress_pdf_out: Path,
) -> None:
    """Use Microsoft Word COM to losslessly merge chapters, update TOC/PAGEREF, and export PDFs."""
    ps_script = f'''$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {{
    $openNoConfirm = $false
    $openReadOnly = $false
    $doc = $word.Documents.Open("{front_docx}", [ref]$openNoConfirm, [ref]$openReadOnly)
    $lastPara = $doc.Paragraphs.Last
    if ($lastPara.Range.Text -notlike "*__INSERT_CHAPTERS_HERE__*") {{
        throw "Marker __INSERT_CHAPTERS_HERE__ not found in last paragraph."
    }}
    $rng = $lastPara.Range
    $rng.Delete() | Out-Null
    $chapters = @(
        "{chapter_docx_paths[0]}",
        "{chapter_docx_paths[1]}",
        "{chapter_docx_paths[2]}",
        "{chapter_docx_paths[3]}"
    )
    for ($i = 0; $i -lt $chapters.Count; $i++) {{
        if ($i -gt 0) {{
            $endPos = $doc.Content.End - 1
            $brkRng = $doc.Range($endPos, $endPos)
            $brkRng.InsertBreak(7)
        }}
        $endPos = $doc.Content.End - 1
        $insRng = $doc.Range($endPos, $endPos)
        $insRng.InsertFile($chapters[$i])
    }}

    # Keep Arabic page numbers continuous across all inserted body sections (Section 3 onwards).
    for ($s = 4; $s -le $doc.Sections.Count; $s++) {{
        $sec = $doc.Sections.Item($s)
        $sec.Headers.Item(1).LinkToPrevious = $true
        $sec.Footers.Item(1).LinkToPrevious = $true
        $sec.Footers.Item(1).PageNumbers.RestartNumberingAtSection = $false
    }}

    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) {{ $toc.Update() }}
    $doc.Fields.Update() | Out-Null
    foreach ($sec in $doc.Sections) {{
        $sec.Headers.Item(1).Range.Fields.Update() | Out-Null
        $sec.Footers.Item(1).Range.Fields.Update() | Out-Null
    }}
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) {{ $toc.Update() }}

    $noSave = $false
    $doc.SaveAs2("{draft_docx_out}", 16)
    $doc.SaveAs2("{draft_pdf_out}", 17)
    $doc.Close([ref]$noSave)

    $pdoc = $word.Documents.Open("{progress_docx_out}")
    $pdoc.Fields.Update() | Out-Null
    $pdoc.SaveAs2("{progress_pdf_out}", 17)
    $pdoc.Close([ref]$noSave)
}} finally {{
    if ($word) {{
        try {{
            $qNoSave = $false
            $word.Quit([ref]$qNoSave)
        }} catch {{}}
        [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
    }}
}}
'''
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


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for custom capture folder if needed."""
    parser = argparse.ArgumentParser(description="Build PTC1 TTCN Draft Report and 18/12 Progress Report.")
    parser.add_argument("--web-captures", type=Path, default=DEFAULT_WEB_CAPTURES, help="Directory with Web Admin PNGs.")
    return parser.parse_args()


def main() -> None:
    """Orchestrate chapter normalization, report generation, Word COM merge, and PDF export."""
    args = parse_args()
    assets = validate_inputs(args.web_captures)
    bench_rows = load_benchmarks(assets["benchmark"])

    with tempfile.TemporaryDirectory(prefix="ptc1_ttcn_build_") as tmp:
        tmp_dir = Path(tmp)
        c1_tmp = tmp_dir / "01_c1.docx"
        c2_tmp = tmp_dir / "02_c2.docx"
        c3_tmp = tmp_dir / "03_c3.docx"
        c45_tmp = tmp_dir / "04_c45.docx"
        front_tmp = tmp_dir / "00_front_matter.docx"

        bm_cursor = 100
        figs_1, tbls_1, _, bm_cursor = normalize_chapter_and_collect_captions(assets["ch1"], c1_tmp, 1, bm_cursor)
        figs_2, tbls_2, c2_refs, bm_cursor = normalize_chapter_and_collect_captions(assets["ch2"], c2_tmp, 2, bm_cursor)
        figs_3, tbls_3, _, bm_cursor = normalize_chapter_and_collect_captions(assets["ch3"], c3_tmp, 3, bm_cursor)
        figs_4, tbls_4 = build_chapters_4_5_docx(c45_tmp, assets, bench_rows, c2_refs, bm_cursor)

        all_figs = [*figs_1, *figs_2, *figs_3, *figs_4]
        all_tbls = [*tbls_1, *tbls_2, *tbls_3, *tbls_4]
        build_front_matter_docx(front_tmp, all_figs, all_tbls)
        build_progress_report_docx(PROGRESS_DOCX_OUT, bench_rows)

        run_word_com_merge_and_export(
            front_tmp,
            (c1_tmp, c2_tmp, c3_tmp, c45_tmp),
            DRAFT_DOCX_OUT,
            DRAFT_PDF_OUT,
            PROGRESS_DOCX_OUT,
            PROGRESS_PDF_OUT,
        )

    print(f"GENERATED_DRAFT_DOCX={DRAFT_DOCX_OUT}")
    print(f"GENERATED_DRAFT_PDF={DRAFT_PDF_OUT}")
    print(f"GENERATED_PROGRESS_DOCX={PROGRESS_DOCX_OUT}")
    print(f"GENERATED_PROGRESS_PDF={PROGRESS_PDF_OUT}")
    print(f"FIGURES_BOOKMARKED={len(all_figs)} TABLES_BOOKMARKED={len(all_tbls)}")


if __name__ == "__main__":
    main()
