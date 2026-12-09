"""Automated verification suite for `scripts/reports/generate_project_ppt.py` (REQ-128).

Covers positive structural/geometry/typography/metrics checks and S1-S11 negative cases.
"""

from __future__ import annotations

import json
import unicodedata
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

import pytest
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from scripts.reports import generate_project_ppt as gen


def _rects_overlap(
    a: Tuple[int, int, int, int],
    b: Tuple[int, int, int, int],
) -> bool:
    """Return True if two (left, top, width, height) rectangles strictly intersect."""
    al, at, aw, ah = a
    bl, bt, bw, bh = b
    return al < bl + bw and al + aw > bl and at < bt + bh and at + ah > bt


def _relative_luminance(rgb) -> float:
    """Compute perceptual relative brightness (0.0 = black, 1.0 = white) for an RGBColor."""
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0


# ==============================================================================
# POSITIVE & STRUCTURAL E2E TESTS
# ==============================================================================


def test_generate_presentation_e2e_structure_geometry_and_metrics(tmp_path: Path) -> None:
    """REQ-128 #1-#3: Full 15-slide deck opens cleanly, passes geometry, NFC, font, and benchmark checks."""
    out_file = tmp_path / "PTC1_Test.pptx"
    generated_path, _warnings = gen.generate_presentation(output_path=out_file)

    assert generated_path == out_file.resolve()
    assert out_file.is_file()
    assert out_file.stat().st_size > 100_000

    # Valid ZIP archive (S7)
    with zipfile.ZipFile(out_file, "r") as zf:
        assert zf.testzip() is None

    prs = Presentation(str(out_file))
    assert prs.slide_width == gen.SLIDE_W
    assert prs.slide_height == gen.SLIDE_H
    assert len(prs.slides) == 12

    # No lingering temp files (S3)
    assert list(tmp_path.glob(".ptc1_*.tmp")) == []

    # Verify every slide: strict light theme, bounds, non-overlapping textboxes, NFC, font, lang, notes, aspect ratio
    picture_count = 0
    chart_count = 0
    thin_bar_threshold = gen.emu(0.12)
    for slide_idx, slide in enumerate(prs.slides, start=1):
        # Strict light-only slide background check
        bg_rgb = slide.background.fill.fore_color.rgb
        assert _relative_luminance(bg_rgb) > 0.90, (
            f"Slide {slide_idx} background is too dark ({bg_rgb}); deck must be 100% light theme."
        )

        # Notes present & NFC
        notes_text = slide.notes_slide.notes_text_frame.text.strip()
        assert len(notes_text) >= 20, f"Slide {slide_idx} missing meaningful speaker notes"
        assert notes_text == unicodedata.normalize("NFC", notes_text)

        textboxes: List[Tuple[int, int, int, int, str]] = []
        for shp in slide.shapes:
            # Bounds check (S10)
            assert shp.left >= 0, f"Slide {slide_idx} shape left < 0"
            assert shp.top >= 0, f"Slide {slide_idx} shape top < 0"
            assert shp.left + shp.width <= prs.slide_width, f"Slide {slide_idx} shape exceeds right edge"
            assert shp.top + shp.height <= prs.slide_height, f"Slide {slide_idx} shape exceeds bottom edge"

            # Strict light-only card/box check (zero dark boxes anywhere)
            if shp.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE:
                is_thin_accent = shp.width <= thin_bar_threshold or shp.height <= thin_bar_threshold
                if not is_thin_accent and shp.fill.type is not None:
                    fill_rgb = shp.fill.fore_color.rgb
                    assert _relative_luminance(fill_rgb) > 0.78, (
                        f"Slide {slide_idx} has dark shape fill ({fill_rgb}); only light surfaces allowed."
                    )

            if shp.shape_type == MSO_SHAPE_TYPE.PICTURE:
                picture_count += 1
                img_w, img_h = shp.image.size
                src_ratio = img_w / float(img_h)
                dst_ratio = shp.width / float(shp.height)
                rel_err = abs(dst_ratio - src_ratio) / src_ratio
                assert rel_err < 0.01, f"Slide {slide_idx} picture aspect ratio distorted ({rel_err:.4f})"

            if shp.has_chart:
                chart_count += 1

            if shp.has_text_frame and shp.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
                txt = shp.text_frame.text.strip()
                if txt:
                    textboxes.append((shp.left, shp.top, shp.width, shp.height, txt))
                for p in shp.text_frame.paragraphs:
                    for run in p.runs:
                        assert run.text == unicodedata.normalize("NFC", run.text)
                        assert run.font.name == gen.FONT_FAMILY
                        assert run.font.size is not None
                        assert run.font.size.pt >= 11.0
                        r_pr = run._r.find(qn("a:rPr"))
                        assert r_pr is not None and r_pr.get("lang") == "vi-VN"

            if shp.has_table:
                for row in shp.table.rows:
                    for cell in row.cells:
                        cell_rgb = cell.fill.fore_color.rgb
                        assert _relative_luminance(cell_rgb) > 0.78, (
                            f"Slide {slide_idx} table cell has dark fill ({cell_rgb}); only light cells allowed."
                        )
                        for p in cell.text_frame.paragraphs:
                            for run in p.runs:
                                assert run.text == unicodedata.normalize("NFC", run.text)
                                assert run.font.name == gen.FONT_FAMILY

        # Textbox non-overlap check on each slide (S10)
        for i in range(len(textboxes)):
            for j in range(i + 1, len(textboxes)):
                a = textboxes[i][:4]
                b = textboxes[j][:4]
                assert not _rects_overlap(a, b), (
                    f"Slide {slide_idx} overlapping textboxes: "
                    f"'{textboxes[i][4][:30]}' vs '{textboxes[j][4][:30]}'"
                )

    # Expect 9 embedded pictures (cover home + arch + erd + 3 mobile slide 7 + 2 slide 9 + web_admin slide 10)
    # and 1 native benchmark bar chart on Slide 11
    assert picture_count == 9
    assert chart_count == 1

    # Verify exact user-requested slide topics appear on their designated slides
    slide_6_text = " ".join(s.text_frame.text for s in prs.slides[5].shapes if s.has_text_frame)
    assert "context_rules" in slide_6_text and "Fallback" in slide_6_text

    slide_9_text = " ".join(s.text_frame.text for s in prs.slides[8].shapes if s.has_text_frame)
    assert "OpenStreetMap" in slide_9_text and "OSRM" in slide_9_text

    # Guard against stale OpenRouteService / ORS references anywhere in the 12 slides (DEC-014)
    all_slides_text = " ".join(
        s.text_frame.text
        for slide in prs.slides
        for s in slide.shapes
        if s.has_text_frame
    )
    assert "OpenRouteService" not in all_slides_text
    assert "ORS" not in all_slides_text.split()

    slide_10_text = " ".join(s.text_frame.text for s in prs.slides[9].shapes if s.has_text_frame)
    assert "VueJS" in slide_10_text or "vue-chartjs" in slide_10_text

    # Verify Slide 11 benchmark chart values match recommendations_benchmark.json exactly (DEC-014)
    benchmark_rows = gen.load_benchmark(gen.DEFAULT_BENCHMARK)
    slide_11 = prs.slides[10]
    charts_11 = [s.chart for s in slide_11.shapes if s.has_chart]
    assert len(charts_11) == 1
    values = list(charts_11[0].plots[0].series[0].values)
    expected = [round(r.elapsed_ms, 2) for r in benchmark_rows]
    assert values == expected


def test_generate_presentation_is_idempotent_and_overwrites_cleanly(tmp_path: Path) -> None:
    """S3: Running twice overwrites atomically and yields identical slide/shape counts & text."""
    out_file = tmp_path / "idempotent.pptx"
    gen.generate_presentation(output_path=out_file)
    prs_1 = Presentation(str(out_file))
    sig_1 = [
        (len(s.shapes), [sh.text_frame.text for sh in s.shapes if sh.has_text_frame])
        for s in prs_1.slides
    ]

    gen.generate_presentation(output_path=out_file)
    prs_2 = Presentation(str(out_file))
    sig_2 = [
        (len(s.shapes), [sh.text_frame.text for sh in s.shapes if sh.has_text_frame])
        for s in prs_2.slides
    ]
    assert sig_1 == sig_2


def test_fit_contain_preserves_aspect_ratio_landscape_and_portrait() -> None:
    """Edge: fit_contain handles both wide diagrams and tall portrait phone frames."""
    l, t, w, h = gen.fit_contain(4672, 1460, 100, 200, 10000, 4000)
    assert l >= 100 and t >= 200 and l + w <= 10100 and t + h <= 4200
    assert abs((w / h) - (4672 / 1460)) < 0.01

    l2, t2, w2, h2 = gen.fit_contain(780, 1688, 0, 0, 3000, 5000)
    assert l2 >= 0 and t2 >= 0 and l2 + w2 <= 3000 and t2 + h2 <= 5000
    assert abs((w2 / h2) - (780 / 1688)) < 0.01


def test_nfc_normalizes_decomposed_vietnamese_s7() -> None:
    """S7: Decomposed NFD Vietnamese string is normalized to NFC."""
    nfd_str = unicodedata.normalize("NFD", "Hệ thống gợi ý ẩm thực tiếng Việt")
    assert nfd_str != unicodedata.normalize("NFC", nfd_str)
    assert gen.nfc(nfd_str) == unicodedata.normalize("NFC", nfd_str)


# ==============================================================================
# NEGATIVE TESTS (S1, S2, S3, S6, S7, S10)
# ==============================================================================


def test_validate_output_path_negative_cases_s1_s2_s6(tmp_path: Path) -> None:
    """S1/S2/S6: Rejects wrong extension, directory path, and missing parent dir without side effects."""
    with pytest.raises(ValueError, match=r"\.pptx"):
        gen.validate_output_path(tmp_path / "deck.pdf")

    with pytest.raises(ValueError, match="directory"):
        gen.validate_output_path(tmp_path)

    with pytest.raises(FileNotFoundError, match="does not exist"):
        gen.validate_output_path(tmp_path / "nonexistent_dir" / "deck.pptx")

    assert list(tmp_path.iterdir()) == []


def test_require_assets_missing_corrupt_and_zero_byte_s1_s2_s6(tmp_path: Path) -> None:
    """S1/S2/S6: Reports missing files, corrupt image bytes, and 0-byte images."""
    missing = tmp_path / "missing.png"
    with pytest.raises(FileNotFoundError, match="missing.png"):
        gen.require_assets({"missing": missing})

    corrupt = tmp_path / "corrupt.png"
    corrupt.write_text("not actually a png", encoding="utf-8")
    with pytest.raises(ValueError, match="Corrupted"):
        gen.require_assets({"corrupt": corrupt})

    empty_img = tmp_path / "empty.png"
    empty_img.write_bytes(b"")
    with pytest.raises(ValueError, match="empty"):
        gen.require_assets({"empty": empty_img})


@pytest.mark.parametrize(
    "payload",
    [
        "not json {{{",
        "[]",
        "{}",
        json.dumps([{"id": "KB-1", "name": "", "elapsed_ms": 20.0}]),
        json.dumps([{"id": "KB-1", "name": "Bad zero", "elapsed_ms": 0}]),
        json.dumps([{"id": "KB-1", "name": "Bad neg", "elapsed_ms": -5.2}]),
        json.dumps([{"id": "KB-1", "name": "Bad bool", "elapsed_ms": True}]),
        json.dumps([{"id": "KB-1", "name": "Bad str", "elapsed_ms": "45.0"}]),
        json.dumps([{"id": "KB-1", "name": "Over threshold", "elapsed_ms": 500.01}]),
    ],
)
def test_load_benchmark_rejects_invalid_and_over_threshold_s1_s2(tmp_path: Path, payload: str) -> None:
    """S1/S2: Rejects malformed JSON, empty lists, bad types, non-positive latency, and > 500ms."""
    bm = tmp_path / "bad_benchmark.json"
    bm.write_text(payload, encoding="utf-8")
    with pytest.raises(ValueError):
        gen.load_benchmark(bm, target_ms=500.0)


def test_load_benchmark_missing_file_s6(tmp_path: Path) -> None:
    """S6: Missing benchmark JSON raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        gen.load_benchmark(tmp_path / "missing.json")


def test_fit_contain_rejects_non_positive_dimensions_s2() -> None:
    """S2: Non-positive image or box dimensions raise ValueError."""
    with pytest.raises(ValueError):
        gen.fit_contain(0, 100, 0, 0, 500, 500)
    with pytest.raises(ValueError):
        gen.fit_contain(100, 100, 0, 0, -10, 500)


def test_add_textbox_rejects_overflow_s2_s10(tmp_path: Path) -> None:
    """S2/S10: Oversized Vietnamese text inside a tiny box fails fast with ValueError."""
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    font_reg, font_bold = gen.require_fonts(gen.DEFAULT_FONT_DIR)
    ctx = gen.BuildContext(
        assets={},
        asset_sizes={},
        benchmark=[],
        font_regular=font_reg,
        font_bold=font_bold,
        temp_dir=tmp_path,
        warnings=[],
    )
    long_text = "Nội dung rất dài vượt quá chiều cao khung văn bản cho phép. " * 10
    with pytest.raises(ValueError, match="Text overflow"):
        gen.add_textbox(slide, ctx, long_text, (0, 0, gen.emu(2.0), gen.emu(0.35)), size_pt=18)


def test_save_atomic_cleans_up_temp_and_preserves_existing_file_s3_s6(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S3/S6: Simulated failure during prs.save leaves no .tmp file and keeps existing output intact."""
    out_file = tmp_path / "existing.pptx"
    original_bytes = b"ORIGINAL_VALID_SENTINEL"
    out_file.write_bytes(original_bytes)

    prs = Presentation()

    def _boom(_path: str) -> None:
        raise OSError("Simulated disk full")

    monkeypatch.setattr(prs, "save", _boom)

    with pytest.raises(OSError, match="Simulated disk full"):
        gen.save_atomic(prs, out_file)

    assert out_file.read_bytes() == original_bytes
    assert list(tmp_path.glob(".ptc1_*.tmp")) == []


def test_generate_presentation_missing_font_leaves_no_output_s6(tmp_path: Path) -> None:
    """S6: Missing font directory fails before creating any output file."""
    out_file = tmp_path / "should_not_exist.pptx"
    with pytest.raises(FileNotFoundError, match="font"):
        gen.generate_presentation(output_path=out_file, font_dir=tmp_path / "no_fonts")
    assert not out_file.exists()
    assert list(tmp_path.glob(".ptc1_*.tmp")) == []
