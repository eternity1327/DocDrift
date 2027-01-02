import json
import os
from pathlib import Path

from openai import OpenAI

from env import load_env
from store import search
from tracing import setup_tracing

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
CONFLICTS_FILE = Path(__file__).parent / "conflicts.json"
NOT_FOUND = "I couldn't find this in the company docs. Please ask the document owner or HR."

SYSTEM_PROMPT = """You answer employee questions using ONLY the company doc sections given to you.
Rules:
- If no section answers the question, set found to false.
- If sections disagree, trust the one with status "active" and the newest effective_date.
- Never use outside knowledge. Never guess numbers.
- Include every condition or exception the doc attaches to the rule (required days, limits, approvals).
- If the rule depends on a threshold (an amount, a number of days), state the threshold in the answer.
- List every disagreement you see between sections in conflicts.
- If a known conflict is about the same topic as the question, list it in conflicts too. Leave out the others.
Reply with JSON only:
{"found": true, "answer": "...", "source": "path of the doc you used", "section": "section name",
 "conflicts": [{"docs": ["path a", "path b"], "detail": "what disagrees"}]}"""


def format_context(hits):
    return "\n\n".join(
        f"[{h['source']} | section: {h['section']} | status: {h['status']} | "
        f"effective: {h['effective_date']} | version: {h['version']} | owner: {h['owner']}]\n{h['text']}"
        for h in hits
    )


def chat_json(system_prompt, user_content, span_name):
    model = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]
    with setup_tracing().start_as_current_span(span_name) as span:
        span.set_attribute("gen_ai.span.kind", "LLM")
        span.set_attribute("gen_ai.request.model", model)
        span.set_attribute("input.value", json.dumps(messages))
        client = OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url=GROQ_BASE_URL, max_retries=5)
        response = client.chat.completions.create(
            model=model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=messages,
        )
        content = response.choices[0].message.content
        span.set_attribute("output.value", content)
        span.set_attribute("gen_ai.usage.input_tokens", response.usage.prompt_tokens)
        span.set_attribute("gen_ai.usage.output_tokens", response.usage.completion_tokens)
        return json.loads(content)


def load_conflicts(sources):
    if not CONFLICTS_FILE.exists():
        return []
    conflicts = json.loads(CONFLICTS_FILE.read_text(encoding="utf-8"))
    return [c for c in conflicts if set(c["docs"]) <= sources]


def normalize(text):
    return " ".join(text.replace("\u202f", " ").lower().split()).rstrip(".")


def quoted_conflicts(reply, hits):
    used = [h["text"] for h in hits if h["source"] == reply.get("source") and h["section"] == reply.get("section")]
    if not used:
        return []
    text = normalize(used[0])
    return [
        {"docs": c["docs"], "detail": f"{c['docs'][0]} says \"{c['doc_a_says']}\" but {c['docs'][1]} says \"{c['doc_b_says']}\""}
        for c in load_conflicts({h["source"] for h in hits})
        if normalize(c["doc_a_says"]) in text or normalize(c["doc_b_says"]) in text
    ]


def known_conflicts(sources):
    lines = [
        f"- {c['topic']}: {c['docs'][0]} says \"{c['doc_a_says']}\" but {c['docs'][1]} says \"{c['doc_b_says']}\""
        for c in load_conflicts(sources)
    ]
    return "\n".join(lines) or "None"


def call_llm(question, context, conflicts):
    content = f"Doc sections:\n{context}\n\nKnown conflicts:\n{conflicts}\n\nQuestion: {question}"
    return chat_json(SYSTEM_PROMPT, content, "groq.chat")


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
    listed = {frozenset(c.get("docs", [])) for c in reply["conflicts"]}
    reply["conflicts"] += [c for c in quoted_conflicts(reply, hits) if frozenset(c["docs"]) not in listed]
    return reply


def answer(question):
    load_env()
    tracer = setup_tracing()
    with tracer.start_as_current_span("docdrift.answer") as span:
        span.set_attribute("gen_ai.span.kind", "AGENT")
        span.set_attribute("input.value", question)
        with tracer.start_as_current_span("docdrift.search") as search_span:
            search_span.set_attribute("gen_ai.span.kind", "RETRIEVER")
            search_span.set_attribute("input.value", question)
            hits = search(question, k=5)
            search_span.set_attribute("retrieved.sources", [h["source"] for h in hits])
        context = format_context(hits)
        reply = verify(call_llm(question, context, known_conflicts({h["source"] for h in hits})), hits)
        reply["context"] = context
        span.set_attribute("output.value", reply["answer"])
        span.set_attribute("docdrift.found", bool(reply.get("found")))
        span.set_attribute("docdrift.conflicts", len(reply["conflicts"]))
        span.set_attribute("docdrift.flag", reply.get("flag", ""))
        return reply
