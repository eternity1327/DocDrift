import json
import os
import urllib.request
from pathlib import Path

from store import search

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
NOT_FOUND = "I couldn't find this in the company docs. Please ask the document owner or HR."

SYSTEM_PROMPT = """You answer employee questions using ONLY the company doc sections given to you.
Rules:
- If no section answers the question, set found to false.
- If sections disagree, trust the one with status "active" and the newest effective_date.
- Never use outside knowledge. Never guess numbers.
- List every disagreement you see between sections in conflicts.
Reply with JSON only:
{"found": true, "answer": "...", "source": "path of the doc you used", "section": "section name",
 "conflicts": [{"docs": ["path a", "path b"], "detail": "what disagrees"}]}"""


def load_env():
    env_file = Path(__file__).parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def format_context(hits):
    return "\n\n".join(
        f"[{h['source']} | section: {h['section']} | status: {h['status']} | "
        f"effective: {h['effective_date']} | version: {h['version']} | owner: {h['owner']}]\n{h['text']}"
        for h in hits
    )


def call_llm(question, context):
    body = json.dumps({
        "model": os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"),
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Doc sections:\n{context}\n\nQuestion: {question}"},
        ],
    }).encode()
    request = urllib.request.Request(GROQ_URL, data=body, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {os.environ['GROQ_API_KEY']}",
        "User-Agent": "docdrift",
    })
    with urllib.request.urlopen(request) as response:
        return json.loads(json.load(response)["choices"][0]["message"]["content"])


def verify(reply, hits):
    sources = {h["source"] for h in hits}
    if reply.get("found") and reply.get("source") not in sources:
        return {"found": False, "answer": NOT_FOUND, "source": None, "section": None,
                "conflicts": [], "flag": "cited a doc that was not retrieved"}
    reply["conflicts"] = [
        c for c in reply.get("conflicts", []) if set(c.get("docs", [])) <= sources
    ]
    if not reply.get("found"):
        reply["answer"] = NOT_FOUND
    return reply


def answer(question):
    load_env()
    hits = search(question, k=5)
    reply = call_llm(question, format_context(hits))
    return verify(reply, hits)
