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
python scan_cli.py
python app.py
```

`app.py` starts the web app at http://localhost:8000 with three tabs: Ask, Conflicts (approve or reject each fix) and Evals.

`scan_cli.py` checks every doc against its closest neighbors, lists each conflict with the doc to fix and its owner, saves them to `conflicts.json`, and scores the result against the 6 planted conflicts.

## Evals

```
python run_evals.py
python run_evals.py Q7
```

`run_evals.py` asks the test questions and checks four things: found or not found, the source doc, the conflict flag, and the answer. A full run uses about 29 Groq requests, and the free tier allowed 100 a day when we tested.

`run_fi_evals.py` scores the saved answers with Future AGI's `context_adherence`. It needs its own environment:

```
python -m venv .venv-evals
.venv-evals\Scripts\python -m pip install agent-learning-kit==0.3.8
.venv-evals\Scripts\python run_fi_evals.py
```

## Google Drive

DocDrift can read a Google Drive folder. It uses [rclone](https://rclone.org) with read-only access.

1. In Google Cloud, create a project, enable the Google Drive API, and create an OAuth client of type Desktop app. Add yourself as a test user.
2. Connect rclone:
   ```
   rclone config create gdrive drive client_id=YOUR_ID client_secret=YOUR_SECRET scope=drive.readonly
   ```
3. Put your Google Docs in a Drive folder named `DocDrift Demo`. Start each doc with its details, then use headings for sections:
   ```
   Department: Operations
   Owner: Carlo Reyes
   Version: 2.0
   Effective date: 2026-11-01
   Status: active

   ## Driving Hours
   Drivers may drive at most 8 hours per shift.
   ```
4. Sync, or press **Sync from Google Drive** on the Conflicts tab:
   ```
   python sync_drive.py
   ```

The sync exports each doc as Markdown into `docs/drive/`, rebuilds the index, and scans only the doc pairs that include a Drive doc. If a doc has no details, DocDrift uses its last edit date.

Set `PORT` if port 8000 is taken: `$env:PORT="8001"; python app.py`.

## Status

- [x] Document search (ChromaDB + Ollama embeddings)
- [x] Answer agent with citations and "not found" (Groq)
- [x] Conflict scan across all docs, scored against planted conflicts
- [x] Owner review: approve or reject fixes
- [x] Future AGI tracing
- [x] Evals: 16 test questions, plus Future AGI context adherence
- [x] Web UI
- [x] Google Drive sync (rclone, read-only)

## Demo video

`demo/record.py` records screen clips from the running app, and `demo/make_video.py` turns them into a narrated demo video (Edge TTS + FFmpeg).
