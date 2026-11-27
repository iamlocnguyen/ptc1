"""Build 1080p 3D motion-graphics & real-app product demo videos for PTC1."""

from __future__ import annotations

import base64
import html
import json
import math
import os
import subprocess
import tempfile
import threading
import unicodedata
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
from playwright.sync_api import sync_playwright

from scripts.capture_demo_clips import validate_capture_manifest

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


@dataclass(frozen=True)
class CalloutCue:
    """Timed floating callout cue in local scene seconds (half-open [start_s, end_s))."""

    start_s: float
    end_s: float
    text: str
    y_pct: float = 28.0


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
    fade_out_s: float = 0.0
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


def validate_demo_scene(scene: DemoSceneSpec) -> None:
    """Validate scene duration, fade_out_s, camera_path, and non-overlapping CalloutCues."""
    if scene.duration_s <= 0:
        raise ValueError(f"Scene {scene.index} duration_s must be positive")
    if scene.fade_out_s < 0 or scene.fade_out_s >= scene.duration_s:
        raise ValueError(f"Scene {scene.index} fade_out_s must be in [0, duration_s)")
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
        if i > 0 and cue.start_s < cues[i - 1].end_s:
            raise ValueError(
                f"Scene {scene.index} overlapping callout cues: "
                f"[{cues[i - 1].start_s}, {cues[i - 1].end_s}] and [{cue.start_s}, {cue.end_s}]"
            )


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
        duration_s=13.0,
        capture_key="scene_1_onboarding",
        eyebrow="01 / 06 · CÁ NHÂN HÓA NGAY TỪ ĐẦU",
        title="Chọn gu ăn & lọc dị ứng ngay khi vào app",
        subtitle="Vừa đăng ký xong, chỉ vài chạm để thiết lập thể loại yêu thích, chỉ số BMI, mục tiêu và món cần tránh.",
        badge="Thiết lập gu trong 10 giây",
        chips=("Chọn thể loại yêu thích", "Tính BMI & mục tiêu", "Tự lọc dị ứng"),
        mode="onboarding",
        hud_side="left",
        callouts=(
            CalloutCue(start_s=0.4, end_s=3.8, text="Chọn thể loại yêu thích của bạn", y_pct=42.0),
            CalloutCue(start_s=3.9, end_s=6.5, text="Thiết lập thể trạng & mục tiêu", y_pct=36.0),
            CalloutCue(start_s=6.6, end_s=9.9, text="Tick dị ứng Sữa bò & ngân sách", y_pct=50.0),
            CalloutCue(start_s=10.0, end_s=12.8, text="Hồ sơ BMI & lọc dị ứng sẵn sàng", y_pct=34.0),
        ),
        camera_path=(
            CameraPose(0.0, 340.0, 38.0, -40.0, 7.0, -16.0, 1.2, 0.90),
            CameraPose(0.32, 368.0, 18.0, 6.0, 2.8, -11.0, 0.2, 0.94),
            CameraPose(1.0, 366.0, 16.0, 10.0, 2.2, -9.5, 0.0, 0.95),
        ),
    ),
    DemoSceneSpec(
        index=2,
        duration_s=8.5,
        capture_key="scene_2_home",
        eyebrow="02 / 06 · GỢI Ý THEO NGỮ CẢNH",
        title="Mở app là thấy quán hợp gu & thời tiết",
        subtitle="Cập nhật thời tiết tại Gia Lâm cùng loạt quán đang mở cửa, giá từng món và nhãn phù hợp.",
        badge="Thời tiết thực tế · Đúng gu",
        chips=("Thời tiết Gia Lâm", "Nhãn Hợp gu & Thời tiết", "Giá từng món"),
        mode="home",
        hud_side="left",
        callouts=(
            CalloutCue(start_s=0.5, end_s=3.6, text="Thẻ thời tiết động tại vị trí", y_pct=19.0),
            CalloutCue(start_s=3.8, end_s=8.1, text="Quán đang mở · Chuẩn gu vừa chọn", y_pct=45.0),
        ),
        camera_path=(
            CameraPose(0.0, 366.0, 16.0, 10.0, 2.2, -9.5, 0.0, 0.95),
            CameraPose(0.42, 370.0, 14.0, 16.0, 1.8, -8.0, -0.2, 0.96),
            CameraPose(1.0, 366.0, 18.0, 8.0, 2.4, -10.0, 0.2, 0.94),
        ),
    ),
    DemoSceneSpec(
        index=3,
        duration_s=10.0,
        capture_key="scene_3_explore",
        eyebrow="03 / 06 · KHÁM PHÁ CALO & GACHA",
        title="Chuẩn Calo & Lắc chọn quán tức thì",
        subtitle="Tách biệt Top yêu thích và món chuẩn thể trạng; bí ý tưởng chỉ cần lắc “Ăn Gì Cũng Được!” là xem menu ngay.",
        badge="Ăn Gì Cũng Được!",
        chips=("Không lặp gợi ý", "Chuẩn thể trạng & Calo", "Lắc & mở menu ngay"),
        mode="explore",
        hud_side="left",
        callouts=(
            CalloutCue(start_s=0.5, end_s=2.9, text="Top quán & Chuẩn Calo đa dạng", y_pct=58.0),
            CalloutCue(start_s=3.1, end_s=7.7, text="Lắc chọn quán sạch chuẩn gu", y_pct=46.0),
            CalloutCue(start_s=7.9, end_s=9.8, text="Chạm Xem menu mở chi tiết", y_pct=69.0),
        ),
        camera_path=(
            CameraPose(0.0, 366.0, 18.0, 8.0, 2.4, -10.0, 0.2, 0.94),
            CameraPose(0.38, 372.0, 14.0, 18.0, 1.4, -7.0, 0.0, 0.96),
            CameraPose(1.0, 366.0, 16.0, 10.0, 2.0, -9.0, 0.0, 0.95),
        ),
    ),
    DemoSceneSpec(
        index=4,
        duration_s=8.5,
        capture_key="scene_4_detail",
        eyebrow="04 / 06 · THỰC ĐƠN & DINH DƯỠNG",
        title="Minh bạch Calo, dinh dưỡng & ATTP",
        subtitle="Ảnh thực tế chuẩn quán, chứng nhận ATTP/HACCP, lưu yêu thích và xem Tinh bột · Đạm · Béo từng món.",
        badge="Dinh dưỡng minh bạch",
        chips=("Chứng nhận ATTP", "Lưu quán yêu thích", "Tinh bột · Đạm · Béo"),
        mode="detail",
        hud_side="left",
        callouts=(
            CalloutCue(start_s=0.5, end_s=3.8, text="Ảnh chuẩn quán · ATTP & Yêu thích", y_pct=38.0),
            CalloutCue(start_s=4.0, end_s=8.1, text="Tinh bột · Đạm · Béo & Nguyên liệu", y_pct=78.0),
        ),
        camera_path=(
            CameraPose(0.0, 366.0, 16.0, 10.0, 2.0, -9.0, 0.0, 0.95),
            CameraPose(0.45, 370.0, 14.0, 18.0, 1.2, -6.5, -0.2, 0.97),
            CameraPose(1.0, 366.0, 18.0, 10.0, 2.2, -9.5, 0.0, 0.95),
        ),
    ),
    DemoSceneSpec(
        index=5,
        duration_s=14.5,
        capture_key="scene_5_map",
        eyebrow="05 / 06 · BẢN ĐỒ & DẪN ĐƯỜNG TẬN NƠI",
        title="Lọc 2 km quanh bạn, hiện lộ trình tức thì",
        subtitle="Quét bán kính 1–20 km quanh bạn, chọn Đi bộ, Xe máy hay Ô tô và theo dõi lộ trình trực tiếp trên bản đồ.",
        badge="Chỉ đường đa phương tiện",
        chips=("Lọc bán kính 2 km", "Đi bộ · Xe máy · Ô tô", "Lộ trình trực tiếp"),
        mode="map",
        hud_side="left",
        callouts=(
            CalloutCue(start_s=0.5, end_s=3.8, text="Lọc bán kính 2 km quanh bạn", y_pct=84.0),
            CalloutCue(start_s=4.0, end_s=6.4, text="Chọn Mi sushi & Xe máy", y_pct=78.0),
            CalloutCue(start_s=6.6, end_s=14.1, text="Tuyến đường & thời gian thực tế", y_pct=50.0),
        ),
        camera_path=(
            CameraPose(0.0, 366.0, 18.0, 10.0, 2.2, -9.5, 0.0, 0.95),
            CameraPose(0.45, 370.0, 14.0, 18.0, 1.4, -7.0, 0.2, 0.97),
            CameraPose(1.0, 352.0, 12.0, 8.0, 2.4, -10.5, 0.0, 0.93),
        ),
    ),
    DemoSceneSpec(
        index=6,
        duration_s=5.5,
        capture_key="scene_2_home",
        eyebrow="06 / 06 · PTC1",
        title="Ăn đúng vị · Hợp thời tiết · Ngay gần bạn",
        subtitle="Trợ lý chọn món thông minh mỗi ngày — mở app lên là biết hôm nay ăn gì ngon.",
        badge="Trải nghiệm ngay PTC1",
        chips=("Hiểu thể trạng", "Hợp thời tiết", "Dẫn đường tận nơi"),
        mode="outro",
        hud_side="bottom",
        callout_text="",
        fade_out_s=0.9,
        freeze_frame=0,
        camera_path=(
            CameraPose(0.0, 352.0, 12.0, 8.0, 2.4, -10.5, 0.0, 0.93),
            CameraPose(0.45, 0.0, -84.0, 4.0, 2.0, 0.0, 0.0, 0.74),
            CameraPose(1.0, 0.0, -86.0, 12.0, 1.2, 0.0, 0.0, 0.75),
        ),
    ),
)


def _nfc(text: str) -> str:
    """Normalize Vietnamese text to NFC and escape for safe HTML embedding."""
    return html.escape(unicodedata.normalize("NFC", text), quote=True)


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


def _synthesize_lofi_bed(duration_s: float, sample_rate: int) -> tuple[np.ndarray, np.ndarray]:
    """Generate stereo Lo-fi ambient musical bed in float64."""
    total_samples = int(round(duration_s * sample_rate))
    t = np.arange(total_samples, dtype=np.float64) / float(sample_rate)

    chords_hz = (
        (174.61, 220.00, 261.63, 329.63),  # Fmaj7
        (164.81, 196.00, 246.94, 293.66),  # Em7
        (146.83, 174.61, 220.00, 261.63),  # Dm7
        (130.81, 164.81, 196.00, 246.94),  # Cmaj7
    )
    bass_hz = (87.31, 82.41, 73.42, 65.41)
    chord_len = 3.0

    chord_idx = (np.floor(t / chord_len).astype(np.int64)) % len(chords_hz)
    local_t = np.mod(t, chord_len)
    pad_env = np.minimum(local_t / 0.16, 1.0) * np.exp(-local_t * 0.42)

    left = np.zeros(total_samples, dtype=np.float64)
    right = np.zeros(total_samples, dtype=np.float64)

    for idx, freqs in enumerate(chords_hz):
        mask = chord_idx == idx
        if not np.any(mask):
            continue
        tm = t[mask]
        env = pad_env[mask]
        sig_l = np.zeros_like(tm)
        sig_r = np.zeros_like(tm)
        for v_i, f in enumerate(freqs):
            detune = 1.0 + (0.0018 if v_i % 2 == 0 else -0.0018)
            tone_l = np.sin(2.0 * math.pi * f * tm) + 0.22 * np.sin(4.0 * math.pi * f * tm)
            tone_r = np.sin(2.0 * math.pi * f * detune * tm) + 0.22 * np.sin(4.0 * math.pi * f * detune * tm)
            sig_l += tone_l * 0.15
            sig_r += tone_r * 0.15

        bf = bass_hz[idx]
        bass_env = np.minimum(local_t[mask] / 0.08, 1.0) * np.exp(-local_t[mask] * 0.7)
        bass = np.sin(2.0 * math.pi * bf * tm) * 0.25 * bass_env
        left[mask] += sig_l * env + bass
        right[mask] += sig_r * env + bass

    beat_t = np.mod(t, 0.75)
    kick_env = np.exp(-beat_t * 22.0) * (np.mod(np.floor(t / 0.75), 2) == 0)
    kick_freq = 55.0 + 60.0 * np.exp(-beat_t * 35.0)
    kick = np.sin(2.0 * math.pi * kick_freq * beat_t) * kick_env * 0.21

    rng = np.random.default_rng(seed=42)
    hat_noise = rng.normal(0.0, 1.0, total_samples)
    hat_env = np.exp(-np.mod(t + 0.375, 0.75) * 45.0) * 0.032
    vinyl = rng.normal(0.0, 0.0035, total_samples)

    left += kick + hat_noise * hat_env + vinyl
    right += kick + hat_noise * hat_env * 0.9 + vinyl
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

    # Subtle glass tap SFX (920Hz -> 420Hz sine drop, 75ms)
    tap_len = int(0.08 * sample_rate)
    if tap_len > 0:
        dt = np.arange(tap_len, dtype=np.float64) / float(sample_rate)
        tap_freq = 420.0 + 500.0 * np.exp(-dt * 55.0)
        tap_wave = np.sin(2.0 * math.pi * np.cumsum(tap_freq) / float(sample_rate))
        tap_env = np.minimum(dt / 0.004, 1.0) * np.exp(-dt * 48.0) * 0.22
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
    """Build @font-face rules referencing bundled local Vietnamese TTF fonts."""
    if not fonts_dir or not fonts_dir.is_dir():
        return ""
    specs = (
        ("BeVietnamPro", "BeVietnamPro-Regular.ttf", 400),
        ("BeVietnamPro", "BeVietnamPro-Medium.ttf", 500),
        ("BeVietnamPro", "BeVietnamPro-SemiBold.ttf", 600),
        ("BeVietnamPro", "BeVietnamPro-Bold.ttf", 700),
        ("Nunito", "Nunito-SemiBold.ttf", 600),
        ("Nunito", "Nunito-Bold.ttf", 700),
        ("Nunito", "Nunito-ExtraBold.ttf", 800),
    )
    rules: list[str] = []
    for family, filename, weight in specs:
        font_path = fonts_dir / filename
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

    wing_left_uri = _safe_scene_frame_uri("scene_3_explore", 225) or _safe_scene_frame_uri(
        next((k for k in manifest_scenes if "explore" in k), ""), 0
    )
    wing_right_uri = _safe_scene_frame_uri("scene_5_map", 380) or _safe_scene_frame_uri("scene_4_map", 300)

    cursor = 0.0
    for idx, s in enumerate(scenes):
        if idx > 0:
            transition_times_global.append(cursor)

        capture_info = manifest_scenes[s.capture_key] if s.capture_key else None
        frame_count = int(capture_info["frame_count"]) if capture_info else 1
        frame_base_uri = (captures_dir / s.capture_key).resolve().as_uri() if s.capture_key else ""
        taps = [] if s.freeze_frame is not None else (list(capture_info.get("tap_events", [])) if capture_info else [])
        for te in taps:
            t_local = float(te["t"])
            if 0.0 <= t_local <= s.duration_s:
                tap_times_global.append(cursor + t_local)

        chips_html = "".join(
            f'<span class="chip" data-chip-idx="{ci}">{_nfc(chip)}</span>'
            for ci, chip in enumerate(s.chips)
        )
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
              <div class="chips">{chips_html}</div>
              <div class="badge-row">
                <span class="amber-badge"><span class="badge-dot"></span>{_nfc(s.badge)}</span>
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
            "callouts": [
                {
                    "start": cue.start_s,
                    "end": cue.end_s,
                    "text": unicodedata.normalize("NFC", cue.text),
                    "yPct": cue.y_pct,
                }
                for cue in s.effective_callouts
            ],
            "fadeOutS": s.fade_out_s,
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
    meta_json = json.dumps(timeline_meta, ensure_ascii=False)

    status_bar_html = """
          <div class="ios-status-bar">
            <span class="sb-time">9:41</span>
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
    font-family: 'BeVietnamPro', 'Nunito', 'Segoe UI', Arial, sans-serif;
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
    background: rgba(255, 255, 255, 0.90);
    backdrop-filter: blur(20px);
    border: 1px solid rgba(221, 216, 206, 0.95);
    border-radius: 30px;
    padding: 42px 44px;
    box-shadow: 0 32px 70px rgba(17, 24, 22, 0.08);
    will-change: transform, opacity;
  }}
  .hud-side-left {{
    left: 72px; top: 50%; width: 660px; margin-top: -220px;
  }}
  .hud-side-right {{
    right: 72px; top: 50%; width: 660px; margin-top: -220px;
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
    font-size: 14.5px; font-weight: 700; letter-spacing: 0.12em;
    color: #8A6420; margin-bottom: 14px;
  }}
  .title {{
    font-family: 'Nunito', 'BeVietnamPro', sans-serif;
    font-size: 44px; line-height: 1.16; font-weight: 800;
    color: #111816; margin-bottom: 16px; letter-spacing: -0.02em;
  }}
  .subtitle {{
    font-size: 20px; line-height: 1.52; font-weight: 500;
    color: #374151; margin-bottom: 24px;
  }}
  .chips {{
    display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 24px;
  }}
  .chip {{
    padding: 8px 16px; border-radius: 999px;
    background: #F3F1EC; border: 1px solid #DFDBD2;
    font-size: 14.5px; font-weight: 600; color: #111816;
  }}
  .chip.active {{
    background: #111816; color: #FAF9F6; border-color: #111816;
    box-shadow: 0 8px 18px rgba(17, 24, 22, 0.14);
  }}
  .badge-row {{ display: flex; align-items: center; }}
  .amber-badge {{
    display: inline-flex; align-items: center; gap: 10px;
    padding: 13px 22px; border-radius: 15px;
    background: #C88A2E; color: #FFFFFF;
    font-size: 16.5px; font-weight: 700; letter-spacing: 0.01em;
    box-shadow: 0 12px 26px rgba(200, 138, 46, 0.28);
    white-space: nowrap;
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
    transform: translateZ(36px);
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
    width: 9px; height: 9px; border-radius: 50%; background: #C88A2E;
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
            <img id="screen-img" alt="PTC1 App Screen" />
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

window.renderAtTime = async function(t) {{
  const safeT = clamp(t, 0, TOTAL);
  document.getElementById("global-progress").style.width = ((safeT / TOTAL) * 100).toFixed(2) + "%";

  let activeScene = SCENES[0];
  for (const s of SCENES) {{
    if (safeT >= s.start && safeT <= s.end) {{
      activeScene = s;
      break;
    }}
  }}

  document.getElementById("step-label").textContent = String(activeScene.index).padStart(2, "0") + " / " + String(SCENES.length).padStart(2, "0");

  for (const s of SCENES) {{
    const hud = document.getElementById("hud-" + s.index);
    const fade = 0.50;
    let alpha = 0;
    if (safeT >= s.start && safeT <= s.end) {{
      const inA = clamp((safeT - s.start) / fade, 0, 1);
      const outA = s.index === SCENES.length ? 1 : clamp((s.end - safeT) / fade, 0, 1);
      alpha = Math.min(inA, outA);
    }}
    hud.style.opacity = alpha.toFixed(4);
    if (alpha > 0.001) {{
      const p = clamp((safeT - s.start) / s.duration, 0, 1);
      const enter = easeOutCubic(clamp((safeT - s.start) / 0.75, 0, 1));
      const slideX = s.hudSide === "left" ? -(1 - enter) * 24 : (s.hudSide === "right" ? (1 - enter) * 24 : 0);
      const slideY = s.hudSide === "bottom" ? (1 - enter) * 24 : (1 - enter) * 12;
      hud.style.transform = `translate3d(${{slideX.toFixed(1)}}px, ${{slideY.toFixed(1)}}px, 0)`;
      const chips = hud.querySelectorAll(".chip");
      if (chips.length > 0) {{
        const activeIdx = Math.min(chips.length - 1, Math.floor(p * chips.length));
        chips.forEach((c, idx) => c.classList.toggle("active", idx <= activeIdx));
      }}
    }}
  }}

  const localT = clamp(safeT - activeScene.start, 0, activeScene.duration);
  const p = clamp(localT / activeScene.duration, 0, 1);
  const cam = sampleCamera(activeScene.camera, p);
  const floatY = Math.sin(safeT * 1.45) * 4.0;

  const rig = document.getElementById("phone-rig");
  rig.style.transform =
    `translate3d(${{cam.x.toFixed(2)}}px, ${{(cam.y + floatY).toFixed(2)}}px, ${{cam.z.toFixed(2)}}px) ` +
    `rotateX(${{cam.rx.toFixed(2)}}deg) rotateY(${{cam.ry.toFixed(2)}}deg) rotateZ(${{cam.rz.toFixed(2)}}deg) ` +
    `scale(${{cam.s.toFixed(4)}})`;

  const shadow = document.getElementById("phone-shadow");
  shadow.style.transform = `translate3d(${{(cam.x * 0.92).toFixed(1)}}px, 0, 0) scale(${{(0.92 + (1 - cam.s) * 0.45).toFixed(3)}})`;

  const glare = document.getElementById("glass-glare");
  const glareShift = cam.ry * 1.5;
  glare.style.background = `linear-gradient(${{(122 + glareShift).toFixed(1)}}deg, rgba(255,255,255,0.20) 0%, rgba(255,255,255,0.04) 26%, transparent 48%, rgba(255,255,255,0.03) 85%)`;

  // Multi-phase Floating 3D Callout badge beside the phone
  const callout = document.getElementById("floating-callout");
  const calloutLabel = document.getElementById("callout-label");
  let activeCue = null;
  for (const cue of activeScene.callouts || []) {{
    if (localT >= cue.start && localT < cue.end) {{
      activeCue = cue;
      break;
    }}
  }}
  if (activeCue) {{
    const span = Math.max(0.05, activeCue.end - activeCue.start);
    const fadeEdge = Math.min(0.28, span * 0.45);
    const callIn = easeOutCubic(clamp((localT - activeCue.start) / fadeEdge, 0, 1));
    const callOut = clamp((activeCue.end - localT) / fadeEdge, 0, 1);
    callout.style.opacity = Math.min(callIn, callOut).toFixed(3);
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
  }} else {{
    callout.style.opacity = "0";
  }}

  // Outro fade-out veil synchronized with audio fade-out
  const fadeVeil = document.getElementById("fade-veil");
  if (activeScene.fadeOutS > 0 && localT >= activeScene.duration - activeScene.fadeOutS) {{
    const uFade = clamp((localT - (activeScene.duration - activeScene.fadeOutS)) / activeScene.fadeOutS, 0, 1);
    fadeVeil.style.opacity = easeInOutCubic(uFade).toFixed(4);
  }} else {{
    fadeVeil.style.opacity = "0";
  }}

  // Outro 3-Phone Fan-out wings
  const wingL = document.getElementById("wing-left");
  const wingR = document.getElementById("wing-right");
  if (activeScene.mode === "outro") {{
    const fan = easeOutCubic(clamp((localT - 0.35) / 1.35, 0, 1));
    wingL.style.opacity = (fan * 0.96).toFixed(3);
    wingR.style.opacity = (fan * 0.96).toFixed(3);
    wingL.style.transform =
      `translate3d(${{(-315 * fan).toFixed(1)}}px, ${{( -64 + floatY * 0.6).toFixed(1)}}px, -110px) ` +
      `rotateX(4deg) rotateY(${{(24 * fan).toFixed(1)}}deg) scale(${{(0.58 + 0.04 * fan).toFixed(3)}})`;
    wingR.style.transform =
      `translate3d(${{(315 * fan).toFixed(1)}}px, ${{( -64 + floatY * 0.6).toFixed(1)}}px, -110px) ` +
      `rotateX(4deg) rotateY(${{(-24 * fan).toFixed(1)}}deg) scale(${{(0.58 + 0.04 * fan).toFixed(3)}})`;
  }} else {{
    wingL.style.opacity = "0";
    wingR.style.opacity = "0";
  }}

  // Deterministic screen frame update via <img> + decode()
  if (activeScene.frameBaseUri) {{
    const frameIdx = activeScene.freezeFrame !== null && activeScene.freezeFrame !== undefined
      ? Math.min(activeScene.frameCount - 1, Math.max(0, activeScene.freezeFrame))
      : Math.min(activeScene.frameCount - 1, Math.max(0, Math.floor(p * (activeScene.frameCount - 1))));
    const nextSrc = activeScene.frameBaseUri + "/frame_" + pad4(frameIdx) + ".jpg";
    if (nextSrc !== lastSrc) {{
      const img = document.getElementById("screen-img");
      img.src = nextSrc;
      lastSrc = nextSrc;
      if (img.decode) {{
        try {{ await img.decode(); }} catch (_) {{}}
      }}
    }}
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
    root = Path(__file__).resolve().parent.parent
    out = render_product_demo(
        captures_dir=root / "docs" / "demo-captures",
        output_mp4=root / "docs" / "ptc1_product_demo_3d.mp4",
        fps=30,
        fonts_dir=root / "mobile" / "assets" / "fonts",
    )
    print(f"Rendered product demo 3D video: {out}")
