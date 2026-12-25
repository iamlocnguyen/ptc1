"""Build 1080p 3D motion-graphics & real-app product demo videos for PTC1."""

from __future__ import annotations

import base64
import html
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import unicodedata
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
from playwright.sync_api import sync_playwright

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import DEMO_CAPTURES_DIR, MEDIA_DIR, REPO_ROOT
from scripts.media.capture_demo_clips import validate_capture_manifest

REQUIRED_KEYFRAMES: tuple[str, ...] = (
    "keyframe_01_hook.jpg",
    "keyframe_02_cars.jpg",
    "keyframe_03_season.jpg",
    "keyframe_05_profile.jpg",
    "keyframe_04_postgis.jpg",
    "keyframe_06_outro.jpg",
)

FORBIDDEN_TECH_TERMS: tuple[str, ...] = (
    "cars",
    "postgis",
    "st_distance",
    "glsl",
    "opinion",
    "15 nhãn",
    "16 luật",
)


@dataclass(frozen=True)
class SceneSpec:
    """Metadata and visual copy for one legacy keyframe showcase scene."""

    index: int
    duration_s: float
    keyframe_name: str
    eyebrow: str
    title: str
    subtitle: str
    badge: str
    chips: tuple[str, ...]
    mode: str


@dataclass(frozen=True)
class CameraPose:
    """3D studio camera pose for the phone rig at a normalized scene progress."""

    t_norm: float
    x: float
    y: float
    z: float
    rot_x: float
    rot_y: float
    rot_z: float
    scale: float


VALID_FOCUS_SHAPES: tuple[str, ...] = ("rect", "pill", "circle")
VALID_LOUPE_SIDES: tuple[str, ...] = ("left", "right", "auto")
VALID_PROOF_KINDS: tuple[str, ...] = ("stepper", "context", "metric_pair", "macro", "route")
VALID_PROOF_ACCENTS: tuple[str, ...] = ("neutral", "amber", "green", "strike", "dark")
FOCUS_DIM_ALPHA: float = 0.0
MIN_EFFECTIVE_LOUPE_ZOOM: float = 1.6
SFX_ALLOWED_TAP_KINDS: tuple[str, ...] = ("cta", "select", "submit", "navigate")


@dataclass(frozen=True)
class FeatureProofItem:
    """Single key-value evidence pill/metric displayed in the dynamic HUD proof stage."""

    label: str
    value: str
    accent: str = "neutral"


@dataclass(frozen=True)
class FeatureProofPhase:
    """Timed dynamic feature-proof panel synchronized with scene-local seconds."""

    start_s: float
    end_s: float
    kicker: str
    headline: str
    items: tuple[FeatureProofItem, ...]
    kind: str = "metric_pair"
    chip_index: int = 0
    show_badge: bool = False


@dataclass(frozen=True)
class FocusRegion:
    """Normalized [0..1] viewport highlight & optional 2D magnifier crop region inside 390x844."""

    x: float
    y: float
    w: float
    h: float
    shape: str = "pill"
    zoom: float = 1.6
    loupe_side: str = "left"
    show_loupe: bool = False


@dataclass(frozen=True)
class CalloutCue:
    """Timed floating callout & optional focus spotlight/loupe cue in local scene seconds."""

    start_s: float
    end_s: float
    text: str
    y_pct: float = 28.0
    focus: FocusRegion | None = None


@dataclass(frozen=True)
class DemoSceneSpec:
    """Metadata, copy, and 3D camera choreography for one product-demo scene."""

    index: int
    duration_s: float
    capture_key: str | None
    eyebrow: str
    title: str
    subtitle: str
    badge: str
    chips: tuple[str, ...]
    mode: str
    camera_path: tuple[CameraPose, ...]
    hud_side: str = "left"
    callout_text: str = ""
    callout_y_pct: float = 28.0
    callouts: tuple[CalloutCue, ...] = ()
    proof_phases: tuple[FeatureProofPhase, ...] = ()
    fade_out_s: float = 0.0
    crossfade_s: float = 0.36
    freeze_frame: int | None = None

    @property
    def effective_callouts(self) -> tuple[CalloutCue, ...]:
        """Return multi-phase callouts or wrap legacy single callout_text."""
        if self.callouts:
            return self.callouts
        if self.callout_text:
            start = min(0.65, self.duration_s * 0.2)
            return (CalloutCue(start_s=start, end_s=self.duration_s, text=self.callout_text, y_pct=self.callout_y_pct),)
        return ()


def validate_focus_region(focus: FocusRegion, context_label: str = "") -> None:
    """Validate normalized viewport focus bounds, shape, zoom, loupe side, and show_loupe rules."""
    prefix = f"{context_label} " if context_label else ""
    if not isinstance(focus, FocusRegion):
        raise TypeError(f"{prefix}focus must be a FocusRegion")
    if not isinstance(focus.show_loupe, bool):
        raise ValueError(f"{prefix}focus.show_loupe={focus.show_loupe!r} must be a bool")
    for fname, val in (("x", focus.x), ("y", focus.y), ("w", focus.w), ("h", focus.h), ("zoom", focus.zoom)):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise ValueError(f"{prefix}focus.{fname}={val!r} must be a finite number")
    if not (0.0 <= focus.x <= 1.0) or not (0.0 <= focus.y <= 1.0):
        raise ValueError(f"{prefix}focus origin ({focus.x}, {focus.y}) out of [0, 1]")
    if not (0.0 < focus.w <= 1.0) or not (0.0 < focus.h <= 1.0):
        raise ValueError(f"{prefix}focus size ({focus.w}, {focus.h}) must be in (0, 1]")
    if focus.x + focus.w > 1.0 + 1e-9 or focus.y + focus.h > 1.0 + 1e-9:
        raise ValueError(
            f"{prefix}focus region exceeds viewport [0, 1]: x+w={focus.x + focus.w}, y+h={focus.y + focus.h}"
        )
    if focus.zoom < 1.0 or focus.zoom > 3.5:
        raise ValueError(f"{prefix}focus.zoom={focus.zoom} must be in [1.0, 3.5]")
    if focus.show_loupe and focus.zoom < MIN_EFFECTIVE_LOUPE_ZOOM:
        raise ValueError(
            f"{prefix}focus.show_loupe=True requires zoom >= {MIN_EFFECTIVE_LOUPE_ZOOM} (got {focus.zoom})"
        )
    if focus.shape not in VALID_FOCUS_SHAPES:
        raise ValueError(f"{prefix}focus.shape={focus.shape!r} must be one of {VALID_FOCUS_SHAPES}")
    if focus.loupe_side not in VALID_LOUPE_SIDES:
        raise ValueError(f"{prefix}focus.loupe_side={focus.loupe_side!r} must be one of {VALID_LOUPE_SIDES}")


def validate_proof_phase(
    phase: FeatureProofPhase,
    duration_s: float,
    context_label: str = "",
) -> None:
    """Validate one dynamic FeatureProofPhase bounds, text, items, and styling tokens."""
    prefix = f"{context_label} " if context_label else ""
    if not isinstance(phase, FeatureProofPhase):
        raise TypeError(f"{prefix}proof_phase must be a FeatureProofPhase")
    for fname, val in (("start_s", phase.start_s), ("end_s", phase.end_s)):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise ValueError(f"{prefix}proof_phase.{fname}={val!r} must be a finite number")
    if phase.start_s < 0 or phase.end_s > duration_s or phase.start_s >= phase.end_s:
        raise ValueError(
            f"{prefix}proof_phase invalid range [{phase.start_s}, {phase.end_s}] for duration {duration_s}"
        )
    if not phase.kicker or not phase.kicker.strip():
        raise ValueError(f"{prefix}proof_phase kicker must not be empty")
    if not phase.headline or not phase.headline.strip():
        raise ValueError(f"{prefix}proof_phase headline must not be empty")
    if phase.kind not in VALID_PROOF_KINDS:
        raise ValueError(f"{prefix}proof_phase.kind={phase.kind!r} must be one of {VALID_PROOF_KINDS}")
    if isinstance(phase.chip_index, bool) or not isinstance(phase.chip_index, int) or phase.chip_index < 0:
        raise ValueError(f"{prefix}proof_phase.chip_index={phase.chip_index!r} must be >= 0")
    if not phase.items:
        raise ValueError(f"{prefix}proof_phase items must not be empty")
    for idx, item in enumerate(phase.items):
        if not isinstance(item, FeatureProofItem):
            raise TypeError(f"{prefix}proof_phase item #{idx} must be a FeatureProofItem")
        if not item.label or not item.label.strip():
            raise ValueError(f"{prefix}proof_phase item #{idx} label must not be empty")
        if not item.value or not item.value.strip():
            raise ValueError(f"{prefix}proof_phase item #{idx} value must not be empty")
        if item.accent not in VALID_PROOF_ACCENTS:
            raise ValueError(
                f"{prefix}proof_phase item #{idx} accent={item.accent!r} must be one of {VALID_PROOF_ACCENTS}"
            )


def validate_demo_scene(scene: DemoSceneSpec) -> None:
    """Validate scene duration, fade_out_s, crossfade_s, camera_path, CalloutCues and ProofPhases."""
    if scene.duration_s <= 0:
        raise ValueError(f"Scene {scene.index} duration_s must be positive")
    if isinstance(scene.fade_out_s, bool) or not isinstance(scene.fade_out_s, (int, float)) or not math.isfinite(float(scene.fade_out_s)):
        raise ValueError(f"Scene {scene.index} fade_out_s must be a finite number")
    if scene.fade_out_s < 0 or scene.fade_out_s >= scene.duration_s:
        raise ValueError(f"Scene {scene.index} fade_out_s must be in [0, duration_s)")
    if isinstance(scene.crossfade_s, bool) or not isinstance(scene.crossfade_s, (int, float)) or not math.isfinite(float(scene.crossfade_s)):
        raise ValueError(f"Scene {scene.index} crossfade_s must be a finite number")
    if scene.crossfade_s < 0 or scene.crossfade_s > scene.duration_s * 0.45:
        raise ValueError(f"Scene {scene.index} crossfade_s={scene.crossfade_s} must be in [0, 0.45 * duration_s]")
    if not scene.camera_path:
        raise ValueError(f"Scene {scene.index} camera_path must not be empty")

    cues = sorted(scene.effective_callouts, key=lambda c: c.start_s)
    for i, cue in enumerate(cues):
        if not cue.text or not cue.text.strip():
            raise ValueError(f"Scene {scene.index} callout cue #{i} text must not be empty")
        if cue.start_s < 0 or cue.end_s > scene.duration_s or cue.start_s >= cue.end_s:
            raise ValueError(
                f"Scene {scene.index} callout cue #{i} has invalid time range "
                f"[{cue.start_s}, {cue.end_s}] for duration {scene.duration_s}"
            )
        if not (0.0 <= cue.y_pct <= 100.0):
            raise ValueError(f"Scene {scene.index} callout cue #{i} y_pct={cue.y_pct} out of [0, 100]")
        if cue.focus is not None:
            validate_focus_region(cue.focus, context_label=f"Scene {scene.index} callout cue #{i}")
        if i > 0 and cue.start_s < cues[i - 1].end_s:
            raise ValueError(
                f"Scene {scene.index} overlapping callout cues: "
                f"[{cues[i - 1].start_s}, {cues[i - 1].end_s}] and [{cue.start_s}, {cue.end_s}]"
            )

    phases = sorted(scene.proof_phases, key=lambda p: p.start_s)
    for i, phase in enumerate(phases):
        validate_proof_phase(phase, scene.duration_s, context_label=f"Scene {scene.index} proof #{i}")
        if i > 0 and phase.start_s < phases[i - 1].end_s:
            raise ValueError(
                f"Scene {scene.index} overlapping proof phases: "
                f"[{phases[i - 1].start_s}, {phases[i - 1].end_s}] and [{phase.start_s}, {phase.end_s}]"
            )


def _validate_rect4(rect: tuple[float, float, float, float], name: str) -> tuple[float, float, float, float]:
    """Validate an axis-aligned (left, top, right, bottom) rectangle tuple."""
    if not isinstance(rect, tuple) or len(rect) != 4:
        raise TypeError(f"{name} must be a 4-tuple (left, top, right, bottom)")
    vals: list[float] = []
    for idx, v in enumerate(rect):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
            raise ValueError(f"{name}[{idx}]={v!r} must be a finite number")
        vals.append(float(v))
    l_val, t_val, r_val, b_val = vals
    if l_val > r_val or t_val > b_val:
        raise ValueError(f"{name}={rect!r} has inverted bounds")
    return l_val, t_val, r_val, b_val


def rects_intersect(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    gap: float = 0.0,
) -> bool:
    """Return True if two (left, top, right, bottom) rectangles overlap within `gap` pixels.

    Purpose:
        Enforce strict non-overlapping studio layout invariants between `#magnifier-loupe`,
        `.hud-card`, and `.phone-rig`.
    Args:
        a: First AABB `(left, top, right, bottom)`.
        b: Second AABB `(left, top, right, bottom)`.
        gap: Minimum required separation margin (>= 0).
    Returns:
        True when the expanded boxes intersect, False when separated by at least `gap`.
    Raises:
        TypeError / ValueError: On non-tuple, non-finite, boolean, inverted bounds, or negative gap.
    """
    if isinstance(gap, bool) or not isinstance(gap, (int, float)) or not math.isfinite(float(gap)) or gap < 0:
        raise ValueError(f"gap={gap!r} must be a finite non-negative number")
    al, at, ar, ab = _validate_rect4(a, "rect_a")
    bl, bt, br, bb = _validate_rect4(b, "rect_b")
    g = float(gap)
    return (al - g) < br and (ar + g) > bl and (at - g) < bb and (ab + g) > bt


def compute_loupe_layout(
    focus_w_px: float,
    focus_h_px: float,
    zoom: float,
    anchor_y: float,
    rig_rect: tuple[float, float, float, float],
    hud_rect: tuple[float, float, float, float] | None = None,
    side: str = "left",
) -> dict[str, float | bool]:
    """Compute provably non-overlapping Magnifier Loupe bounds in 1920x1080 studio coordinates.

    Purpose:
        Guarantee `lo <= hi` before clamping so `#magnifier-loupe` never overlaps `.hud-card`
        or `.phone-rig` regardless of caption length or `FocusRegion` aspect ratio.
    Args:
        focus_w_px: Width of focus cutout in 390x844 viewport pixels (> 0).
        focus_h_px: Height of focus cutout in 390x844 viewport pixels (> 0).
        zoom: Requested magnification factor in [1.0, 3.5].
        anchor_y: Stage Y coordinate of the focus anchor on the 3D phone screen.
        rig_rect: Stage bounding box `(left, top, right, bottom)` of `.phone-rig`.
        hud_rect: Optional stage bounding box `(left, top, right, bottom)` of active `.hud-card`.
        side: `"left"` or `"right"`.
    Returns:
        Dict with `left`, `top`, `right`, `bottom`, `card_w`, `card_h`, `box_w`, `box_h`,
        `max_card_w`, `eff_zoom`, and `vertically_clear_of_hud`.
    Raises:
        TypeError / ValueError: On invalid dimensions, bounds, side, or insufficient corridor width.
    """
    for name, val in (("focus_w_px", focus_w_px), ("focus_h_px", focus_h_px), ("zoom", zoom), ("anchor_y", anchor_y)):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise ValueError(f"{name}={val!r} must be a finite number")
    if focus_w_px <= 0 or focus_h_px <= 0:
        raise ValueError("focus_w_px and focus_h_px must be positive")
    if zoom < 1.0 or zoom > 3.5:
        raise ValueError(f"zoom={zoom} must be in [1.0, 3.5]")
    if side not in ("left", "right"):
        raise ValueError(f"side={side!r} must be 'left' or 'right'")

    rl, rt, rr, rb = _validate_rect4(rig_rect, "rig_rect")
    hl, ht, hr, hb = _validate_rect4(hud_rect, "hud_rect") if hud_rect is not None else (0.0, 0.0, 0.0, 0.0)

    chrome_w = 20.0
    chrome_h = 56.0
    edge_top = 104.0
    edge_bot = 1048.0
    gap = 20.0
    min_card_w = 248.0

    raw_w = float(focus_w_px) * float(zoom)
    raw_h = float(focus_h_px) * float(zoom)

    if side == "right":
        corridor_l = rr + 22.0
        corridor_r = 1872.0
        corridor_w = corridor_r - corridor_l
        if corridor_w < 180.0:
            raise ValueError(f"Right corridor too narrow for loupe: {corridor_w:.1f}px")
        max_loupe_w = min(430.0, corridor_w - chrome_w)
        max_loupe_h = 360.0
        fit = min(1.0, max_loupe_w / max(1.0, raw_w), max_loupe_h / max(1.0, raw_h))
        box_w = float(max(60, round(raw_w * fit)))
        box_h = float(max(36, round(raw_h * fit)))
        max_card_w = min(450.0, corridor_w)
        card_w = min(max_card_w, max(box_w + chrome_w, min(min_card_w, max_card_w)))
        card_h = box_h + chrome_h
        card_top = max(edge_top, min(edge_bot - card_h, float(anchor_y) - card_h * 0.5))
        card_left = corridor_l
        vertically_clear = True
    else:
        # Check if Loupe fits cleanly in the wide band below or above the left HUD card
        avail_below = (edge_bot - (hb + 18.0)) if hud_rect is not None else 0.0
        avail_above = ((ht - 18.0) - edge_top) if hud_rect is not None else 0.0
        can_place_below = hud_rect is not None and anchor_y >= (hb - 48.0) and avail_below >= (chrome_h + 96.0)
        can_place_above = hud_rect is not None and anchor_y <= (ht + 36.0) and avail_above >= (chrome_h + 96.0)

        if can_place_below or can_place_above:
            vertically_clear = True
            corridor_l = 64.0
            corridor_r = rl - 22.0
            corridor_w = corridor_r - corridor_l
            if corridor_w < 180.0:
                raise ValueError(f"Wide corridor too narrow for loupe: {corridor_w:.1f}px")
            band_h = avail_below if can_place_below else avail_above
            max_loupe_w = min(430.0, corridor_w - chrome_w)
            max_loupe_h = min(340.0, band_h - chrome_h)
            fit = min(1.0, max_loupe_w / max(1.0, raw_w), max_loupe_h / max(1.0, raw_h))
            box_w = float(max(60, round(raw_w * fit)))
            box_h = float(max(36, round(raw_h * fit)))
            max_card_w = min(450.0, corridor_w)
            card_w = min(max_card_w, max(box_w + chrome_w, min(min_card_w, max_card_w)))
            card_h = box_h + chrome_h
            if can_place_below:
                lo_t, hi_t = hb + 18.0, edge_bot - card_h
            else:
                lo_t, hi_t = edge_top, ht - 18.0 - card_h
            card_top = max(lo_t, min(hi_t, float(anchor_y) - card_h * 0.5))
            card_left = max(corridor_l, min(corridor_r - card_w, rl - 22.0 - card_w))
        else:
            vertically_clear = False
            corridor_l = (hr + gap) if hud_rect is not None else 64.0
            corridor_r = rl - gap
            corridor_w = corridor_r - corridor_l
            if corridor_w < 180.0:
                raise ValueError(f"Middle corridor too narrow for loupe: {corridor_w:.1f}px")
            max_loupe_w = min(342.0, corridor_w - chrome_w)
            max_loupe_h = 350.0
            fit = min(1.0, max_loupe_w / max(1.0, raw_w), max_loupe_h / max(1.0, raw_h))
            box_w = float(max(60, round(raw_w * fit)))
            box_h = float(max(36, round(raw_h * fit)))
            max_card_w = min(362.0, corridor_w)
            card_w = min(max_card_w, max(box_w + chrome_w, min(min_card_w, max_card_w)))
            card_h = box_h + chrome_h
            card_top = max(edge_top, min(edge_bot - card_h, float(anchor_y) - card_h * 0.5))
            # Because card_w <= corridor_w, corridor_l <= corridor_r - card_w always holds
            card_left = max(corridor_l, min(corridor_r - card_w, rl - gap - card_w))

    eff_zoom = box_w / max(1.0, float(focus_w_px))
    return {
        "left": card_left,
        "top": card_top,
        "right": card_left + card_w,
        "bottom": card_top + card_h,
        "card_w": card_w,
        "card_h": card_h,
        "box_w": box_w,
        "box_h": box_h,
        "max_card_w": max_card_w,
        "eff_zoom": eff_zoom,
        "vertically_clear_of_hud": vertically_clear,
    }


SCENES: tuple[SceneSpec, ...] = (
    SceneSpec(
        index=1,
        duration_s=10.0,
        keyframe_name="keyframe_01_hook.jpg",
        eyebrow="01 / 06 · BÀI TOÁN THỰC TẾ",
        title="Trời trở gió... Hôm nay ăn gì?",
        subtitle="Không còn đoán mò giữa hàng trăm lựa chọn mỗi ngày.",
        badge="Smart Food Discovery",
        chips=("Mưa rào", "Nắng gắt", "Se lạnh", "Gần bạn"),
        mode="hook",
    ),
    SceneSpec(
        index=2,
        duration_s=12.0,
        keyframe_name="keyframe_02_cars.jpg",
        eyebrow="02 / 06 · TRỤ CỘT 1 — BỘ NÃO CARS",
        title="Gợi ý theo Thời tiết & 16 Luật Ngữ cảnh",
        subtitle="Đọc thời tiết thực tế qua 15 nhãn chi tiết, đối chiếu ma trận 16 luật CARS.",
        badge="Hợp thời tiết",
        chips=("15 Nhãn thời tiết", "16 Luật CARS", "60 FPS Shader"),
        mode="cars",
    ),
    SceneSpec(
        index=3,
        duration_s=11.0,
        keyframe_name="keyframe_03_season.jpg",
        eyebrow="03 / 06 · TRỤ CỘT 2 — MÙA NGUYÊN LIỆU",
        title="Ưu tiên món ngon đúng mùa nguyên liệu",
        subtitle="Phân tách nguyên liệu chính & phụ theo 5 chu kỳ mùa tự nhiên.",
        badge="Hợp mùa",
        chips=("Xuân", "Hạ", "Thu", "Đông", "Quanh năm"),
        mode="season",
    ),
    SceneSpec(
        index=4,
        duration_s=12.0,
        keyframe_name="keyframe_05_profile.jpg",
        eyebrow="04 / 06 · TRỤ CỘT 3 — CÁ NHÂN HÓA & OPINION",
        title="Lọc dị ứng, cân Macro & Tự học khẩu vị",
        subtitle="Chạm món +1 điểm opinion — đạt 100đ tự động ưu tiên gợi ý chuẩn gu.",
        badge="Hợp gu",
        chips=("BMI & Macro", "Lọc dị ứng", "+1 Opinion → 100đ"),
        mode="profile",
    ),
    SceneSpec(
        index=5,
        duration_s=11.0,
        keyframe_name="keyframe_04_postgis.jpg",
        eyebrow="05 / 06 · TRỤ CỘT 4 — KHÔNG GIAN POSTGIS",
        title="Tìm quán gần nhất, tự động nới bán kính",
        subtitle="Truy vấn không gian PostGIS 2 km và tự mở rộng 5 km → 10 km khi thưa quán.",
        badge="2 km → 5 km → 10 km",
        chips=("ST_Distance", "Ẩn POI nhiễu", "Marker hạt nước"),
        mode="postgis",
    ),
    SceneSpec(
        index=6,
        duration_s=10.0,
        keyframe_name="keyframe_06_outro.jpg",
        eyebrow="06 / 06 · HỆ SINH THÁI PTC1",
        title="PTC1 — Ăn đúng vị · Hợp thời tiết · Ngay gần bạn",
        subtitle="Đồng bộ Mobile App Flutter, Backend FastAPI CARS/PostGIS & Web Admin Vue 3.",
        badge="PTC1 Ecosystem",
        chips=("Mobile Flutter", "FastAPI + PostGIS", "Web Admin Vue 3"),
        mode="outro",
    ),
)


DEMO_SCENES: tuple[DemoSceneSpec, ...] = (
    DemoSceneSpec(
        index=1,
        duration_s=13.5,
        capture_key="scene_1_onboarding",
        eyebrow="01 / 08 · THIẾT LẬP HỒ SƠ CÁ NHÂN",
        title="Hiểu thể trạng & gu ăn ngay lần đầu",
        subtitle="Mỗi lựa chọn ở bước khảo sát sẽ trở thành bộ lọc tự động cho toàn bộ thực đơn về sau.",
        badge="Hồ sơ dinh dưỡng đã kích hoạt",
        chips=("1. Nhóm món thích", "2. Thể trạng & mục tiêu", "3. Độ cay & dị ứng"),
        mode="onboarding",
        hud_side="left",
        crossfade_s=0.0,
        proof_phases=(
            FeatureProofPhase(
                start_s=0.0,
                end_s=2.95,
                kicker="KHỞI TẠO TÀI KHOẢN",
                headline="Mở khảo sát cá nhân hóa ngay sau khi đăng ký",
                kind="stepper",
                chip_index=0,
                items=(
                    FeatureProofItem("Thực khách", "Minh Anh", "dark"),
                    FeatureProofItem("Khảo sát", "3 bước nhanh", "amber"),
                    FeatureProofItem("Đồng bộ", "Tự động lưu", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=2.95,
                end_s=3.80,
                kicker="BƯỚC 1 / 3 · GU ẨM THỰC",
                headline="Ghi nhận 3 nhóm món quen thuộc để ưu tiên xếp hạng",
                kind="stepper",
                chip_index=0,
                items=(
                    FeatureProofItem("Lựa chọn", "Phở · Cơm · Lẩu", "amber"),
                    FeatureProofItem("Số nhóm", "3 danh mục", "dark"),
                    FeatureProofItem("Trạng thái", "Ưu tiên cao", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=3.80,
                end_s=6.80,
                kicker="BƯỚC 2 / 3 · THỂ TRẠNG & MỤC TIÊU",
                headline="Tính chỉ số cơ thể tức thì để cân đối mức năng lượng",
                kind="stepper",
                chip_index=1,
                items=(
                    FeatureProofItem("Chiều cao · Nặng", "170cm · 70kg", "dark"),
                    FeatureProofItem("Chỉ số BMI", "24.2 · Thừa cân", "amber"),
                    FeatureProofItem("Mục tiêu", "Giảm cân", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=6.80,
                end_s=9.85,
                kicker="BƯỚC 3 / 3 · KHẨU VỊ & AN TOÀN",
                headline="Ghi nhận mức độ cay ưa thích & loại trừ cứng dị ứng Sữa",
                kind="stepper",
                chip_index=2,
                items=(
                    FeatureProofItem("Mức độ cay", "Cay nhẹ", "amber"),
                    FeatureProofItem("Dị ứng Sữa", "Loại trừ cứng", "strike"),
                    FeatureProofItem("Khám phá", "An toàn 100%", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=9.85,
                end_s=13.5,
                kicker="HỒ SƠ CÁ NHÂN HOÀN TẤT",
                headline="Lưu trọn vẹn thể trạng, định mức kcal & lối tắt sổ tay",
                kind="context",
                chip_index=2,
                show_badge=True,
                items=(
                    FeatureProofItem("Hồ sơ", "Đã thiết lập", "green"),
                    FeatureProofItem("Chỉ số BMI", "24.2 · 1931 kcal", "dark"),
                    FeatureProofItem("Bảo vệ", "Đã lọc Sữa", "amber"),
                ),
            ),
        ),
        callouts=(
            CalloutCue(start_s=0.15, end_s=1.25, text="Đăng ký tài khoản trong 1 chạm", y_pct=91.0),
            CalloutCue(start_s=1.45, end_s=3.65, text="Chọn 3 nhóm món yêu thích", y_pct=56.0),
            CalloutCue(
                start_s=5.80, end_s=6.28, text="Tự tính BMI 24.2 · Thừa cân", y_pct=42.0,
                focus=FocusRegion(x=0.118, y=0.335, w=0.764, h=0.056, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
            CalloutCue(
                start_s=6.32, end_s=6.78, text="Chọn mục tiêu Giảm cân / Đốt mỡ", y_pct=70.0,
                focus=FocusRegion(x=0.495, y=0.592, w=0.388, h=0.072, shape="pill", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
            CalloutCue(
                start_s=7.20, end_s=8.12, text="Chọn mức độ cay nhẹ hợp khẩu vị", y_pct=44.0,
                focus=FocusRegion(x=0.088, y=0.268, w=0.824, h=0.195, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
            CalloutCue(
                start_s=8.18, end_s=9.55, text="Chặn Sữa khỏi thực đơn gợi ý", y_pct=69.0,
                focus=FocusRegion(x=0.088, y=0.478, w=0.824, h=0.285, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
            CalloutCue(
                start_s=10.15, end_s=13.25, text="Đồng bộ BMI · 1931 kcal · Lọc Sữa", y_pct=28.0,
                focus=FocusRegion(x=0.048, y=0.218, w=0.904, h=0.116, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
        ),
        camera_path=(
            CameraPose(0.0, 336.0, 14.0, -10.0, 2.6, -7.5, 0.3, 1.01),
            CameraPose(0.26, 344.0, 8.0, 16.0, 1.0, -3.2, 0.0, 1.04),
            CameraPose(0.76, 346.0, 7.0, 20.0, 0.8, -2.4, 0.0, 1.05),
            CameraPose(1.0, 344.0, 8.0, 16.0, 1.0, -3.0, 0.0, 1.04),
        ),
    ),
    DemoSceneSpec(
        index=2,
        duration_s=9.5,
        capture_key="scene_2_home",
        eyebrow="02 / 08 · TRANG CHỦ NGỮ CẢNH ĐÊM",
        title="Thẻ bầu trời đêm thực tế & Gợi ý mở cửa tối",
        subtitle="Tự động chuyển giao diện trăng sao theo giờ tối tại Gia Lâm, ưu tiên quán có món hợp gu và khử lặp thực đơn.",
        badge="Bầu trời đêm · Đa dạng thực đơn",
        chips=("Bầu trời đêm 19:30", "Quán mở cửa tối", "Không lặp thực đơn"),
        mode="home",
        hud_side="left",
        crossfade_s=0.0,
        proof_phases=(
            FeatureProofPhase(
                start_s=0.0,
                end_s=3.95,
                kicker="BỐI CẢNH BUỔI TỐI TẠI GIA LÂM",
                headline="Tự động bật bầu trời đêm 16°C & lọc quán đang mở cửa",
                kind="context",
                chip_index=0,
                items=(
                    FeatureProofItem("Khung giờ", "19:30 · Ban đêm", "dark"),
                    FeatureProofItem("Thời tiết", "16°C · Nhiều mây", "amber"),
                    FeatureProofItem("Trạng thái", "Đang mở cửa", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=3.95,
                end_s=9.5,
                kicker="ĐA DẠNG HÓA ĐỀ XUẤT",
                headline="Mỗi thẻ quán giới thiệu hai món đặc trưng ảnh thật sắc nét",
                kind="metric_pair",
                chip_index=2,
                show_badge=True,
                items=(
                    FeatureProofItem("Món đặc trưng", "2 món / quán", "amber"),
                    FeatureProofItem("Điểm cộng đồng", "★ 4.6 – 5.0", "dark"),
                    FeatureProofItem("Khử trùng lặp", "100% khác món", "green"),
                ),
            ),
        ),
        callouts=(
            CalloutCue(start_s=0.45, end_s=3.35, text="19:30 · 16°C Nhiều mây tự động", y_pct=16.5),
            CalloutCue(start_s=4.55, end_s=9.20, text="Quán đang mở cửa · Ảnh món thật", y_pct=44.0),
        ),
        camera_path=(
            CameraPose(0.0, 344.0, 8.0, 16.0, 1.0, -3.0, 0.0, 1.04),
            CameraPose(0.50, 346.0, 7.0, 20.0, 0.8, -2.3, 0.0, 1.05),
            CameraPose(1.0, 344.0, 8.0, 16.0, 1.0, -3.2, 0.0, 1.04),
        ),
    ),
    DemoSceneSpec(
        index=3,
        duration_s=8.5,
        capture_key="scene_3_search",
        eyebrow="03 / 08 · TÌM KIẾM & THỂ LOẠI",
        title="Tra cứu tức thì qua 10 nhóm thể loại",
        subtitle="Hiển thị nhanh lưới 10 danh mục ẩm thực trực quan và lọc tức thì theo từ khóa món ăn kèm khoảng cách thực tế.",
        badge="Tìm nhanh không dấu & có dấu",
        chips=("10 nhóm thể loại", "Gõ từ khóa trực tiếp", "Trạng thái mở cửa"),
        mode="search",
        hud_side="left",
        crossfade_s=0.0,
        proof_phases=(
            FeatureProofPhase(
                start_s=0.0,
                end_s=3.95,
                kicker="KHÁM PHÁ THEO DANH MỤC",
                headline="Gợi ý sẵn 10 nhóm thể loại ẩm thực dễ chạm 1 tay",
                kind="context",
                chip_index=0,
                items=(
                    FeatureProofItem("Danh mục", "10 nhóm món", "amber"),
                    FeatureProofItem("Bố cục", "Lưới 2 cột", "dark"),
                    FeatureProofItem("Tốc độ", "Sẵn sàng ngay", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=3.95,
                end_s=8.5,
                kicker="LỌC TỨC THÌ THEO TỪ KHÓA",
                headline="Đối chiếu tên quán, nhóm món & từ đồng nghĩa",
                kind="metric_pair",
                chip_index=2,
                show_badge=True,
                items=(
                    FeatureProofItem("Từ khóa", "Bún", "dark"),
                    FeatureProofItem("Kết quả khớp", "18 quán khớp", "amber"),
                    FeatureProofItem("Phản hồi", "Tức thì 200ms", "green"),
                ),
            ),
        ),
        callouts=(
            CalloutCue(
                start_s=1.05, end_s=3.45, text="Chọn nhanh 1 trong 10 nhóm thể loại", y_pct=52.0,
                focus=FocusRegion(x=0.036, y=0.125, w=0.928, h=0.450, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
            CalloutCue(start_s=4.75, end_s=8.20, text="Gõ 'Bún' lọc 18 quán kèm khoảng cách", y_pct=24.0),
        ),
        camera_path=(
            CameraPose(0.0, 344.0, 8.0, 16.0, 1.0, -3.2, 0.0, 1.04),
            CameraPose(0.50, 346.0, 7.0, 20.0, 0.7, -2.2, 0.0, 1.05),
            CameraPose(1.0, 344.0, 8.0, 16.0, 1.0, -3.0, 0.0, 1.04),
        ),
    ),
    DemoSceneSpec(
        index=4,
        duration_s=10.5,
        capture_key="scene_4_explore",
        eyebrow="04 / 08 · KHÁM PHÁ CALO & LẮC CHỌN QUÁN",
        title="Bí ý tưởng? Lắc chọn quán đúng tầm ví",
        subtitle="Tách bạch dải món chuẩn Calo dưới 80.000đ và vòng quay ngẫu nhiên tuân thủ chặt chẽ hồ sơ dị ứng.",
        badge="Ăn Gì Cũng Được · Đúng ngân sách",
        chips=("Chuẩn Calo <= 80k", "Lắc đổi quán 1 chạm", "Chốt Dan Dan"),
        mode="explore",
        hud_side="left",
        crossfade_s=0.0,
        proof_phases=(
            FeatureProofPhase(
                start_s=0.0,
                end_s=6.75,
                kicker="PHÂN TẦNG KHÁM PHÁ THÔNG MINH",
                headline="Giữ toàn bộ món gợi ý nằm gọn trong trần 40k–80k",
                kind="metric_pair",
                chip_index=0,
                items=(
                    FeatureProofItem("Chuẩn Calo", "480 – 580 kcal", "amber"),
                    FeatureProofItem("Mức giá", "45k – 75k", "green"),
                    FeatureProofItem("An toàn", "Đã lọc Sữa", "dark"),
                ),
            ),
            FeatureProofPhase(
                start_s=6.75,
                end_s=10.5,
                kicker="CHỐT QUÁN TỪ VÒNG QUAY NGẪU NHIÊN",
                headline="Dan Dan · Há cảo tôm tươi hấp xửng tre",
                kind="metric_pair",
                chip_index=2,
                show_badge=True,
                items=(
                    FeatureProofItem("Năng lượng", "280 kcal", "amber"),
                    FeatureProofItem("Chứng nhận", "ATTP · HACCP", "dark"),
                    FeatureProofItem("Đơn giá", "45.000đ", "green"),
                ),
            ),
        ),
        callouts=(
            CalloutCue(start_s=0.45, end_s=2.95, text="Chuẩn Calo nằm gọn trong 40k–80k", y_pct=69.0),
            CalloutCue(start_s=3.65, end_s=6.65, text="Lắc đổi quán mới vẫn giữ lọc Sữa", y_pct=52.0),
            CalloutCue(
                start_s=6.85, end_s=8.45, text="Chốt Dan Dan · Chạm Xem menu", y_pct=75.0,
                focus=FocusRegion(x=0.562, y=0.648, w=0.285, h=0.044, shape="pill", zoom=2.15, loupe_side="left", show_loupe=True),
            ),
            CalloutCue(start_s=8.75, end_s=10.25, text="Mở liền mạch thực đơn Dan Dan", y_pct=42.0),
        ),
        camera_path=(
            CameraPose(0.0, 344.0, 8.0, 16.0, 1.0, -3.0, 0.0, 1.04),
            CameraPose(0.55, 352.0, 7.0, 20.0, 0.8, -2.5, 0.0, 1.04),
            CameraPose(1.0, 344.0, 8.0, 16.0, 1.0, -2.8, 0.0, 1.04),
        ),
    ),
    DemoSceneSpec(
        index=5,
        duration_s=14.5,
        capture_key="scene_5_detail",
        eyebrow="05 / 08 · DINH DƯỠNG MÓN, CHỨNG CHỈ & ĐÁNH GIÁ",
        title="Minh bạch Macro, ảnh giấy phép & Review",
        subtitle="Phân tích tỷ lệ Đạm · Tinh bột · Béo từng món, đối chiếu ảnh giấy phép ATTP · HACCP thật và đọc nhận xét thực tế.",
        badge="Biểu đồ Donut Macro & Ảnh chứng chỉ thật",
        chips=("Donut Macro 280 kcal", "Ảnh giấy phép ATTP · HACCP", "Đánh giá thực khách"),
        mode="detail",
        hud_side="left",
        crossfade_s=0.0,
        proof_phases=(
            FeatureProofPhase(
                start_s=0.0,
                end_s=3.15,
                kicker="CHỨNG NHẬN VỆ SINH & YÊU THÍCH",
                headline="Dan Dan đạt chuẩn ATTP, HACCP — lưu quán 1 chạm",
                kind="context",
                chip_index=1,
                items=(
                    FeatureProofItem("Chứng nhận", "ATTP · HACCP", "green"),
                    FeatureProofItem("Điểm quán", "★ 4.6 · Mở cửa", "amber"),
                    FeatureProofItem("Sổ tay", "Đã thích quán", "dark"),
                ),
            ),
            FeatureProofPhase(
                start_s=3.15,
                end_s=7.45,
                kicker="PHÂN TÍCH DINH DƯỠNG CHI TIẾT",
                headline="Há cảo tôm tươi hấp · 280 kcal · Tim lưu món riêng",
                kind="macro",
                chip_index=0,
                show_badge=True,
                items=(
                    FeatureProofItem("Đạm", "40g (57%)", "green"),
                    FeatureProofItem("Tinh bột", "10g (15%)", "amber"),
                    FeatureProofItem("Béo", "9g (28%)", "dark"),
                ),
            ),
            FeatureProofPhase(
                start_s=7.45,
                end_s=10.65,
                kicker="ẢNH MINH CHỨNG CHỨNG CHỈ THẬT",
                headline="Xem trực tiếp ảnh giấy phép ATTP & HACCP ngay dưới thực đơn",
                kind="context",
                chip_index=1,
                show_badge=True,
                items=(
                    FeatureProofItem("Giấy phép", "ATTP · HACCP", "green"),
                    FeatureProofItem("Định dạng", "Ảnh WebP thật", "amber"),
                    FeatureProofItem("Xác thực", "Minh bạch 100%", "dark"),
                ),
            ),
            FeatureProofPhase(
                start_s=10.65,
                end_s=14.5,
                kicker="CỘNG ĐỒNG THỰC KHÁCH XÁC THỰC",
                headline="Chuyển sang tab Đánh giá xem trải nghiệm thực tế",
                kind="context",
                chip_index=2,
                show_badge=True,
                items=(
                    FeatureProofItem("Tổng hợp", "4.6 / 5.0 ★", "amber"),
                    FeatureProofItem("Nhận xét mới", "5★ khen HACCP", "green"),
                    FeatureProofItem("Tương tác", "Viết đánh giá", "dark"),
                ),
            ),
        ),
        callouts=(
            CalloutCue(start_s=0.45, end_s=2.85, text="Chuẩn ATTP · HACCP & Lưu quán", y_pct=36.0),
            CalloutCue(
                start_s=3.25, end_s=7.05, text="Donut Macro 280 kcal · Lưu món", y_pct=78.0,
                focus=FocusRegion(x=0.036, y=0.618, w=0.928, h=0.355, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
            CalloutCue(
                start_s=11.35, end_s=14.20, text="Nhận xét 5★ thực tế từ thực khách", y_pct=74.0,
                focus=FocusRegion(x=0.036, y=0.576, w=0.928, h=0.334, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
        ),
        camera_path=(
            CameraPose(0.0, 344.0, 8.0, 16.0, 1.0, -2.8, 0.0, 1.04),
            CameraPose(0.45, 346.0, 7.0, 22.0, 0.6, -2.0, 0.0, 1.05),
            CameraPose(1.0, 344.0, 8.0, 16.0, 0.9, -2.8, 0.0, 1.04),
        ),
    ),
    DemoSceneSpec(
        index=6,
        duration_s=9.5,
        capture_key="scene_6_memory",
        eyebrow="06 / 08 · YÊU THÍCH 2 TẦNG & LỊCH SỬ",
        title="Lưu riêng quán & món, tự nhớ lịch sử xem",
        subtitle="Mọi địa điểm và món ngon vừa thả tim ở Dan Dan đều được phân ngăn rõ ràng để mở lại bất cứ lúc nào.",
        badge="Đồng bộ 2 chiều tức thì",
        chips=("Tab Nhà hàng đã lưu", "Tab Món ăn yêu thích", "Lịch sử Đã xem"),
        mode="memory",
        hud_side="left",
        crossfade_s=0.0,
        proof_phases=(
            FeatureProofPhase(
                start_s=0.0,
                end_s=5.65,
                kicker="DANH SÁCH YÊU THÍCH 2 TẦNG",
                headline="Tách riêng địa điểm Dan Dan và món Há cảo tôm tươi",
                kind="metric_pair",
                chip_index=1,
                items=(
                    FeatureProofItem("Tổng đã lưu", "2 mục đã lưu", "dark"),
                    FeatureProofItem("Nhà hàng", "Dan Dan · ★ 4.6", "amber"),
                    FeatureProofItem("Món ăn", "Há cảo · 45k", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=5.65,
                end_s=9.5,
                kicker="NHẬT KÝ HOẠT ĐỘNG TỰ ĐỘNG",
                headline="Ghi lại lịch sử quán đã xem & đã bấm chỉ đường",
                kind="context",
                chip_index=2,
                show_badge=True,
                items=(
                    FeatureProofItem("Ghi nhận", "Dan Dan", "dark"),
                    FeatureProofItem("Phân loại", "Đã xem quán", "amber"),
                    FeatureProofItem("Truy cập lại", "Mở lại 1 chạm", "green"),
                ),
            ),
        ),
        callouts=(
            CalloutCue(start_s=0.95, end_s=2.85, text="Tab Nhà hàng lưu sẵn Dan Dan", y_pct=26.0),
            CalloutCue(start_s=3.20, end_s=5.20, text="Tab Món ăn lưu riêng Há cảo 45k", y_pct=31.0),
            CalloutCue(
                start_s=6.45, end_s=9.25, text="Tự động lưu nhật ký Đã xem Dan Dan", y_pct=22.0,
                focus=FocusRegion(x=0.032, y=0.145, w=0.936, h=0.146, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
        ),
        camera_path=(
            CameraPose(0.0, 344.0, 8.0, 16.0, 0.9, -2.8, 0.0, 1.04),
            CameraPose(0.50, 346.0, 7.0, 20.0, 0.7, -2.2, 0.0, 1.05),
            CameraPose(1.0, 344.0, 8.0, 16.0, 1.0, -3.0, 0.0, 1.04),
        ),
    ),
    DemoSceneSpec(
        index=7,
        duration_s=12.5,
        capture_key="scene_7_map",
        eyebrow="07 / 08 · BẢN ĐỒ BÁN KÍNH & DẪN ĐƯỜNG VỆ TINH",
        title="Quét bán kính 2 km, dẫn đường tận cửa quán",
        subtitle="Tùy chỉnh phạm vi tìm kiếm quanh GPS, chọn phương tiện di chuyển và đối chiếu trực quan trên nền ảnh vệ tinh.",
        badge="3 phút · 1,1 km trên nền Vệ tinh",
        chips=("1. Áp dụng bán kính 2 km", "2. Chọn Xe máy", "3. Lộ trình & Vệ tinh"),
        mode="map",
        hud_side="left",
        crossfade_s=0.0,
        proof_phases=(
            FeatureProofPhase(
                start_s=0.0,
                end_s=6.25,
                kicker="QUÉT VÙNG & CHỌN PHƯƠNG TIỆN",
                headline="Áp dụng vòng quét 2 km, ghim Trạm Tea & Coffee & đổi Xe máy",
                kind="route",
                chip_index=1,
                items=(
                    FeatureProofItem("Phạm vi lọc", "Bán kính 2 km", "amber"),
                    FeatureProofItem("Điểm hẹn", "Trạm Tea · 750m", "dark"),
                    FeatureProofItem("Di chuyển", "Xe máy", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=6.25,
                end_s=9.45,
                kicker="VẼ TUYẾN ĐƯỜNG THỰC TẾ",
                headline="Tính toán thời gian xe máy & địa hình tới quán",
                kind="route",
                chip_index=2,
                items=(
                    FeatureProofItem("Thời gian", "3 phút", "amber"),
                    FeatureProofItem("Quãng đường", "1,1 km", "dark"),
                    FeatureProofItem("Địa hình", "Bằng phẳng", "green"),
                ),
            ),
            FeatureProofPhase(
                start_s=9.45,
                end_s=12.5,
                kicker="TRỰC QUAN HÓA ĐỊA HÌNH THẬT",
                headline="Chuyển sang lớp ảnh Vệ tinh giữ nguyên đường dẫn xanh",
                kind="route",
                chip_index=2,
                show_badge=True,
                items=(
                    FeatureProofItem("Chế độ nền", "Ảnh Vệ tinh", "dark"),
                    FeatureProofItem("Tuyến đường", "3 phút · 1,1 km", "amber"),
                    FeatureProofItem("Định vị", "Trâu Quỳ", "green"),
                ),
            ),
        ),
        callouts=(
            CalloutCue(start_s=1.00, end_s=2.10, text="Áp dụng bán kính quét 2 km", y_pct=88.0),
            CalloutCue(
                start_s=4.45, end_s=6.05, text="Ghim Trạm Tea · Chọn Xe máy", y_pct=78.5,
                focus=FocusRegion(x=0.056, y=0.756, w=0.888, h=0.064, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
            CalloutCue(
                start_s=6.45, end_s=9.25, text="Lộ trình xe máy 3 phút (1,1 km)", y_pct=79.0,
                focus=FocusRegion(x=0.032, y=0.726, w=0.936, h=0.130, shape="rect", zoom=1.6, loupe_side="left", show_loupe=False),
            ),
            CalloutCue(start_s=9.60, end_s=12.25, text="Bật lớp bản đồ Vệ tinh trực quan", y_pct=36.0),
        ),
        camera_path=(
            CameraPose(0.0, 344.0, 8.0, 16.0, 1.0, -3.0, 0.0, 1.04),
            CameraPose(0.50, 346.0, 7.0, 20.0, 0.7, -2.2, 0.0, 1.05),
            CameraPose(1.0, 342.0, 9.0, 14.0, 1.1, -3.4, 0.0, 1.02),
        ),
    ),
    DemoSceneSpec(
        index=8,
        duration_s=5.5,
        capture_key="scene_2_home",
        eyebrow="08 / 08 · PTC1 MOBILE",
        title="Ăn đúng vị · Hợp thời tiết · Ngay gần bạn",
        subtitle="Trợ lý ẩm thực cá nhân hóa trọn vòng đời từ khảo sát dinh dưỡng đến dẫn đường tận quán.",
        badge="Trải nghiệm ngay PTC1",
        chips=("Hiểu thể trạng", "Khớp thời tiết", "Dẫn đường vệ tinh"),
        mode="outro",
        hud_side="bottom",
        callout_text="",
        fade_out_s=0.9,
        crossfade_s=0.0,
        freeze_frame=60,
        camera_path=(
            CameraPose(0.0, 342.0, 9.0, 14.0, 1.1, -3.4, 0.0, 1.02),
            CameraPose(0.10, 0.0, -112.0, 4.0, 1.8, 0.0, 0.0, 0.69),
            CameraPose(1.0, 0.0, -112.0, 10.0, 1.0, 0.0, 0.0, 0.70),
        ),
    ),
)


def _nfc(text: str) -> str:
    """Normalize Vietnamese text to NFC, strip JS line separators, and escape for safe HTML."""
    cleaned = unicodedata.normalize("NFC", text).replace("\u2028", " ").replace("\u2029", " ")
    return html.escape(cleaned, quote=True)


def validate_keyframes(
    keyframes_dir: Path,
    required: Sequence[str] = REQUIRED_KEYFRAMES,
) -> list[Path]:
    """Ensure every required keyframe image exists and is non-empty."""
    if not keyframes_dir.exists() or not keyframes_dir.is_dir():
        raise FileNotFoundError(f"Keyframes directory not found: {keyframes_dir}")

    resolved: list[Path] = []
    for name in required:
        path = keyframes_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"Missing keyframe image: {path}")
        if path.stat().st_size == 0:
            raise ValueError(f"Empty keyframe image: {path}")
        resolved.append(path)
    return resolved


def _lowpass_fir(signal: np.ndarray, cutoff_hz: float, sample_rate: int, taps: int = 65) -> np.ndarray:
    """Apply symmetric windowed-sinc FIR low-pass filter to warm harsh digital harmonics.

    Purpose:
        Attenuate upper-frequency metallic ringing (> cutoff_hz) on synthesized chord voices
        without introducing phase distortion, producing a warm Rhodes-like electric piano bed.
    Args:
        signal: 1D float64 PCM audio array.
        cutoff_hz: Desired -6 dB cutoff frequency in Hz (clamped safely to [80 Hz, 0.45 * sample_rate]).
        sample_rate: Audio sampling rate in Hz (> 0).
        taps: Odd FIR kernel length (>= 3, defaults to 65).
    Returns:
        Filtered 1D float64 array of identical length (`mode="same"`).
    Raises:
        ValueError: If `sample_rate <= 0` or `taps < 3`.
    """
    if sample_rate <= 0 or taps < 3:
        raise ValueError(f"Invalid FIR parameters: sample_rate={sample_rate}, taps={taps}")
    fc = max(80.0, min(float(cutoff_hz), sample_rate * 0.45)) / float(sample_rate)
    n = np.arange(taps, dtype=np.float64) - (taps - 1) * 0.5
    h = np.sinc(2.0 * fc * n) * np.hamming(taps)
    h /= float(np.sum(h)) or 1.0
    return np.convolve(signal, h, mode="same")


def select_sfx_tap_times(
    tap_events: Sequence[dict[str, object]],
    scene_start_s: float,
    scene_duration_s: float,
    min_gap_s: float = 1.15,
    max_per_scene: int = 3,
) -> list[float]:
    """Filter raw UI tap events into sparse, intentional SFX timestamps for one scene.

    Purpose:
        Eliminate rapid typing/zoom tap spam (e.g. 12 beeps in 9s during onboarding) while
        preserving crisp audio feedback on primary user actions.
    Args:
        tap_events: Sequence of tap event dicts (`{"t": float, "kind": Optional[str], ...}`).
        scene_start_s: Global scene start offset in seconds (>= 0).
        scene_duration_s: Scene duration in seconds (> 0).
        min_gap_s: Minimum gap in seconds between consecutive SFX ticks (>= 0).
        max_per_scene: Maximum number of SFX ticks allowed in this scene (>= 0).
    Returns:
        Sorted list of global timestamps `[scene_start_s + t_local, ...]` in `[0, scene_start_s + scene_duration_s]`.
    Raises:
        TypeError / ValueError: If arguments have invalid types, booleans, NaNs, or negative bounds.
    """
    for name, val in (("scene_start_s", scene_start_s), ("scene_duration_s", scene_duration_s), ("min_gap_s", min_gap_s)):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
            raise ValueError(f"{name}={val!r} must be a finite number")
    if scene_start_s < 0 or scene_duration_s <= 0 or min_gap_s < 0:
        raise ValueError("scene_start_s >= 0, scene_duration_s > 0, and min_gap_s >= 0 are required")
    if isinstance(max_per_scene, bool) or not isinstance(max_per_scene, int) or max_per_scene < 0:
        raise ValueError(f"max_per_scene={max_per_scene!r} must be a non-negative integer")
    if max_per_scene == 0 or not tap_events:
        return []

    parsed_locals: list[float] = []
    for idx, ev in enumerate(tap_events):
        if not isinstance(ev, dict) or "t" not in ev:
            raise TypeError(f"tap_events[{idx}] must be a dict containing 't'")
        t_raw = ev["t"]
        if isinstance(t_raw, bool) or not isinstance(t_raw, (int, float)) or not math.isfinite(float(t_raw)):
            raise ValueError(f"tap_events[{idx}]['t']={t_raw!r} must be a finite number")
        t_local = float(t_raw)
        if t_local < 0.0 or t_local > float(scene_duration_s):
            continue
        kind = str(ev.get("kind") or "cta").strip().lower()
        if kind not in SFX_ALLOWED_TAP_KINDS:
            continue
        parsed_locals.append(t_local)

    kept_global: list[float] = []
    last_local = -1e9
    for t_local in sorted(parsed_locals):
        # Idempotent guard: duplicate or overly close taps within min_gap_s emit at most one tick
        if (t_local - last_local) < max(1e-6, float(min_gap_s)):
            continue
        kept_global.append(round(float(scene_start_s) + t_local, 4))
        last_local = t_local
        if len(kept_global) >= max_per_scene:
            break
    return kept_global


def _synthesize_lofi_bed(duration_s: float, sample_rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Generate warm stereo Rhodes-style Lo-fi electric piano bed in float64."""
    total_samples = int(round(duration_s * sample_rate))
    t = np.arange(total_samples, dtype=np.float64) / float(sample_rate)

    chords_hz = (
        (174.61, 220.00, 261.63, 329.63),  # Fmaj7
        (164.81, 196.00, 246.94, 293.66),  # Em7
        (146.83, 174.61, 220.00, 261.63),  # Dm7
        (130.81, 164.81, 196.00, 246.94),  # Cmaj7
    )
    bass_hz = (87.31, 82.41, 73.42, 65.41)
    chord_len = 3.75

    chord_idx = (np.floor(t / chord_len).astype(np.int64)) % len(chords_hz)
    local_t = np.mod(t, chord_len)
    # Soft cosine attack (55ms) + warm electric-piano sustain decay + gentle release before chord change
    attack = 0.5 - 0.5 * np.cos(math.pi * np.minimum(local_t / 0.055, 1.0))
    release = 0.5 - 0.5 * np.cos(math.pi * np.minimum((chord_len - local_t) / 0.14, 1.0))
    pad_env = attack * np.exp(-local_t * 0.34) * release
    wow = 1.0 + 0.0007 * np.sin(2.0 * math.pi * 0.38 * t)

    left = np.zeros(total_samples, dtype=np.float64)
    right = np.zeros(total_samples, dtype=np.float64)

    for idx, freqs in enumerate(chords_hz):
        mask = chord_idx == idx
        if not np.any(mask):
            continue
        tm = t[mask] * wow[mask]
        lt = local_t[mask]
        env = pad_env[mask]
        sig_l = np.zeros_like(tm)
        sig_r = np.zeros_like(tm)
        for v_i, f in enumerate(freqs):
            # Staggered arpeggio micro-strum (18ms per voice) + warm 1/n^2 Rhodes harmonics
            strum = np.maximum(0.0, lt - v_i * 0.018)
            v_att = 0.5 - 0.5 * np.cos(math.pi * np.minimum(strum / 0.045, 1.0))
            detune = 1.0 + (0.0014 if v_i % 2 == 0 else -0.0014)
            h2_decay = np.exp(-strum * 1.45)
            h3_decay = np.exp(-strum * 2.80)
            tone_l = (
                np.sin(2.0 * math.pi * f * tm)
                + 0.24 * h2_decay * np.sin(4.0 * math.pi * f * tm)
                + 0.07 * h3_decay * np.sin(6.0 * math.pi * f * tm)
            ) * v_att
            tone_r = (
                np.sin(2.0 * math.pi * f * detune * tm)
                + 0.24 * h2_decay * np.sin(4.0 * math.pi * f * detune * tm)
                + 0.07 * h3_decay * np.sin(6.0 * math.pi * f * detune * tm)
            ) * v_att
            pan_l = 0.145 if v_i % 2 == 0 else 0.120
            pan_r = 0.120 if v_i % 2 == 0 else 0.145
            sig_l += tone_l * pan_l
            sig_r += tone_r * pan_r

        bf = bass_hz[idx]
        bass_env = (0.5 - 0.5 * np.cos(math.pi * np.minimum(lt / 0.06, 1.0))) * np.exp(-lt * 0.58) * release[mask]
        bass = (np.sin(2.0 * math.pi * bf * tm) + 0.12 * np.sin(4.0 * math.pi * bf * tm)) * 0.23 * bass_env
        left[mask] += sig_l * env + bass
        right[mask] += sig_r * env + bass

    # Warm FIR low-pass filter (~2.5 kHz) removes digital harshness before gentle percussion
    if total_samples > 65:
        left = _lowpass_fir(left, cutoff_hz=2500.0, sample_rate=sample_rate, taps=65)
        right = _lowpass_fir(right, cutoff_hz=2500.0, sample_rate=sample_rate, taps=65)

    beat_t = np.mod(t, 0.9375)
    kick_env = np.exp(-beat_t * 24.0) * (np.mod(np.floor(t / 0.9375), 2) == 0)
    kick_freq = 50.0 + 42.0 * np.exp(-beat_t * 38.0)
    kick = np.sin(2.0 * math.pi * kick_freq * beat_t) * kick_env * 0.15

    rng = np.random.default_rng(seed=42)
    shaker_noise = rng.normal(0.0, 1.0, total_samples)
    shaker_env = np.exp(-np.mod(t + 0.46875, 0.9375) * 52.0) * 0.016
    vinyl = rng.normal(0.0, 0.0018, total_samples)

    left += kick + shaker_noise * shaker_env + vinyl
    right += kick + shaker_noise * shaker_env * 0.88 + vinyl
    return left, right


def _write_normalized_stereo_wav(
    output_wav: Path,
    left: np.ndarray,
    right: np.ndarray,
    sample_rate: int,
    fade_out_s: float = 2.2,
) -> Path:
    """Apply smooth fades, normalize peak safely below 0.88, and write PCM16 stereo WAV."""
    total_samples = len(left)
    fade_in_n = min(int(1.6 * sample_rate), total_samples // 3)
    fade_out_n = min(int(max(0.0, fade_out_s) * sample_rate), total_samples // 3)
    if fade_in_n > 0:
        ramp_in = np.linspace(0.0, 1.0, fade_in_n)
        left[:fade_in_n] *= ramp_in
        right[:fade_in_n] *= ramp_in
    if fade_out_n > 0:
        ramp_out = np.linspace(1.0, 0.0, fade_out_n)
        left[-fade_out_n:] *= ramp_out
        right[-fade_out_n:] *= ramp_out

    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-9)
    scale = (0.86 / peak) if peak > 0.86 else (0.84 / peak)
    left *= scale
    right *= scale

    stereo = np.column_stack((left, right))
    pcm = np.clip(stereo * 32767.0, -32767.0, 32767.0).astype("<i2")

    output_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return output_wav


def synthesize_lofi_audio(
    output_wav: Path,
    duration_s: float,
    sample_rate: int = 44100,
) -> Path:
    """Synthesize a warm Lo-fi Ambient stereo WAV track with peak <= 0.88."""
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")

    left, right = _synthesize_lofi_bed(duration_s, sample_rate)
    return _write_normalized_stereo_wav(output_wav, left, right, sample_rate)


def synthesize_demo_audio(
    output_wav: Path,
    duration_s: float,
    tap_times_s: Sequence[float] = (),
    transition_times_s: Sequence[float] = (),
    sample_rate: int = 44100,
    fade_out_s: float = 2.2,
) -> Path:
    """Synthesize Lo-fi background music mixed with crisp tap and transition SFX."""
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")
    if fade_out_s < 0 or fade_out_s >= duration_s:
        raise ValueError(f"fade_out_s {fade_out_s} must be in [0, {duration_s})")
    for t_val in (*tap_times_s, *transition_times_s):
        if t_val < 0 or t_val > duration_s:
            raise ValueError(f"SFX timestamp {t_val} out of range [0, {duration_s}]")

    left, right = _synthesize_lofi_bed(duration_s, sample_rate)
    total_samples = len(left)

    # Warm marimba/wood tick SFX (520Hz -> 330Hz damped body, 46ms, soft -21dB blend)
    tap_len = int(0.046 * sample_rate)
    if tap_len > 0:
        dt = np.arange(tap_len, dtype=np.float64) / float(sample_rate)
        tap_freq = 330.0 + 190.0 * np.exp(-dt * 72.0)
        tap_wave = np.sin(2.0 * math.pi * np.cumsum(tap_freq) / float(sample_rate))
        tap_env = np.sin(0.5 * math.pi * np.minimum(dt / 0.003, 1.0)) * np.exp(-dt * 68.0) * 0.115
        tap_sig = tap_wave * tap_env
        for t_tap in tap_times_s:
            idx = int(round(t_tap * sample_rate))
            end = min(total_samples, idx + tap_len)
            if end > idx:
                seg = tap_sig[: end - idx]
                left[idx:end] += seg
                right[idx:end] += seg

    # Soft harmonic studio chime on scene transitions (260ms, no harsh white noise)
    chime_len = int(0.26 * sample_rate)
    if chime_len > 0:
        dt = np.arange(chime_len, dtype=np.float64) / float(sample_rate)
        attack = np.sin(0.5 * math.pi * np.minimum(dt / 0.035, 1.0))
        decay = np.exp(-dt * 11.5)
        chime_env = attack * decay * 0.075
        tone_l = 0.65 * np.sin(2.0 * math.pi * 523.25 * dt) + 0.35 * np.sin(2.0 * math.pi * 659.25 * dt)
        tone_r = 0.65 * np.sin(2.0 * math.pi * 524.00 * dt) + 0.35 * np.sin(2.0 * math.pi * 660.20 * dt)
        chime_l = tone_l * chime_env
        chime_r = tone_r * chime_env
        for t_tr in transition_times_s:
            idx = max(0, int(round(t_tr * sample_rate)))
            end = min(total_samples, idx + chime_len)
            if end > idx:
                left[idx:end] += chime_l[: end - idx]
                right[idx:end] += chime_r[: end - idx]

    return _write_normalized_stereo_wav(output_wav, left, right, sample_rate, fade_out_s=fade_out_s)


def _encode_image_data_uri(path: Path) -> str:
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _build_font_face_css(fonts_dir: Path | None) -> str:
    """Build @font-face rules referencing bundled local Vietnamese BeVietnamPro TTF fonts.

    Purpose:
        Resolve `fonts_dir` (even when passed as a relative path) to absolute file URIs
        for local offline rendering without `ValueError: relative path can't be expressed as a file URI`.
    Args:
        fonts_dir: Directory containing `BeVietnamPro-*.ttf` weight files, or `None`.
    Returns:
        CSS `@font-face` rules string (empty string if `fonts_dir` is `None` or missing).
    """
    if not fonts_dir:
        return ""
    resolved_dir = Path(fonts_dir).resolve()
    if not resolved_dir.is_dir():
        return ""
    specs = (
        ("BeVietnamPro", "BeVietnamPro-Regular.ttf", 400),
        ("BeVietnamPro", "BeVietnamPro-Medium.ttf", 500),
        ("BeVietnamPro", "BeVietnamPro-SemiBold.ttf", 600),
        ("BeVietnamPro", "BeVietnamPro-Bold.ttf", 700),
    )
    rules: list[str] = []
    for family, filename, weight in specs:
        font_path = (resolved_dir / filename).resolve()
        if font_path.is_file():
            rules.append(
                f"@font-face {{ font-family: '{family}'; font-weight: {weight}; "
                f"font-style: normal; src: url('{font_path.as_uri()}') format('truetype'); }}"
            )
    return "\n  ".join(rules)


def build_showcase_html(keyframes_dir: Path, scenes: Sequence[SceneSpec] = SCENES) -> str:
    """Build deterministic HTML5/CSS 3D showcase page driven by window.renderAtTime(t)."""
    validate_keyframes(keyframes_dir, [s.keyframe_name for s in scenes])

    scene_blocks: list[str] = []
    timeline_meta: list[dict[str, object]] = []
    cursor = 0.0
    for s in scenes:
        img_uri = _encode_image_data_uri(keyframes_dir / s.keyframe_name)
        chips_html = "".join(f'<span class="chip" data-chip-idx="{i}">{_nfc(c)}</span>' for i, c in enumerate(s.chips))
        extra_hud = ""
        if s.mode == "profile":
            extra_hud = """
            <div class="opinion-meter">
              <div class="opinion-head">
                <span>Điểm sở thích (opinion)</span>
                <span class="opinion-val" id="opinion-val">0 / 100đ</span>
              </div>
              <div class="opinion-track"><div class="opinion-fill" id="opinion-fill"></div></div>
            </div>
            """
        elif s.mode == "postgis":
            extra_hud = """
            <div class="radius-bar">
              <span class="rad-pill" id="rad-2">2 km</span>
              <span class="rad-arrow">→</span>
              <span class="rad-pill" id="rad-5">5 km</span>
              <span class="rad-arrow">→</span>
              <span class="rad-pill" id="rad-10">10 km</span>
            </div>
            """

        scene_blocks.append(f"""
        <section class="scene" id="scene-{s.index}" data-mode="{_nfc(s.mode)}">
          <div class="stage-3d" id="stage-{s.index}">
            <div class="card-3d" id="card-{s.index}">
              <img src="{img_uri}" alt="{_nfc(s.title)}" />
              <div class="card-sheen"></div>
            </div>
          </div>
          <div class="hud-panel" id="hud-{s.index}">
            <div class="eyebrow">{_nfc(s.eyebrow)}</div>
            <h1 class="title">{_nfc(s.title)}</h1>
            <p class="subtitle">{_nfc(s.subtitle)}</p>
            <div class="chips">{chips_html}</div>
            {extra_hud}
            <div class="badge-row">
              <span class="amber-badge">{_nfc(s.badge)}</span>
            </div>
          </div>
        </section>
        """)
        timeline_meta.append({
            "index": s.index,
            "start": cursor,
            "end": cursor + s.duration_s,
            "duration": s.duration_s,
            "mode": s.mode,
        })
        cursor += s.duration_s

    total_duration = cursor
    meta_json = json.dumps(timeline_meta)

    return f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1920px; height: 1080px; overflow: hidden;
    background: #FAF9F6;
    color: #111816;
    font-family: "Segoe UI", "Inter", Arial, sans-serif;
  }}
  .canvas-root {{
    position: relative; width: 1920px; height: 1080px;
    background: radial-gradient(circle at 75% 25%, #FFFFFF 0%, #FAF9F6 55%, #EFECE5 100%);
  }}
  .top-brand {{
    position: absolute; top: 44px; left: 72px; right: 72px; z-index: 30;
    display: flex; align-items: center; justify-content: space-between;
  }}
  .brand-pill {{
    display: inline-flex; align-items: center; gap: 12px;
    padding: 10px 20px; border-radius: 999px;
    background: rgba(17, 24, 22, 0.94); color: #FAF9F6;
    font-size: 18px; font-weight: 700; letter-spacing: 0.08em;
    box-shadow: 0 12px 30px rgba(17, 24, 22, 0.14);
  }}
  .brand-dot {{
    width: 10px; height: 10px; border-radius: 50%; background: #C88A2E;
  }}
  .progress-wrap {{
    width: 360px; height: 6px; border-radius: 999px;
    background: rgba(17, 24, 22, 0.12); overflow: hidden;
  }}
  .progress-bar {{
    height: 100%; width: 0%; background: linear-gradient(90deg, #111816, #C88A2E);
  }}
  .scene {{
    position: absolute; inset: 0; opacity: 0; pointer-events: none;
    display: flex; align-items: center; justify-content: space-between;
    padding: 120px 80px 80px 80px;
    perspective: 1600px;
  }}
  .hud-panel {{
    width: 44%; z-index: 20;
    background: rgba(255, 255, 255, 0.82);
    backdrop-filter: blur(18px);
    border: 1px solid rgba(207, 203, 194, 0.85);
    border-radius: 28px;
    padding: 42px 44px;
    box-shadow: 0 28px 64px rgba(17, 24, 22, 0.08);
  }}
  .eyebrow {{
    font-size: 16px; font-weight: 700; letter-spacing: 0.12em;
    color: #8A6420; margin-bottom: 16px;
  }}
  .title {{
    font-size: 46px; line-height: 1.18; font-weight: 800;
    color: #111816; margin-bottom: 18px;
  }}
  .subtitle {{
    font-size: 22px; line-height: 1.5; font-weight: 500;
    color: #374151; margin-bottom: 26px;
  }}
  .chips {{
    display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 24px;
  }}
  .chip {{
    padding: 9px 16px; border-radius: 999px;
    background: #F3F1EC; border: 1px solid #DFDBD2;
    font-size: 16px; font-weight: 600; color: #111816;
  }}
  .chip.active {{
    background: #111816; color: #FAF9F6; border-color: #111816;
  }}
  .badge-row {{ display: flex; align-items: center; }}
  .amber-badge {{
    display: inline-flex; align-items: center; gap: 8px;
    padding: 12px 22px; border-radius: 14px;
    background: #C88A2E; color: #FFFFFF;
    font-size: 18px; font-weight: 700; letter-spacing: 0.02em;
    box-shadow: 0 10px 24px rgba(200, 138, 46, 0.28);
  }}
  .stage-3d {{
    width: 52%; height: 680px;
    display: flex; align-items: center; justify-content: center;
    transform-style: preserve-3d;
  }}
  .card-3d {{
    position: relative; width: 100%; height: 540px;
    border-radius: 28px; overflow: hidden;
    border: 2px solid rgba(17, 24, 22, 0.12);
    box-shadow: 0 36px 80px rgba(17, 24, 22, 0.18);
    transform-style: preserve-3d;
    background: #111816;
  }}
  .card-3d img {{
    width: 100%; height: 100%; object-fit: cover; display: block;
  }}
  .card-sheen {{
    position: absolute; inset: 0;
    background: linear-gradient(125deg, rgba(255,255,255,0.22) 0%, rgba(255,255,255,0) 45%);
    pointer-events: none;
  }}
  .opinion-meter {{
    margin-bottom: 22px; padding: 14px 18px; border-radius: 16px;
    background: #F3F1EC; border: 1px solid #DFDBD2;
  }}
  .opinion-head {{
    display: flex; justify-content: space-between; font-size: 16px; font-weight: 700;
    margin-bottom: 10px; color: #111816;
  }}
  .opinion-val {{ color: #8A6420; }}
  .opinion-track {{
    width: 100%; height: 12px; border-radius: 999px; background: #DFDBD2; overflow: hidden;
  }}
  .opinion-fill {{
    height: 100%; width: 0%; border-radius: 999px;
    background: linear-gradient(90deg, #111816, #C88A2E);
  }}
  .radius-bar {{
    display: flex; align-items: center; gap: 10px; margin-bottom: 22px;
  }}
  .rad-pill {{
    padding: 8px 16px; border-radius: 999px; font-size: 16px; font-weight: 700;
    background: #F3F1EC; color: #374151; border: 1px solid #DFDBD2;
  }}
  .rad-pill.on {{
    background: #111816; color: #FAF9F6; border-color: #111816;
  }}
  .rad-arrow {{ color: #C88A2E; font-weight: 800; font-size: 18px; }}
</style>
</head>
<body>
<div class="canvas-root">
  <div class="top-brand">
    <div class="brand-pill"><span class="brand-dot"></span><span>PTC1 · SMART FOOD RECOMMENDATION</span></div>
    <div class="progress-wrap"><div class="progress-bar" id="global-progress"></div></div>
  </div>
  {"".join(scene_blocks)}
</div>
<script>
const SCENES = {meta_json};
const TOTAL = {total_duration};

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutCubic(x) {{ return 1 - Math.pow(1 - clamp(x, 0, 1), 3); }}

window.renderAtTime = function(t) {{
  const gProg = clamp(t / TOTAL, 0, 1) * 100;
  document.getElementById("global-progress").style.width = gProg.toFixed(2) + "%";

  for (const s of SCENES) {{
    const el = document.getElementById("scene-" + s.index);
    const card = document.getElementById("card-" + s.index);
    const hud = document.getElementById("hud-" + s.index);

    const fade = 0.65;
    let alpha = 0;
    if (t >= s.start && t <= s.end) {{
      const inA = clamp((t - s.start) / fade, 0, 1);
      const outA = s.index === SCENES.length ? 1 : clamp((s.end - t) / fade, 0, 1);
      alpha = Math.min(inA, outA);
    }}
    el.style.opacity = alpha.toFixed(4);
    if (alpha <= 0.001) continue;

    const p = clamp((t - s.start) / s.duration, 0, 1);
    const enter = easeOutCubic(clamp((t - s.start) / 1.2, 0, 1));

    const rotY = -9 + p * 12;
    const rotX = 4 - Math.sin(p * Math.PI) * 5;
    const scale = 0.96 + p * 0.07;
    card.style.transform = `rotateY(${{rotY.toFixed(2)}}deg) rotateX(${{rotX.toFixed(2)}}deg) scale(${{scale.toFixed(4)}})`;

    const hudY = (1 - enter) * 28;
    hud.style.transform = `translateY(${{hudY.toFixed(2)}}px)`;

    const chips = el.querySelectorAll(".chip");
    if (chips.length > 0) {{
      const activeIdx = Math.min(chips.length - 1, Math.floor(p * chips.length));
      chips.forEach((c, idx) => c.classList.toggle("active", idx <= activeIdx));
    }}

    if (s.mode === "profile") {{
      const score = Math.round(easeOutCubic(clamp(p * 1.25, 0, 1)) * 100);
      const fill = document.getElementById("opinion-fill");
      const val = document.getElementById("opinion-val");
      if (fill) fill.style.width = score + "%";
      if (val) val.textContent = score + " / 100đ";
    }}

    if (s.mode === "postgis") {{
      const r2 = document.getElementById("rad-2");
      const r5 = document.getElementById("rad-5");
      const r10 = document.getElementById("rad-10");
      if (r2) r2.classList.toggle("on", p >= 0.0);
      if (r5) r5.classList.toggle("on", p >= 0.35);
      if (r10) r10.classList.toggle("on", p >= 0.70);
    }}
  }}
}};
</script>
</body>
</html>
"""


def _safe_json_for_script(payload: object) -> str:
    """Serialize JSON safely for inline <script> blocks without closing tag or line-sep injection."""
    raw = json.dumps(payload, ensure_ascii=False)
    return raw.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def build_product_demo_html(
    captures_dir: Path,
    scenes: Sequence[DemoSceneSpec] = DEMO_SCENES,
    fonts_dir: Path | None = None,
) -> tuple[str, list[float], list[float]]:
    """Build deterministic CSS-3D Studio HTML stage backed by real captured Flutter Web frames."""
    if not scenes:
        raise ValueError("scenes must not be empty")
    for s in scenes:
        validate_demo_scene(s)

    required_keys = tuple(dict.fromkeys(s.capture_key for s in scenes if s.capture_key))
    manifest = validate_capture_manifest(captures_dir, required_keys)
    manifest_scenes = manifest["scenes"]

    font_css = _build_font_face_css(fonts_dir)

    timeline_meta: list[dict[str, object]] = []
    hud_blocks: list[str] = []
    tap_times_global: list[float] = []
    transition_times_global: list[float] = []

    def _safe_scene_frame_uri(scene_key: str, preferred_idx: int) -> str:
        info = manifest_scenes.get(scene_key)
        if not info:
            return ""
        cnt = max(1, int(info.get("frame_count", 1)))
        idx = min(cnt - 1, max(0, preferred_idx))
        return (captures_dir / scene_key / f"frame_{idx:04d}.jpg").resolve().as_uri()

    wing_left_uri = (
        _safe_scene_frame_uri("scene_5_detail", 222)
        or _safe_scene_frame_uri("scene_4_explore", 45)
        or _safe_scene_frame_uri(next((k for k in manifest_scenes), ""), 0)
    )
    wing_right_uri = (
        _safe_scene_frame_uri("scene_7_map", 375)
        or _safe_scene_frame_uri(next((k for k in manifest_scenes), ""), 0)
    )

    cursor = 0.0
    for idx, s in enumerate(scenes):
        if idx > 0:
            transition_times_global.append(cursor)

        capture_info = manifest_scenes[s.capture_key] if s.capture_key else None
        frame_count = int(capture_info["frame_count"]) if capture_info else 1
        frame_base_uri = (captures_dir / s.capture_key).resolve().as_uri() if s.capture_key else ""
        taps = [] if s.freeze_frame is not None else (list(capture_info.get("tap_events", [])) if capture_info else [])
        tap_times_global.extend(
            select_sfx_tap_times(
                taps,
                scene_start_s=cursor,
                scene_duration_s=s.duration_s,
                min_gap_s=1.40,
                max_per_scene=4,
            )
        )

        chips_html = "".join(
            f'<span class="chip" data-chip-idx="{ci}">{_nfc(chip)}</span>'
            for ci, chip in enumerate(s.chips)
        )
        proof_stage_html = ""
        if s.proof_phases:
            phase_blocks: list[str] = []
            for pi, phase in enumerate(s.proof_phases):
                items_html = "".join(
                    f'<div class="proof-item proof-accent-{_nfc(item.accent)}">'
                    f'<span class="proof-item-label">{_nfc(item.label)}</span>'
                    f'<span class="proof-item-value">{_nfc(item.value)}</span>'
                    f'</div>'
                    for item in phase.items
                )
                active_cls = " is-active" if pi == 0 else ""
                phase_blocks.append(
                    f'<div class="proof-phase proof-kind-{_nfc(phase.kind)}{active_cls}" '
                    f'id="proof-{s.index}-{pi}" data-phase-idx="{pi}">'
                    f'<div class="proof-kicker">{_nfc(phase.kicker)}</div>'
                    f'<div class="proof-headline">{_nfc(phase.headline)}</div>'
                    f'<div class="proof-items">{items_html}</div>'
                    f'</div>'
                )
            proof_stage_html = f'<div class="proof-stage" id="proof-stage-{s.index}">{"".join(phase_blocks)}</div>'

        side_class = f"hud-side-{s.hud_side}"
        if s.hud_side == "bottom":
            hud_blocks.append(f"""
            <div class="hud-card {side_class}" id="hud-{s.index}" data-mode="{_nfc(s.mode)}">
              <div class="outro-row">
                <div class="outro-text">
                  <div class="eyebrow">{_nfc(s.eyebrow)}</div>
                  <h1 class="title outro-title">{_nfc(s.title)}</h1>
                  <p class="subtitle outro-sub">{_nfc(s.subtitle)}</p>
                </div>
                <div class="outro-cta">
                  <span class="amber-badge"><span class="badge-dot"></span>{_nfc(s.badge)}</span>
                </div>
              </div>
            </div>
            """)
        else:
            hud_blocks.append(f"""
            <div class="hud-card {side_class}" id="hud-{s.index}" data-mode="{_nfc(s.mode)}">
              <div class="eyebrow">{_nfc(s.eyebrow)}</div>
              <h1 class="title">{_nfc(s.title)}</h1>
              <p class="subtitle">{_nfc(s.subtitle)}</p>
              {proof_stage_html}
              <div class="chips">{chips_html}</div>
              <div class="badge-row">
                <span class="amber-badge" id="badge-{s.index}"><span class="badge-dot"></span>{_nfc(s.badge)}</span>
              </div>
            </div>
            """)

        timeline_meta.append({
            "index": s.index,
            "start": cursor,
            "end": cursor + s.duration_s,
            "duration": s.duration_s,
            "mode": s.mode,
            "hudSide": s.hud_side,
            "calloutText": unicodedata.normalize("NFC", s.callout_text),
            "calloutYPct": s.callout_y_pct,
            "proofPhases": [
                {
                    "idx": pi,
                    "start": phase.start_s,
                    "end": phase.end_s,
                    "chipIndex": phase.chip_index,
                    "showBadge": phase.show_badge,
                }
                for pi, phase in enumerate(s.proof_phases)
            ],
            "callouts": [
                {
                    "start": cue.start_s,
                    "end": cue.end_s,
                    "text": unicodedata.normalize("NFC", cue.text),
                    "yPct": cue.y_pct,
                    "focus": (
                        {
                            "x": cue.focus.x,
                            "y": cue.focus.y,
                            "w": cue.focus.w,
                            "h": cue.focus.h,
                            "shape": cue.focus.shape,
                            "zoom": cue.focus.zoom,
                            "loupeSide": cue.focus.loupe_side,
                            "showLoupe": cue.focus.show_loupe,
                        }
                        if cue.focus is not None
                        else None
                    ),
                }
                for cue in s.effective_callouts
            ],
            "fadeOutS": s.fade_out_s,
            "crossfadeS": s.crossfade_s,
            "freezeFrame": s.freeze_frame,
            "frameCount": frame_count,
            "frameBaseUri": frame_base_uri,
            "taps": taps,
            "camera": [
                {
                    "t": p.t_norm,
                    "x": p.x,
                    "y": p.y,
                    "z": p.z,
                    "rx": p.rot_x,
                    "ry": p.rot_y,
                    "rz": p.rot_z,
                    "s": p.scale,
                }
                for p in s.camera_path
            ],
        })
        cursor += s.duration_s

    total_duration = cursor
    meta_json = _safe_json_for_script(timeline_meta)
    raw_clock = manifest.get("clock_hhmm")
    clock_label = _nfc(raw_clock.strip()) if isinstance(raw_clock, str) and raw_clock.strip() else "19:30"

    status_bar_html = f"""
          <div class="ios-status-bar">
            <span class="sb-time">{clock_label}</span>
            <div class="dynamic-island"></div>
            <div class="sb-icons">
              <svg width="16" height="11" viewBox="0 0 16 11" fill="none">
                <rect x="0" y="7" width="2.6" height="4" rx="0.8" fill="#111816"/>
                <rect x="4" y="5" width="2.6" height="6" rx="0.8" fill="#111816"/>
                <rect x="8" y="2.5" width="2.6" height="8.5" rx="0.8" fill="#111816"/>
                <rect x="12" y="0" width="2.6" height="11" rx="0.8" fill="#111816"/>
              </svg>
              <svg width="22" height="11" viewBox="0 0 22 11" fill="none">
                <rect x="0.7" y="0.7" width="18" height="9.6" rx="2.6" stroke="#111816" stroke-width="1.3"/>
                <rect x="2.6" y="2.6" width="13.8" height="5.8" rx="1.2" fill="#111816"/>
                <rect x="19.6" y="3.5" width="1.8" height="4" rx="0.8" fill="#111816"/>
              </svg>
            </div>
          </div>
    """

    html_doc = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8" />
<style>
  {font_css}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1920px; height: 1080px; overflow: hidden;
    background: #FAF9F6;
    color: #111816;
    font-family: 'BeVietnamPro', 'Segoe UI', Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .studio {{
    position: relative; width: 1920px; height: 1080px;
    background: radial-gradient(circle at 50% 38%, #FFFFFF 0%, #FAF9F6 56%, #EAE4DA 100%);
    overflow: hidden;
  }}
  .studio-grid {{
    position: absolute; inset: 0; pointer-events: none; opacity: 0.24;
    background-image:
      linear-gradient(to right, rgba(17, 24, 22, 0.05) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(17, 24, 22, 0.05) 1px, transparent 1px);
    background-size: 72px 72px;
    mask-image: radial-gradient(circle at 50% 50%, black 26%, transparent 80%);
  }}
  .softbox {{
    position: absolute; pointer-events: none; border-radius: 50%;
  }}
  .softbox-key {{
    width: 980px; height: 620px; left: -210px; top: -180px;
    background: radial-gradient(ellipse at center, rgba(255,255,255,0.92), rgba(255,255,255,0.18) 52%, transparent 74%);
    transform: rotate(-18deg);
  }}
  .softbox-amber {{
    width: 820px; height: 820px; right: 70px; top: 100px;
    background: radial-gradient(circle at center, rgba(200,138,46,0.12), rgba(200,138,46,0.03) 48%, transparent 72%);
  }}
  .top-bar {{
    position: absolute; top: 36px; left: 72px; right: 72px; z-index: 40;
    display: flex; align-items: center; justify-content: space-between;
  }}
  .brand-pill {{
    display: inline-flex; align-items: center; gap: 12px;
    padding: 11px 22px; border-radius: 999px;
    background: #111816; color: #FAF9F6;
    font-size: 15.5px; font-weight: 700; letter-spacing: 0.06em;
    box-shadow: 0 14px 30px rgba(17, 24, 22, 0.14);
  }}
  .brand-dot {{
    width: 10px; height: 10px; border-radius: 50%; background: #C88A2E;
  }}
  .scene-counter {{
    display: flex; align-items: center; gap: 16px;
  }}
  .step-label {{
    font-size: 14px; font-weight: 700; letter-spacing: 0.08em; color: #374151;
  }}
  .progress-wrap {{
    width: 300px; height: 6px; border-radius: 999px;
    background: rgba(17, 24, 22, 0.10); overflow: hidden;
  }}
  .progress-bar {{
    height: 100%; width: 0%; background: linear-gradient(90deg, #111816, #C88A2E);
  }}

  /* Alternating HUD stage (Left / Right / Bottom Outro) */
  .hud-stage {{
    position: absolute; inset: 0; z-index: 30; pointer-events: none;
  }}
  .hud-card {{
    position: absolute; opacity: 0;
    background: rgba(255, 255, 255, 0.92);
    backdrop-filter: blur(20px);
    border: 1px solid rgba(221, 216, 206, 0.95);
    border-radius: 28px;
    padding: 28px 32px;
    box-shadow: 0 32px 70px rgba(17, 24, 22, 0.08);
    will-change: transform, opacity;
  }}
  .hud-side-left {{
    left: 60px; top: 50%; width: 576px; margin-top: -284px;
  }}
  .hud-side-right {{
    right: 60px; top: 50%; width: 576px; margin-top: -284px;
  }}
  .hud-side-bottom {{
    left: 50%; bottom: 44px; width: 1220px; margin-left: -610px;
    padding: 28px 40px; border-radius: 26px;
  }}
  .outro-row {{
    display: flex; align-items: center; justify-content: space-between; gap: 32px;
  }}
  .outro-title {{
    font-size: 36px !important; margin-bottom: 8px !important;
  }}
  .outro-sub {{
    font-size: 18px !important; margin-bottom: 0 !important;
  }}
  .eyebrow {{
    font-size: 13px; font-weight: 700; letter-spacing: 0.12em;
    color: #8A6420; margin-bottom: 10px;
  }}
  .title {{
    font-family: 'BeVietnamPro', sans-serif;
    font-size: 35px; line-height: 1.16; font-weight: 700;
    color: #111816; margin-bottom: 11px; letter-spacing: -0.02em;
  }}
  .subtitle {{
    font-size: 16.5px; line-height: 1.44; font-weight: 500;
    color: #374151; margin-bottom: 16px;
  }}
  .proof-stage {{
    position: relative;
    height: 156px;
    margin-bottom: 16px;
    border-radius: 20px;
    background: #F6F4EE;
    border: 1px solid #E3DED3;
    overflow: hidden;
  }}
  .proof-phase {{
    position: absolute;
    inset: 0;
    padding: 15px 16px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    opacity: 0;
    transform: translate3d(0, 8px, 0);
    will-change: transform, opacity;
  }}
  .proof-kicker {{
    font-size: 11.5px;
    font-weight: 800;
    letter-spacing: 0.10em;
    color: #8A6420;
  }}
  .proof-headline {{
    font-family: 'BeVietnamPro', sans-serif;
    font-size: 18px;
    font-weight: 700;
    line-height: 1.24;
    color: #111816;
  }}
  .proof-items {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 9px;
  }}
  .proof-item {{
    display: flex;
    flex-direction: column;
    gap: 3px;
    padding: 9px 9px;
    border-radius: 13px;
    background: #FFFFFF;
    border: 1px solid #E4DFD4;
    min-width: 0;
  }}
  .proof-item-label {{
    font-size: 11px;
    font-weight: 700;
    color: #6B7280;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .proof-item-value {{
    font-family: 'BeVietnamPro', sans-serif;
    font-size: 14px;
    font-weight: 700;
    color: #111816;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .proof-accent-amber {{
    background: #FFF8EC;
    border-color: rgba(200, 138, 46, 0.55);
  }}
  .proof-accent-amber .proof-item-value {{
    color: #8A5A10;
  }}
  .proof-accent-green {{
    background: #F0F7F2;
    border-color: rgba(63, 91, 69, 0.35);
  }}
  .proof-accent-green .proof-item-value {{
    color: #254D32;
  }}
  .proof-accent-dark {{
    background: #111816;
    border-color: #111816;
  }}
  .proof-accent-dark .proof-item-label {{
    color: rgba(250, 249, 246, 0.72);
  }}
  .proof-accent-dark .proof-item-value {{
    color: #FAF9F6;
  }}
  .proof-accent-strike {{
    background: #FEF2F2;
    border-color: rgba(140, 47, 57, 0.38);
  }}
  .proof-accent-strike .proof-item-label {{
    text-decoration: line-through;
    color: #8C2F39;
  }}
  .proof-accent-strike .proof-item-value {{
    color: #8C2F39;
  }}
  .chips {{
    display: flex; flex-wrap: wrap; gap: 9px; margin-bottom: 18px;
  }}
  .chip {{
    padding: 7px 14px; border-radius: 999px;
    background: #F3F1EC; border: 1px solid #DFDBD2;
    font-size: 14px; font-weight: 600; color: #111816;
  }}
  .chip.active {{
    background: #111816; color: #FAF9F6; border-color: #111816;
    box-shadow: 0 8px 18px rgba(17, 24, 22, 0.14);
  }}
  .badge-row {{ display: flex; align-items: center; }}
  .amber-badge {{
    display: inline-flex; align-items: center; gap: 10px;
    padding: 11px 20px; border-radius: 14px;
    background: #C88A2E; color: #FFFFFF;
    font-size: 16px; font-weight: 700; letter-spacing: 0.01em;
    box-shadow: 0 12px 26px rgba(200, 138, 46, 0.28);
    white-space: nowrap;
    transform-origin: left center;
  }}
  .amber-badge.payoff {{
    background: #111816;
    color: #FAF9F6;
    border: 1.5px solid #C88A2E;
    box-shadow: 0 14px 28px rgba(17, 24, 22, 0.22);
  }}
  .amber-badge.payoff .badge-dot {{
    background: #C88A2E;
  }}
  .badge-dot {{
    width: 8px; height: 8px; border-radius: 50%; background: #FFFFFF;
  }}

  /* 3D Studio Phone Stage */
  .camera-world {{
    position: absolute; inset: 0;
    display: flex; align-items: center; justify-content: center;
    perspective: 1850px;
    perspective-origin: 50% 48%;
    pointer-events: none;
  }}
  .phone-shadow-ambient {{
    position: absolute; width: 480px; height: 96px;
    bottom: 58px; left: 50%; margin-left: -240px;
    border-radius: 50%;
    background: radial-gradient(ellipse at center, rgba(17, 24, 22, 0.22), rgba(17, 24, 22, 0.06) 52%, transparent 74%);
    filter: blur(18px);
  }}
  .phone-rig, .wing-phone {{
    position: absolute;
    width: 416px; height: 908px;
    transform-style: preserve-3d;
    will-change: transform, opacity;
    backface-visibility: hidden;
  }}
  .wing-phone {{
    opacity: 0;
  }}
  .phone-backplate {{
    position: absolute; inset: 0;
    border-radius: 58px;
    background: linear-gradient(135deg, #1F2A26 0%, #0D1210 55%, #2A3531 100%);
    transform: translateZ(-16px);
    box-shadow: 0 40px 90px rgba(17, 24, 22, 0.24);
  }}
  .phone-midplate {{
    position: absolute; inset: 1px;
    border-radius: 57px;
    background: linear-gradient(90deg, #3A433F 0%, #161E1B 50%, #444D49 100%);
    transform: translateZ(-8px);
  }}
  .side-btn {{
    position: absolute; width: 4px; border-radius: 3px;
    background: linear-gradient(180deg, #7A827E, #2C3431, #7A827E);
    transform: translateZ(-5px);
  }}
  .btn-power {{ right: -4px; top: 238px; height: 82px; }}
  .btn-vol-up {{ left: -4px; top: 196px; height: 52px; }}
  .btn-vol-dn {{ left: -4px; top: 264px; height: 52px; }}

  .phone-body {{
    position: relative; width: 416px; height: 908px;
    border-radius: 58px; padding: 13px;
    background: linear-gradient(
      125deg,
      #5B635F 0%,
      #1E2623 18%,
      #111816 52%,
      #333D39 78%,
      #6B726E 100%
    );
    box-shadow:
      inset 0 0 0 1.5px rgba(255, 255, 255, 0.22),
      inset 0 0 0 4px rgba(9, 14, 12, 0.92),
      0 28px 65px rgba(17, 24, 22, 0.22);
    transform-style: preserve-3d;
  }}
  .phone-screen {{
    position: relative; width: 390px; height: 882px;
    border-radius: 46px; overflow: hidden;
    background: #FAFAF8;
    display: flex; flex-direction: column;
    box-shadow: inset 0 0 0 1px rgba(17, 24, 22, 0.12);
  }}
  .ios-status-bar {{
    position: relative; width: 390px; height: 38px; flex: 0 0 38px;
    background: #FAFAF8;
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 24px;
    z-index: 16;
  }}
  .sb-time {{
    font-size: 13.5px; font-weight: 700; color: #111816; letter-spacing: 0.01em;
  }}
  .sb-icons {{
    display: flex; align-items: center; gap: 6px;
  }}
  .dynamic-island {{
    position: absolute; top: 8px; left: 50%; transform: translateX(-50%);
    width: 88px; height: 22px; border-radius: 999px;
    background: #090E0C;
    box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.08);
  }}
  .app-viewport {{
    position: relative; width: 390px; height: 844px; flex: 1 1 auto;
    overflow: hidden; background: #FAFAF8;
  }}
  .app-viewport img {{
    width: 390px; height: 844px; display: block; object-fit: cover;
  }}
  .app-viewport img.screen-layer {{
    position: absolute; left: 0; top: 0;
  }}
  #screen-under {{
    z-index: 1; opacity: 0;
  }}
  #screen-img {{
    position: relative; z-index: 2; opacity: 1;
  }}
  .touch-indicator {{
    position: absolute; width: 52px; height: 52px;
    margin-left: -26px; margin-top: -26px;
    border-radius: 50%;
    pointer-events: none; z-index: 18; opacity: 0;
  }}
  .touch-ring {{
    position: absolute; inset: 0; border-radius: 50%;
    border: 2.5px solid #C88A2E;
    background: rgba(200, 138, 46, 0.16);
  }}
  .touch-core {{
    position: absolute; left: 50%; top: 50%;
    width: 14px; height: 14px; margin-left: -7px; margin-top: -7px;
    border-radius: 50%;
    background: rgba(200, 138, 46, 0.92);
    box-shadow: 0 0 10px rgba(200, 138, 46, 0.45);
  }}
  .glass-glare {{
    position: absolute; inset: 0; pointer-events: none; z-index: 20;
    background: linear-gradient(
      122deg,
      rgba(255, 255, 255, 0.20) 0%,
      rgba(255, 255, 255, 0.04) 26%,
      transparent 48%,
      rgba(255, 255, 255, 0.03) 85%
    );
  }}
  .floating-callout {{
    position: absolute; z-index: 28; opacity: 0;
    display: inline-flex; align-items: center; gap: 10px;
    padding: 11px 18px; border-radius: 999px;
    background: rgba(17, 24, 22, 0.94); color: #FAF9F6;
    border: 1.5px solid rgba(200, 138, 46, 0.78);
    font-size: 14.5px; font-weight: 700; letter-spacing: 0.01em;
    box-shadow: 0 18px 36px rgba(17, 24, 22, 0.20);
    white-space: nowrap;
    transform: translateY(-50%) translateZ(36px);
  }}
  .floating-callout.callout-left::after {{
    content: "";
    position: absolute; right: -20px; top: 50%;
    width: 18px; height: 2px; margin-top: -1px;
    background: linear-gradient(90deg, rgba(200, 138, 46, 0.95), rgba(200, 138, 46, 0.25));
  }}
  .floating-callout.callout-right::before {{
    content: "";
    position: absolute; left: -20px; top: 50%;
    width: 18px; height: 2px; margin-top: -1px;
    background: linear-gradient(270deg, rgba(200, 138, 46, 0.95), rgba(200, 138, 46, 0.25));
  }}
  .callout-dot {{
    width: 9px; height: 9px; border-radius: 50%; background: #C88A2E; flex-shrink: 0;
  }}
  .focus-overlay {{
    position: absolute; inset: 0; width: 390px; height: 844px;
    pointer-events: none; z-index: 16; opacity: 0;
  }}
  .connector-overlay {{
    position: absolute; inset: 0; width: 1920px; height: 1080px;
    pointer-events: none; z-index: 34; opacity: 0;
  }}
  .magnifier-loupe {{
    position: absolute; z-index: 36; opacity: 0; pointer-events: none;
    box-sizing: border-box;
    width: max-content;
    max-width: var(--loupe-max-w, 450px);
    min-width: 0;
    border-radius: 20px; overflow: hidden;
    background: #FAF9F6;
    border: 2px solid #C88A2E;
    box-shadow: 0 26px 60px rgba(17, 24, 22, 0.24), 0 0 0 1px rgba(255, 255, 255, 0.72) inset;
    transform-origin: center center;
    will-change: transform, opacity;
  }}
  .loupe-header {{
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 10px 14px;
    min-width: 0;
    background: #111816; color: #FAF9F6;
    border-bottom: 1.5px solid rgba(200, 138, 46, 0.45);
  }}
  .loupe-title-wrap {{
    display: flex; align-items: center; gap: 8px;
    min-width: 0; max-width: 100%;
    overflow: hidden; text-overflow: ellipsis;
    font-size: 13.5px; font-weight: 700; letter-spacing: 0.01em;
    white-space: nowrap;
  }}
  #loupe-label {{
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }}
  .loupe-zoom-tag {{
    padding: 2px 8px; border-radius: 999px;
    background: rgba(200, 138, 46, 0.22); color: #F5C26B;
    border: 1px solid rgba(200, 138, 46, 0.48);
    font-size: 11.5px; font-weight: 800; flex-shrink: 0;
  }}
  .loupe-body {{
    padding: 8px; background: #FAF9F6;
    display: flex; align-items: center; justify-content: center;
  }}
  .loupe-viewport {{
    position: relative; overflow: hidden;
    border-radius: 12px; background: #FFFFFF;
    border: 1px solid rgba(17, 24, 22, 0.12);
    box-shadow: inset 0 0 0 1px rgba(200, 138, 46, 0.22);
  }}
  #loupe-img {{
    position: absolute; left: 0; top: 0; max-width: none;
    transform-origin: 0 0; display: block;
  }}
  .fade-veil {{
    position: absolute; inset: 0; z-index: 60; pointer-events: none;
    background: #111816; opacity: 0;
  }}
</style>
</head>
<body>
<div class="studio">
  <div class="studio-grid"></div>
  <div class="softbox softbox-key"></div>
  <div class="softbox softbox-amber"></div>

  <div class="top-bar">
    <div class="brand-pill"><span class="brand-dot"></span><span>PTC1 · GỢI Ý ẨM THỰC THÔNG MINH</span></div>
    <div class="scene-counter">
      <span class="step-label" id="step-label">01 / 05</span>
      <div class="progress-wrap"><div class="progress-bar" id="global-progress"></div></div>
    </div>
  </div>

  <div class="hud-stage">
    {"".join(hud_blocks)}
  </div>

  <div class="camera-world">
    <div class="phone-shadow-ambient" id="phone-shadow"></div>

    <!-- Wing phones for Outro 3-Phone Studio Fan-out -->
    <div class="wing-phone" id="wing-left">
      <div class="phone-backplate"></div>
      <div class="phone-body">
        <div class="phone-screen">
          {status_bar_html}
          <div class="app-viewport">
            <img src="{wing_left_uri}" alt="Khám phá PTC1" />
          </div>
          <div class="glass-glare"></div>
        </div>
      </div>
    </div>

    <div class="wing-phone" id="wing-right">
      <div class="phone-backplate"></div>
      <div class="phone-body">
        <div class="phone-screen">
          {status_bar_html}
          <div class="app-viewport">
            <img src="{wing_right_uri}" alt="Bản đồ PTC1" />
          </div>
          <div class="glass-glare"></div>
        </div>
      </div>
    </div>

    <!-- Primary 3D Phone Rig -->
    <div class="phone-rig" id="phone-rig">
      <div class="phone-backplate"></div>
      <div class="phone-midplate"></div>
      <div class="side-btn btn-power"></div>
      <div class="side-btn btn-vol-up"></div>
      <div class="side-btn btn-vol-dn"></div>
      <div class="phone-body">
        <div class="phone-screen">
          {status_bar_html}
          <div class="app-viewport">
            <img id="screen-under" class="screen-layer" alt="" />
            <img id="screen-img" class="screen-layer" alt="PTC1 App Screen" />
            <svg class="focus-overlay" id="focus-overlay" viewBox="0 0 390 844">
              <defs>
                <mask id="spotlight-mask">
                  <rect x="0" y="0" width="390" height="844" fill="white" />
                  <rect id="spotlight-cutout" x="0" y="0" width="0" height="0" rx="0" ry="0" fill="black" />
                </mask>
              </defs>
              <rect x="0" y="0" width="390" height="844" fill="rgba(17, 24, 22, {FOCUS_DIM_ALPHA:.2f})" mask="url(#spotlight-mask)" />
              <rect id="focus-ring-halo" x="0" y="0" width="0" height="0" rx="0" ry="0" fill="none" stroke="rgba(200, 138, 46, 0.34)" stroke-width="7" />
              <rect id="focus-ring" x="0" y="0" width="0" height="0" rx="0" ry="0" fill="rgba(200, 138, 46, 0.04)" stroke="#C88A2E" stroke-width="2.6" />
            </svg>
            <div id="focus-anchor" style="position:absolute; width:0; height:0; pointer-events:none;"></div>
            <div class="touch-indicator" id="touch-indicator">
              <div class="touch-ring"></div>
              <div class="touch-core"></div>
            </div>
          </div>
          <div class="glass-glare" id="glass-glare"></div>
        </div>
      </div>
      <div class="floating-callout" id="floating-callout">
        <span class="callout-dot"></span>
        <span id="callout-label"></span>
      </div>
    </div>
  </div>
  <svg class="connector-overlay" id="connector-overlay" viewBox="0 0 1920 1080">
    <path id="connector-glow" d="" fill="none" stroke="rgba(200, 138, 46, 0.25)" stroke-width="6" stroke-linecap="round" />
    <path id="connector-path" d="" fill="none" stroke="#C88A2E" stroke-width="2.4" stroke-linecap="round" />
    <circle id="connector-dot" cx="0" cy="0" r="5" fill="#C88A2E" stroke="#FAF9F6" stroke-width="2" />
  </svg>
  <div class="magnifier-loupe" id="magnifier-loupe">
    <div class="loupe-header">
      <div class="loupe-title-wrap">
        <span class="callout-dot"></span>
        <span id="loupe-label"></span>
      </div>
      <span class="loupe-zoom-tag" id="loupe-zoom-tag"></span>
    </div>
    <div class="loupe-body">
      <div class="loupe-viewport" id="loupe-viewport">
        <img id="loupe-img" alt="Zoomed detail" />
      </div>
    </div>
  </div>
  <div class="fade-veil" id="fade-veil"></div>
</div>

<script>
const SCENES = {meta_json};
const TOTAL = {total_duration};

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function lerp(a, b, t) {{ return a + (b - a) * t; }}
function easeInOutCubic(x) {{
  const t = clamp(x, 0, 1);
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}}
function easeOutCubic(x) {{
  return 1 - Math.pow(1 - clamp(x, 0, 1), 3);
}}
function smoothstep(x) {{
  const u = clamp(x, 0, 1);
  return u * u * (3 - 2 * u);
}}

function sampleCamera(path, p) {{
  if (path.length === 1) return path[0];
  for (let i = 0; i < path.length - 1; i++) {{
    const a = path[i];
    const b = path[i + 1];
    if (p <= b.t || i === path.length - 2) {{
      const span = Math.max(0.0001, b.t - a.t);
      const u = easeInOutCubic((p - a.t) / span);
      return {{
        x: lerp(a.x, b.x, u),
        y: lerp(a.y, b.y, u),
        z: lerp(a.z, b.z, u),
        rx: lerp(a.rx, b.rx, u),
        ry: lerp(a.ry, b.ry, u),
        rz: lerp(a.rz, b.rz, u),
        s: lerp(a.s, b.s, u),
      }};
    }}
  }}
  return path[path.length - 1];
}}

function pad4(n) {{ return String(n).padStart(4, "0"); }}

let lastSrc = "";
let lastUnderSrc = "";

window.renderAtTime = async function(t) {{
  const safeT = clamp(t, 0, TOTAL);
  document.getElementById("global-progress").style.width = ((safeT / TOTAL) * 100).toFixed(2) + "%";

  let activeSceneIdx = 0;
  for (let i = 0; i < SCENES.length; i++) {{
    const s = SCENES[i];
    if (safeT >= s.start && safeT <= s.end) {{
      activeSceneIdx = i;
      break;
    }}
  }}
  const activeScene = SCENES[activeSceneIdx];

  document.getElementById("step-label").textContent = String(activeScene.index).padStart(2, "0") + " / " + String(SCENES.length).padStart(2, "0");

  for (const s of SCENES) {{
    const hud = document.getElementById("hud-" + s.index);
    const fade = 0.50;
    // Ở Cảnh Outro (hudSide === "bottom"), trễ 0.56s đúng thời điểm máy chính đã thu nhỏ lên y=-112 (p=0.10 -> 0.55s)
    const inDelay = s.hudSide === "bottom" ? 0.56 : 0.0;
    let alpha = 0;
    if (safeT >= s.start + inDelay && safeT <= s.end) {{
      const inA = clamp((safeT - (s.start + inDelay)) / fade, 0, 1);
      const outA = s.index === SCENES.length ? 1 : clamp((s.end - safeT) / fade, 0, 1);
      alpha = Math.min(inA, outA);
    }}
    hud.style.opacity = alpha.toFixed(4);
    if (alpha > 0.001) {{
      const sLocal = clamp(safeT - s.start, 0, s.duration);
      const p = clamp(sLocal / s.duration, 0, 1);
      const enter = easeOutCubic(clamp((safeT - (s.start + inDelay)) / 0.65, 0, 1));
      const slideX = s.hudSide === "left" ? -(1 - enter) * 24 : (s.hudSide === "right" ? (1 - enter) * 24 : 0);
      const slideY = s.hudSide === "bottom" ? (1 - enter) * 24 : (1 - enter) * 12;
      hud.style.transform = `translate3d(${{slideX.toFixed(1)}}px, ${{slideY.toFixed(1)}}px, 0)`;

      const proofs = s.proofPhases || [];
      let activeProof = null;
      for (const ph of proofs) {{
        if (sLocal >= ph.start && (sLocal < ph.end || ph.idx === proofs.length - 1)) {{
          activeProof = ph;
          break;
        }}
      }}
      const phaseEls = hud.querySelectorAll(".proof-phase");
      phaseEls.forEach((el, pi) => {{
        const ph = proofs[pi];
        if (!ph || !activeProof || ph.idx !== activeProof.idx) {{
          el.style.opacity = "0";
          el.style.transform = "translate3d(0, 8px, 0)";
        }} else {{
          const phIn = easeOutCubic(clamp((sLocal - ph.start) / 0.24, 0, 1));
          el.style.opacity = phIn.toFixed(3);
          el.style.transform = `translate3d(0, ${{(1 - phIn) * 8}}px, 0)`;
          // Khóa chặt không cho bất kỳ ô giá trị .proof-item-value nào bị cắt "..." trên khung 1080p
          if (phIn > 0.95) {{
            el.querySelectorAll(".proof-item-value").forEach((valEl) => {{
              if (valEl.scrollWidth > valEl.clientWidth + 1) {{
                window.__layoutViolations = window.__layoutViolations || [];
                window.__layoutViolations.push({{
                  t: Number(safeT.toFixed(3)),
                  scene: s.index,
                  cue: "proof_item_ellipsis_overflow",
                  text: valEl.textContent,
                  scrollW: valEl.scrollWidth,
                  clientW: valEl.clientWidth,
                }});
              }}
            }});
          }}
        }}
      }});

      const chips = hud.querySelectorAll(".chip");
      if (chips.length > 0) {{
        const activeIdx = activeProof ? Math.min(chips.length - 1, activeProof.chipIndex) : Math.min(chips.length - 1, Math.floor(p * chips.length));
        chips.forEach((c, idx) => c.classList.toggle("active", idx <= activeIdx));
      }}
      const badgeEl = document.getElementById("badge-" + s.index);
      if (badgeEl) {{
        badgeEl.classList.toggle("payoff", Boolean(activeProof && activeProof.showBadge));
      }}
    }}
  }}

  const localT = clamp(safeT - activeScene.start, 0, activeScene.duration);
  const p = clamp(localT / activeScene.duration, 0, 1);
  const cam = sampleCamera(activeScene.camera, p);
  const floatY = Math.sin(safeT * 1.45) * 3.5;
  const xfDur = activeScene.crossfadeS || 0;
  const inCrossfade = activeSceneIdx > 0 && xfDur > 0 && localT < xfDur;
  const turnBump = (inCrossfade && activeScene.mode !== "outro")
    ? Math.sin(Math.PI * clamp(localT / xfDur, 0, 1)) * -1.8
    : 0.0;
  const effRy = cam.ry + turnBump;

  const rig = document.getElementById("phone-rig");
  rig.style.transform =
    `translate3d(${{cam.x.toFixed(2)}}px, ${{(cam.y + floatY).toFixed(2)}}px, ${{cam.z.toFixed(2)}}px) ` +
    `rotateX(${{cam.rx.toFixed(2)}}deg) rotateY(${{effRy.toFixed(2)}}deg) rotateZ(${{cam.rz.toFixed(2)}}deg) ` +
    `scale(${{cam.s.toFixed(4)}})`;

  const shadow = document.getElementById("phone-shadow");
  shadow.style.transform = `translate3d(${{(cam.x * 0.92).toFixed(1)}}px, 0, 0) scale(${{(0.92 + (1 - cam.s) * 0.45).toFixed(3)}})`;

  const glare = document.getElementById("glass-glare");
  const glareShift = effRy * 1.5;
  glare.style.background = `linear-gradient(${{(122 + glareShift).toFixed(1)}}deg, rgba(255,255,255,0.20) 0%, rgba(255,255,255,0.04) 26%, transparent 48%, rgba(255,255,255,0.03) 85%)`;

  // Dual-layer screen crossfade: keep #screen-under at opacity=1 during crossfade so #FAFAF8 never bleeds through
  const img = document.getElementById("screen-img");
  const underImg = document.getElementById("screen-under");
  const loupeImg = document.getElementById("loupe-img");
  const decodes = [];
  let needPaintFlush = false;

  if (inCrossfade) {{
    const prevScene = SCENES[activeSceneIdx - 1];
    if (prevScene && prevScene.frameBaseUri) {{
      const prevIdx = prevScene.freezeFrame !== null && prevScene.freezeFrame !== undefined
        ? Math.min(prevScene.frameCount - 1, Math.max(0, prevScene.freezeFrame))
        : Math.max(0, prevScene.frameCount - 1);
      const nextUnderSrc = prevScene.frameBaseUri + "/frame_" + pad4(prevIdx) + ".jpg";
      if (nextUnderSrc !== lastUnderSrc) {{
        underImg.src = nextUnderSrc;
        lastUnderSrc = nextUnderSrc;
        needPaintFlush = true;
        if (underImg.decode) decodes.push(underImg.decode().catch(() => {{}}));
      }}
      underImg.style.opacity = "1";
    }} else {{
      underImg.style.opacity = "0";
    }}
  }} else {{
    underImg.style.opacity = "0";
  }}

  if (activeScene.frameBaseUri) {{
    const frameIdx = activeScene.freezeFrame !== null && activeScene.freezeFrame !== undefined
      ? Math.min(activeScene.frameCount - 1, Math.max(0, activeScene.freezeFrame))
      : Math.min(activeScene.frameCount - 1, Math.max(0, Math.floor(p * (activeScene.frameCount - 1))));
    const nextSrc = activeScene.frameBaseUri + "/frame_" + pad4(frameIdx) + ".jpg";
    if (nextSrc !== lastSrc) {{
      img.src = nextSrc;
      loupeImg.src = nextSrc;
      lastSrc = nextSrc;
      needPaintFlush = true;
      if (img.decode) decodes.push(img.decode().catch(() => {{}}));
      if (loupeImg.decode) decodes.push(loupeImg.decode().catch(() => {{}}));
    }}
    img.style.opacity = inCrossfade
      ? (activeScene.mode === "map" ? easeOutCubic(localT / xfDur) : smoothstep(localT / xfDur)).toFixed(4)
      : "1";
  }}

  if (decodes.length > 0) await Promise.all(decodes);
  if (needPaintFlush && typeof requestAnimationFrame === "function") {{
    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  }}

  // Multi-phase Spotlight + 2D Magnifier Loupe + fallback Floating 3D Callout
  const callout = document.getElementById("floating-callout");
  const calloutLabel = document.getElementById("callout-label");
  const focusOverlay = document.getElementById("focus-overlay");
  const spotlightCutout = document.getElementById("spotlight-cutout");
  const focusRing = document.getElementById("focus-ring");
  const focusHalo = document.getElementById("focus-ring-halo");
  const focusAnchor = document.getElementById("focus-anchor");
  const loupe = document.getElementById("magnifier-loupe");
  const loupeLabel = document.getElementById("loupe-label");
  const loupeZoomTag = document.getElementById("loupe-zoom-tag");
  const loupeViewport = document.getElementById("loupe-viewport");
  const connSvg = document.getElementById("connector-overlay");
  const connGlow = document.getElementById("connector-glow");
  const connPath = document.getElementById("connector-path");
  const connDot = document.getElementById("connector-dot");

  let activeCue = null;
  for (const cue of activeScene.callouts || []) {{
    if (localT >= cue.start && localT < cue.end) {{
      activeCue = cue;
      break;
    }}
  }}
  if (activeCue) {{
    const span = Math.max(0.05, activeCue.end - activeCue.start);
    const fadeEdge = Math.min(0.26, span * 0.40);
    const callIn = easeOutCubic(clamp((localT - activeCue.start) / fadeEdge, 0, 1));
    const callOut = clamp((activeCue.end - localT) / fadeEdge, 0, 1);
    const cueAlpha = Math.min(callIn, callOut);

    if (activeCue.focus) {{
      const f = activeCue.focus;
      const fx = f.x * 390.0;
      const fy = f.y * 844.0;
      const fw = f.w * 390.0;
      const fh = f.h * 844.0;
      const rx = f.shape === "circle" ? fw * 0.5 : (f.shape === "pill" ? Math.min(26.0, Math.min(fw, fh) * 0.5) : 14.0);
      const ry = f.shape === "circle" ? fh * 0.5 : rx;
      const pulse = 0.5 + 0.5 * Math.sin((localT - activeCue.start) * Math.PI * 2.2);
      const haloPad = 2.5 + pulse * 3.5;

      for (const el of [spotlightCutout, focusRing]) {{
        el.setAttribute("x", fx.toFixed(2));
        el.setAttribute("y", fy.toFixed(2));
        el.setAttribute("width", fw.toFixed(2));
        el.setAttribute("height", fh.toFixed(2));
        el.setAttribute("rx", rx.toFixed(2));
        el.setAttribute("ry", ry.toFixed(2));
      }}
      focusHalo.setAttribute("x", (fx - haloPad).toFixed(2));
      focusHalo.setAttribute("y", (fy - haloPad).toFixed(2));
      focusHalo.setAttribute("width", (fw + haloPad * 2).toFixed(2));
      focusHalo.setAttribute("height", (fh + haloPad * 2).toFixed(2));
      focusHalo.setAttribute("rx", (rx + haloPad).toFixed(2));
      focusHalo.setAttribute("ry", (ry + haloPad).toFixed(2));
      focusHalo.setAttribute("stroke-opacity", (0.42 - pulse * 0.20).toFixed(3));
      focusOverlay.style.opacity = cueAlpha.toFixed(3);

      if (f.showLoupe) {{
        callout.style.opacity = "0";
        const side = f.loupeSide === "right" ? "right" : "left";
        // Neo điểm bắt đầu ở cạnh dưới của nút nhỏ để đường chỉ vòng xuống khoảng trắng, không bao giờ gạch ngang chữ bên trái nút
        const anchorX = side === "right" ? (fx + fw * 0.75) : (fx + fw * 0.25);
        const anchorY = fy + fh;
        focusAnchor.style.left = anchorX.toFixed(2) + "px";
        focusAnchor.style.top = anchorY.toFixed(2) + "px";

        const ar = focusAnchor.getBoundingClientRect();
        const rigRect = rig.getBoundingClientRect();
        const activeHudEl = activeScene.hudSide !== "bottom"
          ? document.getElementById("hud-" + activeScene.index)
          : null;
        const hudRect = activeHudEl ? activeHudEl.getBoundingClientRect() : null;
        const chromeW = 20.0;
        const chromeH = 56.0;
        const edgeTop = 104.0;
        const edgeBot = 1048.0;
        const gap = 20.0;
        const rawW = fw * f.zoom;
        const rawH = fh * f.zoom;

        let corridorL, corridorR, maxLoupeW, maxLoupeH, maxCardW, loTop, hiTop, verticallyClearOfHud;
        if (side === "right") {{
          verticallyClearOfHud = true;
          corridorL = rigRect.right + 22.0;
          corridorR = 1872.0;
          maxLoupeW = Math.min(430.0, (corridorR - corridorL) - chromeW);
          maxLoupeH = 360.0;
          maxCardW = Math.min(450.0, corridorR - corridorL);
          loTop = edgeTop;
          hiTop = edgeBot;
        }} else {{
          const availBelow = hudRect ? (edgeBot - (hudRect.bottom + 18.0)) : 0.0;
          const availAbove = hudRect ? ((hudRect.top - 18.0) - edgeTop) : 0.0;
          const canPlaceBelow = Boolean(hudRect && ar.top >= (hudRect.bottom - 48.0) && availBelow >= (chromeH + 96.0));
          const canPlaceAbove = Boolean(hudRect && ar.top <= (hudRect.top + 36.0) && availAbove >= (chromeH + 96.0));
          if (canPlaceBelow || canPlaceAbove) {{
            verticallyClearOfHud = true;
            corridorL = 64.0;
            corridorR = rigRect.left - 22.0;
            const bandH = canPlaceBelow ? availBelow : availAbove;
            maxLoupeW = Math.min(430.0, (corridorR - corridorL) - chromeW);
            maxLoupeH = Math.min(340.0, bandH - chromeH);
            maxCardW = Math.min(450.0, corridorR - corridorL);
            loTop = canPlaceBelow ? (hudRect.bottom + 18.0) : edgeTop;
            hiTop = canPlaceBelow ? edgeBot : (hudRect.top - 18.0);
          }} else {{
            verticallyClearOfHud = false;
            corridorL = hudRect ? (hudRect.right + gap) : 64.0;
            corridorR = rigRect.left - gap;
            maxLoupeW = Math.min(342.0, (corridorR - corridorL) - chromeW);
            maxLoupeH = 350.0;
            maxCardW = Math.min(362.0, Math.max(180.0, corridorR - corridorL));
            loTop = edgeTop;
            hiTop = edgeBot;
          }}
        }}

        const fit = Math.min(1.0, maxLoupeW / Math.max(1.0, rawW), maxLoupeH / Math.max(1.0, rawH));
        const boxW = Math.max(60, Math.round(rawW * fit));
        const boxH = Math.max(36, Math.round(rawH * fit));
        const effZoom = boxW / Math.max(1.0, fw);

        loupe.style.transform = "none";
        loupe.style.setProperty("--loupe-max-w", Math.round(maxCardW) + "px");
        loupeLabel.textContent = activeCue.text;
        loupeZoomTag.textContent = effZoom.toFixed(1) + "×";
        loupeViewport.style.width = boxW + "px";
        loupeViewport.style.height = boxH + "px";
        loupeImg.style.width = (390.0 * effZoom).toFixed(2) + "px";
        loupeImg.style.height = (844.0 * effZoom).toFixed(2) + "px";
        loupeImg.style.transform = `translate3d(${{(-fx * effZoom).toFixed(2)}}px, ${{(-fy * effZoom).toFixed(2)}}px, 0)`;

        const cardW = Math.min(maxCardW, Math.max(loupe.offsetWidth || 0, boxW + chromeW));
        const cardH = Math.max(loupe.offsetHeight || 0, boxH + chromeH);
        const safeHiTop = Math.max(loTop, hiTop - cardH);
        const cardTop = clamp(ar.top - cardH * 0.5, loTop, safeHiTop);
        const safeHiLeft = Math.max(corridorL, corridorR - cardW);
        const targetLeft = side === "right" ? corridorL : (rigRect.left - 22.0 - cardW);
        const cardLeft = clamp(targetLeft, corridorL, safeHiLeft);

        loupe.style.left = cardLeft.toFixed(1) + "px";
        loupe.style.top = cardTop.toFixed(1) + "px";
        const meRect = loupe.getBoundingClientRect();
        window.__layoutViolations = window.__layoutViolations || [];
        const hitsHud = Boolean(
          hudRect && !verticallyClearOfHud &&
          meRect.left < hudRect.right + 4 && meRect.right > hudRect.left - 4 &&
          meRect.top < hudRect.bottom + 4 && meRect.bottom > hudRect.top - 4
        );
        const hitsRig = (
          meRect.left < rigRect.right + 4 && meRect.right > rigRect.left - 4 &&
          meRect.top < rigRect.bottom + 4 && meRect.bottom > rigRect.top - 4
        );
        if (hitsHud || hitsRig) {{
          window.__layoutViolations.push({{
            t: Number(safeT.toFixed(3)),
            scene: activeScene.index,
            cue: activeCue.text,
            hitsHud,
            hitsRig,
            loupe: [meRect.left, meRect.top, meRect.right, meRect.bottom],
            rig: [rigRect.left, rigRect.top, rigRect.right, rigRect.bottom],
          }});
        }}

        const popScale = 0.93 + 0.07 * easeOutCubic(clamp((localT - activeCue.start) / 0.25, 0, 1));
        loupe.style.transform = `scale(${{popScale.toFixed(4)}})`;
        loupe.style.opacity = cueAlpha.toFixed(3);

        const sx = side === "right" ? cardLeft : (cardLeft + cardW);
        const sy = clamp(ar.top + 16.0, cardTop + 26.0, cardTop + cardH - 22.0);
        const tx = ar.left;
        const ty = ar.top;
        const dipY = Math.max(sy, ty + 18.0);
        const midX = lerp(sx, tx, 0.52);
        const pathD = `M ${{sx.toFixed(1)}} ${{sy.toFixed(1)}} C ${{midX.toFixed(1)}} ${{dipY.toFixed(1)}}, ${{(tx - (side === "right" ? -18.0 : 18.0)).toFixed(1)}} ${{dipY.toFixed(1)}}, ${{tx.toFixed(1)}} ${{ty.toFixed(1)}}`;
        connGlow.setAttribute("d", pathD);
        connPath.setAttribute("d", pathD);
        connDot.setAttribute("cx", tx.toFixed(1));
        connDot.setAttribute("cy", ty.toFixed(1));
        connSvg.style.opacity = cueAlpha.toFixed(3);
      }} else {{
        loupe.style.opacity = "0";
        loupe.style.transform = "none";
        connSvg.style.opacity = "0";
        connGlow.setAttribute("d", "");
        connPath.setAttribute("d", "");
        callout.style.opacity = cueAlpha.toFixed(3);
        calloutLabel.textContent = activeCue.text;
        callout.style.top = activeCue.yPct + "%";
        if (activeScene.hudSide === "left") {{
          callout.style.right = "calc(100% + 22px)";
          callout.style.left = "auto";
          callout.classList.add("callout-left");
          callout.classList.remove("callout-right");
        }} else {{
          callout.style.left = "calc(100% + 22px)";
          callout.style.right = "auto";
          callout.classList.add("callout-right");
          callout.classList.remove("callout-left");
        }}
      }}
    }} else {{
      focusOverlay.style.opacity = "0";
      loupe.style.opacity = "0";
      loupe.style.transform = "none";
      connSvg.style.opacity = "0";
      connGlow.setAttribute("d", "");
      connPath.setAttribute("d", "");
      callout.style.opacity = cueAlpha.toFixed(3);
      calloutLabel.textContent = activeCue.text;
      callout.style.top = activeCue.yPct + "%";
      if (activeScene.hudSide === "left") {{
        callout.style.right = "calc(100% + 22px)";
        callout.style.left = "auto";
        callout.classList.add("callout-left");
        callout.classList.remove("callout-right");
      }} else {{
        callout.style.left = "calc(100% + 22px)";
        callout.style.right = "auto";
        callout.classList.add("callout-right");
        callout.classList.remove("callout-left");
      }}
    }}
  }} else {{
    callout.style.opacity = "0";
    focusOverlay.style.opacity = "0";
    loupe.style.opacity = "0";
    loupe.style.transform = "none";
    connSvg.style.opacity = "0";
    connGlow.setAttribute("d", "");
    connPath.setAttribute("d", "");
  }}

  // Outro fade-out veil synchronized with audio fade-out (reaches 1.0 on final frame)
  const fadeVeil = document.getElementById("fade-veil");
  const effectiveEnd = Math.max(0.05, activeScene.duration - (1.0 / 30.0));
  if (activeScene.fadeOutS > 0 && localT >= effectiveEnd - activeScene.fadeOutS) {{
    const uFade = clamp((localT - (effectiveEnd - activeScene.fadeOutS)) / activeScene.fadeOutS, 0, 1);
    fadeVeil.style.opacity = easeInOutCubic(uFade).toFixed(4);
  }} else {{
    fadeVeil.style.opacity = "0";
  }}

  // Outro 3-Phone Fan-out wings anchored around cam.x so wings never peek on wrong side
  const wingL = document.getElementById("wing-left");
  const wingR = document.getElementById("wing-right");
  if (activeScene.mode === "outro") {{
    const fan = easeOutCubic(clamp((localT - 0.62) / 1.15, 0, 1));
    wingL.style.opacity = (fan * 0.96).toFixed(3);
    wingR.style.opacity = (fan * 0.96).toFixed(3);
    wingL.style.transform =
      `translate3d(${{(cam.x - 325 * fan).toFixed(1)}}px, ${{(-88 + floatY * 0.6).toFixed(1)}}px, -110px) ` +
      `rotateX(3deg) rotateY(${{(22 * fan).toFixed(1)}}deg) scale(${{(0.56 + 0.04 * fan).toFixed(3)}})`;
    wingR.style.transform =
      `translate3d(${{(cam.x + 325 * fan).toFixed(1)}}px, ${{(-88 + floatY * 0.6).toFixed(1)}}px, -110px) ` +
      `rotateX(3deg) rotateY(${{(-22 * fan).toFixed(1)}}deg) scale(${{(0.56 + 0.04 * fan).toFixed(3)}})`;
    const bottomHud = document.getElementById("hud-" + activeScene.index);
    // Kiểm tra bất biến không giao cắt trên TOÀN BỘ thời gian hud-6 đang hiển thị (opacity > 0.01)
    if (bottomHud && parseFloat(bottomHud.style.opacity || "0") > 0.01) {{
      const rigNow = rig.getBoundingClientRect();
      const bHudRect = bottomHud.getBoundingClientRect();
      if (rigNow.bottom > bHudRect.top - 8) {{
        window.__layoutViolations = window.__layoutViolations || [];
        window.__layoutViolations.push({{
          t: Number(safeT.toFixed(3)),
          scene: activeScene.index,
          cue: "outro_bottom_clearance",
          rigBottom: rigNow.bottom,
          hudTop: bHudRect.top,
        }});
      }}
    }}
  }} else {{
    wingL.style.opacity = "0";
    wingR.style.opacity = "0";
  }}

  // Crisp 0.35s touch ripple overlay synchronized with real tap_events
  const touchEl = document.getElementById("touch-indicator");
  let activeTap = null;
  let tapProgress = 0;
  for (const te of activeScene.taps || []) {{
    const dt = localT - te.t;
    if (dt >= 0 && dt <= 0.35) {{
      activeTap = te;
      tapProgress = dt / 0.35;
      break;
    }}
  }}
  if (activeTap) {{
    const easeT = easeOutCubic(tapProgress);
    const fadeOut = 1 - clamp((tapProgress - 0.25) / 0.75, 0, 1);
    touchEl.style.left = (activeTap.x_norm * 100).toFixed(2) + "%";
    touchEl.style.top = (activeTap.y_norm * 100).toFixed(2) + "%";
    touchEl.style.opacity = fadeOut.toFixed(3);
    touchEl.style.transform = `scale(${{(0.68 + easeT * 0.62).toFixed(3)}})`;
  }} else {{
    touchEl.style.opacity = "0";
  }}
}};
</script>
</body>
</html>
"""
    return html_doc, tap_times_global, transition_times_global


def _launch_browser(playwright_obj):
    """Launch headless Chromium, falling back to system Edge or Chrome if needed."""
    for kwargs in (
        {"headless": True},
        {"headless": True, "channel": "msedge"},
        {"headless": True, "channel": "chrome"},
    ):
        try:
            return playwright_obj.chromium.launch(**kwargs)
        except Exception:
            continue
    return playwright_obj.chromium.launch(headless=True)


def _render_html_frames_to_mp4(
    html_content: str,
    audio_wav: Path,
    output_mp4: Path,
    total_duration: float,
    fps: int,
    tmp_dir: Path,
    await_async_render: bool = False,
) -> Path:
    """Render deterministic Playwright frames into H.264 + AAC MP4 safely via .part file."""
    total_frames = int(round(total_duration * fps))
    html_file = tmp_dir / "stage.html"
    html_file.write_text(html_content, encoding="utf-8")

    part_mp4 = output_mp4.with_name(output_mp4.name + ".part.mp4")
    if part_mp4.exists():
        part_mp4.unlink()

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-loglevel", "error",
        "-nostats",
        "-f", "image2pipe",
        "-vcodec", "mjpeg",
        "-framerate", str(fps),
        "-i", "-",
        "-i", str(audio_wav),
        "-map", "0:v",
        "-map", "1:a",
        "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "17",
        "-pix_fmt", "yuv420p",
        "-color_range", "tv",
        "-color_primaries", "bt709",
        "-colorspace", "bt709",
        "-color_trc", "bt709",
        "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
        "-map_metadata", "-1",
        "-r", str(fps),
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-t", f"{total_duration:.4f}",
        "-movflags", "+faststart",
        str(part_mp4),
    ]

    proc = subprocess.Popen(
        ffmpeg_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    stderr_chunks: list[bytes] = []

    def _drain_stderr() -> None:
        if proc.stderr is not None:
            stderr_chunks.append(proc.stderr.read())

    stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
    stderr_thread.start()

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            try:
                page = browser.new_page(viewport={"width": 1920, "height": 1080})
                page.goto(html_file.as_uri(), wait_until="load")
                page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                for frame_idx in range(total_frames):
                    t = frame_idx / float(fps)
                    if await_async_render:
                        page.evaluate("async (t) => { await window.renderAtTime(t); }", t)
                    else:
                        page.evaluate(f"window.renderAtTime({t:.4f})")
                    jpg_bytes = page.screenshot(type="jpeg", quality=93)
                    if proc.stdin is None:
                        raise RuntimeError("ffmpeg stdin pipe is closed")
                    proc.stdin.write(jpg_bytes)
                    if frame_idx > 0 and frame_idx % 300 == 0:
                        print(f"Rendered {frame_idx}/{total_frames} frames...", flush=True)
                if await_async_render:
                    violations = page.evaluate("() => window.__layoutViolations || []")
                    if isinstance(violations, list) and violations:
                        raise RuntimeError(f"Studio layout overlap violation detected: {violations[0]}")
            finally:
                browser.close()
    except Exception:
        if proc.stdin:
            try:
                proc.stdin.close()
            except Exception:
                pass
        proc.kill()
        proc.wait()
        stderr_thread.join(timeout=2)
        if part_mp4.exists():
            part_mp4.unlink()
        raise
    else:
        if proc.stdin:
            proc.stdin.close()
        proc.wait()
        stderr_thread.join(timeout=5)
        if proc.returncode != 0:
            if part_mp4.exists():
                part_mp4.unlink()
            err_text = b"".join(stderr_chunks).decode("utf-8", errors="replace")
            raise RuntimeError(f"ffmpeg failed ({proc.returncode}): {err_text}")

    os.replace(part_mp4, output_mp4)
    return output_mp4


def render_video(
    keyframes_dir: Path,
    output_mp4: Path,
    fps: int = 30,
    scenes: Sequence[SceneSpec] = SCENES,
) -> Path:
    """Render 1920x1080 3D motion-graphics MP4 from static keyframes (legacy API)."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    if not scenes:
        raise ValueError("scenes must not be empty")

    total_duration = sum(s.duration_s for s in scenes)
    if total_duration <= 0:
        raise ValueError("total duration must be positive")

    validate_keyframes(keyframes_dir, [s.keyframe_name for s in scenes])
    html_content = build_showcase_html(keyframes_dir, scenes)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="ptc1_vid_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        audio_wav = tmp_dir / "lofi_bgm.wav"
        synthesize_lofi_audio(audio_wav, duration_s=total_duration)
        return _render_html_frames_to_mp4(
            html_content=html_content,
            audio_wav=audio_wav,
            output_mp4=output_mp4,
            total_duration=total_duration,
            fps=fps,
            tmp_dir=tmp_dir,
            await_async_render=False,
        )


def render_product_demo(
    captures_dir: Path,
    output_mp4: Path,
    fps: int = 30,
    scenes: Sequence[DemoSceneSpec] = DEMO_SCENES,
    fonts_dir: Path | None = None,
) -> Path:
    """Render 1920x1080 CSS-3D Product Demo MP4 using live Flutter Web frame captures."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    if not scenes:
        raise ValueError("scenes must not be empty")
    for s in scenes:
        validate_demo_scene(s)

    total_duration = sum(s.duration_s for s in scenes)
    if total_duration <= 0:
        raise ValueError("total duration must be positive")

    html_content, tap_times, transition_times = build_product_demo_html(
        captures_dir=captures_dir,
        scenes=scenes,
        fonts_dir=fonts_dir,
    )
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    last_fade = scenes[-1].fade_out_s if scenes[-1].fade_out_s > 0 else 2.2
    with tempfile.TemporaryDirectory(prefix="ptc1_demo_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        audio_wav = tmp_dir / "demo_audio.wav"
        synthesize_demo_audio(
            audio_wav,
            duration_s=total_duration,
            tap_times_s=tap_times,
            transition_times_s=transition_times,
            fade_out_s=min(last_fade, total_duration * 0.45),
        )
        return _render_html_frames_to_mp4(
            html_content=html_content,
            audio_wav=audio_wav,
            output_mp4=output_mp4,
            total_duration=total_duration,
            fps=fps,
            tmp_dir=tmp_dir,
            await_async_render=True,
        )


if __name__ == "__main__":
    out = render_product_demo(
        captures_dir=DEMO_CAPTURES_DIR,
        output_mp4=MEDIA_DIR / "ptc1_product_demo_3d.mp4",
        fps=30,
        fonts_dir=REPO_ROOT / "mobile" / "assets" / "fonts",
    )
    print(f"Rendered product demo 3D video: {out}")
