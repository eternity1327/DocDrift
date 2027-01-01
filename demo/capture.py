import json
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "out" / "shots"
CONFLICTS = ROOT / "conflicts.json"
URL = "http://localhost:8000"
VIEWPORT = {"width": 1440, "height": 810}


def box(page, selector):
    element = page.query_selector(selector)
    if not element:
        return None
    b = element.bounding_box()
    scale = 1920 / VIEWPORT["width"]
    return [round(v * scale) for v in (b["x"], b["y"], b["width"], b["height"])]


def shot(page, name, boxes, highlights):
    page.wait_for_timeout(400)
    page.screenshot(path=OUT / f"{name}.png")
    boxes[name] = {key: box(page, sel) for key, sel in highlights.items()}


def ask(page, question):
    page.fill("#question", "")
    page.type("#question", question, delay=25)
    page.click("#ask-btn")
    page.wait_for_selector("#reply .card", timeout=120000)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    backup = CONFLICTS.read_text(encoding="utf-8")
    server = subprocess.Popen([sys.executable, str(ROOT / "app.py")], cwd=ROOT)
    boxes = {}
    try:
        time.sleep(4)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1920 / VIEWPORT["width"])
            page.goto(URL)
            page.wait_for_load_state("networkidle")
            shot(page, "01_home", boxes, {"input": ".ask", "chips": "#chips"})

            ask(page, "How many vacation days do I get?")
            shot(page, "02_answer", boxes, {"card": "#reply .card", "source": ".source", "warn": ".warn"})

            ask(page, "How many days of paternity leave do I get?")
            shot(page, "03_notfound", boxes, {"card": "#reply .card"})

            page.click("nav button[data-tab=conflicts]")
            page.wait_for_selector(".compare")
            shot(page, "04_conflicts", boxes, {"first": "#conflict-list .card", "compare": ".compare", "actions": ".actions"})

            page.click(".approve")
            page.wait_for_selector(".status.approved")
            shot(page, "05_approved", boxes, {"status": ".status.approved", "first": "#conflict-list .card"})

            page.click("nav button[data-tab=evals]")
            page.wait_for_selector(".tile")
            shot(page, "06_evals", boxes, {"tiles": "#tiles", "table": "table"})
            browser.close()
    finally:
        server.terminate()
        CONFLICTS.write_text(backup, encoding="utf-8")
    (OUT / "boxes.json").write_text(json.dumps(boxes, indent=2), encoding="utf-8")
    print("Saved", len(boxes), "screens to", OUT)


if __name__ == "__main__":
    main()
