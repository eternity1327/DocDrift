import json
import sys
from pathlib import Path

from agent import answer, chat_json, load_env
from tracing import flush, setup_tracing

ROOT = Path(__file__).parent
QUESTIONS = ROOT / "eval" / "test_questions.json"
RESULTS = ROOT / "eval" / "results.json"
CHECKS = ["found", "source", "conflict", "answer"]

JUDGE_PROMPT = """You grade an answer against the expected answer.
Pass it only if it states the same key facts. Extra correct detail is fine. A different number is a fail.
Reply with JSON only: {"correct": true, "reason": "one short sentence"}"""


def judge(case, reply):
    content = (f"Question: {case['question']}\nExpected: {case['expected_answer']}\n"
               f"Answer: {reply['answer']}")
    return chat_json(JUDGE_PROMPT, content, "groq.judge")


def grade(case, reply):
    should_find = case["type"] == "answer"
    found = bool(reply.get("found"))
    checks = {
        "found": found == should_find,
        "source": (reply.get("source") if found else None) == case["expected_source"],
        "conflict": bool(reply["conflicts"]) == case["should_flag_conflict"],
    }
    if should_find and found:
        checks["answer"] = bool(judge(case, reply)["correct"])
    else:
        checks["answer"] = checks["found"]
    return checks


def run_case(case):
    with setup_tracing().start_as_current_span("docdrift.eval") as span:
        span.set_attribute("gen_ai.span.kind", "EVALUATOR")
        span.set_attribute("input.value", case["question"])
        reply = answer(case["question"])
        checks = grade(case, reply)
        span.set_attribute("output.value", reply["answer"])
        for name, passed in checks.items():
            span.set_attribute(f"docdrift.eval.{name}", passed)
    return {**case, "actual_answer": reply["answer"], "actual_source": reply.get("source"),
            "conflicts": reply["conflicts"], "context": reply["context"], "checks": checks}


def main():
    load_env()
    wanted = set(sys.argv[1:])
    cases = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if wanted:
        cases = [c for c in cases if c["id"] in wanted]
    results = []
    for case in cases:
        result = run_case(case)
        results.append(result)
        failed = [name for name, passed in result["checks"].items() if not passed]
        print(f"{'FAIL' if failed else 'PASS'} {case['id']}: {case['question']}", flush=True)
        if failed:
            print(f"  Failed: {', '.join(failed)}")
            print(f"  Got: {result['actual_answer']} ({result['actual_source']})")
    print()
    for name in CHECKS:
        print(f"{name}: {sum(r['checks'][name] for r in results)}/{len(results)}")
    print(f"All checks: {sum(all(r['checks'].values()) for r in results)}/{len(results)}")
    if not wanted:
        RESULTS.write_text(json.dumps(results, indent=2), encoding="utf-8")
    flush()


if __name__ == "__main__":
    main()
