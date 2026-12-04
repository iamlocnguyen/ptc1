"""Unit & pipeline tests for scripts/media/build_showcase_video.py and scripts/media/capture_demo_clips.py."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.media.build_showcase_video import (  # noqa: E402
    DEMO_SCENES,
    FOCUS_DIM_ALPHA,
    FORBIDDEN_TECH_TERMS,
    MIN_EFFECTIVE_LOUPE_ZOOM,
    REQUIRED_KEYFRAMES,
    CalloutCue,
    CameraPose,
    DemoSceneSpec,
    FeatureProofItem,
    FeatureProofPhase,
    FocusRegion,
    _build_font_face_css,
    _lowpass_fir,
    build_product_demo_html,
    compute_loupe_layout,
    rects_intersect,
    render_product_demo,
    render_video,
    select_sfx_tap_times,
    synthesize_demo_audio,
    synthesize_lofi_audio,
    validate_demo_scene,
    validate_focus_region,
    validate_keyframes,
    validate_proof_phase,
)
from scripts.media.capture_demo_clips import (  # noqa: E402
    DEFAULT_DEMO_DB_NAME,
    VALID_SCENE_KEYS,
    _install_demo_safety_routes,
    _prefetch_demo_image_cache,
    _safe_drop_demo_db,
    _seed_demo_hero_reviews,
    _sniff_image_mime,
    extract_demo_clock_hhmm,
    assert_isolated_demo_db_connection,
    clone_demo_db,
    drop_demo_db,
    filter_demo_api_payload,
    is_budget_fit_lucky_pick,
    is_demo_safe_restaurant,
    is_lucky_pick_safe,
    plan_demo_image_dedup,
    resample_frames_to_cfr,
    validate_capture_inputs,
    validate_capture_manifest,
    validate_demo_db_target,
    validate_scene_keys,
)


def _create_dummy_keyframes(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in REQUIRED_KEYFRAMES:
        (folder / name).write_bytes(b"\xff\xd8\xff\xe0dummy-jpeg")


def _create_dummy_captures(folder: Path, scene_keys: tuple[str, ...] = VALID_SCENE_KEYS) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    scenes_meta: dict[str, dict] = {}
    for key in scene_keys:
        sdir = folder / key
        sdir.mkdir(parents=True, exist_ok=True)
        (sdir / "frame_0000.jpg").write_bytes(b"\xff\xd8\xff\xe0dummy-frame")
        scenes_meta[key] = {
            "key": key,
            "fps": 30,
            "duration_s": 8.0,
            "frame_count": 1,
            "tap_events": [{"t": 1.5, "x_norm": 0.5, "y_norm": 0.5, "label": "tap"}],
        }
    (folder / "manifest.json").write_text(
        json.dumps({"fps": 30, "scenes": scenes_meta}),
        encoding="utf-8",
    )


def test_validate_keyframes_happy_path(tmp_path: Path) -> None:
    _create_dummy_keyframes(tmp_path)
    resolved = validate_keyframes(tmp_path)
    assert len(resolved) == len(REQUIRED_KEYFRAMES)


def test_validate_keyframes_missing_and_empty_s1(tmp_path: Path) -> None:
    _create_dummy_keyframes(tmp_path)
    (tmp_path / REQUIRED_KEYFRAMES[-1]).unlink()
    with pytest.raises(FileNotFoundError):
        validate_keyframes(tmp_path)

    (tmp_path / REQUIRED_KEYFRAMES[-1]).write_bytes(b"")
    with pytest.raises(ValueError):
        validate_keyframes(tmp_path)


def test_synthesize_lofi_audio_happy_and_no_clipping_s6(tmp_path: Path) -> None:
    wav_path = tmp_path / "test_bgm.wav"
    result = synthesize_lofi_audio(wav_path, duration_s=2.0, sample_rate=44100)
    assert result == wav_path
    assert wav_path.is_file()

    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 44100
        frames = wf.readframes(wf.getnframes())

    samples = np.frombuffer(frames, dtype="<i2")
    assert len(samples) == 44100 * 2 * 2
    peak = int(np.max(np.abs(samples)))
    assert 0 < peak <= int(0.90 * 32767)


@pytest.mark.parametrize("duration_s,sample_rate", [(0.0, 44100), (-1.5, 44100), (2.0, 0), (2.0, -44100)])
def test_synthesize_lofi_audio_invalid_bounds_s2(tmp_path: Path, duration_s: float, sample_rate: int) -> None:
    wav_path = tmp_path / "bad.wav"
    with pytest.raises(ValueError):
        synthesize_lofi_audio(wav_path, duration_s=duration_s, sample_rate=sample_rate)
    assert not wav_path.exists()


def test_render_video_invalid_params_and_missing_keyframes_s1_s2(tmp_path: Path) -> None:
    out_mp4 = tmp_path / "out.mp4"
    with pytest.raises(ValueError):
        render_video(tmp_path, out_mp4, fps=0)
    with pytest.raises(ValueError):
        render_video(tmp_path, out_mp4, fps=30, scenes=())
    with pytest.raises(FileNotFoundError):
        render_video(tmp_path, out_mp4, fps=30)
    assert not out_mp4.exists()


def test_render_video_cleans_up_ffmpeg_on_playwright_error_s9(tmp_path: Path) -> None:
    _create_dummy_keyframes(tmp_path)
    out_mp4 = tmp_path / "failed.mp4"

    mock_proc = MagicMock()
    mock_proc.stdin = MagicMock()
    mock_proc.stderr = None

    with (
        patch("scripts.media.build_showcase_video.subprocess.Popen", return_value=mock_proc),
        patch("scripts.media.build_showcase_video.sync_playwright", side_effect=RuntimeError("browser boom")),
    ):
        with pytest.raises(RuntimeError, match="browser boom"):
            render_video(tmp_path, out_mp4, fps=30)

    mock_proc.stdin.close.assert_called_once()
    mock_proc.kill.assert_called_once()
    mock_proc.wait.assert_called_once()
    assert not out_mp4.exists()
    assert not out_mp4.with_name(out_mp4.name + ".part.mp4").exists()


def test_validate_capture_inputs_and_manifest_s1_s2(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    with pytest.raises(FileNotFoundError):
        validate_capture_inputs(web_dir, fps=30)

    web_dir.mkdir()
    with pytest.raises(FileNotFoundError):
        validate_capture_inputs(web_dir, fps=30)

    (web_dir / "index.html").write_text("<html></html>", encoding="utf-8")
    validate_capture_inputs(web_dir, fps=30)

    with pytest.raises(ValueError):
        validate_capture_inputs(web_dir, fps=0)

    cap_dir = tmp_path / "captures"
    with pytest.raises(FileNotFoundError):
        validate_capture_manifest(cap_dir, ("scene_1_onboarding",))

    _create_dummy_captures(cap_dir)
    manifest = validate_capture_manifest(cap_dir, ("scene_1_onboarding", "scene_7_map"))
    assert manifest["fps"] == 30

    (cap_dir / "scene_7_map" / "frame_0000.jpg").write_bytes(b"")
    with pytest.raises(FileNotFoundError):
        validate_capture_manifest(cap_dir, ("scene_7_map",))


def test_synthesize_demo_audio_happy_and_invalid_sfx_s2_s6(tmp_path: Path) -> None:
    wav_ok = tmp_path / "demo_ok.wav"
    synthesize_demo_audio(
        wav_ok,
        duration_s=3.0,
        tap_times_s=(0.5, 1.8),
        transition_times_s=(1.5,),
    )
    assert wav_ok.is_file()
    with wave.open(str(wav_ok), "rb") as wf:
        assert wf.getnchannels() == 2
        assert wf.getframerate() == 44100
        samples = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2")
    assert 0 < int(np.max(np.abs(samples))) <= int(0.90 * 32767)

    wav_bad = tmp_path / "demo_bad.wav"
    with pytest.raises(ValueError):
        synthesize_demo_audio(wav_bad, duration_s=2.0, tap_times_s=(-0.1,))
    with pytest.raises(ValueError):
        synthesize_demo_audio(wav_bad, duration_s=2.0, transition_times_s=(2.5,))
    assert not wav_bad.exists()


def test_build_product_demo_html_user_facing_and_xss_safe_s6_s8(tmp_path: Path) -> None:
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)

    html_doc, tap_times, tr_times = build_product_demo_html(cap_dir, scenes=DEMO_SCENES)
    assert len(tap_times) >= 3
    assert len(tr_times) == len(DEMO_SCENES) - 1

    lower_html = html_doc.lower()
    for term in FORBIDDEN_TECH_TERMS:
        assert term not in lower_html, f"Technical term '{term}' leaked into user-facing demo HTML"

    # S8: HTML escaping on untrusted copy fields
    injected_scene = (
        DemoSceneSpec(
            index=1,
            duration_s=2.0,
            capture_key="scene_2_home",
            eyebrow="01",
            title="<script>alert(1)</script>Món ngon",
            subtitle="Mô tả",
            badge="Hợp gu",
            chips=("<img src=x onerror=alert(1)>",),
            mode="home",
            camera_path=(CameraPose(0.0, 0, 0, 0, 0, 0, 0, 1.0),),
        ),
    )
    safe_html, _, _ = build_product_demo_html(cap_dir, scenes=injected_scene)
    assert "<script>alert(1)</script>" not in safe_html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in safe_html

    with pytest.raises(ValueError):
        build_product_demo_html(cap_dir, scenes=())


def test_render_product_demo_bounds_and_ffmpeg_cleanup_s2_s9(tmp_path: Path) -> None:
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)
    out_mp4 = tmp_path / "product_demo.mp4"

    with pytest.raises(ValueError):
        render_product_demo(cap_dir, out_mp4, fps=-1)
    with pytest.raises(ValueError):
        render_product_demo(cap_dir, out_mp4, fps=30, scenes=())
    assert not out_mp4.exists()

    # Simulate ffmpeg non-zero exit (S9 cleanup)
    mock_proc = MagicMock()
    mock_proc.stdin = MagicMock()
    mock_proc.stderr = MagicMock()
    mock_proc.stderr.read.return_value = b"codec error"
    mock_proc.returncode = 1

    mock_pw_cm = MagicMock()
    mock_pw = mock_pw_cm.__enter__.return_value
    mock_browser = mock_pw.chromium.launch.return_value
    mock_page = mock_browser.new_page.return_value
    mock_page.screenshot.return_value = b"jpg"

    one_scene = (DEMO_SCENES[0],)
    with (
        patch("scripts.media.build_showcase_video.subprocess.Popen", return_value=mock_proc),
        patch("scripts.media.build_showcase_video.sync_playwright", return_value=mock_pw_cm),
    ):
        with pytest.raises(RuntimeError, match="ffmpeg failed"):
            render_product_demo(cap_dir, out_mp4, fps=5, scenes=one_scene)

    assert not out_mp4.exists()
    assert not out_mp4.with_name(out_mp4.name + ".part.mp4").exists()


def test_resample_frames_to_cfr_happy_and_errors_s1_s2(tmp_path: Path) -> None:
    scene_dir = tmp_path / "scene_test"
    samples = [
        (0.0, b"frame-a"),
        (0.06, b"frame-b"),
        (0.15, b"frame-c"),
    ]
    count = resample_frames_to_cfr(samples, scene_dir, duration_s=0.2, fps=30)
    assert count == 6
    assert (scene_dir / "frame_0000.jpg").read_bytes() == b"frame-a"
    assert (scene_dir / "frame_0002.jpg").read_bytes() == b"frame-b"
    assert (scene_dir / "frame_0005.jpg").read_bytes() == b"frame-c"

    with pytest.raises(RuntimeError):
        resample_frames_to_cfr([], tmp_path / "empty", duration_s=1.0, fps=30)
    with pytest.raises(ValueError):
        resample_frames_to_cfr(samples, tmp_path / "bad_fps", duration_s=1.0, fps=0)
    with pytest.raises(ValueError):
        resample_frames_to_cfr(samples, tmp_path / "bad_dur", duration_s=0.0, fps=30)
    assert not (tmp_path / "bad_fps").exists()


def test_build_product_demo_html_callout_outside_phone_bezel_s11(tmp_path: Path) -> None:
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)

    html_doc, _, _ = build_product_demo_html(cap_dir, scenes=DEMO_SCENES)
    assert 'calc(100% + 22px)' in html_doc
    assert '"-150px"' not in html_doc
    assert 'id="fade-veil"' in html_doc
    assert "width: 576px;" in html_doc
    assert len(DEMO_SCENES) == 8
    assert DEMO_SCENES[0].capture_key == "scene_1_onboarding"
    assert sum(s.duration_s for s in DEMO_SCENES) == pytest.approx(84.0)
    # Bảo đảm không nhảy cóc trái-phải và phóng lớn điện thoại rõ nét (scale >= 1.03) ở các cảnh app (1..7)
    for sc in DEMO_SCENES[:-1]:
        assert sc.hud_side == "left"
        assert max(p.scale for p in sc.camera_path) >= 1.04


def test_validate_demo_scene_callouts_and_fade_s1_s2_s6(tmp_path: Path) -> None:
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)

    base_cam = (CameraPose(0.0, 0, 0, 0, 0, 0, 0, 1.0),)

    # Happy path: multi-phase non-overlapping callouts + outro fade_out_s
    valid_scene = DemoSceneSpec(
        index=1,
        duration_s=8.0,
        capture_key="scene_2_home",
        eyebrow="01",
        title="Món ngon",
        subtitle="Mô tả",
        badge="Hợp thời tiết",
        chips=("Chip 1",),
        mode="home",
        camera_path=base_cam,
        callouts=(
            CalloutCue(0.5, 3.5, "Pha 1", 20.0),
            CalloutCue(3.5, 7.5, "Pha 2", 60.0),
        ),
        fade_out_s=0.9,
    )
    validate_demo_scene(valid_scene)
    html_doc, _, _ = build_product_demo_html(cap_dir, scenes=(valid_scene,))
    assert "Pha 1" in html_doc and "Pha 2" in html_doc

    # S1: empty callout text
    with pytest.raises(ValueError, match="text must not be empty"):
        validate_demo_scene(
            DemoSceneSpec(
                index=1, duration_s=5.0, capture_key="scene_2_home",
                eyebrow="01", title="T", subtitle="S", badge="B", chips=(), mode="home",
                camera_path=base_cam, callouts=(CalloutCue(0.5, 2.0, "   ", 30.0),),
            )
        )

    # S2: invalid time range & y_pct & fade_out_s
    for bad_cue in (
        CalloutCue(-0.1, 2.0, "Bad", 30.0),
        CalloutCue(2.0, 2.0, "Bad", 30.0),
        CalloutCue(1.0, 6.0, "Bad", 30.0),
        CalloutCue(1.0, 2.0, "Bad", 105.0),
    ):
        with pytest.raises(ValueError):
            validate_demo_scene(
                DemoSceneSpec(
                    index=1, duration_s=5.0, capture_key="scene_2_home",
                    eyebrow="01", title="T", subtitle="S", badge="B", chips=(), mode="home",
                    camera_path=base_cam, callouts=(bad_cue,),
                )
            )

    with pytest.raises(ValueError, match="fade_out_s"):
        validate_demo_scene(
            DemoSceneSpec(
                index=1, duration_s=5.0, capture_key="scene_2_home",
                eyebrow="01", title="T", subtitle="S", badge="B", chips=(), mode="home",
                camera_path=base_cam, fade_out_s=5.0,
            )
        )

    # S6: overlapping cues
    with pytest.raises(ValueError, match="overlapping"):
        validate_demo_scene(
            DemoSceneSpec(
                index=1, duration_s=5.0, capture_key="scene_2_home",
                eyebrow="01", title="T", subtitle="S", badge="B", chips=(), mode="home",
                camera_path=base_cam,
                callouts=(CalloutCue(0.5, 3.0, "A", 20.0), CalloutCue(2.5, 4.5, "B", 60.0)),
            )
        )


def test_validate_scene_keys_and_audio_fade_bounds_s1_s2(tmp_path: Path) -> None:
    assert validate_scene_keys(None) == VALID_SCENE_KEYS
    assert validate_scene_keys(["scene_2_home", "scene_4_explore", "scene_2_home"]) == (
        "scene_2_home",
        "scene_4_explore",
    )
    with pytest.raises(ValueError):
        validate_scene_keys([])
    with pytest.raises(ValueError):
        validate_scene_keys(["scene_unknown"])

    wav_bad = tmp_path / "bad_fade.wav"
    with pytest.raises(ValueError, match="fade_out_s"):
        synthesize_demo_audio(wav_bad, duration_s=2.0, fade_out_s=2.5)
    assert not wav_bad.exists()


def test_demo_restaurant_safety_filter_s1_s2_s6() -> None:
    # Happy path: clean restaurants & dishes pass
    assert is_demo_safe_restaurant("Mi sushi", "Sushi cá hồi tươi") is True
    assert is_demo_safe_restaurant("Dan Dan | Hong Kong BBQ Kitchen | Trâu Quỳ, Gia Lâm") is True
    assert is_demo_safe_restaurant("Bánh xèo không dầu mỡ - Bếp An Nhiên") is True

    # S1: empty / whitespace
    assert is_demo_safe_restaurant("") is False
    assert is_demo_safe_restaurant("   ") is False

    # S2/S6: kaomoji & sensitive restaurant names
    assert is_demo_safe_restaurant("Hiệp Huy - Đặc Sản Nem Nướng Nha Trang ⊂((・⊥・))⊃") is False
    assert is_demo_safe_restaurant("THỊT CHÓ ANH BÉO Chuyên thịt chó Tiểu Hổ") is False
    assert is_demo_safe_restaurant("Quán Ngon", "Thịt chó hấp") is False

    assert is_lucky_pick_safe({"restaurant": {"id": 338, "name": "Mi sushi"}}) is True
    assert is_lucky_pick_safe({"restaurant": {"id": 185, "name": "THỊT CHÓ ANH BÉO"}}) is False
    assert is_lucky_pick_safe({}) is False

    filtered = filter_demo_api_payload([
        {"id": 338, "name": "Mi sushi", "latitude": 21.0},
        {"id": 185, "name": "THỊT CHÓ ANH BÉO", "latitude": 21.0},
        {"id": 182, "name": "Hiệp Huy ⊂((・⊥・))⊃", "latitude": 21.0},
    ])
    assert len(filtered) == 1
    assert filtered[0]["name"] == "Mi sushi"

    ctx_filtered = filter_demo_api_payload({
        "hero_restaurant": {"id": 182, "name": "Hiệp Huy ⊂((・⊥・))⊃", "latitude": 21.0},
        "recommended_restaurants": [
            {"id": 185, "name": "THỊT CHÓ ANH BÉO", "latitude": 21.0},
            {"id": 291, "name": "Nem Nướng Cô Trắm", "latitude": 21.0},
            {"id": 338, "name": "Mi sushi", "latitude": 21.0},
        ],
    })
    assert ctx_filtered["hero_restaurant"]["id"] == 291
    assert [r["id"] for r in ctx_filtered["recommended_restaurants"]] == [338]


def test_render_product_demo_ffmpeg_tv_bt709_color_args_s6(tmp_path: Path) -> None:
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)
    out_mp4 = tmp_path / "color_check.mp4"

    captured_cmd: list[str] = []

    def _fake_popen(cmd, **_kwargs):
        captured_cmd.extend(cmd)
        part_path = Path(cmd[-1])
        part_path.write_bytes(b"fake-mp4")
        proc = MagicMock()
        proc.stdin = MagicMock()
        proc.stderr = MagicMock()
        proc.stderr.read.return_value = b""
        proc.returncode = 0
        return proc

    mock_pw_cm = MagicMock()
    mock_pw = mock_pw_cm.__enter__.return_value
    mock_browser = mock_pw.chromium.launch.return_value
    mock_page = mock_browser.new_page.return_value
    mock_page.screenshot.return_value = b"jpg"

    one_scene = (DEMO_SCENES[0],)
    with (
        patch("scripts.media.build_showcase_video.subprocess.Popen", side_effect=_fake_popen),
        patch("scripts.media.build_showcase_video.sync_playwright", return_value=mock_pw_cm),
    ):
        render_product_demo(cap_dir, out_mp4, fps=5, scenes=one_scene)

    assert out_mp4.is_file()
    assert "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p" in captured_cmd
    assert "-color_range" in captured_cmd
    assert "tv" in captured_cmd


def test_demo_db_isolation_guards_and_clone_s1_s5_s9() -> None:
    """Kiểm tra guard bảo vệ DB gốc (S1/S5) và clone_demo_db giữ nguyên password & xử lý lỗi pg_dump (S9)."""
    # Happy path
    validate_demo_db_target("ptc1_db", DEFAULT_DEMO_DB_NAME)

    # S1 / S2: tên DB rỗng hoặc chứa ký tự không hợp lệ
    for bad_name in ("", "   ", "ptc1;drop", "123_demo", "ptc1-demo"):
        with pytest.raises(ValueError):
            validate_demo_db_target("ptc1_db", bad_name)

    # S5: nghiêm cấm chạm vào DB gốc / DB hệ thống / trùng DB nguồn
    for protected in ("ptc1_db", "PTC1_DB", "ptc1_test_db", "postgres", "template0", "template1", "custom_src"):
        with pytest.raises(ValueError, match="protected database"):
            validate_demo_db_target("custom_src", protected)

    with pytest.raises(ValueError):
        clone_demo_db("", DEFAULT_DEMO_DB_NAME)
    with pytest.raises(ValueError):
        drop_demo_db("postgresql+psycopg://postgres:2005@localhost:5432/ptc1_db", "ptc1_db")

    # Happy path clone_demo_db với subprocess mock: password không bị che ***
    mock_dump = MagicMock()
    mock_dump.stdout = MagicMock()
    mock_dump.wait.return_value = 0
    with (
        patch("scripts.media.capture_demo_clips._resolve_pg_tool", side_effect=lambda name: f"/bin/{name}"),
        patch("scripts.media.capture_demo_clips.subprocess.run") as mock_run,
        patch("scripts.media.capture_demo_clips.subprocess.Popen", return_value=mock_dump),
    ):
        demo_url = clone_demo_db("postgresql+psycopg://postgres:2005@localhost:5432/ptc1_db", "ptc1_demo")
        assert demo_url == "postgresql+psycopg://postgres:2005@localhost:5432/ptc1_demo"
        assert "***" not in demo_url
        assert mock_run.call_count == 3

    # S9: pg_dump trả exit code != 0 phải báo lỗi và đóng stdout
    mock_dump_fail = MagicMock()
    mock_dump_fail.stdout = MagicMock()
    mock_dump_fail.wait.return_value = 2
    with (
        patch("scripts.media.capture_demo_clips._resolve_pg_tool", side_effect=lambda name: f"/bin/{name}"),
        patch("scripts.media.capture_demo_clips.subprocess.run"),
        patch("scripts.media.capture_demo_clips.subprocess.Popen", return_value=mock_dump_fail),
    ):
        with pytest.raises(RuntimeError, match="pg_dump failed"):
            clone_demo_db("postgresql+psycopg://postgres:2005@localhost:5432/ptc1_db", "ptc1_demo")
    mock_dump_fail.stdout.close.assert_called_once()


EXPECTED_FOCUS_CUES: set[tuple[int, int]] = {
    (1, 3),
    (1, 4),
    (1, 5),
    (1, 6),
    (1, 7),
    (3, 1),
    (4, 3),
    (5, 2),
    (5, 3),
    (6, 3),
    (7, 2),
    (7, 3),
}

EXPECTED_LOUPE_CUES: set[tuple[int, int]] = {
    (4, 3),
}


def test_focus_region_spotlight_and_loupe_validation_s1_s2_s6_s11(tmp_path: Path) -> None:
    """Validate selective FocusRegion curation, non-dimming ring, bounds/types (S1/S2/S6) and HTML markup (S11)."""
    assert FOCUS_DIM_ALPHA == pytest.approx(0.0)
    assert MIN_EFFECTIVE_LOUPE_ZOOM == pytest.approx(1.6)

    actual_focus: set[tuple[int, int]] = set()
    actual_loupe: set[tuple[int, int]] = set()
    all_cues: list[tuple[int, int, CalloutCue]] = []
    for sc in DEMO_SCENES[:-1]:
        assert sc.callouts
        for cue_idx, cue in enumerate(sc.callouts, start=1):
            all_cues.append((sc.index, cue_idx, cue))
            if cue.focus is not None:
                actual_focus.add((sc.index, cue_idx))
                validate_focus_region(cue.focus)
                assert 0.0 < cue.focus.w * cue.focus.h <= 0.35
                if cue.focus.show_loupe:
                    actual_loupe.add((sc.index, cue_idx))
                    assert cue.focus.zoom >= MIN_EFFECTIVE_LOUPE_ZOOM
            else:
                assert cue.text.strip()
                assert 5.0 <= cue.y_pct <= 95.0

    assert len(all_cues) == 25
    assert actual_focus == EXPECTED_FOCUS_CUES
    assert actual_loupe == EXPECTED_LOUPE_CUES
    assert any(cue.focus is None for _, _, cue in all_cues)
    assert any(cue.focus is not None for _, _, cue in all_cues)

    # Scrolling home scene (index 2) must stay clean without static spotlight/loupe
    home_scene = next(sc for sc in DEMO_SCENES if sc.index == 2)
    assert all(cue.focus is None for cue in home_scene.callouts)

    # Scene 5 Donut Macro sheet focus wraps dish title + 280 kcal + heart + Donut Macro card without 1.0x loupe clutter
    macro_focus = next(cue.focus for sc_idx, cue_idx, cue in all_cues if (sc_idx, cue_idx) == (5, 2))
    assert macro_focus is not None
    assert macro_focus.show_loupe is False
    assert macro_focus.y <= 0.640
    assert macro_focus.y + macro_focus.h >= 0.935
    assert macro_focus.y + macro_focus.h <= 1.0

    # Boundary valid values (x=0, y=0, x+w=1, y+h=1, zoom=1.0 when show_loupe=False, zoom=1.6 when show_loupe=True)
    for shape in ("rect", "pill", "circle"):
        for side in ("left", "right", "auto"):
            validate_focus_region(FocusRegion(0.0, 0.0, 1.0, 1.0, shape=shape, zoom=1.0, loupe_side=side, show_loupe=False))
            validate_focus_region(FocusRegion(0.1, 0.1, 0.3, 0.1, shape=shape, zoom=1.6, loupe_side=side, show_loupe=True))

    # S1: wrong type / empty shape / bool / non-bool show_loupe
    with pytest.raises(TypeError):
        validate_focus_region("not-a-focus")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        validate_focus_region(FocusRegion(0.1, 0.1, 0.5, 0.2, shape=""))
    with pytest.raises(ValueError):
        validate_focus_region(FocusRegion(True, 0.1, 0.5, 0.2))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="show_loupe"):
        validate_focus_region(FocusRegion(0.1, 0.1, 0.5, 0.2, zoom=2.0, show_loupe="yes"))  # type: ignore[arg-type]

    # S2 & S6: out of bounds, zero/negative size, NaN/Inf, invalid zoom, show_loupe with fake zoom < 1.6
    bad_regions = (
        FocusRegion(-0.01, 0.1, 0.3, 0.2),
        FocusRegion(0.1, -0.01, 0.3, 0.2),
        FocusRegion(0.1, 0.1, 0.0, 0.2),
        FocusRegion(0.1, 0.1, 0.3, -0.1),
        FocusRegion(0.8, 0.1, 0.25, 0.2),
        FocusRegion(0.1, 0.85, 0.2, 0.2),
        FocusRegion(0.1, 0.1, 0.2, 0.2, zoom=0.95),
        FocusRegion(0.1, 0.1, 0.2, 0.2, zoom=4.0),
        FocusRegion(0.1, 0.1, 0.2, 0.2, zoom=1.25, show_loupe=True),
        FocusRegion(0.1, 0.1, 0.2, 0.2, shape="triangle"),
        FocusRegion(0.1, 0.1, 0.2, 0.2, loupe_side="top"),
        FocusRegion(float("nan"), 0.1, 0.2, 0.2),
        FocusRegion(0.1, 0.1, float("inf"), 0.2),
    )
    for bad in bad_regions:
        with pytest.raises(ValueError):
            validate_focus_region(bad)

    # S6: validate_demo_scene rejects invalid FocusRegion before any HTML/render side-effect
    bad_scene = DemoSceneSpec(
        index=1,
        duration_s=5.0,
        capture_key="scene_2_home",
        eyebrow="01",
        title="T",
        subtitle="S",
        badge="B",
        chips=(),
        mode="home",
        camera_path=(CameraPose(0.0, 0, 0, 0, 0, 0, 0, 1.0),),
        callouts=(CalloutCue(0.5, 3.0, "Highlight", 30.0, focus=FocusRegion(0.9, 0.1, 0.2, 0.2)),),
    )
    with pytest.raises(ValueError, match="exceeds viewport"):
        validate_demo_scene(bad_scene)

    # S11: generated HTML includes Spotlight mask, ring, Magnifier Loupe, SVG connector, clean reset & zero tech terms
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)
    html_doc, _, _ = build_product_demo_html(cap_dir, scenes=DEMO_SCENES)
    for marker in (
        'id="focus-overlay"',
        'id="spotlight-mask"',
        'id="spotlight-cutout"',
        'id="focus-ring"',
        'id="magnifier-loupe"',
        'id="loupe-img"',
        'id="connector-overlay"',
        'id="connector-path"',
        'loupe.style.transform = "none"',
        'connPath.setAttribute("d", "")',
    ):
        assert marker in html_doc
    for term in FORBIDDEN_TECH_TERMS:
        assert term not in html_doc.lower()


def test_feature_proof_phases_validation_xss_and_layout_s1_s2_s5_s6_s8_s11(tmp_path: Path) -> None:
    """Validate FeatureProofPhase coverage across Scenes 1..5, bounds/overlap (S1/S2/S6), XSS (S8), and layout (S11)."""
    # Happy path: Scenes 1..5 all define non-overlapping proof_phases covering [0, duration_s]
    for sc in DEMO_SCENES[:-1]:
        assert sc.proof_phases, f"Scene {sc.index} must define FeatureProofPhase items"
        assert sc.proof_phases[0].start_s == pytest.approx(0.0)
        assert sc.proof_phases[-1].end_s == pytest.approx(sc.duration_s)
        for ph in sc.proof_phases:
            validate_proof_phase(ph, sc.duration_s)
            assert ph.chip_index < len(sc.chips)
        # Camera choreography settles into low-distortion reading angle (|rot_y| <= 6 deg)
        assert any(abs(pose.rot_y) <= 6.0 for pose in sc.camera_path)

    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)
    html_doc, _, _ = build_product_demo_html(cap_dir, scenes=DEMO_SCENES)
    for sc in DEMO_SCENES[:-1]:
        assert f'id="proof-stage-{sc.index}"' in html_doc
        assert f'id="badge-{sc.index}"' in html_doc
    assert "verticallyClearOfHud" in html_doc
    for term in FORBIDDEN_TECH_TERMS:
        assert term not in html_doc.lower()

    # S1: empty kicker/headline/items/label/value & wrong types
    with pytest.raises(TypeError):
        validate_proof_phase("bad", 5.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="kicker"):
        validate_proof_phase(
            FeatureProofPhase(0.0, 2.0, "  ", "Tiêu đề", (FeatureProofItem("A", "1"),)),
            5.0,
        )
    with pytest.raises(ValueError, match="headline"):
        validate_proof_phase(
            FeatureProofPhase(0.0, 2.0, "KICKER", "", (FeatureProofItem("A", "1"),)),
            5.0,
        )
    with pytest.raises(ValueError, match="items must not be empty"):
        validate_proof_phase(
            FeatureProofPhase(0.0, 2.0, "KICKER", "Tiêu đề", ()),
            5.0,
        )
    with pytest.raises(ValueError, match="label"):
        validate_proof_phase(
            FeatureProofPhase(0.0, 2.0, "KICKER", "Tiêu đề", (FeatureProofItem("", "1"),)),
            5.0,
        )
    with pytest.raises(ValueError, match="value"):
        validate_proof_phase(
            FeatureProofPhase(0.0, 2.0, "KICKER", "Tiêu đề", (FeatureProofItem("A", "  "),)),
            5.0,
        )

    # S2: invalid time range, NaN, bad kind/accent/chip_index
    for bad_phase in (
        FeatureProofPhase(-0.1, 2.0, "K", "H", (FeatureProofItem("A", "1"),)),
        FeatureProofPhase(2.0, 2.0, "K", "H", (FeatureProofItem("A", "1"),)),
        FeatureProofPhase(1.0, 6.0, "K", "H", (FeatureProofItem("A", "1"),)),
        FeatureProofPhase(float("nan"), 2.0, "K", "H", (FeatureProofItem("A", "1"),)),
        FeatureProofPhase(0.0, 2.0, "K", "H", (FeatureProofItem("A", "1"),), kind="unknown"),
        FeatureProofPhase(0.0, 2.0, "K", "H", (FeatureProofItem("A", "1", accent="neon"),)),
        FeatureProofPhase(0.0, 2.0, "K", "H", (FeatureProofItem("A", "1"),), chip_index=-1),
    ):
        with pytest.raises(ValueError):
            validate_proof_phase(bad_phase, 5.0)

    # S6: overlapping proof_phases rejected before rendering
    base_cam = (CameraPose(0.0, 0, 0, 0, 0, 0, 0, 1.0),)
    overlap_scene = DemoSceneSpec(
        index=1,
        duration_s=5.0,
        capture_key="scene_2_home",
        eyebrow="01",
        title="T",
        subtitle="S",
        badge="B",
        chips=("C1",),
        mode="home",
        camera_path=base_cam,
        proof_phases=(
            FeatureProofPhase(0.0, 3.0, "K1", "H1", (FeatureProofItem("A", "1"),)),
            FeatureProofPhase(2.5, 5.0, "K2", "H2", (FeatureProofItem("B", "2"),)),
        ),
    )
    with pytest.raises(ValueError, match="overlapping proof phases"):
        validate_demo_scene(overlap_scene)

    # S8: XSS & </script> breakout inside proof_phases is safely escaped
    xss_scene = DemoSceneSpec(
        index=1,
        duration_s=4.0,
        capture_key="scene_2_home",
        eyebrow="01",
        title="Món ngon",
        subtitle="Mô tả",
        badge="Hợp gu",
        chips=("C1",),
        mode="home",
        camera_path=base_cam,
        proof_phases=(
            FeatureProofPhase(
                0.0,
                4.0,
                "</script><script>alert(1)</script>",
                "Tiêu đề <img src=x onerror=alert(1)>",
                (FeatureProofItem("<b>Nhãn</b>", "Giá trị \u2028 OK"),),
            ),
        ),
    )
    xss_html, _, _ = build_product_demo_html(cap_dir, scenes=(xss_scene,))
    assert "<script>alert(1)</script>" not in xss_html
    assert "&lt;/script&gt;&lt;script&gt;alert(1)&lt;/script&gt;" in xss_html
    assert "\u2028" not in xss_html


def test_loupe_layout_invariants_never_overlap_hud_or_phone_s1_s2_s6_s11(tmp_path: Path) -> None:
    """Verify Magnifier Loupe mathematical non-overlap invariants across all scenes & error cases (S1/S2/S6/S11)."""
    hud_rect = (60.0, 256.0, 636.0, 824.0)
    rig_rect = (1080.0, 72.0, 1516.0, 1025.0)

    # Happy path: verify every active FocusRegion in DEMO_SCENES separates cleanly from HUD and Phone
    for sc in DEMO_SCENES[:-1]:
        for cue in sc.callouts:
            if cue.focus is None:
                continue
            fw = cue.focus.w * 390.0
            fh = cue.focus.h * 844.0
            anchor_y = 92.0 + 38.0 + (cue.focus.y + cue.focus.h * 0.5) * 844.0 * 0.97
            layout = compute_loupe_layout(
                focus_w_px=fw,
                focus_h_px=fh,
                zoom=cue.focus.zoom,
                anchor_y=anchor_y,
                rig_rect=rig_rect,
                hud_rect=hud_rect,
                side="right" if cue.focus.loupe_side == "right" else "left",
            )
            loupe_box = (
                float(layout["left"]),
                float(layout["top"]),
                float(layout["right"]),
                float(layout["bottom"]),
            )
            assert not rects_intersect(loupe_box, hud_rect, gap=12.0), (
                f"Scene {sc.index} cue {cue.text!r} loupe {loupe_box} overlapped HUD {hud_rect}"
            )
            assert not rects_intersect(loupe_box, rig_rect, gap=16.0), (
                f"Scene {sc.index} cue {cue.text!r} loupe {loupe_box} overlapped Phone {rig_rect}"
            )
            assert loupe_box[0] >= 48.0 and loupe_box[2] <= 1872.0
            assert loupe_box[1] >= 100.0 and loupe_box[3] <= 1052.0

    # Right-side loupe happy path
    right_layout = compute_loupe_layout(
        focus_w_px=120.0,
        focus_h_px=80.0,
        zoom=1.8,
        anchor_y=520.0,
        rig_rect=(620.0, 92.0, 1036.0, 982.0),
        hud_rect=None,
        side="right",
    )
    right_box = (
        float(right_layout["left"]),
        float(right_layout["top"]),
        float(right_layout["right"]),
        float(right_layout["bottom"]),
    )
    assert not rects_intersect(right_box, (620.0, 92.0, 1036.0, 982.0), gap=16.0)

    # S1/S2/S6: invalid types, booleans, NaN/Inf, inverted rects, negative gap, narrow corridor
    with pytest.raises(TypeError):
        rects_intersect((0.0, 0.0, 10.0), (20.0, 20.0, 30.0, 30.0))  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        rects_intersect((10.0, 0.0, 5.0, 10.0), (20.0, 20.0, 30.0, 30.0))
    with pytest.raises(ValueError):
        rects_intersect((0.0, 0.0, 10.0, 10.0), (20.0, 20.0, 30.0, 30.0), gap=-1.0)
    with pytest.raises(ValueError):
        compute_loupe_layout(0.0, 80.0, 1.5, 500.0, rig_rect, hud_rect)
    with pytest.raises(ValueError):
        compute_loupe_layout(100.0, 80.0, float("nan"), 500.0, rig_rect, hud_rect)
    with pytest.raises(ValueError):
        compute_loupe_layout(True, 80.0, 1.5, 500.0, rig_rect, hud_rect)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="narrow"):
        compute_loupe_layout(
            180.0,
            120.0,
            1.5,
            500.0,
            rig_rect=(850.0, 92.0, 1266.0, 982.0),
            hud_rect=hud_rect,
            side="left",
        )

    # S11: HTML CSS enforces --loupe-max-w & ellipsis so long captions never expand #magnifier-loupe
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)
    html_doc, _, _ = build_product_demo_html(cap_dir, scenes=DEMO_SCENES)
    assert "--loupe-max-w" in html_doc
    assert "text-overflow: ellipsis" in html_doc
    assert "__layoutViolations" in html_doc


def test_assert_isolated_demo_db_connection_and_gacha_tokens_s1_s5_s9_s11() -> None:
    """Verify live DB isolation check blocks ptc1_db (S1/S5/S9) and Explore Gacha uses REQ-075 tokens (S11)."""
    # S1 / S5: empty URL, protected DB in URL, or URL DB mismatch rejected BEFORE opening socket
    with pytest.raises(ValueError):
        assert_isolated_demo_db_connection("")
    for bad_db in ("ptc1_db", "ptc1_test_db", "postgres"):
        with pytest.raises(ValueError):
            assert_isolated_demo_db_connection(
                f"postgresql+psycopg://postgres:2005@localhost:5432/{bad_db}",
                expected_db_name=bad_db,
            )
    with pytest.raises(ValueError, match="does not match"):
        assert_isolated_demo_db_connection(
            "postgresql+psycopg://postgres:2005@localhost:5432/other_demo",
            expected_db_name="ptc1_demo",
        )

    # Happy path: live SELECT current_database() returns expected isolated 'ptc1_demo'
    mock_cur = MagicMock()
    mock_cur.fetchone.return_value = ("ptc1_demo",)
    mock_conn = MagicMock()
    mock_conn.__enter__.return_value = mock_conn
    mock_conn.cursor.return_value.__enter__.return_value = mock_cur

    with patch("scripts.media.capture_demo_clips.psycopg.connect", return_value=mock_conn) as mock_connect:
        verified = assert_isolated_demo_db_connection(
            "postgresql+psycopg://postgres:2005@localhost:5432/ptc1_demo",
            expected_db_name="ptc1_demo",
        )
        assert verified == "ptc1_demo"
        called_dsn = mock_connect.call_args[0][0]
        assert called_dsn.startswith("postgresql://")
        assert "2005" in called_dsn

    # S5/S9: if PostgreSQL somehow resolves to 'ptc1_db', fail immediately without side effects
    mock_cur_bad = MagicMock()
    mock_cur_bad.fetchone.return_value = ("ptc1_db",)
    mock_conn_bad = MagicMock()
    mock_conn_bad.__enter__.return_value = mock_conn_bad
    mock_conn_bad.cursor.return_value.__enter__.return_value = mock_cur_bad
    with patch("scripts.media.capture_demo_clips.psycopg.connect", return_value=mock_conn_bad):
        with pytest.raises(ValueError, match="unexpected database"):
            assert_isolated_demo_db_connection(
                "postgresql+psycopg://postgres:2005@localhost:5432/ptc1_demo",
                expected_db_name="ptc1_demo",
            )

    # S11: ExploreScreen Gacha dialog no longer contains legacy 0xFF0F766E teal literal
    explore_src = (ROOT_DIR / "mobile" / "lib" / "screens" / "explore_screen.dart").read_text(encoding="utf-8")
    assert "0xFF0F766E" not in explore_src

    # S6/S8: Playwright LIFO route registration must register generic port-rewrite BEFORE safety filters
    mock_page = MagicMock()
    registered_patterns: list[str] = []
    mock_page.route.side_effect = lambda pattern, _handler: registered_patterns.append(pattern)
    _install_demo_safety_routes(mock_page, backend_base_url="http://127.0.0.1:59999")
    last_generic_idx = max(i for i, p in enumerate(registered_patterns) if "localhost" in p or "127.0.0.1" in p)
    first_safety_idx = min(i for i, p in enumerate(registered_patterns) if p.startswith("**/api/v1/"))
    assert last_generic_idx < first_safety_idx, (
        f"Generic routes must be registered BEFORE safety filters for Playwright LIFO: {registered_patterns}"
    )


def test_dual_screen_crossfade_continuity_and_sfx_filter_s1_s2_s6_s7_s11(tmp_path: Path) -> None:
    """Verify non-dimming screen, dual-layer crossfade, 1-restaurant continuity, rating guard, and SFX filtering."""
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)
    html_doc, _, _ = build_product_demo_html(cap_dir, scenes=DEMO_SCENES)

    # S11: Bright screen (0.00 dim alpha), dual-layer crossfade (#screen-under + #screen-img), paint flush & valid <script> JS syntax
    assert 'rgba(17, 24, 22, 0.00)' in html_doc
    assert 'rgba(17, 24, 22, 0.40)' not in html_doc
    assert 'id="screen-under"' in html_doc
    assert 'id="screen-img"' in html_doc
    assert "smoothstep(" in html_doc
    assert "requestAnimationFrame" in html_doc

    script_body = html_doc.split("<script>", 1)[1].rsplit("</script>", 1)[0]
    declared_consts = [
        line.strip().split()[1]
        for line in script_body.splitlines()
        if line.startswith("  const ")
    ]
    assert len(declared_consts) == len(set(declared_consts)), f"Duplicate top-level renderAtTime consts: {declared_consts}"
    node_bin = shutil.which("node")
    if node_bin:
        js_check = subprocess.run(
            [node_bin, "--check"],
            input=script_body,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        assert js_check.returncode == 0, f"Inline <script> syntax error: {js_check.stderr}"

    # TASK-083 (Phương án A): crossfade_s == 0.0 trên toàn bộ 8 cảnh để triệt tiêu 100% bóng mờ chữ giữa 2 màn hình
    for sc in DEMO_SCENES:
        assert sc.crossfade_s == pytest.approx(0.0)

    # S6/S11: Seamless story continuity across Scenes 4 -> 5 -> 6 -> 7 on Dan Dan (no sudden jump to Mi sushi / Guu Chicken)
    for idx in (4, 5, 6, 7):
        scene_obj = next(sc for sc in DEMO_SCENES if sc.index == idx)
        combined = " ".join(
            [
                scene_obj.subtitle,
                *(ph.headline for ph in scene_obj.proof_phases),
                *(it.value for ph in scene_obj.proof_phases for it in ph.items),
            ]
        )
        assert "Dan Dan" in combined
        assert "Mi sushi" not in combined
        assert "Guu Chicken" not in combined

    # Happy path + Edge + S7 (duplicate timestamp idempotency): select_sfx_tap_times filters typing/zoom & dense taps
    dense_onboarding_taps = [
        {"t": 0.67, "kind": "submit"},
        {"t": 0.67, "kind": "submit"},  # duplicate timestamp (S7)
        {"t": 1.90, "kind": "select"},
        {"t": 2.45, "kind": "select"},
        {"t": 3.00, "kind": "select"},
        {"t": 4.15, "kind": "typing"},
        {"t": 4.75, "kind": "typing"},
        {"t": 5.55, "kind": "select"},
        {"t": 7.35, "kind": "zoom"},
        {"t": 9.55, "kind": "submit"},
    ]
    kept = select_sfx_tap_times(dense_onboarding_taps, scene_start_s=10.0, scene_duration_s=13.0, min_gap_s=1.40, max_per_scene=4)
    assert kept == [10.67, 12.45, 15.55, 19.55]
    assert select_sfx_tap_times([], scene_start_s=0.0, scene_duration_s=5.0) == []
    assert select_sfx_tap_times(dense_onboarding_taps, scene_start_s=0.0, scene_duration_s=13.0, max_per_scene=0) == []

    # S1 / S2: invalid types, missing 't', booleans, negative bounds, NaN
    with pytest.raises(TypeError):
        select_sfx_tap_times(["bad"], 0.0, 5.0)  # type: ignore[list-item]
    with pytest.raises(TypeError):
        select_sfx_tap_times([{"kind": "cta"}], 0.0, 5.0)
    for bad_kwargs in (
        {"tap_events": [{"t": True}], "scene_start_s": 0.0, "scene_duration_s": 5.0},
        {"tap_events": [{"t": float("nan")}], "scene_start_s": 0.0, "scene_duration_s": 5.0},
        {"tap_events": [], "scene_start_s": -0.5, "scene_duration_s": 5.0},
        {"tap_events": [], "scene_start_s": 0.0, "scene_duration_s": 0.0},
        {"tap_events": [], "scene_start_s": 0.0, "scene_duration_s": 5.0, "min_gap_s": -0.1},
        {"tap_events": [], "scene_start_s": 0.0, "scene_duration_s": 5.0, "max_per_scene": -1},
        {"tap_events": [], "scene_start_s": 0.0, "scene_duration_s": 5.0, "max_per_scene": True},
    ):
        with pytest.raises(ValueError):
            select_sfx_tap_times(**bad_kwargs)  # type: ignore[arg-type]

    # S2: crossfade_s bounds validation on DemoSceneSpec
    base_cam = (CameraPose(0.0, 0, 0, 0, 0, 0, 0, 1.0),)
    for bad_xf in (-0.1, 2.5, float("nan"), True):
        with pytest.raises(ValueError, match="crossfade_s"):
            validate_demo_scene(
                DemoSceneSpec(
                    index=2,
                    duration_s=5.0,
                    capture_key="scene_2_home",
                    eyebrow="02",
                    title="T",
                    subtitle="S",
                    badge="B",
                    chips=(),
                    mode="home",
                    camera_path=base_cam,
                    crossfade_s=bad_xf,  # type: ignore[arg-type]
                )
            )

    # DEC-014 & S2/S6: filter_demo_api_payload drops rating < 4.2 outliers without mutating valid records
    feed = [
        {"id": 194, "name": "Nem nướng nông nghiệp Hải Anh", "latitude": 21.0, "rating": 3.0},
        {"id": 164, "name": "Dan Dan | Hong Kong BBQ Kitchen", "latitude": 21.0, "rating": 4.6},
        {"id": 295, "name": "Cơm Bình Dân Cơm Mẹ Nấu Minh Trang", "latitude": 21.0, "rating": 5.0},
    ]
    cleaned_feed = filter_demo_api_payload(feed)
    assert [r["id"] for r in cleaned_feed] == [164, 295]
    assert cleaned_feed[0]["rating"] == 4.6
    with pytest.raises(ValueError):
        filter_demo_api_payload(feed, min_rating=5.5)
    with pytest.raises(ValueError):
        filter_demo_api_payload(feed, min_rating=True)  # type: ignore[arg-type]

    # S2: _lowpass_fir parameter bounds
    dummy_sig = np.ones(128, dtype=np.float64)
    assert len(_lowpass_fir(dummy_sig, cutoff_hz=2500.0, sample_rate=44100, taps=65)) == 128
    with pytest.raises(ValueError):
        _lowpass_fir(dummy_sig, cutoff_hz=2500.0, sample_rate=0, taps=65)
    with pytest.raises(ValueError):
        _lowpass_fir(dummy_sig, cutoff_hz=2500.0, sample_rate=44100, taps=2)


def test_budget_fit_gacha_and_hud_outro_invariants_s1_s2_s6_s11(tmp_path: Path) -> None:
    """Kiểm tra lọc ngân sách Gacha 40k-80k (S1/S2/S6), khớp số liệu HUD, Loupe né chữ và bất biến Outro (S11)."""
    def _lucky_payload(price: object, name: str = "Mỳ cay korea", dish: str = "Mì cay hải sản") -> dict:
        return {
            "restaurant": {
                "id": 210,
                "name": name,
                "recommendation": {
                    "featured_dish": {
                        "id": 901,
                        "name": dish,
                        "price": price,
                    }
                },
            }
        }

    # Happy path + biên S2 chính xác tại 40.000đ và 80.000đ
    assert is_budget_fit_lucky_pick(_lucky_payload(40000.0), 40000.0, 80000.0) is True
    assert is_budget_fit_lucky_pick(_lucky_payload(55000), 40000.0, 80000.0) is True
    assert is_budget_fit_lucky_pick(_lucky_payload(80000.0), 40000.0, 80000.0) is True

    # S2 & S6: sát biên ngoài khoảng [40k, 80k] (39.999đ, 80.001đ, 120.000đ) hoặc tên nhạy cảm phải bị từ chối
    assert is_budget_fit_lucky_pick(_lucky_payload(39999.0), 40000.0, 80000.0) is False
    assert is_budget_fit_lucky_pick(_lucky_payload(80001.0), 40000.0, 80000.0) is False
    assert is_budget_fit_lucky_pick(_lucky_payload(120000.0), 40000.0, 80000.0) is False
    assert is_budget_fit_lucky_pick(_lucky_payload(50000.0, name="THỊT CHÓ ANH BÉO"), 40000.0, 80000.0) is False

    # S1: payload thiếu trường, rỗng, kiểu sai hoặc price dạng bool/chuỗi trả False an toàn không crash
    for malformed in ({}, {"restaurant": None}, _lucky_payload(None), _lucky_payload(True), _lucky_payload("50000")):
        assert is_budget_fit_lucky_pick(malformed, 40000.0, 80000.0) is False  # type: ignore[arg-type]

    # S1/S2: min_price / max_price sai kiểu bool, âm, NaN/Inf hoặc đảo biên phải ném ValueError
    for bad_lo, bad_hi in ((True, 80000.0), (40000.0, False), (-1.0, 80000.0), (90000.0, 40000.0), (float("nan"), 80000.0), (40000.0, float("inf"))):
        with pytest.raises(ValueError):
            is_budget_fit_lucky_pick(_lucky_payload(50000.0), bad_lo, bad_hi)  # type: ignore[arg-type]

    # S6/S11: ProofPhase kết quả Gacha ở Cảnh 4 không được bật trước 6.45s (lúc hộp thoại còn đang xoay)
    scene4 = next(sc for sc in DEMO_SCENES if sc.index == 4)
    assert scene4.proof_phases[1].start_s >= 6.45
    # Cảnh 1 có pha mở đầu tại form Đăng ký trước khi hiện lựa chọn Phở · Cơm · Lẩu
    scene1 = next(sc for sc in DEMO_SCENES if sc.index == 1)
    assert "Phở · Cơm · Lẩu" not in " ".join(it.value for it in scene1.proof_phases[0].items)

    # S5/S9: _seed_demo_hero_reviews chặn ngay mọi kết nối trỏ vào ptc1_db trước khi mở transaction ghi dữ liệu
    with pytest.raises(ValueError):
        _seed_demo_hero_reviews("postgresql+psycopg://postgres:2005@localhost:5432/ptc1_db")

    # S11: HTML dựng ra kiểm tra bất biến hud-8 trên mọi frame opacity > 0.01 (không còn lỗ hổng localT >= 1.2)
    # và đường nối Loupe neo cạnh dưới nút (fy + fh) để không gạch ngang chữ bên trái nút Xem menu
    cap_dir = tmp_path / "captures"
    _create_dummy_captures(cap_dir)
    html_doc, _, _ = build_product_demo_html(cap_dir, scenes=DEMO_SCENES)
    assert "localT >= 1.2" not in html_doc
    assert 'parseFloat(bottomHud.style.opacity || "0") > 0.01' in html_doc
    assert "proof_item_ellipsis_overflow" in html_doc
    assert "const anchorY = fy + fh;" in html_doc


def test_demo_v12_clock_sync_night_hud_and_xss_guard_s1_s2_s3_s5_s6_s11(tmp_path: Path) -> None:
    """Kiểm tra đồng bộ giờ `clock_hhmm` (S1/S2/S3), kịch bản Đêm 19:30 + ETA Xe máy 2 phút (S6/S11),
    và chặn tuyệt đối ghi vào `ptc1_db` / `ptc1_test_db` (S5/S9)."""
    # 1. Happy path + quy đổi múi giờ UTC -> UTC+7 cho extract_demo_clock_hhmm
    assert extract_demo_clock_hhmm("2026-11-28T19:30:00+07:00") == "19:30"
    assert extract_demo_clock_hhmm("2026-11-28T12:30:00Z") == "19:30"

    # 2. Case SAI S1/S2: rỗng, không phải chuỗi hoặc sai chuẩn ISO phải ném ValueError
    for bad_iso in ("", "   ", None, 12345, "not-an-iso-time", "2026-13-40T99:00:00"):
        with pytest.raises(ValueError):
            extract_demo_clock_hhmm(bad_iso)  # type: ignore[arg-type]

    # 3. Case SAI S5/S9: từ chối chạy seed/dedup trên mọi DB bảo vệ với 0 câu lệnh SQL được mở
    for protected_db in ("ptc1_db", "ptc1_test_db", "postgres"):
        with pytest.raises(ValueError):
            _seed_demo_hero_reviews(f"postgresql+psycopg://postgres:2005@localhost:5432/{protected_db}")

    # 4. S6/S11: Cảnh 2 không còn nhắc tới nhãn cũ đã gỡ ở commit 5703051; Cảnh 7 dùng ETA Xe máy 2 phút
    scene2 = next(sc for sc in DEMO_SCENES if sc.index == 2)
    scene2_blob = " ".join(
        [scene2.title, scene2.subtitle, scene2.badge, *scene2.chips]
        + [ph.headline for ph in scene2.proof_phases]
        + [it.value for ph in scene2.proof_phases for it in ph.items]
        + [c.text for c in scene2.callouts]
    )
    assert "Nhãn Hợp thời tiết" not in scene2_blob
    assert "Ưu tiên Nóng" not in scene2_blob
    assert "19:30" in scene2_blob

    scene7 = next(sc for sc in DEMO_SCENES if sc.index == 7)
    scene7_blob = " ".join(
        [scene7.badge]
        + [it.value for ph in scene7.proof_phases for it in ph.items]
        + [c.text for c in scene7.callouts]
    )
    assert "2 phút" in scene7_blob
    assert "5 phút" not in scene7_blob

    # 5. S3/S11: `.sb-time` đọc `clock_hhmm` từ manifest và escape an toàn payload XSS
    cap_dir = tmp_path / "captures_clock"
    _create_dummy_captures(cap_dir)
    manifest_file = cap_dir / "manifest.json"
    raw_manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    raw_manifest["clock_hhmm"] = '19:30<script>alert(1)</script>'
    manifest_file.write_text(json.dumps(raw_manifest, ensure_ascii=False), encoding="utf-8")

    html_xss, _, _ = build_product_demo_html(cap_dir, scenes=DEMO_SCENES)
    assert "<script>alert(1)</script>" not in html_xss
    assert "19:30&lt;script&gt;alert(1)&lt;/script&gt;" in html_xss
    assert '<span class="sb-time">9:41</span>' not in html_xss


def test_font_css_image_cache_dedup_and_cleanup_logging_s1_s2_s6_s7_s8_s10_s11(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Kiểm tra _build_font_face_css đường dẫn tương đối/khoảng trắng (S1/S2/S11),
    sniff/preload ảnh (S1/S2/S8), khử trùng slug+digest (S6/S7), và cleanup log lỗi không che lỗi gốc (S10)."""
    # 1. Happy path + S2/S11: relative fonts_dir & spaced Vietnamese dir resolve cleanly with zero Nunito
    rel_dir = tmp_path / "Phông chữ"
    rel_dir.mkdir()
    for fname in (
        "BeVietnamPro-Regular.ttf",
        "BeVietnamPro-Medium.ttf",
        "BeVietnamPro-SemiBold.ttf",
        "BeVietnamPro-Bold.ttf",
    ):
        (rel_dir / fname).write_bytes(b"TTF")
    monkeypatch.chdir(tmp_path)
    css = _build_font_face_css(Path("Phông chữ"))
    assert "file:///" in css
    assert "BeVietnamPro" in css
    assert "Nunito" not in css
    assert _build_font_face_css(None) == ""
    assert _build_font_face_css(tmp_path / "does_not_exist") == ""

    # 2. _sniff_image_mime & _prefetch_demo_image_cache: happy + S1/S2/S8
    assert _sniff_image_mime(b"\xff\xd8\xff\xe0jpg") == "image/jpeg"
    assert _sniff_image_mime(b"\x89PNG\r\n\x1a\npng") == "image/png"
    assert _sniff_image_mime(b"RIFF1234WEBPdata") == "image/webp"
    for bad_body in (b"", b"<html>404</html>", b'{"err":1}', None, 123):
        assert _sniff_image_mime(bad_body) is None

    with pytest.raises(ValueError):
        _prefetch_demo_image_cache(["https://example.com/a.jpg"], max_workers=0)
    with pytest.raises(ValueError):
        _prefetch_demo_image_cache(["https://example.com/a.jpg"], timeout_s=True)  # type: ignore[arg-type]

    assert _prefetch_demo_image_cache(["not-a-url", "", None, "ftp://x/a.jpg"]) == {}

    class _FakeResp:
        def __init__(self, body: bytes, status: int = 200) -> None:
            self._body = body
            self.status = status

        def read(self) -> bytes:
            return self._body

        def __enter__(self) -> _FakeResp:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    def _fake_urlopen(req, timeout=10.0):  # noqa: ARG001
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if "good.jpg" in url:
            return _FakeResp(b"\xff\xd8\xff\xe0validjpeg")
        if "html.jpg" in url:
            return _FakeResp(b"<html>not an image</html>")
        raise TimeoutError("network timeout")

    with patch("scripts.media.capture_demo_clips.urllib.request.urlopen", side_effect=_fake_urlopen):
        cache = _prefetch_demo_image_cache(
            ["https://cdn.example/good.jpg", "https://cdn.example/html.jpg", "https://cdn.example/fail.jpg"]
        )
    assert list(cache.keys()) == ["https://cdn.example/good.jpg"]
    assert cache["https://cdn.example/good.jpg"][1] == "image/jpeg"

    # 3. plan_demo_image_dedup (S1/S2/S6/S7): catches template slug + SHA-256 duplicates and stays idempotent
    r_rows = [
        (218, "https://cdn/r218/d773_bun_ca_thu_bien_cha_muc_ha_lon.jpg"),
        (204, "https://cdn/r204/d720_bun_ca_thu_bien_cha_muc_ha_lon.jpg"),
        (300, "   "),
        (301, None),
    ]
    d_rows = [
        (773, 218, "https://cdn/r218/d773_bun_ca_thu_bien_cha_muc_ha_lon.jpg"),
        (718, 204, "https://cdn/r204/d718_bun_ca_ro_dong_chien_gion_ngot.jpg"),
        (720, 204, "https://cdn/r204/d720_bun_ca_thu_bien_cha_muc_ha_lon.jpg"),
    ]
    r_upd, d_upd = plan_demo_image_dedup(r_rows, d_rows)
    assert r_upd == {204: "https://cdn/r204/d718_bun_ca_ro_dong_chien_gion_ngot.jpg"}
    assert d_upd == {720: None}
    # Pass 2 is strictly idempotent (S7)
    r_rows_after = [(rid, r_upd.get(rid, u)) for rid, u in r_rows]
    d_rows_after = [(did, rid, d_upd.get(did, u)) for did, rid, u in d_rows]
    assert plan_demo_image_dedup(r_rows_after, d_rows_after) == ({}, {})
    with pytest.raises(ValueError):
        plan_demo_image_dedup([(-1, None)], [])

    # 4. S10: _safe_drop_demo_db preserves original failure + logs cleanup error
    with caplog.at_level("ERROR"):
        with patch("scripts.media.capture_demo_clips.drop_demo_db", side_effect=OSError("db busy")):
            # When primary_failed=True, cleanup exception must NOT mask upstream error
            _safe_drop_demo_db("postgresql://x/ptc1_db", "ptc1_demo", primary_failed=True)
            # When primary_failed=False, cleanup exception surfaces clearly
            with pytest.raises(OSError, match="db busy"):
                _safe_drop_demo_db("postgresql://x/ptc1_db", "ptc1_demo", primary_failed=False)
    assert "Cleanup failed while dropping isolated demo database ptc1_demo" in caplog.text

    # 5. S11: HTML stage contains no dead Nunito / scene_3_explore / scene_5_map and wing_left uses frame 0222
    cap_dir = tmp_path / "captures_v12_1"
    _create_dummy_captures(cap_dir)
    # Create frame_0222 in dummy captures since _safe_scene_frame_uri clamps to frame_count-1
    (cap_dir / "scene_5_detail" / "frame_0222.jpg").write_bytes(b"\xff\xd8\xff\xe0fake")
    m_path = cap_dir / "manifest.json"
    m_data = json.loads(m_path.read_text(encoding="utf-8"))
    m_data["scenes"]["scene_5_detail"]["frame_count"] = 240
    m_path.write_text(json.dumps(m_data), encoding="utf-8")

    html_doc, _, _ = build_product_demo_html(cap_dir, scenes=DEMO_SCENES, fonts_dir=Path("Phông chữ"))
    assert "Nunito" not in html_doc
    assert "scene_3_explore" not in html_doc
    assert "scene_5_map" not in html_doc
    assert "scene_5_detail/frame_0222.jpg" in html_doc


