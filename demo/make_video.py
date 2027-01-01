import asyncio
import json
import math
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "out" / "shots"
CLIPS = HERE / "out" / "clips"
TRACE = HERE / "trace.png"
ROOT = HERE.parent
AUDIO = HERE / "out" / "audio"
VIDEO = HERE / "out" / "docdrift_demo.mp4"
W, H, FPS, RATE = 1920, 1080, 30, 24000
VOICE, VOICE_RATE, VOICE_PITCH = "en-US-AndrewNeural", "-4%", "-2Hz"
PAD = 0.7

BG = (14, 22, 40)
CARD = (27, 38, 64)
WHITE = (245, 247, 251)
MUTED = (160, 174, 200)
BLUE = (143, 176, 255)
AMBER = (242, 184, 75)
RED = (242, 109, 91)
GREEN = (60, 203, 143)

FONT_FILES = {
    False: ["C:/Windows/Fonts/segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    True: ["C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
}
_fonts = {}

SCENES = [
    ("hook", "An employee asks the company chatbot how many vacation days they get. It says fifteen. "
             "Confidently. But the real answer is eighteen."),
    ("problem", "This happens because company docs drift. A new leave policy comes out, but the old handbook "
                "still says fifteen. An AI that searches both has no idea which one to trust."),
    ("intro", "So I built DocDrift. It answers questions only from your company docs, shows exactly where "
              "each answer came from, and catches the docs that drifted."),
    ("ask", "Here it is running on seventeen policy docs for a made-up company. I ask how many vacation days "
            "I get. It answers eighteen, cites the exact doc and section, and warns me that the handbook and "
            "the old policy still say fifteen."),
    ("notfound", "When the answer isn't in any doc, like paternity leave, it says so instead of guessing. "
                 "And if the model ever cites a doc it didn't actually retrieve, DocDrift throws that answer out."),
    ("scan", "I planted six conflicts in the docs on purpose. When I ran the conflict scan, it caught all six."),
    ("conflicts", "The conflict scan checks every doc against its closest neighbors and lists each "
                  "contradiction. It shows which doc is current, which one is outdated, a suggested fix, and "
                  "the owner. The owner approves or rejects the fix with one click."),
    ("how", "Under the hood, Ollama embeddings find the right sections in ChromaDB. A Groq model writes the "
            "answer. Then DocDrift checks every citation before you see it. Every step is traced in Future AGI."),
    ("trace", "Here are the real traces in Future AGI. Every question, every answer, and every eval run shows up, "
              "so I can see exactly what the agent did."),
    ("evals", "To test it, I wrote sixteen questions with known answers, including three that aren't in any "
              "doc. It passes fifteen on every check, and Future AGI scores its answers one point zero for "
              "sticking to the docs. The evals also caught a real bug. It said you can work from home three "
              "days, but left out that Tuesday is a required office day. I fixed the prompt, and that question "
              "now passes. The one left: it doesn't treat office hours and core hours as the same rule."),
    ("close", "Next, I want to connect it to Google Drive and Notion, so it can watch a company's real docs. "
              "DocDrift. Answers from your docs, and catches the ones that drifted. The code is on GitHub."),
]


def font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        path = next(p for p in FONT_FILES[bold] if Path(p).exists())
        _fonts[key] = ImageFont.truetype(path, size)
    return _fonts[key]


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def appear(t, start, length=0.35):
    return ease((t - start) / length)


def blank():
    return Image.new("RGB", (W, H), BG)


def fade(color, alpha, base=BG):
    return tuple(round(b + (c - b) * alpha) for c, b in zip(color, base))


def center_text(draw, y, text, size, color, bold=True):
    draw.text((W / 2, y), text, font=font(size, bold), fill=color, anchor="mm")


def slam(img, t, start, text, size, color, y):
    a = appear(t, start, 0.25)
    if a <= 0:
        return
    scale = 1.35 - 0.35 * a
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((W / 2, y), text, font=font(round(size * scale), True),
                               fill=color + (round(255 * a),), anchor="mm")
    img.paste(layer, (0, 0), layer)


def bubble(draw, x, y, text, right, a, color):
    if a <= 0:
        return
    f = font(40)
    tw = draw.textlength(text, font=f)
    x0 = x - tw - 60 if right else x
    dy = round((1 - a) * 30)
    draw.rounded_rectangle([x0, y + dy, x0 + tw + 60, y + 90 + dy], 28, fill=fade(color, a))
    draw.text((x0 + 30, y + 45 + dy), text, font=f, fill=fade(WHITE, a, fade(color, a)), anchor="lm")


def render_hook(t, d):
    img = blank()
    draw = ImageDraw.Draw(img)
    center_text(draw, 120, "Company chatbot", 34, MUTED, False)
    bubble(draw, 1500, 220, "How many vacation days do I get?", True, appear(t, 0.3), (47, 91, 234))
    bubble(draw, 420, 360, "You get 15 days.", False, appear(t, 2.6), CARD)
    slam(img, t, 4.2, "WRONG.", 150, RED, 640)
    slam(img, t, 5.6, "The real answer: 18 days", 70, GREEN, 820)
    return img


def doc_card(img, x, y, title, status, days, a, struck):
    if a <= 0:
        return
    draw = ImageDraw.Draw(img)
    dy = round((1 - a) * 60)
    draw.rounded_rectangle([x, y + dy, x + 500, y + 380 + dy], 24, fill=fade(CARD, a))
    draw.text((x + 36, y + 50 + dy), title, font=font(36, True), fill=fade(WHITE, a))
    color = GREEN if status.startswith("active") else AMBER
    draw.text((x + 36, y + 110 + dy), status, font=font(30), fill=fade(color, a))
    draw.text((x + 36, y + 190 + dy), days, font=font(84, True), fill=fade(WHITE, a))
    draw.text((x + 36, y + 300 + dy), "vacation days / year", font=font(30), fill=fade(MUTED, a))
    if struck:
        draw.line([x + 30, y + 240 + dy, x + 330, y + 240 + dy], fill=RED, width=10)


def render_problem(t, d):
    img = blank()
    draw = ImageDraw.Draw(img)
    center_text(draw, 140, "Company docs drift", 64, WHITE)
    strike = t > 6.5
    doc_card(img, 150, 300, "Leave Policy v1", "superseded · 2024", "15", appear(t, 0.8), strike)
    doc_card(img, 710, 300, "Leave Policy v2", "active · 2026", "18", appear(t, 2.0), False)
    doc_card(img, 1270, 300, "Employee Handbook", "active · 2025", "15", appear(t, 4.0), strike)
    slam(img, t, 7.5, "Which one should the AI trust?", 60, AMBER, 860)
    return img


def logo(draw, y, size):
    f = font(size, True)
    left = draw.textlength("Doc", font=f)
    total = left + draw.textlength("Drift", font=f)
    x = (W - total) / 2
    draw.text((x, y), "Doc", font=f, fill=WHITE, anchor="lm")
    draw.text((x + left, y), "Drift", font=f, fill=BLUE, anchor="lm")


def render_intro(t, d):
    img = blank()
    draw = ImageDraw.Draw(img)
    logo(draw, 330, round(170 * (0.85 + 0.15 * appear(t, 0, 0.4))))
    center_text(draw, 470, "Answers from your docs. Catches the ones that drifted.", 44, MUTED, False)
    pills = ["Answers only from your docs", "Cites the exact doc & section", "Flags docs that drifted"]
    for i, text in enumerate(pills):
        a = appear(t, 2.5 + i * 1.6)
        if a <= 0:
            continue
        x = 90 + i * 590
        dy = round((1 - a) * 40)
        draw.rounded_rectangle([x, 640 + dy, x + 560, 740 + dy], 50, fill=fade(CARD, a))
        draw.text((x + 280, 690 + dy), text, font=font(30, True), fill=fade(WHITE, a), anchor="mm")
    return img


def focus_rect(box, pad=60):
    x, y, w, h = box
    x0, y0, x1, y1 = x - pad, y - pad, x + w + pad, y + h + pad
    cw = min(max(x1 - x0, (y1 - y0) * W / H, 700), W)
    ch = cw * H / W
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if y1 - y0 > ch:
        cy = y0 + ch / 2
    cx = min(max(cx, cw / 2), W - cw / 2)
    cy = min(max(cy, ch / 2), H - ch / 2)
    return (cx - cw / 2, cy - ch / 2, cw, ch)


FULL = (0, 0, W, H)


def lerp_rect(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def render_shot(shot, boxes, keys, t, d):
    return render_shot_image(Image.open(SHOTS / f"{shot}.png").convert("RGB"), boxes, keys, t)


def render_shot_image(src, boxes, keys, t):
    plan = [(0.0, FULL, None)] + [(start, focus_rect(boxes[k]), boxes[k]) for start, k in keys if boxes.get(k)]
    rect, hl = FULL, None
    for i, (start, target, box) in enumerate(plan):
        if t >= start:
            prev = plan[i - 1][1] if i else FULL
            rect, hl = lerp_rect(prev, target, ease((t - start) / 0.8)), box
    x, y, w, h = rect
    frame = src.crop((round(x), round(y), round(x + w), round(y + h))).resize((W, H), Image.BILINEAR)
    if hl:
        s = W / w
        bx, by, bw, bh = hl
        r = [(bx - x) * s - 12, (by - y) * s - 12, (bx + bw - x) * s + 12, (by + bh - y) * s + 12]
        pulse = 0.55 + 0.45 * math.sin(t * 5)
        ImageDraw.Draw(frame).rounded_rectangle(r, 22, outline=fade(AMBER, pulse, (255, 255, 255)), width=7)
    return frame


def box_arrow(draw, x0, x1, y, a):
    if a <= 0:
        return
    end = x0 + (x1 - x0) * a
    draw.line([x0, y, end, y], fill=MUTED, width=6)
    if a >= 1:
        draw.polygon([(x1, y), (x1 - 22, y - 14), (x1 - 22, y + 14)], fill=MUTED)


def render_how(t, d):
    img = blank()
    draw = ImageDraw.Draw(img)
    center_text(draw, 160, "How it works", 64, WHITE)
    steps = [("Ollama + ChromaDB", "finds the right sections", 0.5),
             ("Groq LLM", "writes the answer", 3.6),
             ("Citation check", "rejects made-up sources", 5.6),
             ("Future AGI", "traces every step", 8.4)]
    for i, (title, sub, start) in enumerate(steps):
        a = appear(t, start)
        x = 40 + i * 480
        if a > 0:
            dy = round((1 - a) * 40)
            color = BLUE if i < 3 else GREEN
            draw.rounded_rectangle([x, 420 + dy, x + 400, 640 + dy], 28, fill=fade(CARD, a), outline=fade(color, a), width=4)
            draw.text((x + 200, 500 + dy), title, font=font(34, True), fill=fade(WHITE, a), anchor="mm")
            draw.text((x + 200, 565 + dy), sub, font=font(26), fill=fade(MUTED, a), anchor="mm")
        if i:
            box_arrow(draw, x - 76, x - 10, 530, appear(t, start - 0.3, 0.3))
    return img


def render_close(t, d):
    img = blank()
    draw = ImageDraw.Draw(img)
    if t < 5.5:
        center_text(draw, 300, "What's next", 40, MUTED, False)
        slam(img, t, 0.3, "Google Drive", 90, WHITE, 470)
        slam(img, t, 1.8, "+ Notion", 90, BLUE, 600)
        return img
    logo(draw, 400, 170)
    center_text(draw, 540, "Answers from your docs. Catches the ones that drifted.", 44, MUTED, False)
    a = appear(t, 8.0)
    if a > 0:
        center_text(draw, 700, "github.com/eternity1327/DocDrift", 48, fade(BLUE, a))
        center_text(draw, 790, "Built for Future AGI Hacks · Track 5", 34, fade(MUTED, a), False)
    return img


def scan_lines():
    conflicts = json.loads((ROOT / "conflicts.json").read_text(encoding="utf-8"))
    planted = json.loads((ROOT / "eval" / "planted_conflicts.json").read_text(encoding="utf-8"))
    expected = {tuple(sorted(p["docs"])) for p in planted}
    caught = expected & {tuple(sorted(c["docs"])) for c in conflicts}
    lines = ["$ python scan_cli.py", ""]
    lines += [f"- {c['topic'][:1].upper() + c['topic'][1:]}: {c['outdated']} is outdated" for c in conflicts]
    lines += ["", f"Caught {len(caught)} of {len(expected)} planted conflicts"]
    return lines


def render_scan(t, d):
    img = blank()
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([160, 110, 1760, 900], 24, fill=(9, 13, 24), outline=CARD, width=3)
    for i, c in enumerate([RED, AMBER, GREEN]):
        draw.ellipse([200 + i * 44, 140, 226 + i * 44, 166], fill=c)
    lines = scan_lines()
    shown = int(min(t / max(d - 2.5, 1), 1) * len(lines)) + 1
    for i, line in enumerate(lines[:shown]):
        last = i == len(lines) - 1
        color = GREEN if last else BLUE if line.startswith("$") else WHITE
        draw.text((220, 210 + i * 46), line, font=font(40 if last else 30, last), fill=color)
    return img


TRACE_BOXES = {"rows": [20, 505, 1870, 415], "first": [20, 505, 1870, 100]}


def render_trace(t, d):
    return render_shot_image(Image.open(TRACE).convert("RGB"), TRACE_BOXES, [(1.5, "rows"), (5.5, "first")], t)


class Clip:
    def __init__(self, path, shift):
        self.shift = shift
        self.proc = subprocess.Popen(
            ["ffmpeg", "-loglevel", "error", "-i", str(path), "-vf", f"fps={FPS},crop=1020:574:210:0,scale={W}:{H}:flags=lanczos",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.index, self.frame = -1, None

    def at(self, t):
        target = max(round((t + self.shift) * FPS), 0)
        while self.index < target:
            data = self.proc.stdout.read(W * H * 3)
            if len(data) < W * H * 3:
                break
            self.frame, self.index = data, self.index + 1
        return Image.frombytes("RGB", (W, H), self.frame)


CLIP_ALIGN = {"ask": ("answer", 6.5), "notfound": ("answer", 2.5), "conflicts": ("tab", 0.5), "evals": ("tab", 0.5)}


def clip_renderer(name):
    marks_file = CLIPS / "marks.json"
    if name not in CLIP_ALIGN or not marks_file.exists():
        return None
    key, at = CLIP_ALIGN[name]
    clip = Clip(CLIPS / f"{name}.webm", json.loads(marks_file.read_text())[name][key] - at)
    return lambda t, d: clip.at(t)


def scene_renderer(name, boxes):
    clip = clip_renderer(name)
    if clip:
        return clip
    shots = {
        "ask": ("02_answer", [(2.5, "input"), (6.5, "card"), (9.0, "source"), (11.5, "warn")]),
        "notfound": ("03_notfound", [(0.6, "card")]),
        "conflicts": ("04_conflicts", [(1.5, "first"), (5.0, "compare"), (9.5, "actions")]),
        "evals": ("06_evals", [(1.5, "tiles"), (9.0, "table")]),
    }
    if name == "ask":
        boxes["02_answer"]["input"] = boxes["01_home"]["input"]
    if name in shots:
        shot, keys = shots[name]
        return lambda t, d: render_shot(shot, boxes[shot], keys, t, d)
    if name == "conflicts_approved":
        return lambda t, d: render_shot("05_approved", boxes["05_approved"], [(0.3, "first")], t, d)
    return {"hook": render_hook, "problem": render_problem, "intro": render_intro, "scan": render_scan,
            "how": render_how, "trace": render_trace, "close": render_close}[name]


def caption_chunks(text):
    chunks = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        words, line = sentence.split(), []
        for word in words:
            line.append(word)
            if len(" ".join(line)) > 52 and word.endswith(","):
                chunks.append(" ".join(line))
                line = []
        if line:
            chunks.append(" ".join(line))
    return chunks


def caption_at(chunks, t, d):
    total = sum(len(c) for c in chunks)
    pos = max(t - 0.25, 0) / max(d - PAD, 0.1) * total
    for chunk in chunks:
        pos -= len(chunk)
        if pos <= 0:
            return chunk
    return chunks[-1] if t < d - 0.2 else ""


def draw_caption(img, text):
    if not text:
        return
    draw = ImageDraw.Draw(img, "RGBA")
    f = font(40, True)
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=f) > 1500:
            lines.append(line)
            line = word
        else:
            line = trial
    lines.append(line)
    height = 60 * len(lines) + 30
    top = H - 60 - height
    width = max(draw.textlength(l, font=f) for l in lines) + 80
    draw.rounded_rectangle([(W - width) / 2, top, (W + width) / 2, top + height], 24, fill=(8, 12, 24, 215))
    for i, l in enumerate(lines):
        draw.text((W / 2, top + 45 + i * 60), l, font=f, fill=WHITE, anchor="mm")


async def tts(text, path):
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, pitch=VOICE_PITCH).save(str(path))


def read_wav(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)


def make_audio(use_tts):
    AUDIO.mkdir(parents=True, exist_ok=True)
    clips = []
    for name, text in SCENES:
        wav = AUDIO / f"{name}.wav"
        if use_tts:
            mp3 = AUDIO / f"{name}.mp3"
            asyncio.run(tts(text, mp3))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", str(RATE), str(wav)], check=True)
            clips.append(read_wav(wav))
        else:
            clips.append(np.zeros(int(len(text.split()) / 2.6 * RATE), dtype=np.float32))
    return clips


def whoosh(length=0.45):
    n = int(length * RATE)
    noise = np.random.default_rng(1).standard_normal(n)
    smooth = np.convolve(noise, np.ones(40) / 40, mode="same")
    env = np.sin(np.linspace(0, math.pi, n)) ** 2
    return (smooth * env * 2200).astype(np.float32)


def music(total):
    n = int((total + 1) * RATE)
    t = np.arange(n) / RATE
    chords = [(261.6, 329.6, 392.0, 493.9), (220.0, 261.6, 329.6, 392.0),
              (174.6, 220.0, 261.6, 329.6), (196.0, 246.9, 293.7, 392.0)]
    out = np.zeros(n, dtype=np.float32)
    bar = 4.0
    for k in range(int(total / bar) + 2):
        a, b = int(k * bar * RATE), min(int((k + 1.5) * bar * RATE), n)
        if a >= n:
            break
        seg = t[a:b] - k * bar
        env = np.sin(np.pi * np.clip(seg / (1.5 * bar), 0, 1)) ** 2
        for f in chords[k % 4]:
            out[a:b] += (np.sin(2 * np.pi * f * seg) + 0.3 * np.sin(4 * np.pi * f * seg)) * env
    fade_n = int(2 * RATE)
    out[:fade_n] *= np.linspace(0, 1, fade_n)
    out[-fade_n:] *= np.linspace(1, 0, fade_n)
    return out / np.abs(out).max() * 1100


def build_timeline(clips):
    timeline, start = [], 0.0
    for (name, text), clip in zip(SCENES, clips):
        d = len(clip) / RATE + PAD
        timeline.append((name, text, start, d, clip))
        start += d
    return timeline, start


def write_mix(timeline, total):
    mix = music(total)
    sfx = whoosh()
    for _, _, start, _, clip in timeline:
        i = int(start * RATE)
        mix[i:i + len(sfx)] += sfx[:len(mix) - i]
        j = i + int(0.25 * RATE)
        mix[j:j + len(clip)] += clip[:len(mix) - j]
    mix = np.clip(mix, -32000, 32000).astype(np.int16)
    path = AUDIO / "mix.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(mix.tobytes())
    return path


def frame_for(name, renderer, t, d, boxes):
    if name == "conflicts" and t > d * 0.72 and not (CLIPS / "marks.json").exists():
        return scene_renderer("conflicts_approved", boxes)(t - d * 0.72, d)
    return renderer(t, d)


def main():
    use_tts = "--no-tts" not in sys.argv
    preview = "--preview" in sys.argv
    boxes = json.loads((SHOTS / "boxes.json").read_text(encoding="utf-8"))
    timeline, total = build_timeline(make_audio(use_tts))
    mix = write_mix(timeline, total)
    print(f"Video length: {total:.1f}s")
    if preview:
        out = HERE / "out" / "preview"
        out.mkdir(parents=True, exist_ok=True)
        for name, text, start, d, _ in timeline:
            renderer = scene_renderer(name, boxes)
            for k in (0.15, 0.5, 0.9):
                t = d * k
                img = frame_for(name, renderer, t, d, boxes)
                draw_caption(img, caption_at(caption_chunks(text), t, d))
                img.save(out / f"{name}_{int(k * 100)}.jpg", quality=85)
        print("Saved preview frames to", out)
        return
    ffmpeg = subprocess.Popen([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-i", str(mix), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", str(VIDEO),
    ], stdin=subprocess.PIPE)
    for name, text, start, d, _ in timeline:
        renderer = scene_renderer(name, boxes)
        chunks = caption_chunks(text)
        for f in range(round(d * FPS)):
            t = f / FPS
            img = frame_for(name, renderer, t, d, boxes)
            draw_caption(img, caption_at(chunks, t, d))
            ffmpeg.stdin.write(img.tobytes())
        print(f"Rendered {name}", flush=True)
    ffmpeg.stdin.close()
    ffmpeg.wait()
    print("Saved", VIDEO)


if __name__ == "__main__":
    main()
