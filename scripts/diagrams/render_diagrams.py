import os
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import DIAGRAMS_DIR, SPECS_DIR, ensure_repo_paths

ensure_repo_paths()

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from playwright.sync_api import sync_playwright

def extract_mermaid(markdown_file):
    with open(markdown_file, "r", encoding="utf-8") as f:
        content = f.read()
    match = re.search(r"```mermaid\s*\n(.*?)\n```", content, re.DOTALL)
    if not match:
        raise ValueError(f"Không tìm thấy khối mermaid trong {markdown_file}")
    return match.group(1)

def extract_all_mermaid(markdown_file):
    with open(markdown_file, "r", encoding="utf-8") as f:
        content = f.read()
    return re.findall(r"```mermaid\s*\n(.*?)\n```", content, re.DOTALL)

def render_diagrams(target=None):
    """Đọc nguồn Mermaid từ `docs/specs/*.md` và kết xuất SVG/PNG vào `docs/diagrams/`."""
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    specs_dir = str(SPECS_DIR)
    diagrams_dir = str(DIAGRAMS_DIR)
    diagrams = []

    if target in (None, "all", "erd"):
        from scripts.diagrams.render_erd import render_erd
        print("Đang vẽ ERD (custom layout)...")
        render_erd()

    if target in (None, "all", "class"):
        from scripts.diagrams.render_class_diagram import render_class_diagram
        print("Đang vẽ Class Diagram (custom layout)...")
        render_class_diagram()

    if target in (None, "all", "activity"):
        act_file = os.path.join(specs_dir, "activity-diagram.md")
        if os.path.exists(act_file):
            act_mermaids = extract_all_mermaid(act_file)
            act_configs = [
                ("Sơ đồ 1 - Hoạt động Tổng thể", "act-overall.svg", "act-overall.png"),
                ("Sơ đồ 2 - Khởi động & Phân quyền", "act-auth-nav.svg", "act-auth-nav.png"),
                ("Sơ đồ 3 - Thuật toán Gợi ý CARS", "act-cars-recommendation.svg", "act-cars-recommendation.png"),
                ("Sơ đồ 4 - Bản đồ & Dẫn đường OSRM", "act-map-routing.svg", "act-map-routing.png"),
                ("Sơ đồ 5 - Khảo sát Onboarding & BMI", "act-nutrition-survey.svg", "act-nutrition-survey.png"),
                ("Sơ đồ 6 - Quản trị Cổng Web Admin", "act-web-admin.svg", "act-web-admin.png"),
                ("Sơ đồ 7 - Hệ thống Tin nhắn Thông báo", "act-notifications.svg", "act-notifications.png"),
            ]
            for idx, (title, svg_name, png_name) in enumerate(act_configs):
                if idx < len(act_mermaids):
                    diagrams.append((title, act_mermaids[idx], svg_name, png_name))

    if target in (None, "all", "sequence"):
        seq_file = os.path.join(specs_dir, "sequence-diagrams.md")
        if os.path.exists(seq_file):
            seq_mermaids = extract_all_mermaid(seq_file)
            seq_configs = [
                ("Sequence 1 - Xác thực", "seq-auth.svg", "seq-auth.png"),
                ("Sequence 2 - Tạo Quán ăn", "seq-restaurant-create.svg", "seq-restaurant-create.png"),
                ("Sequence 3 - Tìm kiếm Không gian", "seq-spatial-search.svg", "seq-spatial-search.png"),
                ("Sequence 4 - Geocoding Bản đồ", "seq-map-geocoding.svg", "seq-map-geocoding.png"),
                ("Sequence 5 - Tạo Món ăn", "seq-dish-create.svg", "seq-dish-create.png"),
                ("Sequence 6 - Lọc Món ăn", "seq-dish-filter.svg", "seq-dish-filter.png"),
                ("Sequence 7 - Món Yêu thích", "seq-favourite.svg", "seq-favourite.png"),
                ("Sequence 8 - Danh mục Toàn cục", "seq-categories.svg", "seq-categories.png"),
                ("Sequence 9 - Hồ sơ Người dùng", "seq-user-profile.svg", "seq-user-profile.png"),
                ("Sequence 10 - Gợi ý CARS", "seq-cars-recommendation.svg", "seq-cars-recommendation.png"),
                ("Sequence 11 - Đánh giá & Báo cáo", "seq-review-report.svg", "seq-review-report.png"),
            ]
            for idx, (title, svg_name, png_name) in enumerate(seq_configs):
                if idx < len(seq_mermaids):
                    diagrams.append((title, seq_mermaids[idx], svg_name, png_name))

    if target in (None, "all", "architecture"):
        arch_file = os.path.join(specs_dir, "architecture-diagram.md")
        if os.path.exists(arch_file):
            arch_mermaid = extract_mermaid(arch_file)
            diagrams.append(("System Architecture", arch_mermaid, "architecture-diagram.svg", "architecture-diagram.png"))

    if target in (None, "all", "usecase"):
        uc_file = os.path.join(specs_dir, "use-cases.md")
        if os.path.exists(uc_file):
            uc_mermaids = extract_all_mermaid(uc_file)
            if uc_mermaids:
                diagrams.append(("Use Case Overview", uc_mermaids[0], "uml-uc-overview.svg", "uml-uc-overview.png"))

    base_html = """<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <style>
    body {
      margin: 0;
      padding: 30px;
      background-color: #ffffff;
      display: inline-block;
    }
    #render-container {
      background: #ffffff;
      display: inline-block;
    }
  </style>
</head>
<body>
  <div id="render-container"></div>
  <script>
    mermaid.initialize({
      startOnLoad: false,
      theme: 'default',
      maxTextSize: 200000,
      themeVariables: { fontFamily: 'Segoe UI, Noto Sans, Arial, sans-serif' },
      er: { useMaxWidth: false },
      flowchart: { useMaxWidth: false }
    });
  </script>
</body>
</html>"""

    if not diagrams:
        print("\n🎉 HOÀN THÀNH VẼ VÀ XUẤT TOÀN BỘ SƠ ĐỒ THÀNH CÔNG!")
        return

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        # Use high resolution
        page = browser.new_page(device_scale_factor=2)
        page.set_content(base_html)
        page.wait_for_function('() => typeof window.mermaid !== "undefined"', timeout=15000)

        for idx, (name, code, svg_name, png_name) in enumerate(diagrams):
            print(f"Đang vẽ {name}...")
            svg_id = f"svg_diagram_{idx}"
            
            # Gọi trực tiếp mermaid.render
            render_res = page.evaluate("""async ([svgId, mermaidCode]) => {
                try {
                    const { svg } = await window.mermaid.render(svgId, mermaidCode);
                    const container = document.getElementById('render-container');
                    container.innerHTML = svg;
                    return { ok: true, svg: svg };
                } catch(e) {
                    return { ok: false, err: e.message || String(e) };
                }
            }""", [svg_id, code])

            if not render_res.get("ok"):
                raise RuntimeError(f"Lỗi vẽ {name}: {render_res.get('err')}")

            svg_content = render_res["svg"]
            svg_path = os.path.join(diagrams_dir, svg_name)
            with open(svg_path, "w", encoding="utf-8") as f:
                f.write(svg_content)
            print(f"  ✓ Đã lưu SVG: {svg_path} ({os.path.getsize(svg_path)} bytes)")

            # Chờ DOM layout ổn định
            page.wait_for_timeout(1000)

            # Chụp ảnh PNG chất lượng cao
            png_path = os.path.join(diagrams_dir, png_name)
            svg_element = page.locator("#render-container svg")
            png_bytes = svg_element.screenshot()
            with open(png_path, "wb") as f:
                f.write(png_bytes)
            print(f"  ✓ Đã lưu PNG: {png_path} ({os.path.getsize(png_path)} bytes)")

        browser.close()
    print("\n🎉 HOÀN THÀNH VẼ VÀ XUẤT TOÀN BỘ SƠ ĐỒ THÀNH CÔNG!")

if __name__ == "__main__":
    target_arg = sys.argv[1].lower() if len(sys.argv) > 1 else None
    render_diagrams(target_arg)
