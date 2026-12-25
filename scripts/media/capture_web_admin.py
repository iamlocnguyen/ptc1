"""Capture high-DPI screenshots of the real Vue 3 Web Admin Dashboard on `ptc1_demo`."""

from __future__ import annotations

import os
import subprocess
import sys
import urllib.parse
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import Route, sync_playwright

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import DEMO_CAPTURES_DIR, REPO_ROOT, ensure_repo_paths
from scripts.media.capture_demo_clips import (
    DEFAULT_DEMO_DB_NAME,
    _find_free_port,
    _launch_browser,
    _rewrite_api_url,
    _safe_drop_demo_db,
    _seed_demo_hero_reviews,
    _sniff_image_mime,
    _start_isolated_backend,
    _start_static_server,
    assert_isolated_demo_db_connection,
    clone_demo_db,
)

ensure_repo_paths()

WEB_ADMIN_CAPTURES_DIR = DEMO_CAPTURES_DIR / "web_admin"


def _click_nav_tab(page, label: str) -> None:
    """Click a sidebar navigation button in `AppLayout.vue` by visible Vietnamese text."""
    btn = page.locator("nav button.nav-btn", has_text=label).first
    btn.wait_for(state="visible", timeout=15000)
    btn.click()
    page.wait_for_timeout(1600)


def capture_web_admin_screenshots(
    root_dir: Path = REPO_ROOT,
    web_dist_dir: Path | None = None,
    output_dir: Path = WEB_ADMIN_CAPTURES_DIR,
    admin_email: str = "admin@example.com",
    admin_password: str = "admin123",
) -> dict[str, Path]:
    """Capture real Web Admin Vue 3 screens against an isolated `ptc1_demo` database.

    Purpose:
        Produce genuine Retina (`1440x900 @2x`) screenshots of the live Web Admin console
        for defense slides without touching `ptc1_db`.
    Args:
        root_dir: Repository root containing `.env` and `web/dist`.
        web_dist_dir: Optional override path to built Vue 3 static bundle (`dist/`).
        output_dir: Destination folder for captured PNG files (gitignored under `demo-captures`).
        admin_email: Admin login email seeded in `ptc1_demo`.
        admin_password: Admin login password seeded in `ptc1_demo`.
    Returns:
        Mapping from logical screen key (`dashboard`, `restaurants`, `weather_rules`) to saved PNG path.
    Raises:
        FileNotFoundError: If `web/dist/index.html` is missing.
        RuntimeError: If `DATABASE_URL` is absent or login/UI capture fails.
    """
    dist_dir = (web_dist_dir or (root_dir / "web" / "dist")).resolve()
    if not (dist_dir / "index.html").is_file():
        raise FileNotFoundError(f"Built Web Admin bundle not found: {dist_dir / 'index.html'}")

    load_dotenv(root_dir / ".env")
    src_db_url = os.environ.get("DATABASE_URL")
    if not src_db_url:
        raise RuntimeError("DATABASE_URL not found in environment or .env")

    output_dir.mkdir(parents=True, exist_ok=True)
    demo_db_url = clone_demo_db(src_db_url, DEFAULT_DEMO_DB_NAME)
    demo_port = _find_free_port()
    backend_base_url = f"http://127.0.0.1:{demo_port}"
    backend_proc: subprocess.Popen[bytes] | None = None
    web_server = None
    primary_failed = False
    saved: dict[str, Path] = {}

    try:
        assert_isolated_demo_db_connection(demo_db_url, DEFAULT_DEMO_DB_NAME)
        _seed_demo_hero_reviews(demo_db_url)
        backend_proc = _start_isolated_backend(root_dir, demo_port, demo_db_url)
        web_server, web_port = _start_static_server(dist_dir)
        app_url = f"http://127.0.0.1:{web_port}/"

        uploads_root = (root_dir / "uploads").resolve()

        def _forward_headers(resp) -> dict[str, str]:
            hdrs = dict(resp.headers)
            hdrs.pop("content-length", None)
            hdrs.pop("content-encoding", None)
            hdrs["access-control-allow-origin"] = "*"
            return hdrs

        def _handle_uploads(route: Route) -> None:
            parsed_req = urllib.parse.urlsplit(route.request.url)
            raw_path = urllib.parse.unquote(parsed_req.path or "")
            if ".." in raw_path.replace("\\", "/").split("/"):
                route.fulfill(status=403, body=b"Forbidden")
                return
            rel_path = raw_path.lstrip("/")
            if not rel_path.startswith("uploads/"):
                route.continue_()
                return
            target = (root_dir / rel_path).resolve()
            try:
                target.relative_to(uploads_root)
            except ValueError:
                route.fulfill(status=403, body=b"Forbidden")
                return
            if target.is_file():
                body = target.read_bytes()
                mime = _sniff_image_mime(body) or "application/octet-stream"
                route.fulfill(
                    status=200,
                    body=body,
                    headers={"content-type": mime, "access-control-allow-origin": "*"},
                )
                return
            route.fulfill(status=404, body=b"Not Found")

        def _handle_api(route: Route) -> None:
            if route.request.method == "OPTIONS":
                route.fulfill(
                    status=204,
                    headers={
                        "access-control-allow-origin": "*",
                        "access-control-allow-headers": "*",
                        "access-control-allow-methods": "GET,POST,PUT,PATCH,DELETE,OPTIONS",
                    },
                )
                return
            target_url = _rewrite_api_url(route.request.url, backend_base_url)
            resp = route.fetch(url=target_url)
            route.fulfill(status=resp.status, headers=_forward_headers(resp), body=resp.body())

        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                context = browser.new_context(
                    viewport={"width": 1440, "height": 900},
                    device_scale_factor=2,
                    locale="vi-VN",
                    timezone_id="Asia/Ho_Chi_Minh",
                )
                page = context.new_page()
                page.route("http://localhost:8001/api/**", _handle_api)
                page.route("http://127.0.0.1:8001/api/**", _handle_api)
                page.route("http://localhost:8000/api/**", _handle_api)
                page.route("http://127.0.0.1:8000/api/**", _handle_api)
                page.route("**/api/v1/**", _handle_api)
                page.route("**/uploads/**", _handle_uploads)

                page.goto(app_url, wait_until="networkidle", timeout=45000)
                page.locator("#admin-email").wait_for(state="visible", timeout=20000)
                page.locator("#admin-email").fill(admin_email)
                page.locator("#admin-password").fill(admin_password)
                page.locator("button[type='submit']").click()

                page.locator("nav button.nav-btn", has_text="Tổng quan").wait_for(state="visible", timeout=20000)
                page.wait_for_load_state("networkidle", timeout=30000)
                # Wait for count-up KPI animations and Chart.js canvas drawing to settle
                page.wait_for_timeout(2400)

                dash_path = output_dir / "admin_dashboard.png"
                page.screenshot(path=str(dash_path), full_page=False)
                saved["dashboard"] = dash_path

                _click_nav_tab(page, "Cơ sở quán ăn")
                page.wait_for_load_state("networkidle", timeout=20000)
                page.wait_for_timeout(1200)
                rest_path = output_dir / "admin_restaurants.png"
                page.screenshot(path=str(rest_path), full_page=False)
                saved["restaurants"] = rest_path

                # Navigate to weather/CARS rules tab if present in sidebar
                nav_text = page.locator("nav").inner_text()
                for candidate in ("Thời tiết", "Gợi ý & Thời tiết", "Luật ngữ cảnh"):
                    if candidate in nav_text:
                        _click_nav_tab(page, candidate)
                        page.wait_for_timeout(1200)
                        wx_path = output_dir / "admin_weather_rules.png"
                        page.screenshot(path=str(wx_path), full_page=False)
                        saved["weather_rules"] = wx_path
                        break

                context.close()
            finally:
                browser.close()
    except Exception:
        primary_failed = True
        raise
    finally:
        if web_server is not None:
            web_server.shutdown()
            web_server.server_close()
        if backend_proc is not None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(backend_proc.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                else:
                    backend_proc.kill()
                backend_proc.wait(timeout=5)
        _safe_drop_demo_db(src_db_url, DEFAULT_DEMO_DB_NAME, primary_failed=primary_failed)

    return saved


if __name__ == "__main__":
    results = capture_web_admin_screenshots()
    for key, path in results.items():
        print(f"CAPTURED_WEB_ADMIN[{key}]={path} ({path.stat().st_size} bytes)")
