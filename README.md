# VisitDesk · Repair visit confirmation

Which homes are ready for a technician tomorrow? VisitDesk simulates ten customer calls, extracts English or Hindi replies and reconciles the schedule for three technicians and four standby customers. It uses synthetic data only. No phone numbers, telephony account or cloud model key are needed.

**[Watch the 3-minute demo](demo.mp4)** · [Try the interface](#interactive-call-desk) · [Inspect the traces](evidence/traces.html) · [Read all eight results](docs/results.md)

The video records the running browser simulator with local Ollama inference. Model waiting time is condensed. The inspector opens the original saved database results and trace exports. A synthetic narrator, keypad sounds, open English subtitles and 18 chapters guide the walkthrough. A [separate subtitle file](docs/demo.srt) and [transcript](docs/narration.txt) are included.

**LangSmith** · [Successful Hindi confirmation](https://aws.smith.langchain.com/public/a86ffcd1-9b63-42e1-a744-b088be0f2a5c/r) · [Failed webhook validation](https://aws.smith.langchain.com/public/c9abcbd8-3e61-4ca5-827f-4114bd1d8fe4/r)

The links above already work without signing in. The recorded success contains 17 spans and the negative test contains two. Each public span ID was checked against the corresponding local export.

## Recorded outcome

The verified run made **three visits dispatchable**. Neha confirmed in Hindi. Maya and Noor accepted the two windows released by a cancellation and a change of availability. Seven reservations stayed protected. Eight reviews include one rebooking for a released slot. No technician was assigned twice in a window.

| Requirement | Evidence |
|---|---|
| Logic and the eight cases | [Results and interpretation](docs/results.md) · [Executable cases](tests/test_policy.py) · [Full transcripts and decisions](evidence/run.json) |
| Three connected agents | [Flow diagram](docs/flow.pdf) · [LangGraph state and routing](dispatch/graph.py) · [Batch allocation](dispatch/batch.py) |
| LangChain, RAG and tracing | [Prompts and typed outputs](dispatch/language.py) · [FAQ and price list](data/faq.json) · [Success](evidence/success.json) · [Failed run](evidence/failed.json) · [Trace access](evidence/links.md) |
| PostgreSQL and MongoDB | [Schema](db/schema.sql) · [Schedule query](db/schedule.sql) · [Handoffs query](db/handoffs.js) · [Integration test](tests/test_databases.py) |
| Platform integration | [One-page design](docs/integration.pdf) |
| Documentation and training data | [Ten JSONL pairs](data/training.jsonl) · [Test log](evidence/tests.txt) · [20-minute review guide](docs/review.md) |

## Quick start

Use Python 3.11. Run commands from the directory containing this README. The initial dependency install requires internet access. The following uses PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m dispatch
python -m pytest -q
```

On macOS or Linux, use `python3.11 -m venv .venv` and `source .venv/bin/activate`. If activation is disabled, invoke the environment's Python executable directly. [The exact Windows environment](requirements-lock.txt) is included for reproducibility.

The default run is offline, using LangGraph and a deterministic LangChain extraction chain with no model downloads. It prints all decisions and saves `runtime/run.json`. The offline suite runs 183 tests and skips two database integration tests. Use the next section for the full model and database path shown in the video.

## Interactive call desk

On Windows, after setup, double-click [Open-VisitDesk.cmd](Open-VisitDesk.cmd) to open the local simulator in your browser. The launcher chooses an available port. Close its terminal to stop the server.

The launcher saves submitted turns and decisions in `runtime/desk.sqlite3`. Reopen the app to continue the same mock day. Use `--temporary` for a disposable practice run or `--session-file PATH` for a separate local desk. For a fixed address, run `python -m dispatch.web` and open [VisitDesk on this computer](http://127.0.0.1:8765). To use the model shown in the video, start Ollama with the model installed as described below and run `python -m dispatch.web --model ollama` instead. Use Ctrl+C to stop the server.

1. Open **Schedule** and choose Neha. Press **1**, type “What is the visit fee?” and send. Then use the sample Hindi reply or type your own and inspect the resulting JSON.
2. Work through V01 to V08 and V10. Use **No answer** for V02, **3** for V05, an opt-out phrase for V08 and **2** for V10. The other detail scenarios start with **1**. For V04, the simulator requests clarification. Use **Send to dispatcher** to finish without an exact time, as in the video. A sample button fills the relevant example. Press the arrow to send it. For V01 press **7** and end after the retry.
3. In Tara’s case, open the urgent ticket and acknowledge it. The graph resumes while keeping dispatch blocked. When all ten cases have outcomes, open **Schedule**, fill released slots, filter to **Dispatch only** and export the routes as CSV.
4. **Run inspector** displays the original saved run and both published traces. The single-user browser desk saves submitted replies, open conversations, held slots and decisions after each action. A stale tab must refresh. Daily rollover carries forward opt-outs. An explicit **Reset** starts a fresh mock simulation, including mock consent. No customer is contacted.

### Review a reschedule end to end

Start a separate practice run with `python -m dispatch.web --temporary --open --port 0`. First release Riya’s 11–13 window by pressing 1 and sending her sample withdrawal. On Ravi’s booking press 3. Send `My fridge is leaking`, `How much do you charge to come out?`, `City Park` and `9 to 11` as separate replies. Follow the retained details in the sidebar. With nine to eleven full, choose **Open review → Acknowledge & resume**. His original 16–18 reservation remains held. Select 11–13, record his explicit acceptance and choose **Recheck availability & move**. The schedule now shows his new assignment. The resolution retains the original ticket and window. Acknowledgement alone never books a visit. Urgent cases and opt-outs have no move control.

The [eight-case walkthrough](demo.mp4) leaves Ravi’s hold unresolved to demonstrate the required baseline. Chapters start at 00:25 for the invalid key, 00:37 for silence, 00:47 for withdrawal, 01:00 for ambiguity, 01:12 for capacity, 01:27 for urgency, 01:44 for an unknown price and 01:56 for opt-out. Database evidence starts at 02:25 and traces at 02:46. The [offline report](evidence/walkthrough.html) and [trace viewer](evidence/traces.html) also open as local HTML without running the server.

## Reproduce the full run

Use Docker Compose v2 for isolated demo databases and a running local Ollama server. Start the Ollama app or run `ollama serve` in another terminal if needed.

```powershell
docker compose up -d --wait
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
python -m dispatch --model ollama --db
$env:TEST_DATABASES = "1"
python -m pytest -q
docker compose down
```

For the interactive database path, keep the services running and use `python -m dispatch.web --model ollama --db --open`. This uses the same URLs as the batch runner. The demo isolates browser writes in PostgreSQL schema `desk_live` and MongoDB collection `visitdesk.desk_live_calls`. The PostgreSQL user needs permission to create that schema. Each turn commits the versioned snapshot, responses and reservations in one transaction. Completed decisions also update the outbox. If MongoDB is down, the desk displays **audit pending** and retries delivery on the next action or restart. PostgreSQL write failures roll back the action. Check live routes with `SET search_path TO desk_live;` before running [the schedule query](db/schedule.sql). The run inspector remains a fixed reference for comparison.

Bash uses `TEST_DATABASES=1 python -m pytest -q`. The full suite has **185 tests**. The recorded run was tested with native PostgreSQL 18.3, MongoDB 8.0.12 and Ollama 0.18.0 on Windows. Compose describes an alternative local setup. Use separate disposable services only. A database run replaces this mock service day's schedule, appends call events and retains opt-outs across batches.

- The default database URLs match [compose.yaml](compose.yaml). For native services, put `DATABASE_URL` and `MONGO_URL` in a private `.env` using [.env.example](.env.example). On Windows, if psycopg cannot load its binary wrapper, put your PostgreSQL bin directory on PATH so it can load libpq.
- `python -m dispatch --db` runs both databases without a model. `python -m dispatch --model ollama` runs the model without databases. In model mode an extraction failure creates a human ticket. Inspect the logged error type if V09 is unexpectedly held.
- Database mode prints query results and a saved document. In [the recorded JSON](evidence/run.json) see `database.schedule`, `database.document`, `database.handoffs` and `database.responses`. The first batch has 17 customer events. Later runs skip V08 after the stored opt-out and log no new response for that customer.
- After a MongoDB outage, restore MongoDB and run `python -m dispatch --flush` to replay undelivered audit records without making another simulated call. Compose volumes persist between starts.

## Try a new conversation

```powershell
python -m dispatch --try-visit V05
```

Enter `3`, then `Washer stuck, near Rail gate, 14-16`, then an empty line. The original 16–18 reservation moves to T3 at 14–16. Repeat with 09–11 to see the full-slot response. Try `1` with `पंखा बंद है, बैंक के पास, ४ से ६ बजे`. You can enter a question on its own line before the details. Press Enter at the first prompt for no answer. The terminal gathers turns and then prints the complete replay. Interactive practice uses isolated mock state and writes a local run file.

For predictable offline parsing, separate problem, landmark and time with commas or lines. Use an anchor like “near”, “by”, “पास” or “के पास”. Model mode can recover quotes from less regular text. The parser supports four non-overlapping local windows, 09–11, 11–13, 14–16 and 16–18. Use explicit ranges. Unpunctuated replies such as “My fridge is leaking near City Park from 4 to 6” also work. The desk requests missing facts for up to three clarification turns. An uncertain correction discards unconfirmed facts and asks for a fresh description. Explicit dates, named weekdays, conflicting windows and times outside the supported tomorrow schedule require review. Common Hindi and English patterns are supported. The rules do not cover every dialect, negation or compound intent.

## How decisions are made

![Graph and scheduling flow](docs/flow.png)

1. **Calling** records the exact menu, key or phrase, and a null for no answer. It offers one retry for an invalid key. Cancellation releases the reservation. Silence or invalid input keeps the reservation off the dispatch list.
2. **Detail** follows confirmation or rescheduling. The [retriever](dispatch/retrieval.py) checks a bilingual eight-entry mock FAQ using aliases and concept groups. In Ollama mode it also ranks unresolved non-price questions by cosine similarity to local FAQ embeddings. The minimum score is 0.68 with a 0.11 lead over the next answer. These are conservative demo heuristics. Set `VISITDESK_EMBED_MODEL` to select another installed embedding model or an empty value to disable dense retrieval. Missing models, near ties, unsupported scope and unknown prices fall back to human review. One supported passage supplies the answer and source ID. In model mode a LangChain prompt sends the question and retrieved material to ChatOllama. A Pydantic parser checks the generated response against the approved answer. A mismatch falls back to the source text. Unknown questions go to a human. A separate structured prompt extracts the problem and landmark. Only text present in the reply is accepted. Rules validate time and own safety, consent and scheduling.
3. **Decision** checks the current claims and gives one reason per visit. Withdrawal overrides an earlier confirmation. A full request leaves the original protected. Alternatives reflect availability at the moment of the request. A new selection must be checked again. Urgency triggers an immediate simulated handoff. Opt-out suppresses further calls without assuming cancellation.
4. **Handoff** uses LangGraph `interrupt()` with a thread ID and an in-memory checkpointer. The batch records a ticket and continues to the next visit. The resume test uses `Command(resume="acknowledge")`. Acknowledgement alone does not authorize dispatch. Tickets survive in the audit record when saved. The graph checkpointer is process-local. After a restart the desk reconstructs a pending interrupt from the saved decision without repeating the call or model request. Dispatcher rebooking is a separate consent-checked transaction after acknowledgement.
5. **Reconciliation** considers actual releases in call order after all moves. Standby customers have already agreed to specific windows. The first compatible customer in queue order gets each available release. Unused initial capacity is outside the refill pool. The mock technicians have equal skills and share one service area.

## Why two databases?

**PostgreSQL** stores customers and suppression flags, visits, technicians, standby order, individual call responses, batches and final slot claims. These records need joins, stable foreign keys, atomic replacement and conflict checks. A primary key on `(service_day, technician_id, slot)` protects occupied windows, including holds. A second unique key on day and visit prevents duplicate allocation. Fixed window labels prevent overlapping ranges. An advisory transaction lock serializes mock batch writes. Repeating the same batch ID has no effect.

**MongoDB** stores the variable-length transcript, extracted JSON, FAQ references, decision and optional ticket together in `visitdesk.calls`. A single document answers what happened on one visit. The compound index supports batch-specific human review. A PostgreSQL outbox records the document in the same transaction as capacity. Upsert by batch and visit makes repeated delivery safe. The demo retains outbox payloads for inspection. A deployment should expire delivered copies and restrict access.

The SQL query computes tomorrow in Asia/Kolkata at query time. To inspect a past recording, use the date from that run instead. The Mongo shell query lists human cases across batches. Add the printed batch ID to isolate one run. The application already applies this filter.

## LangSmith traces

The [offline viewer](evidence/traces.html) renders actual LangSmith SDK RunTree exports. The success contains retrieval and two model calls. The negative contract test deliberately sends an object in place of a digit or null. The calling node raises an error before scheduling. An ordinary human referral counts as a handled outcome.

- To capture another pair locally, run `python -m dispatch.traces --model ollama`. This replaces the JSON files. Regenerate the viewer with `python tools/inspect_traces.py`. The original demo refers to the supplied trace IDs.
- To publish a fresh pair to your own workspace, add `LANGSMITH_API_KEY` to the ignored `.env` file using a [LangSmith personal access token](https://docs.langchain.com/langsmith/create-account-api-key) with read, write and share access. Set the appropriate regional endpoint. For the recorded AWS workspace this was `LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com`. Run `python -m dispatch.traces --publish` only when public sharing is intended. This sends the two recorded trees, verifies the roots and writes [share links](evidence/links.md). Keep credentials out of Git.
- The exported JSON omits machine-specific stack frames and client settings. No hosted service is needed to inspect these files. No live calls, customer messages or production integrations are performed.

## Scope

This exercise uses a text simulation and one mock batch. Its state, urgency messages and review queue illustrate workflow logic. The [integration design](docs/integration.pdf) proposes production interfaces, durable callbacks, access controls and failure handling. The browser accepts simulated keypad input and text. Voiceover belongs to the recording. The demo has no telephony gateway, live paging, travel-time optimizer or trained custom model. The JSONL examples are supervised input/output pairs validated against the same Details schema used by the application.
