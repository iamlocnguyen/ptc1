"""Capture deterministic 30fps real-app frame sequences from Flutter Web PTC1."""

from __future__ import annotations

import base64
import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Sequence

from playwright.sync_api import Page, Route, sync_playwright

VALID_SCENE_KEYS: tuple[str, ...] = (
    "scene_1_account",
    "scene_2_home",
    "scene_3_explore",
    "scene_4_detail",
    "scene_5_map",
)

FORBIDDEN_DEMO_RESTAURANT_KEYWORDS: tuple[str, ...] = (
    "thịt chó",
    "thit cho",
    "tiểu hổ",
    "tieu ho",
    "thịt mèo",
    "thit meo",
)

# Chỉ cho phép chữ (kể cả tiếng Việt), số, khoảng trắng và dấu câu phổ thông; loại bỏ kaomoji/ký hiệu lạ
_SAFE_NAME_RE = re.compile(r"^[\w\s\.,\-\(\)&\|'/!:+#*\u00C0-\u024F\u1E00-\u1EFF]+$", re.UNICODE)


def is_demo_safe_restaurant(name: str, dish_name: str = "") -> bool:
    """Return True if restaurant/dish names are clean, respectful, and free of kaomoji."""
    clean_name = unicodedata.normalize("NFC", (name or "").strip())
    if not clean_name:
        return False
    clean_dish = unicodedata.normalize("NFC", (dish_name or "").strip())
    combined_lower = f"{clean_name} {clean_dish}".lower()
    for kw in FORBIDDEN_DEMO_RESTAURANT_KEYWORDS:
        if kw in combined_lower:
            return False
    if not _SAFE_NAME_RE.match(clean_name):
        return False
    if clean_dish and not _SAFE_NAME_RE.match(clean_dish):
        return False
    return True


def _extract_restaurant_names(item: dict) -> tuple[str, str]:
    name = str(item.get("name") or "")
    rec = item.get("recommendation")
    dish_name = ""
    if isinstance(rec, dict):
        fd = rec.get("featured_dish")
        if isinstance(fd, dict):
            dish_name = str(fd.get("name") or "")
    return name, dish_name


def is_lucky_pick_safe(payload: dict) -> bool:
    """Check whether a lucky-pick JSON response points to a clean restaurant."""
    if not isinstance(payload, dict):
        return False
    res = payload.get("restaurant")
    if not isinstance(res, dict):
        return False
    name, dish_name = _extract_restaurant_names(res)
    return is_demo_safe_restaurant(name, dish_name)


def filter_demo_api_payload(payload: object) -> object:
    """Filter unsafe/kaomoji restaurants out of real API list/section/hero responses."""
    if isinstance(payload, list):
        filtered = []
        for item in payload:
            if isinstance(item, dict) and "latitude" in item and "name" in item:
                name, dish_name = _extract_restaurant_names(item)
                if not is_demo_safe_restaurant(name, dish_name):
                    continue
            filtered.append(filter_demo_api_payload(item))
        return filtered
    if isinstance(payload, dict):
        out: dict = {}
        for k, v in payload.items():
            out[k] = filter_demo_api_payload(v)
        hero = out.get("hero_restaurant")
        if isinstance(hero, dict) and "name" in hero:
            h_name, h_dish = _extract_restaurant_names(hero)
            if not is_demo_safe_restaurant(h_name, h_dish):
                recs = out.get("recommended_restaurants")
                if isinstance(recs, list) and recs:
                    out["hero_restaurant"] = recs.pop(0)
                else:
                    out["hero_restaurant"] = None
        return out
    return payload


def validate_scene_keys(scene_keys: Sequence[str] | None) -> tuple[str, ...]:
    """Validate optional selective scene keys without side effects."""
    if scene_keys is None:
        return VALID_SCENE_KEYS
    keys = tuple(dict.fromkeys(scene_keys))
    if not keys:
        raise ValueError("scene_keys must not be empty")
    unknown = [k for k in keys if k not in VALID_SCENE_KEYS]
    if unknown:
        raise ValueError(f"Unknown scene keys: {unknown}. Valid: {VALID_SCENE_KEYS}")
    return keys


@dataclass(frozen=True)
class CaptureTapEvent:
    """Normalized touch/tap coordinate inside the mobile viewport."""

    t: float
    x_norm: float
    y_norm: float
    label: str = ""


@dataclass(frozen=True)
class CaptureSceneResult:
    """Metadata for one captured app scene."""

    key: str
    fps: int
    duration_s: float
    frame_count: int
    tap_events: list[CaptureTapEvent]


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class _ThreadingTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def validate_capture_inputs(web_dir: Path, fps: int) -> None:
    """Validate built Flutter Web directory and target frame rate."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    if not web_dir.exists() or not web_dir.is_dir():
        raise FileNotFoundError(f"Flutter web build directory not found: {web_dir}")
    index_file = web_dir / "index.html"
    if not index_file.is_file() or index_file.stat().st_size == 0:
        raise FileNotFoundError(f"Missing or empty Flutter web index.html: {index_file}")


def validate_capture_manifest(captures_dir: Path, required_keys: tuple[str, ...]) -> dict:
    """Validate captured manifest.json and ensure every scene has non-empty JPEG frames."""
    manifest_path = captures_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Capture manifest not found: {manifest_path}")
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    scenes_map = raw.get("scenes", {})
    if not isinstance(scenes_map, dict):
        raise ValueError("Invalid manifest structure: 'scenes' must be a dict")

    for key in required_keys:
        if key not in scenes_map:
            raise FileNotFoundError(f"Missing captured scene '{key}' in manifest")
        scene_dir = captures_dir / key
        if not scene_dir.is_dir():
            raise FileNotFoundError(f"Missing captured scene directory: {scene_dir}")
        frame_count = int(scenes_map[key].get("frame_count", 0))
        if frame_count <= 0:
            raise ValueError(f"Captured scene '{key}' has 0 frames")
        first_frame = scene_dir / "frame_0000.jpg"
        if not first_frame.is_file() or first_frame.stat().st_size == 0:
            raise FileNotFoundError(f"Missing or empty frame_0000.jpg in {scene_dir}")
    return raw


def _start_static_server(web_dir: Path) -> tuple[_ThreadingTCPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(web_dir))
    server = _ThreadingTCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def _is_backend_healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2.0) as resp:
            return resp.status == 200
    except Exception:
        return False


def _ensure_backend_running(root_dir: Path, port: int) -> subprocess.Popen[bytes] | None:
    if _is_backend_healthy(port):
        return None
    venv_python = root_dir / ".venv" / "Scripts" / "python.exe"
    py_exe = str(venv_python) if venv_python.is_file() else sys.executable
    proc = subprocess.Popen(
        [py_exe, "-m", "uvicorn", "server.app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(root_dir),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Backend uvicorn exited early with code {proc.returncode}")
        if _is_backend_healthy(port):
            return proc
        time.sleep(0.4)
    proc.terminate()
    proc.wait(timeout=5)
    raise RuntimeError(f"Backend did not become healthy on port {port} within 25s")


def _launch_browser(playwright_obj):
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


def _enable_semantics(page: Page) -> None:
    try:
        placeholder = page.locator("flt-semantics-placeholder")
        if placeholder.count() > 0:
            placeholder.first.click(force=True, timeout=2000)
    except Exception:
        pass


def _click_norm(
    page: Page,
    x_norm: float,
    y_norm: float,
    t_local: float,
    taps: list[CaptureTapEvent],
    label: str = "",
) -> None:
    x = round(x_norm * 390.0)
    y = round(y_norm * 844.0)
    page.mouse.click(x, y)
    taps.append(CaptureTapEvent(t=round(t_local, 3), x_norm=x_norm, y_norm=y_norm, label=label))


def resample_frames_to_cfr(
    samples: list[tuple[float, bytes]],
    scene_dir: Path,
    duration_s: float,
    fps: int,
) -> int:
    """Resample timestamped JPEG samples into an exact CFR frame_XXXX.jpg sequence."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")
    if not samples:
        raise RuntimeError(f"No frames captured for {scene_dir.name}")

    ordered = sorted(samples, key=lambda item: item[0])
    scene_dir.mkdir(parents=True, exist_ok=True)
    for old_file in scene_dir.glob("frame_*.jpg"):
        old_file.unlink()

    total_frames = max(1, int(round(duration_s * fps)))
    sample_idx = 0
    for out_idx in range(total_frames):
        target_t = out_idx / float(fps)
        while sample_idx + 1 < len(ordered) and ordered[sample_idx + 1][0] <= target_t:
            sample_idx += 1
        (scene_dir / f"frame_{out_idx:04d}.jpg").write_bytes(ordered[sample_idx][1])
    return total_frames


def _schedule_smooth_scroll(
    actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]],
    page: Page,
    start_t: float,
    x: int,
    y: int,
    total_dy: int,
    steps: int = 18,
    step_interval_s: float = 0.032,
) -> None:
    """Schedule non-blocking micro wheel ticks so CDP screencast captures smooth scroll."""
    dy_step = total_dy / float(max(1, steps))
    for i in range(steps):
        t_tick = start_t + i * step_interval_s

        def _tick(_t: float, _taps: list[CaptureTapEvent], _dy: float = dy_step, _first: bool = (i == 0)) -> None:
            if _first:
                page.mouse.move(x, y)
            page.mouse.wheel(0, _dy)

        actions.append((t_tick, _tick))


def _record_timed_segment(
    page: Page,
    scene_dir: Path,
    duration_s: float,
    fps: int,
    scheduled_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]],
) -> CaptureSceneResult:
    """Capture live Flutter Web frames via CDP Page.startScreencast and resample to CFR."""
    samples: list[tuple[float, bytes]] = []
    tap_events: list[CaptureTapEvent] = []
    actions = sorted(scheduled_actions, key=lambda item: item[0])
    next_action_idx = 0

    # Guarantee crisp frame 0 before any animation or screencast delta arrives
    samples.append((0.0, page.screenshot(type="jpeg", quality=93)))

    cdp = None
    recording = [True]
    start_t = time.monotonic()

    try:
        cdp = page.context.new_cdp_session(page)

        def _on_screencast_frame(params: dict) -> None:
            session_id = params.get("sessionId")
            if session_id is not None and cdp is not None:
                try:
                    cdp.send("Page.screencastFrameAck", {"sessionId": session_id})
                except Exception:
                    pass
            if not recording[0]:
                return
            raw_b64 = params.get("data")
            if raw_b64:
                now_rel = max(0.0, time.monotonic() - start_t)
                samples.append((now_rel, base64.b64decode(raw_b64)))

        cdp.on("Page.screencastFrame", _on_screencast_frame)
        cdp.send(
            "Page.startScreencast",
            {
                "format": "jpeg",
                "quality": 93,
                "maxWidth": 780,
                "maxHeight": 1688,
                "everyNthFrame": 1,
            },
        )
    except Exception:
        cdp = None

    try:
        while True:
            now = time.monotonic() - start_t
            while next_action_idx < len(actions) and now >= actions[next_action_idx][0]:
                _, fn = actions[next_action_idx]
                fn(now, tap_events)
                next_action_idx += 1

            if cdp is None:
                samples.append((now, page.screenshot(type="jpeg", quality=93)))
            else:
                # Pump Playwright event loop so CDP screencast frames stream continuously
                page.wait_for_timeout(16)

            if time.monotonic() - start_t >= duration_s:
                break
    finally:
        recording[0] = False
        if cdp is not None:
            try:
                cdp.send("Page.stopScreencast")
            except Exception:
                pass
            try:
                cdp.detach()
            except Exception:
                pass

    total_frames = resample_frames_to_cfr(samples, scene_dir, duration_s, fps)
    return CaptureSceneResult(
        key=scene_dir.name,
        fps=fps,
        duration_s=duration_s,
        frame_count=total_frames,
        tap_events=tap_events,
    )


def _try_click_aria(
    page: Page,
    text_candidates: tuple[str, ...],
    t_local: float,
    taps: list[CaptureTapEvent],
    fallback_norm: tuple[float, float],
    label: str,
) -> None:
    _enable_semantics(page)
    for text in text_candidates:
        try:
            loc = page.get_by_text(text, exact=False)
            if loc.count() > 0:
                box = loc.first.bounding_box()
                if box and box["width"] > 2 and box["height"] > 2:
                    cx = box["x"] + box["width"] / 2.0
                    cy = box["y"] + box["height"] / 2.0
                    if 0 <= cx <= 390 and 0 <= cy <= 844:
                        page.mouse.click(cx, cy)
                        taps.append(
                            CaptureTapEvent(
                                t=round(t_local, 3),
                                x_norm=round(cx / 390.0, 4),
                                y_norm=round(cy / 844.0, 4),
                                label=label,
                            )
                        )
                        return
        except Exception:
            continue
    _click_norm(page, fallback_norm[0], fallback_norm[1], t_local, taps, label=label)


def _login_demo_user(page: Page, email: str, password: str) -> None:
    """Sign in to Flutter Web via the real Account tab UI and verify HTTP 200 login."""
    login_ok = [False]

    def _on_response(resp) -> None:
        try:
            if resp.status == 200 and ("/login" in resp.url or "/auth/token" in resp.url):
                login_ok[0] = True
        except Exception:
            pass

    page.on("response", _on_response)
    try:
        # 1. Switch to Account tab ("Cá nhân")
        page.mouse.click(round(0.875 * 390), round(0.968 * 844))
        page.wait_for_timeout(1600)
        _enable_semantics(page)
        page.wait_for_timeout(500)

        # 2. Open AuthFormModal ("Đăng nhập / Đăng ký")
        page.mouse.click(195, 255)
        page.wait_for_timeout(1300)

        # 3. Fill Email (195, 603) and Password (195, 687) then tap Submit (195, 780)
        page.mouse.click(195, 603)
        page.wait_for_timeout(250)
        page.keyboard.press("Control+A")
        page.keyboard.type(email, delay=15)
        page.wait_for_timeout(200)

        page.mouse.click(195, 687)
        page.wait_for_timeout(250)
        page.keyboard.press("Control+A")
        page.keyboard.type(password, delay=15)
        page.wait_for_timeout(250)

        page.mouse.click(195, 780)

        deadline = time.monotonic() + 8.0
        while not login_ok[0] and time.monotonic() < deadline:
            page.wait_for_timeout(250)

        if not login_ok[0]:
            raise RuntimeError("Demo user login failed: did not receive HTTP 200 login response")

        # Wait for modal/profile settlement and return to Home tab
        page.wait_for_timeout(1600)
        # Dismiss onboarding survey if it popped up
        _try_click_aria(page, ("Để sau", "Bỏ qua"), 0.0, [], fallback_norm=(0.50, 0.99), label="skip_survey")
        page.wait_for_timeout(500)
        page.mouse.click(round(0.125 * 390), round(0.968 * 844))
        page.wait_for_timeout(2600)
    finally:
        try:
            page.remove_listener("response", _on_response)
        except Exception:
            pass


def _install_demo_safety_routes(page: Page) -> None:
    """Filter out sensitive/kaomoji restaurants from live API payloads without modifying DB."""
    seen_lucky_ids: list[int] = []

    def _handle_lucky_pick(route: Route) -> None:
        base_url = route.request.url
        parsed = urllib.parse.urlsplit(base_url)
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        base_seed = int(qs["seed"][0]) if "seed" in qs and qs["seed"][0].isdigit() else 101

        for attempt in range(12):
            qs_try = dict(qs)
            qs_try["seed"] = [str(base_seed + attempt * 17)]
            try_url = urllib.parse.urlunsplit(
                (parsed.scheme, parsed.netloc, parsed.path, urllib.parse.urlencode(qs_try, doseq=True), parsed.fragment)
            )
            resp = route.fetch(url=try_url)
            if resp.status != 200:
                continue
            try:
                data = json.loads(resp.text())
            except Exception:
                continue
            if not is_lucky_pick_safe(data):
                continue
            rid = data.get("restaurant", {}).get("id")
            if isinstance(rid, int) and rid in seen_lucky_ids and attempt < 8:
                continue
            if isinstance(rid, int):
                seen_lucky_ids.append(rid)
            headers = {k.lower(): v for k, v in resp.headers.items()}
            headers["content-type"] = "application/json; charset=utf-8"
            headers["access-control-allow-origin"] = "*"
            route.fulfill(
                status=200,
                headers=headers,
                body=json.dumps(data, ensure_ascii=False),
            )
            return

        raise RuntimeError("Gacha returned no demo-safe restaurant after retries")

    def _handle_restaurant_feeds(route: Route) -> None:
        resp = route.fetch()
        if resp.status != 200:
            route.fulfill(response=resp)
            return
        try:
            raw = json.loads(resp.text())
            cleaned = filter_demo_api_payload(raw)
            headers = {k.lower(): v for k, v in resp.headers.items()}
            headers["content-type"] = "application/json; charset=utf-8"
            headers["access-control-allow-origin"] = "*"
            route.fulfill(
                status=200,
                headers=headers,
                body=json.dumps(cleaned, ensure_ascii=False),
            )
        except Exception:
            route.fulfill(response=resp)

    page.route("**/api/v1/recommendations/lucky-pick*", _handle_lucky_pick)
    page.route("**/api/v1/recommendations/contextual*", _handle_restaurant_feeds)
    page.route("**/api/v1/recommendations/curated-hub*", _handle_restaurant_feeds)
    page.route("**/api/v1/restaurants*", _handle_restaurant_feeds)


def capture_all_demo_scenes(
    root_dir: Path,
    web_dir: Path,
    output_dir: Path,
    api_port: int = 8001,
    fps: int = 30,
    scene_keys: Sequence[str] | None = None,
    demo_email: str | None = None,
    demo_password: str | None = None,
) -> Path:
    """Run local backend + Flutter Web and capture real user-facing app scenes."""
    selected_keys = validate_scene_keys(scene_keys)
    validate_capture_inputs(web_dir, fps)
    output_dir.mkdir(parents=True, exist_ok=True)

    email = demo_email or os.environ.get("PTC1_DEMO_EMAIL", "user@example.com")
    password = demo_password or os.environ.get("PTC1_DEMO_PASSWORD", "user123")

    manifest_path = output_dir / "manifest.json"
    results: dict[str, dict] = {}
    if manifest_path.is_file():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(existing.get("scenes"), dict):
                results.update(existing["scenes"])
        except Exception:
            pass

    backend_proc: subprocess.Popen[bytes] | None = None
    web_server: _ThreadingTCPServer | None = None

    try:
        backend_proc = _ensure_backend_running(root_dir, api_port)
        web_server, web_port = _start_static_server(web_dir)
        app_url = f"http://127.0.0.1:{web_port}/"

        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                context = browser.new_context(
                    viewport={"width": 390, "height": 844},
                    device_scale_factor=2,
                    locale="vi-VN",
                    timezone_id="Asia/Ho_Chi_Minh",
                    geolocation={"latitude": 21.006256, "longitude": 105.932365},
                    permissions=["geolocation"],
                    is_mobile=True,
                    has_touch=True,
                    service_workers="block",
                )
                page = context.new_page()
                _install_demo_safety_routes(page)
                page.goto(app_url, wait_until="networkidle", timeout=45000)
                page.wait_for_timeout(3200)
                _enable_semantics(page)
                page.wait_for_timeout(600)

                # Login demo user so personalized BMI/Calo/allergy & full recommendations are active
                _login_demo_user(page, email=email, password=password)

                if "scene_1_account" in selected_keys:
                    # Scene 1: AccountScreen (BMI · Mục tiêu Giảm cân · Đã lọc dị ứng)
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2400)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)
                    _click_norm(page, 0.875, 0.968, 0.0, [], label="tab_account")
                    page.wait_for_timeout(2200)

                    account_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []
                    _schedule_smooth_scroll(account_actions, page, start_t=2.2, x=195, y=520, total_dy=240, steps=16, step_interval_s=0.032)
                    _schedule_smooth_scroll(account_actions, page, start_t=4.8, x=195, y=520, total_dy=-240, steps=16, step_interval_s=0.032)

                    res_account = _record_timed_segment(
                        page,
                        output_dir / "scene_1_account",
                        duration_s=7.0,
                        fps=fps,
                        scheduled_actions=account_actions,
                    )
                    results[res_account.key] = {
                        **asdict(res_account),
                        "tap_events": [asdict(te) for te in res_account.tap_events],
                    }

                if "scene_2_home" in selected_keys:
                    # Scene 2: HomeScreen (Thẻ thời tiết động + Gợi ý quán & nhãn Hợp thời tiết)
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2800)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)

                    home_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []
                    _schedule_smooth_scroll(home_actions, page, start_t=2.0, x=195, y=520, total_dy=460, steps=26, step_interval_s=0.032)
                    _schedule_smooth_scroll(home_actions, page, start_t=5.5, x=195, y=520, total_dy=-460, steps=26, step_interval_s=0.032)

                    res_home = _record_timed_segment(
                        page,
                        output_dir / "scene_2_home",
                        duration_s=8.5,
                        fps=fps,
                        scheduled_actions=home_actions,
                    )
                    results[res_home.key] = {
                        **asdict(res_home),
                        "tap_events": [asdict(te) for te in res_home.tap_events],
                    }

                if "scene_3_explore" in selected_keys:
                    # Scene 3: Tab Khám phá (Chuẩn thể trạng & Calo) + Gacha "Ăn Gì Cũng Được!" sạch 100%
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2400)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)
                    _click_norm(page, 0.375, 0.968, 0.0, [], label="tab_explore")
                    page.wait_for_timeout(2600)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)

                    def _tap_gacha(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Lắc ngay",),
                            t_now,
                            taps,
                            fallback_norm=(0.79, 0.174),
                            label="open_gacha",
                        )

                    def _tap_respin(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Lắc Quán Khác",),
                            t_now,
                            taps,
                            fallback_norm=(0.50, 0.715),
                            label="respin_gacha",
                        )

                    res_explore = _record_timed_segment(
                        page,
                        output_dir / "scene_3_explore",
                        duration_s=10.0,
                        fps=fps,
                        scheduled_actions=[
                            (2.2, _tap_gacha),
                            (5.8, _tap_respin),
                        ],
                    )
                    results[res_explore.key] = {
                        **asdict(res_explore),
                        "tap_events": [asdict(te) for te in res_explore.tap_events],
                    }

                if "scene_4_detail" in selected_keys:
                    # Scene 4: Vào Bản đồ -> lọc 2km -> chọn pin Mi sushi -> bấm "Xem thực đơn & Chi tiết" để mở đúng Mi sushi
                    detail_opened = [False]

                    def _on_detail_resp(resp) -> None:
                        try:
                            if resp.status == 200 and "/restaurants/" in resp.url and "/dishes" in resp.url:
                                detail_opened[0] = True
                        except Exception:
                            pass

                    page.on("response", _on_detail_resp)
                    try:
                        page.goto(app_url, wait_until="networkidle", timeout=45000)
                        page.wait_for_timeout(2400)
                        _enable_semantics(page)
                        page.wait_for_timeout(400)
                        _click_norm(page, 0.625, 0.968, 0.0, [], label="tab_map_for_detail")
                        page.wait_for_timeout(3400)

                        _click_norm(page, 0.903, 0.045, 0.0, [], label="open_radius_detail")
                        page.wait_for_timeout(1000)
                        _click_norm(page, 0.295, 0.896, 0.0, [], label="pick_2km_detail")
                        page.wait_for_timeout(800)
                        _click_norm(page, 0.50, 0.954, 0.0, [], label="apply_radius_detail")
                        page.wait_for_timeout(1600)

                        _try_click_aria(
                            page,
                            ("Mi sushi",),
                            0.0,
                            [],
                            fallback_norm=(0.645, 0.525),
                            label="tap_mi_sushi_pin",
                        )
                        page.wait_for_timeout(1500)
                        _try_click_aria(
                            page,
                            ("Xem thực đơn",),
                            0.0,
                            [],
                            fallback_norm=(0.31, 0.895),
                            label="open_mi_sushi_detail",
                        )
                        page.wait_for_timeout(2200)
                    finally:
                        try:
                            page.remove_listener("response", _on_detail_resp)
                        except Exception:
                            pass

                    if not detail_opened[0]:
                        raise RuntimeError("scene_4_detail failed to open Mi sushi RestaurantDetailScreen")

                    def _detail_tap_dish(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _click_norm(page, 0.45, 0.62, t_now, taps, label="open_dish_macro")

                    detail_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []
                    _schedule_smooth_scroll(detail_actions, page, start_t=1.6, x=195, y=520, total_dy=320, steps=18, step_interval_s=0.028)
                    detail_actions.append((3.5, _detail_tap_dish))

                    res_detail = _record_timed_segment(
                        page,
                        output_dir / "scene_4_detail",
                        duration_s=8.5,
                        fps=fps,
                        scheduled_actions=detail_actions,
                    )
                    results[res_detail.key] = {
                        **asdict(res_detail),
                        "tap_events": [asdict(te) for te in res_detail.tap_events],
                    }

                if "scene_5_map" in selected_keys:
                    # Scene 5: Tab Bản đồ -> Lọc 2 km -> Chọn Mi sushi -> Xe máy -> Chỉ đường
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2400)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)
                    _click_norm(page, 0.625, 0.968, 0.0, [], label="tab_map")
                    page.wait_for_timeout(3400)

                    def _open_radius(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _click_norm(page, 0.903, 0.045, t_now, taps, label="open_radius")

                    def _select_2km(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _click_norm(page, 0.295, 0.896, t_now, taps, label="pick_2km")

                    def _apply_radius(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _click_norm(page, 0.50, 0.954, t_now, taps, label="apply_radius")

                    def _tap_pin(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Mi sushi", "Phở Tân", "Lavish", "Thai Express"),
                            t_now,
                            taps,
                            fallback_norm=(0.645, 0.525),
                            label="tap_marker",
                        )

                    def _tap_motorbike(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Xe máy",),
                            t_now,
                            taps,
                            fallback_norm=(0.50, 0.835),
                            label="pick_motorbike",
                        )

                    def _tap_directions(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Chỉ đường",),
                            t_now,
                            taps,
                            fallback_norm=(0.76, 0.912),
                            label="tap_directions",
                        )

                    res_map = _record_timed_segment(
                        page,
                        output_dir / "scene_5_map",
                        duration_s=11.0,
                        fps=fps,
                        scheduled_actions=[
                            (1.1, _open_radius),
                            (2.1, _select_2km),
                            (2.9, _apply_radius),
                            (4.4, _tap_pin),
                            (6.0, _tap_motorbike),
                            (7.6, _tap_directions),
                        ],
                    )
                    results[res_map.key] = {
                        **asdict(res_map),
                        "tap_events": [asdict(te) for te in res_map.tap_events],
                    }

                context.close()
            finally:
                browser.close()
    finally:
        if web_server is not None:
            web_server.shutdown()
            web_server.server_close()
        if backend_proc is not None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
                backend_proc.wait()

    manifest = {
        "fps": fps,
        "viewport": {"width": 390, "height": 844, "device_scale_factor": 2},
        "scenes": results,
    }
    part_manifest = output_dir / "manifest.json.part"
    part_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(part_manifest, manifest_path)
    return manifest_path


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parent.parent
    out_manifest = capture_all_demo_scenes(
        root_dir=project_root,
        web_dir=project_root / "mobile" / "build" / "web",
        output_dir=project_root / "docs" / "demo-captures",
        api_port=8001,
        fps=30,
    )
    print(f"Captured demo scenes manifest: {out_manifest}")
