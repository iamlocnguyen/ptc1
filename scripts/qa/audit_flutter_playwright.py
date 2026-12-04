import os
import time
import json
from playwright.sync_api import sync_playwright
from PIL import Image

OUTPUT_DIR = "playwright_audit/full_inspection"

all_console_logs = []
overflow_exceptions = []
page_errors = []

def stitch_images(image_paths, output_path):
    """Combines a list of image paths vertically into one continuous image."""
    if not image_paths:
        return
    imgs = [Image.open(p) for p in image_paths]
    w = imgs[0].width
    total_h = sum(img.height for img in imgs)
    
    stitched = Image.new("RGB", (w, total_h))
    y = 0
    for img in imgs:
        stitched.paste(img, (0, y))
        y += img.height
    stitched.save(output_path, quality=95)
    print(f"  [STITCHED] {output_path} ({w}x{total_h}px)")

def scroll_and_capture(page, screen_name, steps=3, wheel_delta=480):
    """Scrolls down smoothly and captures each section, then stitches them."""
    print(f"\n>>> Capturing full page for: {screen_name}")
    paths = []
    
    # Ensure mouse is in the center of the scrollable viewport
    page.mouse.move(195, 450)
    time.sleep(0.5)

    # 1. Top
    top_path = f"{OUTPUT_DIR}/{screen_name}_01_top.png"
    page.screenshot(path=top_path)
    paths.append(top_path)
    
    # 2. Sequential scrolls
    for i in range(2, steps + 2):
        page.mouse.move(195, 450)
        page.mouse.wheel(0, wheel_delta)
        time.sleep(1.8)
        
        path = f"{OUTPUT_DIR}/{screen_name}_{i:02d}_scroll.png"
        page.screenshot(path=path)
        paths.append(path)

    full_path = f"{OUTPUT_DIR}/{screen_name}_FULL_PAGE.png"
    stitch_images(paths, full_path)
    return full_path

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chrome")
        context = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
        )
        page = context.new_page()

        def handle_console(msg):
            txt = msg.text
            all_console_logs.append(f"[{msg.type}] {txt}")
            if "overflowed by" in txt.lower():
                overflow_exceptions.append(txt)
                print(f"\n[!!! OVERFLOW CAUGHT !!!]\n{txt[:250]}\n")
            elif "exception caught by rendering library" in txt.lower():
                overflow_exceptions.append(txt)
                print(f"\n[!!! RENDER EXCEPTION !!!]\n{txt[:250]}\n")

        page.on("console", handle_console)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        # ---------------------------------------------------------
        # 1. HOME SCREEN (Guest)
        # ---------------------------------------------------------
        page.goto("http://127.0.0.1:3000/#/", wait_until="networkidle")
        time.sleep(5)
        scroll_and_capture(page, "01_home_guest", steps=3, wheel_delta=450)

        # ---------------------------------------------------------
        # 2. EXPLORE SCREEN (Guest)
        # ---------------------------------------------------------
        # Tab 1: Explore at (117, 815)
        page.mouse.click(117, 815)
        time.sleep(3.5)
        scroll_and_capture(page, "02_explore_guest", steps=3, wheel_delta=500)

        # ---------------------------------------------------------
        # 3. MAP SCREEN (Guest)
        # ---------------------------------------------------------
        # Tab 2: Map at (195, 815)
        page.mouse.click(195, 815)
        time.sleep(4)
        map_path = f"{OUTPUT_DIR}/03_map_screen.png"
        page.screenshot(path=map_path)
        # Click on a map location to open detail card / popup
        page.mouse.click(200, 380)
        time.sleep(2)
        page.screenshot(path=f"{OUTPUT_DIR}/03_map_with_popup.png")

        # ---------------------------------------------------------
        # 4. FAVOURITES SCREEN (Guest)
        # ---------------------------------------------------------
        # Tab 3: Favourites at (273, 815)
        page.mouse.click(273, 815)
        time.sleep(2.5)
        scroll_and_capture(page, "04_favourites_guest", steps=1, wheel_delta=300)

        # ---------------------------------------------------------
        # 5. ACCOUNT SCREEN (Guest)
        # ---------------------------------------------------------
        # Tab 4: Account at (351, 815)
        page.mouse.click(351, 815)
        time.sleep(3)
        scroll_and_capture(page, "05_account_guest", steps=2, wheel_delta=450)

        # ---------------------------------------------------------
        # 6. AUTH MODAL (Login / Register)
        # ---------------------------------------------------------
        # First scroll back up on account screen
        page.mouse.move(195, 450)
        page.mouse.wheel(0, -900)
        time.sleep(1)
        # Click the login button
        page.mouse.click(195, 430)
        time.sleep(2)
        page.screenshot(path=f"{OUTPUT_DIR}/06_auth_modal_login.png")

        # Scroll inside modal
        page.mouse.move(195, 450)
        page.mouse.wheel(0, 300)
        time.sleep(1)
        page.screenshot(path=f"{OUTPUT_DIR}/06_auth_modal_scrolled.png")

        # ---------------------------------------------------------
        # 7. PERFORM QUICK LOGIN (Thực khách)
        # ---------------------------------------------------------
        # Click "Thực khách" 1-touch button inside modal (around x=110, y=285)
        page.mouse.click(110, 285)
        time.sleep(3)
        # Account screen is now logged in!
        scroll_and_capture(page, "07_account_logged_in", steps=3, wheel_delta=450)

        # ---------------------------------------------------------
        # 8. HOME SCREEN (Logged in)
        # ---------------------------------------------------------
        page.mouse.click(39, 815) # Tab 0: Home
        time.sleep(3.5)
        scroll_and_capture(page, "08_home_logged_in", steps=3, wheel_delta=450)

        # ---------------------------------------------------------
        # 9. EXPLORE SCREEN (Logged in)
        # ---------------------------------------------------------
        page.mouse.click(117, 815) # Tab 1: Explore
        time.sleep(3.5)
        scroll_and_capture(page, "09_explore_logged_in", steps=3, wheel_delta=500)

        # ---------------------------------------------------------
        # 10. RESTAURANT DETAIL SCREEN (Full Scroll)
        # ---------------------------------------------------------
        # Click the first restaurant card on Explore (around x=195, y=360)
        page.mouse.click(195, 360)
        time.sleep(4)
        scroll_and_capture(page, "10_restaurant_detail", steps=4, wheel_delta=500)

        # ---------------------------------------------------------
        # 11. FAVOURITES SCREEN (Logged in)
        # ---------------------------------------------------------
        page.goto("http://127.0.0.1:3000/#/favourites", wait_until="networkidle")
        time.sleep(3)
        scroll_and_capture(page, "11_favourites_logged_in", steps=2, wheel_delta=400)

        # ---------------------------------------------------------
        # 12. NUTRITION SURVEY SCREEN (Full Scroll)
        # ---------------------------------------------------------
        page.goto("http://127.0.0.1:3000/#/survey", wait_until="networkidle")
        time.sleep(4)
        scroll_and_capture(page, "12_survey_screen", steps=3, wheel_delta=450)

        # ---------------------------------------------------------
        # 13. WELCOME SCREEN (Full View)
        # ---------------------------------------------------------
        page.goto("http://127.0.0.1:3000/#/welcome", wait_until="networkidle")
        time.sleep(3)
        page.screenshot(path=f"{OUTPUT_DIR}/13_welcome_FULL_PAGE.png")

        # ---------------------------------------------------------
        # 14. DICE SHAKE DIALOG (Modal)
        # ---------------------------------------------------------
        page.goto("http://127.0.0.1:3000/#/home", wait_until="networkidle")
        time.sleep(4)
        # Click banner "Thử ngay" at (280, 370)
        page.mouse.click(280, 370)
        time.sleep(2.5)
        page.screenshot(path=f"{OUTPUT_DIR}/14_dice_dialog.png")

        browser.close()

    # Save detailed logs
    with open(f"{OUTPUT_DIR}/overflow_exceptions.json", "w", encoding="utf-8") as f:
        json.dump(overflow_exceptions, f, ensure_ascii=False, indent=2)

    with open(f"{OUTPUT_DIR}/all_console_logs.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(all_console_logs))

    print("\n[SUCCESS] Comprehensive audit completed!")

if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    run()
