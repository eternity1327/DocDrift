import json
from pathlib import Path

from agent import chat_json, load_env
from store import load_chunks, search
from tracing import setup_tracing

NEIGHBORS = 2
OUTPUT = Path(__file__).parent / "conflicts.json"

SCAN_PROMPT = """You check two company documents for contradictions.
A contradiction is when both docs talk about the same rule but give different facts
(numbers, deadlines, limits, days, hours, steps). Different topics are NOT contradictions.
Use the status and effective date to decide which doc is current: an "active" doc beats a "superseded" one,
and a newer effective date beats an older one.
Reply with JSON only:
{"conflicts": [{"topic": "short name", "doc_a_says": "...", "doc_b_says": "...",
  "current": "path of the doc that should win", "outdated": "path of the doc to fix",
  "fix": "one sentence telling the owner what to change"}]}
Return {"conflicts": []} if there are none."""


def candidate_pairs(chunks):
    pairs = {}
    for chunk in chunks:
        source = chunk["metadata"]["source"]
        others = [h for h in search(chunk["text"], k=NEIGHBORS + 4) if h["source"] != source]
        for hit in others[:NEIGHBORS]:
            key = tuple(sorted([source, hit["source"]]))
            pairs.setdefault(key, {})[chunk["id"]] = chunk
            pairs[key][f"{hit['source']}#{hit['section']}"] = {"text": hit["text"], "metadata": hit}
    return pairs


def describe(source, sections):
    meta = next(s["metadata"] for s in sections if s["metadata"]["source"] == source)
    body = "\n".join(s["text"] for s in sections if s["metadata"]["source"] == source)
    return (f"[{source} | status: {meta['status']} | effective: {meta['effective_date']} | "
            f"version: {meta['version']} | owner: {meta['owner']}]\n{body}")


def check_pair(doc_a, doc_b, sections):
    content = f"Doc A:\n{describe(doc_a, sections)}\n\nDoc B:\n{describe(doc_b, sections)}"
    reply = chat_json(SCAN_PROMPT, content, "groq.scan_pair")
    owners = {s["metadata"]["source"]: s["metadata"]["owner"] for s in sections}
    found = []
    for conflict in reply.get("conflicts", []):
        if {conflict.get("current"), conflict.get("outdated")} != {doc_a, doc_b}:
            continue
        found.append({**conflict, "docs": [doc_a, doc_b],
                      "owner": owners[conflict["outdated"]], "status": "pending"})
    return found


def scan(prefix=""):
    load_env()
    tracer = setup_tracing()
    with tracer.start_as_current_span("docdrift.scan") as span:
        span.set_attribute("gen_ai.span.kind", "AGENT")
        pairs = {pair: sections for pair, sections in candidate_pairs(load_chunks()).items()
                 if any(doc.startswith(prefix) for doc in pair)}
        span.set_attribute("docdrift.pairs_checked", len(pairs))
        conflicts = []
        for (doc_a, doc_b), sections in sorted(pairs.items()):
            conflicts.extend(check_pair(doc_a, doc_b, list(sections.values())))
        span.set_attribute("docdrift.conflicts_found", len(conflicts))
        span.set_attribute("output.value", json.dumps(conflicts))
    kept = []
    if prefix and OUTPUT.exists():
        kept = [c for c in json.loads(OUTPUT.read_text(encoding="utf-8"))
                if not any(doc.startswith(prefix) for doc in c["docs"])]
    OUTPUT.write_text(json.dumps(kept + conflicts, indent=2), encoding="utf-8")
    return pairs, conflicts
