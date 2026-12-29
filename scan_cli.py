import json
from pathlib import Path

from scan import scan
from tracing import flush

PLANTED = Path(__file__).parent / "eval" / "planted_conflicts.json"


def score(conflicts):
    planted = json.loads(PLANTED.read_text(encoding="utf-8"))
    expected = {tuple(sorted(p["docs"])) for p in planted}
    found = {tuple(sorted(c["docs"])) for c in conflicts}
    caught = expected & found
    print(f"\nCaught {len(caught)} of {len(expected)} planted conflicts")
    for pair in sorted(expected - found):
        print(f"  Missed: {pair[0]} vs {pair[1]}")
    for pair in sorted(found - expected):
        print(f"  Extra:  {pair[0]} vs {pair[1]}")


def main():
    pairs, conflicts = scan()
    print(f"Checked {len(pairs)} doc pairs, found {len(conflicts)} conflicts\n")
    for c in conflicts:
        print(f"- {c['topic']}: {c['outdated']} is outdated (owner: {c['owner']})")
        print(f"  Fix: {c['fix']}")
    score(conflicts)
    print("\nSaved to conflicts.json")
    flush()


if __name__ == "__main__":
    main()
