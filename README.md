<div align="center">

# 📞 VISITDESK

**Bilingual Repair-Visit Confirmation & Technician Schedule Reconciliation**

Python 3.11 · LangGraph · LangChain · Local Ollama (Qwen2.5 3B + Nomic Embed) · PostgreSQL · MongoDB · LangSmith · Synthetic Call Desk

![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langgraph&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-146C60?logo=langchain&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-126B43?logo=mongodb&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-252A34?logo=ollama&logoColor=white)
![Pytest 185 tests](https://img.shields.io/badge/Pytest-185%20tests-006F63?logo=pytest&logoColor=white)

[Quickstart](#-quickstart-offline-mode) · [Architecture](#-system-architecture) · [Agent Pipeline](#-agent-pipeline--decision-logic) · [Call Desk](#interactive-call-desk) · [Full Run](#-reproduce-the-full-run-ollama--postgresql--mongodb) · [Traces](#-langsmith-traces--offline-viewer) · [Evidence](#-assessment-evidence-matrix)

</div>

> [!TIP]
> **[3-minute demo video](demo.mp4)** · [Download MP4](https://raw.githubusercontent.com/Arpit-Shukla-20233080/VisitDesk-AI/main/demo.mp4) · [English subtitles](docs/demo.srt) · [Transcript](docs/narration.txt)<br>
> The browser recording uses local Ollama inference with condensed wait time, 18 chapters and on-screen subtitles.<br>
> **Public LangSmith traces** · [Successful Hindi confirmation](https://aws.smith.langchain.com/public/a86ffcd1-9b63-42e1-a744-b088be0f2a5c/r) (17 spans) · [Failed webhook validation](https://aws.smith.langchain.com/public/c9abcbd8-3e61-4ca5-827f-4114bd1d8fe4/r) (2 spans) · No sign-in required.<br>
> **[Offline trace viewer](evidence/traces.html)** · If the public pages return HTTP 403, open this file from a local copy of the repository.

## 📑 Table of Contents

- [Overview](#-overview)
- [Feature Highlights](#-feature-highlights)
- [Quickstart (Offline Mode)](#-quickstart-offline-mode)
- [System Architecture](#-system-architecture)
- [Agent Pipeline & Decision Logic](#-agent-pipeline--decision-logic)
- [Interactive Call Desk & Walkthroughs](#-interactive-call-desk--walkthroughs)
- [Reproduce the Full Run (Ollama + PostgreSQL + MongoDB)](#-reproduce-the-full-run-ollama--postgresql--mongodb)
- [CLI Practice (`--try-visit`)](#-cli-practice---try-visit)
- [LangSmith Traces & Offline Viewer](#-langsmith-traces--offline-viewer)
- [Configuration & Project Structure](#-configuration--project-structure)
- [Troubleshooting](#-troubleshooting)
- [Scope & Limitations](#-scope--limitations)
- [Assessment Evidence Matrix](#-assessment-evidence-matrix)

## 🌍 Overview

### The problem

A customer can confirm in Hindi, ask about a fee in English, then cancel before the call ends. Dispatchers need the latest decision to avoid double-booking a technician or leaving a released slot empty. An unverified price or a dropped handoff can leave the customer expecting service nobody has authorized.

### What VisitDesk does

- Simulates 10 next-day calls with keypad choices, typed replies and unanswered calls.
- Extracts the appliance problem, landmark and time window from English or Hindi replies.
- Retrieves bilingual FAQ answers and checks the source and wording with Pydantic.
- Pauses individual LangGraph threads with `interrupt()` when a dispatcher must intervene.
- Commits reservations and audit records together in PostgreSQL, then delivers the records to MongoDB through an outbox.
- Assigns released windows to eligible standby customers and exports dispatchable visits as CSV.

### Design principles

| Principle | How it shows up |
|---|---|
| Deterministic offline baseline | A LangChain rules pipeline runs the same call graph without model downloads. |
| Guarded extraction | Model-supplied facts must appear in the reply. Code controls consent, time and capacity. |
| Transactional capacity safety | A held reservation occupies its technician’s window even when dispatch is blocked. |
| Auditable delivery | Failed MongoDB writes leave pending outbox records for replay. |
| Resumable human review | A dispatcher can acknowledge a ticket while the original decision stays in force. |
| Synthetic data only | The fixtures require no real customer details, phone numbers or telephony account. |

### Recorded outcome — At a glance

| Metric | Value |
|---|---|
| Simulation scope | 10 customer calls · 3 technicians · 4 standby customers · 4 time windows (09–11, 11–13, 14–16, 16–18) |
| [Verified batch result](evidence/run.json) | **3 dispatchable visits** (Neha in Hindi, Maya and Noor via released slots) · 7 protected reservations · 8 human reviews · 0 double-bookings |
| [Test suite](evidence/tests.txt) | 183 offline tests · 185 full tests with PostgreSQL and MongoDB |
| [LangSmith traces](evidence/links.md) | 17 spans (Hindi confirmation) · 2 spans (failed webhook validation) |

**Why eight reviews for seven holds?** Riya withdrew after confirming. Her 11–13 slot went to Noor, but a dispatcher still needs to arrange a new date for Riya.

## ✨ Feature Highlights

| Area | Capability |
|---|---|
| Calling & IVR flow | Confirm, cancel or reschedule. Capture silence, retry an invalid key once and respect opt-outs. |
| Bilingual extraction & RAG | Combine details across turns, answer supported questions and defer unknown prices. |
| LangGraph handoffs | Interrupt one visit, retain its reason and priority, and continue the batch. |
| Schedule reconciliation | Protect holds, recheck alternatives and refill released windows in standby order. |
| Dual-database persistence | Store capacity in PostgreSQL and project call history into MongoDB. |
| Interactive call desk | Resume a saved session, inspect decisions, acknowledge tickets and export routes. |
| Observability & tracing | Inspect [recorded outcomes](evidence/walkthrough.html) and [trace trees](evidence/traces.html) locally. |

## 🚀 Quickstart (Offline Mode)

Use **Python 3.11** from the directory containing this README. Only the initial dependency install needs internet access. The default simulation runs entirely offline without Ollama, database services or API keys.

**Windows · PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m dispatch
python -m pytest -q
```

**macOS / Linux · Bash**

```bash
python3.11 -m venv .venv && source .venv/bin/activate && python -m pip install -r requirements.txt && python -m dispatch && python -m pytest -q
```

On Windows, if database imports fail during test collection, see [Troubleshooting](#-troubleshooting).

The CLI prints 10 call decisions and 4 standby outcomes, then writes `runtime/run.json`. Expect **183 passed, 2 skipped**. The two integration tests require both databases. See [pinned dependencies](requirements.txt) and the [Windows environment lock](requirements-lock.txt).

## 🧱 System Architecture

```mermaid
flowchart LR
    Web["Browser call desk<br/>dispatch.web<br/>runtime/desk.sqlite3"]
    CLI["Batch CLI<br/>python -m dispatch"]
    subgraph Graph["LangGraph orchestrator"]
        direction TB
        Call["Calling"] --> Detail["Detail & RAG"]
        Detail --> Decide["Decision"]
        Call --> Decide
        Decide -->|Review| Hold["Handoff · interrupt()"]
    end
    Web --> Graph
    CLI --> Graph
    Graph -.-> Models["Local Ollama<br/>qwen2.5:3b<br/>nomic-embed-text"]
    Graph -.-> Trace["LangSmith RunTree<br/>Optional capture"]
    Graph --> Refill["Reconciliation"]
    Refill --> JSON["CLI output<br/>runtime/run.json"]
    Refill --> PG[("PostgreSQL<br/>Capacity locks<br/>Reservations · outbox")]
    PG --> Mongo[("MongoDB<br/>visitdesk.calls<br/>Transcripts · audit")]
```

Each graph handles one visit. The [batch runner](dispatch/batch.py) collects decisions and paused tickets, then reconciles releases **outside the graph**. The [browser desk](dispatch/web.py) saves each turn and lets the dispatcher trigger reconciliation after all 10 calls.

### Why two databases?

| Store | Role | Key guarantees |
|---|---|---|
| [PostgreSQL](db/schema.sql) | Customers, opt-outs, technicians, visits, standby order, response events and slot claims | An advisory transaction lock serializes writes. The schedule primary key `(service_day, technician_id, slot)` prevents conflicts. Unique `(service_day, visit_id)` prevents duplicate assignments. Reservations and outbox rows commit together. |
| [MongoDB](dispatch/store.py) | `visitdesk.calls` stores transcripts, extracted JSON, FAQ citations, decisions and tickets. | The index on `(batch, decision.human)` supports review queries. Upserts use a stable batch-and-visit ID, so retries update the same document. |

## 🔬 Agent Pipeline & Decision Logic

```mermaid
flowchart TD
    C["1 · Calling"] -->|Confirm, reschedule or question| F["2 · Detail & RAG"]
    C -->|Other outcomes| D["3 · Decision"]
    F --> D
    D -->|Human review| H["4 · Handoff via interrupt()"]
    D -->|No review| B["Collect visit outcomes"]
    H -->|Save ticket and continue| B
    H -.->|Dispatcher resumes thread| A["Mark reviewed<br/>Keep booking decision"]
    B -->|All 10 calls complete| R["5 · Reconcile releases"]
    R --> X["Export dispatchable visits"]
```

<details>
<summary>View the original scheduling flow and handoff diagram</summary>

![Graph and scheduling flow](docs/flow.png)

</details>

### Stage 1 · Calling

The [calling node](dispatch/graph.py) logs the menu and exact key or phrase. **1** confirms, **2** cancels and releases the slot, and **3** requests a move. A wrong key gets one retry. Silence (`null`) or an unresolved invalid key keeps the slot off the dispatch list.

### Stage 2 · Detail & Bilingual RAG

1. **Retrieve.** The [retriever](dispatch/retrieval.py) matches aliases and shared concepts across [8 bilingual entries](data/faq.json). Unsupported scope, conflicting matches and unknown prices go to review.
2. **Rank unresolved non-price questions.** Ollama may use `nomic-embed-text`. The top FAQ must score **≥ 0.68 cosine similarity** with a **≥ 0.11 lead** over the runner-up. A missing model or near tie yields no match. `VISITDESK_EMBED_MODEL` selects the model. The thresholds are fixed heuristics.
3. **Verify.** [Pydantic models](dispatch/language.py) validate structured output. The generated citation must match the approved source ID and text exactly. A mismatch or generation failure returns the approved passage. The ₹299 inspection fee cannot answer a question about total repair cost.
4. **Extract.** Qwen can fill missing problem and landmark fields with quotes from the reply. [Rules](dispatch/policy.py) govern time and safety. The application controls scheduling and consent.

### Stage 3 · Decision

Each visit gets one reason. Withdrawal overrides confirmation. A full window protects the original reservation and returns alternatives. A hazard triggers immediate review. An opt-out suppresses future calls while leaving the booking for verification.

### Stage 4 · Handoff (`interrupt()`)

LangGraph pauses the visit thread with a ticket and a process-local checkpointer. `Command(resume="acknowledge")` marks it reviewed. **Acknowledgement alone never authorizes dispatch.** After a restart the desk reconstructs a pending interrupt from the saved decision. A move requires a separate [consent and capacity check](dispatch/conversation.py).

### Stage 5 · Reconciliation

After all moves, the allocator walks the standby queue in order. Each customer takes the first still-free release in call order that matches an accepted window. Slots vacant at the start stay outside the refill pool.

<a id="interactive-call-desk"></a>

## 💻 Interactive Call Desk & Walkthroughs

### Launch options

| Mode | Command | Storage / Notes |
|---|---|---|
| Windows double-click | [Open-VisitDesk.cmd](Open-VisitDesk.cmd) | Opens an available port and saves to `runtime/desk.sqlite3`. |
| Fixed local address | `python -m dispatch.web` | Open [127.0.0.1:8765](http://127.0.0.1:8765). Uses the same SQLite file. |
| Disposable practice | `python -m dispatch.web --temporary --open --port 0` | Discards the session on exit. |
| Ollama + live databases | `python -m dispatch.web --model ollama --db --open` | Uses PostgreSQL schema `desk_live` and MongoDB collection `visitdesk.desk_live_calls`. Start the services below first. |

Use `python -m dispatch.web --model ollama` for the recorded model with local storage. Stop the server with Ctrl+C. The [saved desk](dispatch/sessions.py) restores same-day drafts and decisions. A new day carries forward opt-outs. **Reset** clears the mock session, including mock consent.

### Eight-case walkthrough (V01–V10)

Start a fresh desk. The video uses V09 and V10 to frame the eight required cases. Sample buttons fill the reply field. Use the arrow to send it.

1. **V09 · Neha.** Open **Schedule**, select Neha and press **1**. Ask `What is the visit fee?`, then send `फ्रिज ठंडा नहीं हो रहा, पास मेट्रो गेट, सुबह 9 से 11`. Check source `P1`, ₹299 and the confirmed 09–11 window.
2. **V01–V02 · Unconfirmed calls.** Press **7** for Kiran, then **End after retry**. Choose **No answer** for Nitin. Both windows remain held.
3. **V03–V04 · Withdrawal and ambiguity.** Press **1** for each. Send Riya’s withdrawal to release 11–13. Send Zoya’s vague time, then **Send to dispatcher** to leave her window unresolved.
4. **V05 · Capacity.** Press **3** and request 09–11 using Ravi’s sample. Leave 16–18 protected for this run.
5. **V06 · Urgency.** Press **1** and send Tara’s burning-smell report. Choose **Open review → Acknowledge & resume**. Verify dispatch remains blocked.
6. **V07–V08 · Price and consent.** Press **1** for Isha and ask `How much will the repair cost?`. For Arun, send `Do not call me again` at the menu. Check the referral and opt-out.
7. **V10 · Cancellation.** Press **2** for Sam. In **Schedule**, select **Fill released slots → Dispatch only → Export routes**. Compare Neha, Maya and Noor with the [reference CSV](evidence/routes.csv).

**Run inspector** displays the saved reference batch and traces. The [recorded browser log](evidence/interactive.json) shows Tara’s acknowledgement. Seven tickets remain open after that step.

### Video chapter timestamps

| Time | Case | Time | Case |
|---|---|---|---|
| 00:25 | V01 · Invalid key | 01:27 | V06 · Burning smell |
| 00:37 | V02 · No answer | 01:44 | V07 · Unknown repair cost |
| 00:47 | V03 · Withdrawal | 01:56 | V08 · Opt-out |
| 01:00 | V04 · Ambiguous time | 02:25 | Database evidence |
| 01:12 | V05 · Full window | 02:46 | LangSmith traces |

### End-to-end reschedule walkthrough

1. Start `python -m dispatch.web --temporary --open --port 0`. Press **1** for Riya and send her withdrawal to release 11–13.
2. Press **3** for Ravi. Send four separate replies in order — `My fridge is leaking`, `How much do you charge to come out?`, `City Park` and `9 to 11`. The desk retains the details across the fee question.
3. Since 09–11 is full, choose **Open review → Acknowledge & resume**. Ravi still holds 16–18.
4. Select **11–13**, record his explicit acceptance and choose **Recheck availability & move**. Verify the new window and the release of 16–18. This branch changes the baseline route.

## 🐳 Reproduce the Full Run (Ollama + PostgreSQL + MongoDB)

Use Docker Compose v2, disposable database services and a running Ollama server. Start the Ollama app or run `ollama serve` in another terminal. [Compose](compose.yaml) starts only PostgreSQL and MongoDB. For native services, use [.env.example](.env.example) to configure a private `.env`.

**PowerShell**

```powershell
docker compose up -d --wait
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
python -m dispatch --model ollama --db
$env:TEST_DATABASES = "1"
python -m pytest -q
Remove-Item Env:TEST_DATABASES
docker compose down
```

**Bash**

```bash
docker compose up -d --wait
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
python -m dispatch --model ollama --db
TEST_DATABASES=1 python -m pytest -q
docker compose down
```

Expect **185 passed**. To try the live browser desk, leave the services running until you finish. Its PostgreSQL user needs permission to create the `desk_live` schema.

- **Reference environment** — Windows, PostgreSQL 18.3, MongoDB 8.0.12 and Ollama 0.18.0.
- **First batch** — Inspect `database.schedule`, `database.handoffs`, `database.document` and `database.responses` in [the recording](evidence/run.json). The first run logged 17 customer events.
- **Repeat runs** — Each new batch replaces the mock day’s schedule and appends response events. Stored opt-outs suppress V08 on later runs. Compose volumes survive `docker compose down`.

### Partial & recovery modes

| Command | What it does |
|---|---|
| `python -m dispatch --db` | Runs deterministic extraction with both databases. |
| `python -m dispatch --model ollama` | Uses local models and writes JSON without database services. |
| `python -m dispatch --flush` | Replays undelivered batch outbox records after MongoDB recovers, without simulating new calls. |
| `SET search_path TO desk_live;` | Run in PostgreSQL before the [schedule query](db/schedule.sql) to inspect browser routes in the same SQL session. |

## 💬 CLI Practice (`--try-visit`)

```powershell
python -m dispatch --try-visit V05
```

Run once per example. Enter the key, send the reply on the next line, then press Enter on an empty line. The CLI prints the replay and writes the local run file. Practice cannot be combined with `--db`.

| Key | Reply | Expected result |
|---|---|---|
| `3` | `Washer stuck, near Rail gate, 14-16` | Move to T3 at 14–16. |
| `3` | `Washer stuck, near Rail gate, 09-11` | Hold 16–18 and offer alternatives. |
| `1` | `पंखा बंद है, बैंक के पास, ४ से ६ बजे` | Confirm the original 16–18 window. |

- Use one explicit range for tomorrow in Asia/Kolkata — 09–11, 11–13, 14–16 or 16–18.
- Separate facts with commas or lines. Mark landmarks with `near`, `by`, `पास` or `के पास`.
- The browser asks up to 3 clarification questions. The CLI collects turns before replaying them.
- Explicit dates, named weekdays, conflicting preferences and unsupported windows require clarification or review.

## 🔍 LangSmith Traces & Offline Viewer

Open the downloaded [trace viewer](evidence/traces.html) and [walkthrough report](evidence/walkthrough.html) directly in a browser. Both work without a server or account.

| Public RunTree | Spans | What to inspect |
|---|---|---|
| [Successful Hindi confirmation](https://aws.smith.langchain.com/public/a86ffcd1-9b63-42e1-a744-b088be0f2a5c/r) | 17 | The [success export](evidence/success.json) shows FAQ retrieval, two model calls and V09’s confirmation. |
| [Failed webhook validation](https://aws.smith.langchain.com/public/c9abcbd8-3e61-4ca5-827f-4114bd1d8fe4/r) | 2 | The [negative test](evidence/failed.json) supplies `{"digit":"1"}` in place of a digit string or `null`. Calling rejects it before scheduling. |

**Local capture** replaces the two JSON exports. Use a separate working copy to preserve the recorded trace IDs.

```powershell
python -m dispatch.traces --model ollama
python tools/inspect_traces.py
```

**Optional public sharing.** Only publish synthetic runs intended for public access. Set `LANGSMITH_API_KEY` in the ignored `.env` using a [LangSmith personal access token](https://docs.langchain.com/langsmith/create-account-api-key) with read, write and share access. Match `LANGSMITH_ENDPOINT` to your workspace. The recording used `https://aws.api.smith.langchain.com`.

```powershell
python -m dispatch.traces --publish
```

The [publisher](dispatch/traces.py) uploads the saved trees, verifies the roots and writes [share links](evidence/links.md).

## 🔧 Configuration & Project Structure

| Variable / Flag | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql://dispatch:demo@127.0.0.1:55439/dispatch` | PostgreSQL demo connection. |
| `MONGO_URL` | `mongodb://127.0.0.1:27039` | MongoDB audit connection. |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Local chat model. |
| `VISITDESK_EMBED_MODEL` | `nomic-embed-text` | Embedding model. An empty value disables dense retrieval. |
| `TEST_DATABASES` | Unset | Export `1` in the test shell to enable both integration tests. |
| `LANGSMITH_API_KEY` | Unset | Credential for explicit publication. |
| `LANGSMITH_ENDPOINT` | `https://api.smith.langchain.com` | Publishing API endpoint. |
| `LANGSMITH_PROJECT` | `visitdesk-mock` | Destination project for shared runs. |
| `--session-file` | `runtime/desk.sqlite3` | Choose a separate SQLite desk file. |
| `--temporary` | Off | Discard the browser session on exit. |
| `--model` | `local` for CLI and desk, `ollama` for trace capture | Select `local` or `ollama`. |
| `--db` | Off | Persist to PostgreSQL and MongoDB. |
| `--flush` | Off | Replay the batch outbox and exit. |

The browser accepts only one of `--session-file`, `--temporary` and `--db` at a time.

```text
VisitDesk/
|-- dispatch/              # Graph, language, retrieval, policy and storage
|   |-- __main__.py        # Batch CLI
|   |-- graph.py           # Calling, detail, decision and handoff nodes
|   |-- batch.py           # Reservations and standby allocation
|   |-- web.py             # Local browser server
|   |-- sessions.py        # Durable desk state
|   |-- store.py           # SQL transactions and MongoDB delivery
|   `-- traces.py          # RunTree capture and optional publishing
|-- ui/                    # Browser HTML, CSS and JavaScript
|-- data/                  # Bilingual FAQ and JSONL examples
|-- db/                    # Schema, schedule SQL and MongoDB query
|-- tests/                 # Offline and opt-in database tests
|-- tools/                 # HTML report and trace viewer generators
|-- docs/                  # Diagrams, design, results and review guide
|-- evidence/              # Saved runs, routes, tests and trace exports
|-- .env.example           # Local connection settings
|-- compose.yaml           # Disposable database services
|-- requirements.txt       # Pinned Python dependencies
|-- Open-VisitDesk.cmd     # Windows launcher
`-- demo.mp4               # Three-minute browser walkthrough
```

## 🧰 Troubleshooting

| Symptom | Cause & fix |
|---|---|
| Windows cannot load `psycopg` or `libpq` | Verify the virtual environment and pinned packages. If the binary wrapper fails, add the PostgreSQL `bin` directory to `PATH`. |
| MongoDB is unavailable or the desk shows **audit pending** | Restore MongoDB. For batches, run `python -m dispatch --flush`. The live desk retries its own outbox on the next write or restart. |
| Browser rejects an action from a stale tab | Another action changed the session or revision. Refresh and check the current reservation before retrying. |
| V09 is unexpectedly held in Ollama mode | Check the transcript for `Extraction failed` and the error type. Verify Ollama is running and the configured model is installed. Extraction failures create human tickets. |
| The schedule query omits a recorded run | The SQL filter calculates tomorrow in `Asia/Kolkata`. Query the saved service day explicitly for historical data. The [MongoDB query](db/handoffs.js) spans batches unless you filter by batch ID. |

## 📌 Scope & Limitations

- The single-user desk accepts synthetic keypad and text inputs. Voiceover belongs to the video. There is no telephony gateway or live paging.
- All three technicians have equal skills in one service area. The simulator uses fixed windows and has no travel-time optimizer.
- Retrieval thresholds and bilingual rules are conservative demo heuristics. Unfamiliar dialects, negations and compound requests can be misclassified.
- The [10 JSONL pairs](data/training.jsonl) are supervised examples validated against the `Details` schema. No custom model was trained.
- The [integration design](docs/integration.pdf) describes proposed production interfaces and controls.

## 🎯 Assessment Evidence Matrix

| Requirement | Evidence |
|---|---|
| Logic and the eight cases | [Results and interpretation](docs/results.md) · [Executable cases](tests/test_policy.py) · [Full transcripts and decisions](evidence/run.json) |
| Three connected agents | [Flow diagram](docs/flow.pdf) · [LangGraph state and routing](dispatch/graph.py) · [Batch allocation](dispatch/batch.py) |
| LangChain, RAG and tracing | [Prompts and typed outputs](dispatch/language.py) · [FAQ and price list](data/faq.json) · [Success](evidence/success.json) · [Failed run](evidence/failed.json) · [Trace access](evidence/links.md) |
| PostgreSQL and MongoDB | [Schema](db/schema.sql) · [Schedule query](db/schedule.sql) · [Handoffs query](db/handoffs.js) · [Integration test](tests/test_databases.py) |
| Platform integration | [One-page design](docs/integration.pdf) |
| Documentation and training data | [Ten JSONL pairs](data/training.jsonl) · [Test log](evidence/tests.txt) · [20-minute review guide](docs/review.md) |
