import json

from fi.alk.evals import Evaluator

from env import ROOT, load_env

RESULTS = ROOT / "eval" / "results.json"
OUTPUT = ROOT / "eval" / "fi_results.json"


def score(evaluator, result):
    response = evaluator.evaluate(
        eval_templates="context_adherence",
        inputs={"context": result["context"], "output": result["actual_answer"]},
        model_name="turing_flash",
    )
    if not response.eval_results or response.eval_results[0].output is None:
        raise RuntimeError(f"Future AGI returned no score for {result['id']}")
    item = response.eval_results[0]
    return {"id": result["id"], "question": result["question"],
            "context_adherence": item.output, "reason": item.reason}


def main():
    load_env()
    evaluator = Evaluator()
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    scores = []
    for result in results:
        if result["type"] != "answer":
            continue
        scored = score(evaluator, result)
        scores.append(scored)
        print(f"{scored['id']}: {scored['context_adherence']}", flush=True)
    OUTPUT.write_text(json.dumps(scores, indent=2), encoding="utf-8")
    print(f"Average: {sum(float(s['context_adherence']) for s in scores) / len(scores):.2f}")


if __name__ == "__main__":
    main()
