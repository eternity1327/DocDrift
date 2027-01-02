import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "out" / "clips"
CONFLICTS = ROOT / "conflicts.json"
URL = f"http://localhost:{os.environ.get('PORT', 8000)}"
SIZE = {"width": 1440, "height": 810}


def ask_flow(question, hold):
    def run(page, mark):
        page.wait_for_timeout(800)
        page.click("#question")
        page.type("#question", question, delay=55)
        page.wait_for_timeout(300)
        page.click("#ask-btn")
        page.wait_for_selector("#reply .card", timeout=120000)
        mark("answer")
        page.wait_for_timeout(hold)
    return run


def conflicts_flow(page, mark):
    page.wait_for_timeout(600)
    page.click("nav button[data-tab=conflicts]")
    mark("tab")
    page.wait_for_timeout(4500)
    page.mouse.move(460, 470, steps=25)
    page.wait_for_timeout(5500)
    page.click(".approve")
    mark("approve")
    page.wait_for_timeout(3500)


def smooth_scroll(page, pixels, seconds):
    steps = int(seconds * 30)
    for _ in range(steps):
        page.mouse.wheel(0, pixels / steps)
        page.wait_for_timeout(33)


def evals_flow(page, mark):
    page.wait_for_timeout(600)
    page.click("nav button[data-tab=evals]")
    mark("tab")
    page.wait_for_timeout(12500)
    smooth_scroll(page, 260, 2)
    page.wait_for_timeout(4000)
    smooth_scroll(page, 330, 2)
    page.wait_for_timeout(11000)


FLOWS = {
    "ask": ask_flow("How many vacation days do I get?", 9000),
    "notfound": ask_flow("How many days of paternity leave do I get?", 9000),
    "conflicts": conflicts_flow,
    "evals": evals_flow,
}


def record(browser, name, flow):
    tmp = OUT / f"tmp_{name}"
    context = browser.new_context(viewport=SIZE, record_video_dir=str(tmp), record_video_size=SIZE)
    start = time.monotonic()
    marks = {}
    page = context.new_page()
    page.goto(URL)
    page.wait_for_load_state("networkidle")
    flow(page, lambda key: marks.__setitem__(key, round(time.monotonic() - start, 2)))
    video = page.video.path()
    context.close()
    shutil.move(video, OUT / f"{name}.webm")
    shutil.rmtree(tmp, ignore_errors=True)
    return marks


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    backup = CONFLICTS.read_text(encoding="utf-8")
    server = subprocess.Popen([sys.executable, str(ROOT / "app.py")], cwd=ROOT)
    marks_file = OUT / "marks.json"
    marks = json.loads(marks_file.read_text(encoding="utf-8")) if marks_file.exists() else {}
    names = sys.argv[1:] or list(FLOWS)
    try:
        time.sleep(4)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for name in names:
                marks[name] = record(browser, name, FLOWS[name])
                print(f"Recorded {name}: {marks[name]}", flush=True)
            browser.close()
    finally:
        server.terminate()
        CONFLICTS.write_text(backup, encoding="utf-8")
    marks_file.write_text(json.dumps(marks, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
