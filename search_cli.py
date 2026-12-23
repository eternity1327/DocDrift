import sys

from store import build_index, search


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "index":
        print(f"Indexed {build_index()} sections")
        return
    question = " ".join(sys.argv[1:]) or input("Question: ")
    for hit in search(question):
        print(f"[{hit['distance']:.3f}] {hit['source']} > {hit['section']} ({hit['status']}, {hit['effective_date']})")
        print(f"    {hit['text'].splitlines()[-1]}")


if __name__ == "__main__":
    main()
