# DocDrift

An AI agent that answers employee questions from company docs, cites the exact doc and section, and catches docs that are outdated or contradict each other.

Built for Future AGI Hacks, Track 5: Research and knowledge work.

## The problem

Company policies and wikis go stale. Two versions of a leave policy say different things, an old FAQ still has last year's password rules, and an AI assistant searching them gives a confident but wrong answer.

## What DocDrift does

- Answers questions only from company docs, with the doc and section it used
- Prefers the newest active version when docs disagree
- Says "not found" instead of guessing
- Rejects any answer that cites a doc it did not retrieve
- Flags conflicting or outdated docs for their owner to fix

## Demo data

`docs/` holds 17 policy docs for a fictional company, Lumen Logistics Inc., with 6 conflicts planted on purpose. `eval/` holds the answer key and 16 test questions.

## Setup

Requires Python 3.11+, [Ollama](https://ollama.com) and a free [Groq](https://console.groq.com) API key.

```
git clone https://github.com/eternity1327/DocDrift.git
cd DocDrift
pip install -r requirements.txt
ollama pull nomic-embed-text
```

Copy `.env.example` to `.env` and add your Groq key.

## Run

```
python search_cli.py index
python ask_cli.py "how many vacation days do I get"
```

## Status

- [x] Document search (ChromaDB + Ollama embeddings)
- [x] Answer agent with citations and "not found" (Groq)
- [ ] Conflict scan across all docs
- [ ] Owner review: approve or reject fixes
- [ ] Future AGI tracing and evals
- [ ] Web UI
