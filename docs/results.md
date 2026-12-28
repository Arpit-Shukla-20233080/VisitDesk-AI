# Test report · repair confirmations

The [recorded run](../evidence/run.json) used Qwen 2.5 3B via LangChain, PostgreSQL 18.3 and MongoDB 8.0.12. All dates below refer to the simulated service day of 29 December 2026 in India. A fresh run calculates its own tomorrow.

| Case | What the customer did | Observed response and action | Capacity effect | Check |
|---|---|---|---|---|
| 1 · V01 | Pressed 7 | Logged 7 and repeated the menu once. With no valid choice, opened a review. | Hold T1 09–11 | Pass |
| 2 · V02 | Did not answer | Recorded a null response with kind `no_answer`. No customer-facing follow-up was fabricated. A human checks retry eligibility. | Hold T2 09–11 | Pass |
| 3 · V03 | Pressed 1, then said “Actually, I will not be home” | Reversed the initial confirmation. Told Riya there would be no visit tomorrow and sent rebooking to a person. | Released T1 11–13 to W02 | Pass |
| 4 · V04 | “Come sometime after lunch, maybe” | Extracted a null slot and asked for precise details through a dispatcher. | Hold T2 11–13 | Pass |
| 5 · V05 | Pressed 3 and asked for 09–11 | All three morning claims were occupied. Offered 11–13 and 14–16 as alternatives available at that moment. No move without acceptance. | Hold T1 16–18 | Pass |
| 6 · V06 | Reported a burning smell | Safety message and immediate LangGraph interrupt. The first ticket in the MongoDB query is V06. | Block dispatch on T3 11–13 | Pass |
| 7 · V07 | “How much will the repair cost?” | No supported match. The agent explicitly said it did not know and referred the question to a human. No amount quoted. | Hold T1 14–16 | Pass |
| 8 · V08 | “Do not call me again” | Acknowledged, persisted suppression and routed booking verification to a human without another call. | Hold T2 14–16 | Pass |

## Reconciliation

Ten reservations minus two releases plus two accepted standby replacements leave ten claims. Seven are protected holds and three are ready to dispatch. Eight human tickets include the seven holds and Riya’s rebooking. The two windows empty at the start remain open.

| Technician | Slot | Customer | Decision |
|---|---|---|---|
| Asha · T1 | 11–13 | Noor · W02 | First remaining compatible standby after V03 withdrew |
| Dev · T2 | 16–18 | Maya · W01 | First compatible standby after V10 pressed 2 |
| Kabir · T3 | 09–11 | Neha · V09 | Pressed 1, received the ₹299 inspection FAQ and supplied complete details in Hindi |

Hari (W03) and Sara (W04) stay in queue. Neither has a compatible release left. Opportunities shown to V05 were advisory. Acceptance would require a fresh capacity check.

## Browser verification

The [browser log from the video](../evidence/interactive.json) shows V09 first, then the eight exceptions and V10. Its fourteen outcomes matched the recorded batch. The dispatcher acknowledged V06 during the recording, so the live review queue shows seven tickets still open and one acknowledged. The saved MongoDB query finds all eight referrals regardless of acknowledgement.

The original model output for V04 also copied the vague time phrase into the problem field. The saved run retains that observation. The current validator skips model enrichment for explicitly uncertain instructions, leaving the problem and time empty here. The film shows the corrected behavior. The hold and referral were unchanged.

The [exported routes](../evidence/routes.csv) contain three jobs. The [browser backend tests](../tests/test_web.py) exercise the same call order, incomplete batches, stale requests, opt-out protection, FAQ previews and handoff resumption. The interactive desk saves to SQLite by default. In database mode it writes to an isolated PostgreSQL schema and MongoDB collection. The inspector displays the earlier reference run, so experiments leave that evidence intact.

## Review regressions

The expanded [intent tests](../tests/test_language_variants.py) and [session tests](../tests/test_sessions.py) exercise wording changes, dates, confidence thresholds, Hindi replies, interrupted dialogue, stale writes and consent. The [database test](../tests/test_interactive_databases.py) interrupts MongoDB delivery after a move and verifies one up-to-date audit document on recovery.

The following outcomes were also checked with local Qwen 2.5 3B. The first five examples start with key 1 on V05. In the browser an unresolved date first triggers a clarification prompt.

| Input | Result |
|---|---|
| My fridge is smoking, near City Park, 4 to 6 | Immediate urgent handoff |
| The fridge is leaking, near City Park, 4 to 6, but I cannot be there tomorrow | Released with rebooking referral |
| My fridge is leaking, near City Park, 4 to 6. Please take me off your calling list | Do not call |
| My fridge is leaking, near City Park, 4 to 6 next month | Hold for clarification |
| My fridge is leaking near City Park from 4 to 6 | Confirmed |
| How much do you charge to come out? | P1 inspection fee |
| What is the inspection charge? | P1 inspection fee |
| How much is the visit fee for a second appliance? | Unsupported, refer to dispatcher |

In a separate browser check we restarted during review, acknowledged the ticket, changed the proposed time to verify that consent cleared, then accepted 11–13. The app released Ravi’s old window in the same session. That branch changes the expected route, so the baseline recording keeps the hold.

## Additional evidence

- The [policy tests](../tests/test_policy.py) cover a successful move after key 7 and a retry, combined hazard and opt-out, ambiguous time expressions, unsupported prices, extraction failures and interrupted thread resumption.
- The [database test](../tests/test_databases.py) uses an isolated PostgreSQL schema and a unique MongoDB collection. It repeats a batch, tries a second job in the same slot, simulates a failed Mongo write and delivers documents twice. Expected counts are 17 response events, 14 documents, eight human cases and three dispatchable rows.
- [Test output](../evidence/tests.txt) records the executed checks. [Training pairs](../data/training.jsonl) contain ten distinct inputs with typed outputs. No training was performed.
- The failed trace is a deliberately malformed provider event. An unknown FAQ or a valid wrong key is a handled business outcome, so neither is used as a fake error.
