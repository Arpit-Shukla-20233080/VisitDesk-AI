# Twenty-minute review guide

Run the commands from the repository root with the environment activated. Use fictitious replies only.

| Time | Demonstration | What to explain |
|---|---|---|
| 0–3 min | Play [the video](../demo.mp4) | Explain why three visits are dispatchable while seven reservations remain on hold. |
| 3–6 min | Open [the flow map](flow.pdf) and [graph.py](../dispatch/graph.py) | Follow V03 through calling, detail, decision and interrupt. A customer can withdraw an earlier confirmation. Inspect the saved ticket. |
| 6–9 min | Run `python -m dispatch --try-visit V05` | Enter 3, then `Washer stuck, near Rail gate, 14-16`, then a blank line. T3 can take the job. Repeat with 09-11 to reproduce the full slot. |
| 9–12 min | Open the [trace viewer](../evidence/traces.html) | Expand the model inputs, parser outputs and retrieval hit. Explain why a visit fee does not answer a repair estimate. Inspect the invalid key object in the failed trace. |
| 12–15 min | Show [the schema](../db/schema.sql) and [the MongoDB record](../evidence/run.json) | Show the two unique constraints and point to the indexed decision field. Walk through an outbox retry after a Mongo outage. |
| 15–18 min | Run `python -m pytest -v` with TEST_DATABASES=1 | Show the duplicate-slot rejection, retry and opt-out tests. Explain how the database test isolates its writes. |
| 18–20 min | Open the [integration design](integration.pdf) | Discuss consent, stale callbacks, authentication and what still needs production infrastructure. |

## Questions worth rehearsing

**Can a held slot be reused?** No. A hold occupies capacity but is filtered out of the route. Only explicit cancellation, withdrawal or a committed move creates a release.

**Why do rules own scheduling?** During development a small model misclassified an ordinary fridge complaint. Its final job is extracting source text and answering from approved material. Code checks the evidence, recognizes special intents, parses allowed windows and computes the allocation.

**Why not use a vector database?** Eight bilingual FAQ entries fit in memory. Local mode matches concept groups. Ollama also uses in-memory embeddings for non-price paraphrases and rejects low-confidence or ambiguous matches. Only approved entries can produce an answer. The retrieval thresholds are heuristics.

**What if a callback repeats?** The demo deduplicates the same batch ID and reuses Mongo document IDs. The proposed production adapter also validates provider event IDs and versions. A new CLI invocation simulates another batch and preserves the opt-out list.

**What if a worker crashes?** The SQL transaction protects the schedule and outbox together. MongoDB delivery is at least once with deterministic document IDs. The browser saves each submitted turn to SQLite or PostgreSQL. A pending human interrupt can be reconstructed after restart. The separate batch process commits after its full run. Production needs durable event ingestion and a database checkpointer.

**Is the schedule optimal?** The objective is safe reuse of released windows in queue order. Greedy selection is easy to audit. General optimization would need travel time, skills, duration, fairness and weights for service priorities. No route optimization is claimed.

**What does acknowledgement do?** It resumes the paused graph and records that a dispatcher saw the ticket. It cannot override capacity or finalize a booking. A dispatcher can subsequently move a held reschedule with explicit consent and a fresh capacity check. The simulation has no live dispatch system.

**What should be monitored?** Track duplicate slot violations, suppressed call attempts, urgent review latency, inaccurate price answers, missing details by language, outbox age and the proportion of released windows filled. A single ten-visit run cannot establish production accuracy.
