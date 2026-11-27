"""Capture deterministic 30fps real-app frame sequences from Flutter Web PTC1."""

from __future__ import annotations

import base64
import functools
import glob
import http.server
import json
import os
import re
import shutil
import socket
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

from dotenv import load_dotenv
from playwright.sync_api import Page, Route, sync_playwright
from sqlalchemy.engine import make_url

VALID_SCENE_KEYS: tuple[str, ...] = (
    "scene_1_onboarding",
    "scene_2_home",
    "scene_3_explore",
    "scene_4_detail",
    "scene_5_map",
)

DEFAULT_DEMO_DB_NAME = "ptc1_demo"
PROTECTED_DB_NAMES: tuple[str, ...] = (
    "ptc1_db",
    "ptc1_test_db",
    "postgres",
    "template0",
    "template1",
)
_DB_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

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


def validate_demo_db_target(src_db_name: str, target_db_name: str) -> None:
    """Validate cloned demo database name and strictly forbid touching protected DBs."""
    src_clean = (src_db_name or "").strip()
    target_clean = (target_db_name or "").strip()
    if not target_clean or not _DB_NAME_RE.match(target_clean):
        raise ValueError(f"Invalid demo database name: {target_db_name!r}")
    if target_clean.casefold() in PROTECTED_DB_NAMES or target_clean.casefold() == src_clean.casefold():
        raise ValueError(f"Refusing to overwrite or drop protected database: {target_db_name!r}")


def _resolve_pg_tool(tool_name: str) -> str:
    found = shutil.which(tool_name)
    if found:
        return found
    candidates = sorted(
        glob.glob(rf"C:\Program Files\PostgreSQL\*\bin\{tool_name}.exe"),
        reverse=True,
    )
    if candidates:
        return candidates[0]
    raise FileNotFoundError(f"PostgreSQL CLI tool not found: {tool_name}")


def _pg_env_and_conn(url) -> tuple[dict[str, str], list[str]]:
    env = {**os.environ, "PGPASSWORD": url.password or ""}
    conn = [
        "-h",
        url.host or "localhost",
        "-p",
        str(url.port or 5432),
        "-U",
        url.username or "postgres",
    ]
    return env, conn


def clone_demo_db(src_url: str, demo_db_name: str = DEFAULT_DEMO_DB_NAME) -> str:
    """Clone source PostgreSQL DB into an isolated temporary DB for deterministic demo capture."""
    if not src_url or not src_url.strip():
        raise ValueError("src_url must not be empty")
    url = make_url(src_url.strip())
    src_db = url.database or ""
    if not src_db:
        raise ValueError("Source DATABASE_URL does not specify a database name")
    validate_demo_db_target(src_db, demo_db_name)

    dropdb_bin = _resolve_pg_tool("dropdb")
    createdb_bin = _resolve_pg_tool("createdb")
    pg_dump_bin = _resolve_pg_tool("pg_dump")
    pg_restore_bin = _resolve_pg_tool("pg_restore")

    env, conn = _pg_env_and_conn(url)

    subprocess.run([dropdb_bin, *conn, "--if-exists", "--force", demo_db_name], env=env, check=True)
    subprocess.run([createdb_bin, *conn, "-T", "template0", demo_db_name], env=env, check=True)

    dump_proc = subprocess.Popen([pg_dump_bin, *conn, "-Fc", src_db], env=env, stdout=subprocess.PIPE)
    try:
        subprocess.run(
            [pg_restore_bin, *conn, "--no-owner", "--exit-on-error", "-d", demo_db_name],
            env=env,
            stdin=dump_proc.stdout,
            check=True,
        )
    finally:
        if dump_proc.stdout is not None:
            dump_proc.stdout.close()
        dump_code = dump_proc.wait()
    if dump_code != 0:
        raise RuntimeError(f"pg_dump failed with exit code {dump_code}")

    return url.set(database=demo_db_name).render_as_string(hide_password=False)


def drop_demo_db(src_url: str, demo_db_name: str = DEFAULT_DEMO_DB_NAME) -> None:
    """Drop the temporary isolated demo database safely after capture completes."""
    if not src_url or not src_url.strip():
        raise ValueError("src_url must not be empty")
    url = make_url(src_url.strip())
    validate_demo_db_target(url.database or "", demo_db_name)
    dropdb_bin = _resolve_pg_tool("dropdb")
    env, conn = _pg_env_and_conn(url)
    subprocess.run([dropdb_bin, *conn, "--if-exists", "--force", demo_db_name], env=env, check=True)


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


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _is_backend_healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2.0) as resp:
            return resp.status == 200
    except Exception:
        return False


def _start_isolated_backend(root_dir: Path, port: int, database_url: str) -> subprocess.Popen[bytes]:
    venv_python = root_dir / ".venv" / "Scripts" / "python.exe"
    py_exe = str(venv_python) if venv_python.is_file() else sys.executable
    env = {
        **os.environ,
        "DATABASE_URL": database_url,
        "AUTO_SEED_INITIAL_DATA": "false",
    }
    proc = subprocess.Popen(
        [py_exe, "-m", "uvicorn", "server.app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(root_dir),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Demo backend uvicorn exited early with code {proc.returncode}")
        if _is_backend_healthy(port):
            return proc
        time.sleep(0.4)
    proc.terminate()
    proc.wait(timeout=5)
    raise RuntimeError(f"Demo backend did not become healthy on port {port} within 25s")


def _prewarm_demo_routes(backend_base_url: str, restaurant_id: int = 338) -> None:
    """Pre-warm OSRM route cache for walk & motorbike so MapScene renders routes immediately."""
    for mode in ("motorbike", "walk"):
        url = (
            f"{backend_base_url}/api/v1/restaurants/{restaurant_id}/route"
            f"?user_lat=21.006256&user_lon=105.932365&mode={mode}"
        )
        try:
            with urllib.request.urlopen(url, timeout=8.0):
                pass
        except Exception:
            pass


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
        page.evaluate("""() => {
            const p = document.querySelector('flt-semantics-placeholder');
            if (p) {
                p.focus();
                p.click();
            }
        }""")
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


def _has_aria_text(page: Page, text: str, min_cy: float = 0.0, max_cy: float = 844.0) -> bool:
    """Check whether any visible Flutter semantics node in [min_cy, max_cy] matches text."""
    _enable_semantics(page)
    target = unicodedata.normalize("NFC", text).strip()
    try:
        return bool(
            page.evaluate(
                """([target, minCy, maxCy]) => {
                    const els = Array.from(document.querySelectorAll('flt-semantics, button, [role="button"], [role="tab"]'));
                    for (const el of els) {
                        const aria = (el.getAttribute('aria-label') || '').normalize('NFC').trim();
                        const txt = (el.innerText || '').normalize('NFC').trim();
                        if ((aria && aria.includes(target)) || (txt && txt.includes(target))) {
                            const r = el.getBoundingClientRect();
                            if (r.width > 2 && r.height > 2) {
                                const cy = r.top + r.height / 2;
                                if (cy >= minCy && cy <= maxCy) return true;
                            }
                        }
                    }
                    return false;
                }""",
                [target, min_cy, max_cy],
            )
        )
    except Exception:
        return False


def _try_click_aria(
    page: Page,
    text_candidates: tuple[str, ...],
    t_local: float,
    taps: list[CaptureTapEvent],
    fallback_norm: tuple[float, float] | None,
    label: str,
    exact: bool = False,
    y_frac: float = 0.5,
    max_cy: float = 844.0,
) -> bool:
    _enable_semantics(page)
    for text in text_candidates:
        try:
            target = unicodedata.normalize("NFC", text).strip()
            coords = page.evaluate(
                """([target, exact, yFrac, maxCy]) => {
                    const els = Array.from(document.querySelectorAll('flt-semantics, button, [role="button"], [role="tab"]'));
                    const matches = [];
                    for (const el of els) {
                        const aria = (el.getAttribute('aria-label') || '').normalize('NFC').trim();
                        const txt = (el.innerText || '').normalize('NFC').trim();
                        const hit = exact
                            ? (aria === target || txt === target)
                            : ((aria && aria.includes(target)) || (txt && txt.includes(target)));
                        if (!hit) continue;
                        const r = el.getBoundingClientRect();
                        if (r.width <= 2 || r.height <= 2) continue;
                        const cx = r.left + r.width / 2;
                        const cy = r.top + r.height * yFrac;
                        if (cx < 0 || cx > 390 || cy < 0 || cy > maxCy) continue;
                        matches.push({ cx, cy, area: r.width * r.height });
                    }
                    matches.sort((a, b) => a.area - b.area);
                    return matches.length > 0 ? matches[0] : null;
                }""",
                [target, exact, y_frac, max_cy],
            )
            if coords:
                cx = float(coords["cx"])
                cy = float(coords["cy"])
                page.mouse.click(cx, cy)
                taps.append(
                    CaptureTapEvent(
                        t=round(t_local, 3),
                        x_norm=round(cx / 390.0, 4),
                        y_norm=round(cy / 844.0, 4),
                        label=label,
                    )
                )
                return True
        except Exception:
            continue
    if fallback_norm is not None:
        _click_norm(page, fallback_norm[0], fallback_norm[1], t_local, taps, label=label)
        return True
    return False


def _fill_register_input(page: Page, placeholder: str, value: str) -> None:
    _enable_semantics(page)
    page.wait_for_timeout(150)
    target = unicodedata.normalize("NFC", placeholder).strip()
    coords = page.evaluate(
        """(target) => {
            const els = Array.from(document.querySelectorAll('input, textarea'));
            for (const el of els) {
                const aria = (el.getAttribute('aria-label') || '').normalize('NFC').trim();
                const ph = (el.placeholder || '').normalize('NFC').trim();
                if (aria === target || ph === target || aria.includes(target) || ph.includes(target)) {
                    const r = el.getBoundingClientRect();
                    if (r.width > 2 && r.height > 2) {
                        return { cx: r.left + r.width / 2, cy: r.top + r.height / 2 };
                    }
                }
            }
            return null;
        }""",
        target,
    )
    if coords:
        page.mouse.click(float(coords["cx"]), float(coords["cy"]))
        page.wait_for_timeout(120)
        page.keyboard.press("Control+A")
        page.keyboard.type(value, delay=12)
        page.wait_for_timeout(120)
        return
    raise RuntimeError(f"Could not locate register input with placeholder/label: {placeholder!r}")


def _rewrite_api_url(url: str, backend_base_url: str | None) -> str:
    if not backend_base_url:
        return url
    parsed = urllib.parse.urlsplit(url)
    target = urllib.parse.urlsplit(backend_base_url)
    return urllib.parse.urlunsplit((target.scheme, target.netloc, parsed.path, parsed.query, parsed.fragment))


def _install_demo_safety_routes(page: Page, backend_base_url: str | None = None) -> None:
    """Route Flutter API requests to isolated demo backend & filter unsafe/kaomoji restaurants."""
    seen_lucky_ids: list[int] = []

    def _forward_headers(resp) -> dict[str, str]:
        headers = {k.lower(): v for k, v in resp.headers.items()}
        headers["access-control-allow-origin"] = "*"
        headers["access-control-allow-headers"] = "*"
        headers["access-control-allow-methods"] = "GET,POST,PUT,DELETE,OPTIONS"
        return headers

    def _handle_lucky_pick(route: Route) -> None:
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers={
                "access-control-allow-origin": "*",
                "access-control-allow-headers": "*",
                "access-control-allow-methods": "GET,POST,PUT,DELETE,OPTIONS",
            })
            return

        base_url = _rewrite_api_url(route.request.url, backend_base_url)
        parsed = urllib.parse.urlsplit(base_url)
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        base_seed = int(qs["seed"][0]) if "seed" in qs and qs["seed"][0].isdigit() else 101

        for attempt in range(14):
            qs_try = dict(qs)
            qs_try["seed"] = [str(base_seed + attempt * 17)]
            if seen_lucky_ids and "exclude_restaurant_id" not in qs_try:
                qs_try["exclude_restaurant_id"] = [str(seen_lucky_ids[-1])]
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
            if isinstance(rid, int) and rid in seen_lucky_ids and attempt < 10:
                continue
            if isinstance(rid, int):
                seen_lucky_ids.append(rid)
            headers = _forward_headers(resp)
            headers["content-type"] = "application/json; charset=utf-8"
            route.fulfill(
                status=200,
                headers=headers,
                body=json.dumps(data, ensure_ascii=False),
            )
            return

        raise RuntimeError("Gacha returned no demo-safe restaurant after retries")

    def _handle_restaurant_feeds(route: Route) -> None:
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers={
                "access-control-allow-origin": "*",
                "access-control-allow-headers": "*",
                "access-control-allow-methods": "GET,POST,PUT,DELETE,OPTIONS",
            })
            return

        target_url = _rewrite_api_url(route.request.url, backend_base_url)
        resp = route.fetch(url=target_url)
        if resp.status != 200:
            route.fulfill(response=resp)
            return
        try:
            raw = json.loads(resp.text())
            cleaned = filter_demo_api_payload(raw)
            headers = _forward_headers(resp)
            headers["content-type"] = "application/json; charset=utf-8"
            route.fulfill(
                status=200,
                headers=headers,
                body=json.dumps(cleaned, ensure_ascii=False),
            )
        except Exception:
            route.fulfill(response=resp)

    def _handle_generic_api(route: Route) -> None:
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers={
                "access-control-allow-origin": "*",
                "access-control-allow-headers": "*",
                "access-control-allow-methods": "GET,POST,PUT,DELETE,OPTIONS",
            })
            return
        target_url = _rewrite_api_url(route.request.url, backend_base_url)
        resp = route.fetch(url=target_url)
        headers = _forward_headers(resp)
        route.fulfill(status=resp.status, headers=headers, body=resp.body())

    page.route("**/api/v1/recommendations/lucky-pick*", _handle_lucky_pick)
    page.route("**/api/v1/recommendations/contextual*", _handle_restaurant_feeds)
    page.route("**/api/v1/recommendations/curated-hub*", _handle_restaurant_feeds)
    page.route("**/api/v1/restaurants*", _handle_restaurant_feeds)
    if backend_base_url:
        page.route("http://localhost:8001/api/**", _handle_generic_api)
        page.route("http://127.0.0.1:8001/api/**", _handle_generic_api)
        page.route("http://localhost:8000/api/**", _handle_generic_api)
        page.route("http://127.0.0.1:8000/api/**", _handle_generic_api)


def capture_all_demo_scenes(
    root_dir: Path,
    web_dir: Path,
    output_dir: Path,
    fps: int = 30,
    scene_keys: Sequence[str] | None = None,
    demo_email: str | None = None,
    demo_password: str | None = None,
) -> Path:
    """Clone isolated demo DB, run backend + Flutter Web, and capture 5 real user-facing scenes."""
    selected_keys = validate_scene_keys(scene_keys)
    validate_capture_inputs(web_dir, fps)
    output_dir.mkdir(parents=True, exist_ok=True)

    load_dotenv(root_dir / ".env")
    src_db_url = os.environ.get("DATABASE_URL")
    if not src_db_url:
        raise RuntimeError("DATABASE_URL not found in environment or .env")

    email = demo_email or os.environ.get("PTC1_DEMO_EMAIL", "minhanh@ptc1.vn")
    password = demo_password or os.environ.get("PTC1_DEMO_PASSWORD", "MinhAnh@2026")
    full_name = "Minh Anh"
    phone = "0987654321"

    manifest_path = output_dir / "manifest.json"
    results: dict[str, dict] = {}
    if manifest_path.is_file():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(existing.get("scenes"), dict):
                results.update(existing["scenes"])
        except Exception:
            pass

    demo_db_url = clone_demo_db(src_db_url, DEFAULT_DEMO_DB_NAME)
    demo_port = _find_free_port()
    backend_base_url = f"http://127.0.0.1:{demo_port}"
    backend_proc: subprocess.Popen[bytes] | None = None
    web_server: _ThreadingTCPServer | None = None

    try:
        backend_proc = _start_isolated_backend(root_dir, demo_port, demo_db_url)
        _prewarm_demo_routes(backend_base_url, restaurant_id=338)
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
                _install_demo_safety_routes(page, backend_base_url=backend_base_url)

                # Mở app và chuẩn bị luồng đăng ký mới -> tự bật OnboardingSurveyDialog
                page.goto(app_url, wait_until="networkidle", timeout=45000)
                page.wait_for_timeout(2800)
                _enable_semantics(page)
                page.wait_for_timeout(400)

                # Chuyển sang tab Cá nhân -> mở modal Đăng ký
                _click_norm(page, 0.875, 0.968, 0.0, [], label="open_account_guest")
                page.wait_for_timeout(1200)
                _try_click_aria(
                    page,
                    ("Đăng nhập / Đăng ký", "Đăng nhập"),
                    0.0,
                    [],
                    fallback_norm=(0.50, 0.30),
                    label="open_auth_modal",
                )
                page.wait_for_timeout(900)
                _try_click_aria(
                    page,
                    ("Đăng ký",),
                    0.0,
                    [],
                    fallback_norm=(0.72, 0.59),
                    label="switch_to_register",
                    exact=True,
                )
                page.wait_for_timeout(700)

                _fill_register_input(page, "Nhập họ và tên", full_name)
                _fill_register_input(page, "Nhập email của bạn", email)
                _fill_register_input(page, "Nhập số điện thoại", phone)
                _fill_register_input(page, "Ít nhất 6 ký tự", password)
                _fill_register_input(page, "Nhập lại mật khẩu", password)
                page.wait_for_timeout(350)

                reg_ok = [False]
                profile_saved_payload: list[dict] = []

                def _on_onboarding_resp(resp) -> None:
                    try:
                        if resp.status in (200, 201) and "/register" in resp.url:
                            reg_ok[0] = True
                        if resp.status == 200 and "/profile" in resp.url and resp.request.method == "PUT":
                            try:
                                profile_saved_payload.append(json.loads(resp.text()))
                            except Exception:
                                profile_saved_payload.append({})
                    except Exception:
                        pass

                page.on("response", _on_onboarding_resp)
                try:
                    if "scene_1_onboarding" in selected_keys:
                        onboarding_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []

                        def _act(fn):
                            return lambda t_now, taps: fn(t_now, taps)

                        onboarding_actions.append((0.7, _act(lambda t, taps: _try_click_aria(
                            page, ("Đăng ký ngay",), t, taps, fallback_norm=(0.50, 0.91), label="submit_register"
                        ))))
                        onboarding_actions.append((2.0, _act(lambda t, taps: _try_click_aria(
                            page, ("Phở, Bún & Món nước",), t, taps, fallback_norm=None, label="pick_cat_pho", max_cy=685.0
                        ))))
                        onboarding_actions.append((2.6, _act(lambda t, taps: _try_click_aria(
                            page, ("Cơm & Xôi",), t, taps, fallback_norm=None, label="pick_cat_com", max_cy=685.0
                        ))))
                        onboarding_actions.append((3.2, _act(lambda t, taps: _try_click_aria(
                            page, ("Lẩu & Nướng",), t, taps, fallback_norm=None, label="pick_cat_lau", max_cy=685.0
                        ))))
                        onboarding_actions.append((3.9, _act(lambda t, taps: _try_click_aria(
                            page, ("2. Thể Chất", "Thể chất"), t, taps, fallback_norm=None, label="tab_body", max_cy=685.0
                        ))))
                        onboarding_actions.append((4.7, _act(lambda t, taps: _try_click_aria(
                            page, ("Giảm cân / Đốt mỡ",), t, taps, fallback_norm=None, label="pick_goal", max_cy=685.0
                        ))))
                        _schedule_smooth_scroll(onboarding_actions, page, start_t=5.15, x=195, y=540, total_dy=180, steps=10, step_interval_s=0.03)
                        onboarding_actions.append((5.9, _act(lambda t, taps: _try_click_aria(
                            page, ("Thừa cân",), t, taps, fallback_norm=None, label="pick_bmi_overweight", max_cy=685.0
                        ))))
                        onboarding_actions.append((6.6, _act(lambda t, taps: _try_click_aria(
                            page, ("3. Khẩu Vị", "Khẩu vị"), t, taps, fallback_norm=None, label="tab_taste", max_cy=685.0
                        ))))
                        onboarding_actions.append((7.4, _act(lambda t, taps: _try_click_aria(
                            page, ("Sữa bò",), t, taps, fallback_norm=None, label="pick_allergy_milk", max_cy=685.0
                        ))))
                        _schedule_smooth_scroll(onboarding_actions, page, start_t=7.85, x=195, y=540, total_dy=170, steps=10, step_interval_s=0.03)
                        onboarding_actions.append((8.6, _act(lambda t, taps: _try_click_aria(
                            page, ("Tiết kiệm",), t, taps, fallback_norm=None, label="pick_budget_saving", max_cy=685.0
                        ))))
                        onboarding_actions.append((9.6, _act(lambda t, taps: _try_click_aria(
                            page, ("Lưu & Hoàn tất",), t, taps, fallback_norm=None, label="save_onboarding"
                        ))))

                        res_onb = _record_timed_segment(
                            page,
                            output_dir / "scene_1_onboarding",
                            duration_s=13.0,
                            fps=fps,
                            scheduled_actions=onboarding_actions,
                        )
                        recorded_labels = {te.label for te in res_onb.tap_events}
                        missing_labels = {
                            "submit_register",
                            "pick_cat_pho",
                            "pick_cat_com",
                            "pick_cat_lau",
                            "tab_body",
                            "pick_goal",
                            "pick_bmi_overweight",
                            "tab_taste",
                            "pick_allergy_milk",
                            "pick_budget_saving",
                            "save_onboarding",
                        } - recorded_labels
                        if missing_labels:
                            raise RuntimeError(f"scene_1_onboarding missed expected UI clicks: {sorted(missing_labels)}")
                        results[res_onb.key] = {
                            **asdict(res_onb),
                            "tap_events": [asdict(te) for te in res_onb.tap_events],
                        }
                    else:
                        # Khi chạy quay lẻ scene khác, hoàn tất đăng ký & lưu profile qua UI trước
                        _try_click_aria(page, ("Đăng ký ngay",), 0.0, [], fallback_norm=(0.50, 0.91), label="submit_register")
                        page.wait_for_timeout(1600)
                        _try_click_aria(page, ("Phở, Bún & Món nước",), 0.0, [], fallback_norm=None, label="pick_cat_pho", max_cy=685.0)
                        _try_click_aria(page, ("Cơm & Xôi",), 0.0, [], fallback_norm=None, label="pick_cat_com", max_cy=685.0)
                        _try_click_aria(page, ("Lẩu & Nướng",), 0.0, [], fallback_norm=None, label="pick_cat_lau", max_cy=685.0)
                        _try_click_aria(page, ("2. Thể Chất", "Thể chất"), 0.0, [], fallback_norm=None, label="tab_body", max_cy=685.0)
                        page.wait_for_timeout(500)
                        _try_click_aria(page, ("Giảm cân / Đốt mỡ",), 0.0, [], fallback_norm=None, label="pick_goal", max_cy=685.0)
                        page.mouse.move(195, 540)
                        page.mouse.wheel(0, 180)
                        page.wait_for_timeout(300)
                        _try_click_aria(page, ("Thừa cân",), 0.0, [], fallback_norm=None, label="pick_bmi_overweight", max_cy=685.0)
                        _try_click_aria(page, ("3. Khẩu Vị", "Khẩu vị"), 0.0, [], fallback_norm=None, label="tab_taste", max_cy=685.0)
                        page.wait_for_timeout(500)
                        _try_click_aria(page, ("Sữa bò",), 0.0, [], fallback_norm=None, label="pick_allergy_milk", max_cy=685.0)
                        page.mouse.move(195, 540)
                        page.mouse.wheel(0, 170)
                        page.wait_for_timeout(300)
                        _try_click_aria(page, ("Tiết kiệm",), 0.0, [], fallback_norm=None, label="pick_budget_saving", max_cy=685.0)
                        _try_click_aria(page, ("Lưu & Hoàn tất",), 0.0, [], fallback_norm=None, label="save_onboarding")
                        page.wait_for_timeout(1500)
                finally:
                    try:
                        page.remove_listener("response", _on_onboarding_resp)
                    except Exception:
                        pass

                if not reg_ok[0] or not profile_saved_payload:
                    raise RuntimeError(
                        f"Onboarding capture failed: reg_ok={reg_ok[0]}, profile_saved={bool(profile_saved_payload)}"
                    )
                saved_prof = profile_saved_payload[-1]
                if saved_prof and (
                    not saved_prof.get("target_goal")
                    or not saved_prof.get("allergies")
                ):
                    raise RuntimeError(f"Onboarding profile incomplete: {saved_prof}")

                if "scene_2_home" in selected_keys:
                    # Scene 2: HomeScreen (Thẻ thời tiết động + Gợi ý quán chuẩn gu vừa thiết lập)
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(3000)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)

                    home_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []
                    _schedule_smooth_scroll(home_actions, page, start_t=1.8, x=195, y=520, total_dy=480, steps=26, step_interval_s=0.032)
                    _schedule_smooth_scroll(home_actions, page, start_t=5.4, x=195, y=520, total_dy=-480, steps=26, step_interval_s=0.032)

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
                    # Scene 3: ExploreScreen (Top quán & Chuẩn Calo không lặp + Gacha -> Xem menu)
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2400)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)
                    _click_norm(page, 0.375, 0.968, 0.0, [], label="tab_explore")
                    page.wait_for_timeout(2600)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)

                    explore_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []
                    _schedule_smooth_scroll(explore_actions, page, start_t=0.6, x=195, y=520, total_dy=360, steps=16, step_interval_s=0.03)
                    _schedule_smooth_scroll(explore_actions, page, start_t=2.0, x=195, y=520, total_dy=-360, steps=16, step_interval_s=0.03)

                    def _tap_gacha(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(page, ("Lắc ngay",), t_now, taps, fallback_norm=(0.79, 0.174), label="open_gacha")

                    def _tap_respin(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(page, ("Lắc Quán Khác",), t_now, taps, fallback_norm=(0.50, 0.715), label="respin_gacha")

                    def _tap_view_menu(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(page, ("Xem menu",), t_now, taps, fallback_norm=(0.74, 0.64), label="view_menu_gacha")

                    explore_actions.extend([
                        (3.1, _tap_gacha),
                        (5.0, _tap_respin),
                        (7.9, _tap_view_menu),
                    ])

                    res_explore = _record_timed_segment(
                        page,
                        output_dir / "scene_3_explore",
                        duration_s=10.0,
                        fps=fps,
                        scheduled_actions=explore_actions,
                    )
                    results[res_explore.key] = {
                        **asdict(res_explore),
                        "tap_events": [asdict(te) for te in res_explore.tap_events],
                    }

                if "scene_4_detail" in selected_keys:
                    # Scene 4: Bản đồ lọc 2km -> chọn Mi sushi (đủ ảnh thật từ /nearby) -> Chi tiết + Yêu thích + Macro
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
                        page.wait_for_timeout(3200)

                        _click_norm(page, 0.903, 0.045, 0.0, [], label="open_radius_detail")
                        page.wait_for_timeout(900)
                        _click_norm(page, 0.295, 0.896, 0.0, [], label="pick_2km_detail")
                        page.wait_for_timeout(700)
                        _click_norm(page, 0.50, 0.954, 0.0, [], label="apply_radius_detail")
                        page.wait_for_timeout(1500)

                        _try_click_aria(page, ("Phóng to",), 0.0, [], fallback_norm=(0.903, 0.25), label="zoom_in_detail")
                        page.wait_for_timeout(500)
                        _try_click_aria(page, ("Mi sushi",), 0.0, [], fallback_norm=(0.645, 0.525), label="tap_mi_sushi_pin", y_frac=0.28)
                        page.wait_for_timeout(1200)
                        if not _has_aria_text(page, "Mi sushi", min_cy=420.0):
                            _try_click_aria(page, ("Mi sushi",), 0.0, [], fallback_norm=None, label="tap_mi_sushi_pin_retry", y_frac=0.28)
                            page.wait_for_timeout(1200)
                        _try_click_aria(page, ("Xem thực đơn",), 0.0, [], fallback_norm=(0.31, 0.895), label="open_mi_sushi_detail")
                        page.wait_for_timeout(2200)
                    finally:
                        try:
                            page.remove_listener("response", _on_detail_resp)
                        except Exception:
                            pass

                    if not detail_opened[0]:
                        raise RuntimeError("scene_4_detail failed to open Mi sushi RestaurantDetailScreen")

                    def _tap_fav_restaurant(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(page, ("Yêu thích",), t_now, taps, fallback_norm=(0.27, 0.945), label="save_fav_restaurant")

                    def _detail_tap_dish(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Set Nigiri cá hồi",),
                            t_now,
                            taps,
                            fallback_norm=(0.45, 0.62),
                            label="open_dish_macro",
                        )

                    detail_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = [
                        (1.4, _tap_fav_restaurant),
                    ]
                    _schedule_smooth_scroll(detail_actions, page, start_t=2.5, x=195, y=520, total_dy=240, steps=15, step_interval_s=0.028)
                    detail_actions.append((4.0, _detail_tap_dish))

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
                    # Scene 5: Tab Bản đồ -> Lọc 2 km -> Chọn Mi sushi -> Xe máy -> Bấm Chỉ đường sớm -> Giữ lộ trình >=7.5s
                    route_ok = [False]

                    def _on_route_resp(resp) -> None:
                        try:
                            if resp.status == 200 and "/route" in resp.url:
                                route_ok[0] = True
                        except Exception:
                            pass

                    page.on("response", _on_route_resp)
                    try:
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

                        def _zoom_in_map(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _try_click_aria(page, ("Phóng to",), t_now, taps, fallback_norm=None, label="zoom_in_map")

                        def _tap_pin(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _try_click_aria(
                                page,
                                ("Mi sushi",),
                                t_now,
                                taps,
                                fallback_norm=(0.645, 0.525),
                                label="tap_marker",
                                y_frac=0.28,
                            )
                            page.wait_for_timeout(350)
                            if not _has_aria_text(page, "Mi sushi", min_cy=420.0):
                                _try_click_aria(
                                    page,
                                    ("Mi sushi",),
                                    t_now + 0.35,
                                    taps,
                                    fallback_norm=None,
                                    label="tap_marker_retry",
                                    y_frac=0.28,
                                )
                                page.wait_for_timeout(350)
                            if not _has_aria_text(page, "Mi sushi", min_cy=420.0):
                                raise RuntimeError("scene_5_map failed to open Mi sushi bottom sheet")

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
                            duration_s=14.5,
                            fps=fps,
                            scheduled_actions=[
                                (0.8, _open_radius),
                                (1.6, _select_2km),
                                (2.5, _apply_radius),
                                (3.3, _zoom_in_map),
                                (4.1, _tap_pin),
                                (5.5, _tap_motorbike),
                                (6.5, _tap_directions),
                            ],
                        )
                        results[res_map.key] = {
                            **asdict(res_map),
                            "tap_events": [asdict(te) for te in res_map.tap_events],
                        }
                    finally:
                        try:
                            page.remove_listener("response", _on_route_resp)
                        except Exception:
                            pass

                    if not route_ok[0]:
                        raise RuntimeError("scene_5_map failed: OSRM /route did not return HTTP 200")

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
        try:
            drop_demo_db(src_db_url, DEFAULT_DEMO_DB_NAME)
        except Exception:
            pass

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
        fps=30,
    )
    print(f"Captured demo scenes manifest: {out_manifest}")
