import sys

from agent import answer
from tracing import flush


def main():
    question = " ".join(sys.argv[1:]) or input("Question: ")
    reply = answer(question)
    print(f"\nAnswer: {reply['answer']}")
    if reply.get("found"):
        print(f"Source: {reply['source']} > {reply['section']}")
    for conflict in reply["conflicts"]:
        print(f"Conflict: {' vs '.join(conflict['docs'])} - {conflict['detail']}")
    if reply.get("flag"):
        print(f"Flag: {reply['flag']}")
    flush()


if __name__ == "__main__":
    main()
