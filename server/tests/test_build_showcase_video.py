"""Unit & pipeline tests for scripts/build_showcase_video.py and scripts/capture_demo_clips.py."""

from __future__ import annotations

import json
import sys
import wave
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.build_showcase_video import (  # noqa: E402
    DEMO_SCENES,
    FORBIDDEN_TECH_TERMS,
    REQUIRED_KEYFRAMES,
    CalloutCue,
    CameraPose,
    DemoSceneSpec,
    build_product_demo_html,
    render_product_demo,
    render_video,
    synthesize_demo_audio,
    synthesize_lofi_audio,
    validate_demo_scene,
    validate_keyframes,
)
from scripts.capture_demo_clips import (  # noqa: E402
    DEFAULT_DEMO_DB_NAME,
    VALID_SCENE_KEYS,
    clone_demo_db,
    drop_demo_db,
    filter_demo_api_payload,
    is_demo_safe_restaurant,
    is_lucky_pick_safe,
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


def _create_dummy_captures(folder: Path, scene_keys: tuple[str, ...] = (
    "scene_1_onboarding",
    "scene_2_home",
    "scene_3_explore",
    "scene_4_detail",
    "scene_5_map",
)) -> None:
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
        patch("scripts.build_showcase_video.subprocess.Popen", return_value=mock_proc),
        patch("scripts.build_showcase_video.sync_playwright", side_effect=RuntimeError("browser boom")),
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
    manifest = validate_capture_manifest(cap_dir, ("scene_1_onboarding", "scene_5_map"))
    assert manifest["fps"] == 30

    (cap_dir / "scene_5_map" / "frame_0000.jpg").write_bytes(b"")
    with pytest.raises(FileNotFoundError):
        validate_capture_manifest(cap_dir, ("scene_5_map",))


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
        patch("scripts.build_showcase_video.subprocess.Popen", return_value=mock_proc),
        patch("scripts.build_showcase_video.sync_playwright", return_value=mock_pw_cm),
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
    assert len(DEMO_SCENES) == 6
    assert DEMO_SCENES[0].capture_key == "scene_1_onboarding"
    assert sum(s.duration_s for s in DEMO_SCENES) == pytest.approx(60.0)
    # Bảo đảm không nhảy cóc trái-phải giữa các cảnh app (1..5)
    for sc in DEMO_SCENES[:-1]:
        assert sc.hud_side == "left"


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
    assert validate_scene_keys(["scene_2_home", "scene_3_explore", "scene_2_home"]) == (
        "scene_2_home",
        "scene_3_explore",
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
        patch("scripts.build_showcase_video.subprocess.Popen", side_effect=_fake_popen),
        patch("scripts.build_showcase_video.sync_playwright", return_value=mock_pw_cm),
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
        patch("scripts.capture_demo_clips._resolve_pg_tool", side_effect=lambda name: f"/bin/{name}"),
        patch("scripts.capture_demo_clips.subprocess.run") as mock_run,
        patch("scripts.capture_demo_clips.subprocess.Popen", return_value=mock_dump),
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
        patch("scripts.capture_demo_clips._resolve_pg_tool", side_effect=lambda name: f"/bin/{name}"),
        patch("scripts.capture_demo_clips.subprocess.run"),
        patch("scripts.capture_demo_clips.subprocess.Popen", return_value=mock_dump_fail),
    ):
        with pytest.raises(RuntimeError, match="pg_dump failed"):
            clone_demo_db("postgresql+psycopg://postgres:2005@localhost:5432/ptc1_db", "ptc1_demo")
    mock_dump_fail.stdout.close.assert_called_once()
