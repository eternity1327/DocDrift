import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from scan import scan
from store import DOCS_DIR, build_index
from tracing import flush

REMOTE = "gdrive:DocDrift Demo"
EXPORT = ["--drive-export-formats", "md"]
RAW = Path(__file__).parent / "drive_raw"
OUT = DOCS_DIR / "drive"
FIELDS = {"department": "department", "owner": "owner", "version": "version",
          "effective date": "effective_date", "status": "status"}
KEYS = "|".join(FIELDS)
FIELD_RE = re.compile(rf"({KEYS}):\s*(.*?)(?=\s+(?:{KEYS}):|$)", re.IGNORECASE)


def rclone(*args):
    return subprocess.run(["rclone", *args, *EXPORT], check=True, capture_output=True, text=True).stdout


def download():
    shutil.rmtree(RAW, ignore_errors=True)
    rclone("copy", REMOTE, str(RAW))
    return {Path(f["Name"]).stem: f["ModTime"][:10] for f in json.loads(rclone("lsjson", REMOTE))}


def clean(line):
    return re.sub(r"\\(.)", r"\1", line).replace("**", "").strip()


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def convert(path, modified):
    meta = {"title": path.stem, "department": "Drive", "owner": "unknown", "version": "1.0",
            "effective_date": modified, "status": "active"}
    intro, sections = [], []
    for line in map(clean, path.read_text(encoding="utf-8-sig").splitlines()):
        if line.startswith("#"):
            sections.append((line.lstrip("#").strip(), []))
        elif line:
            (sections[-1][1] if sections else intro).append(line)
    for key, value in FIELD_RE.findall(" ".join(intro)):
        meta[FIELDS[key.lower()]] = value.strip()
    header = "\n".join(f"{key}: {value}" for key, value in meta.items())
    body = "\n\n".join(f"## {heading}\n" + "\n".join(lines) for heading, lines in sections if lines)
    return f"---\n{header}\n---\n\n# {meta['title']}\n\n{body}\n"


def main():
    modified = download()
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    for path in sorted(RAW.glob("*.md")):
        target = OUT / f"{slug(path.stem)}.md"
        target.write_text(convert(path, modified.get(path.stem, "")), encoding="utf-8")
        print(f"Synced {path.name} -> docs/drive/{target.name}")
    print(f"Indexed {build_index()} sections")
    if "--no-scan" not in sys.argv:
        pairs, conflicts = scan(prefix="drive/")
        print(f"Checked {len(pairs)} doc pairs with Drive docs, found {len(conflicts)} conflicts")
        for c in conflicts:
            print(f"- {c['topic']}: {c['outdated']} is outdated (owner: {c['owner']})")
    flush()


if __name__ == "__main__":
    main()
