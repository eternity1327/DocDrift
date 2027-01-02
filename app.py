import json
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from agent import answer
from tracing import flush

ROOT = Path(__file__).parent
PAGE = ROOT / "web" / "index.html"
CONFLICTS = ROOT / "conflicts.json"
RESULTS = ROOT / "eval" / "results.json"
FI_RESULTS = ROOT / "eval" / "fi_results.json"
STATUSES = {"approved", "rejected", "pending"}
PORT = int(os.environ.get("PORT", 8000))


def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def eval_summary():
    results = read_json(RESULTS, [])
    checks = ["found", "source", "conflict", "answer"]
    fi = read_json(FI_RESULTS, [])
    return {
        "total": len(results),
        "passed": sum(all(r["checks"].values()) for r in results),
        "checks": {name: sum(r["checks"][name] for r in results) for name in checks},
        "adherence": round(sum(float(s["context_adherence"]) for s in fi) / len(fi), 2) if fi else None,
        "cases": [{"id": r["id"], "question": r["question"], "answer": r["actual_answer"],
                   "passed": all(r["checks"].values())} for r in results],
    }


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")

    def do_GET(self):
        if self.path == "/":
            body = PAGE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/conflicts":
            self.send_json(read_json(CONFLICTS, []))
        elif self.path == "/api/evals":
            self.send_json(eval_summary())
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path == "/api/ask":
            question = self.read_body().get("question", "").strip()
            if not question:
                return self.send_json({"error": "Type a question first."}, 400)
            reply = answer(question)
            flush()
            reply.pop("context", None)
            return self.send_json(reply)
        if self.path == "/api/sync":
            run = subprocess.run([sys.executable, str(ROOT / "sync_drive.py")], cwd=ROOT, capture_output=True, text=True)
            if run.returncode:
                return self.send_json({"error": "Sync failed. Run python sync_drive.py to see why."}, 500)
            conflicts = [c for c in read_json(CONFLICTS, []) if any(d.startswith("drive/") for d in c["docs"])]
            return self.send_json({"docs": run.stdout.count("Synced "), "conflicts": len(conflicts)})
        if self.path.startswith("/api/conflicts/"):
            index = int(self.path.rsplit("/", 1)[1])
            status = self.read_body().get("status")
            conflicts = read_json(CONFLICTS, [])
            if status not in STATUSES or not 0 <= index < len(conflicts):
                return self.send_json({"error": "bad request"}, 400)
            conflicts[index]["status"] = status
            CONFLICTS.write_text(json.dumps(conflicts, indent=2), encoding="utf-8")
            return self.send_json(conflicts[index])
        self.send_json({"error": "not found"}, 404)

    def log_message(self, *args):
        pass


def main():
    print(f"DocDrift is running at http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
