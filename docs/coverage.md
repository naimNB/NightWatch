# Requirements and evidence

Sources reviewed on 10 December 2026: Problem Statement (17 pages), Rule Language
(16 pages), every Night 0 delivery, and the official general rulebook (10 pages).
Organizer files stay outside Git. The current ZIP linked by the official event
portal contains only the two technical PDFs and Night 0; no Participant Guidelines
were found there or on the official event page. Team must supply any private-channel
guidelines and organizer clarifications before submission.

This matrix is a work record, not a claim of hidden-test correctness.

| Requirement / source | Implementation | Verification / status |
|---|---|---|
| Health, synchronous decide, exact statuses; PS 5, 8 | main.py | Baseline health test passes; expand HTTP errors |
| All 15 event types and nested required fields; PS 7 | validation.py | Audit strict types, dates, null, extras |
| 400 changes no state or sequence; PS 8.4 | validate before session admission | Add retry/state invariants |
| Isolated nights; PS 6 | one Session per session_id | Baseline isolation passes; stress pending |
| Sequence, duplicates, conflicting payload, gaps; PS 6, 8 | engine.py | Baseline order/gap tests pass; cancellation defect identified |
| 1500 ms gap, 8 s response, 30 concurrent requests; PS 6, 12 | session queue | Real HTTP measurements pending |
| Strict operators, missing values, nested groups; RL 1.3–1.5 | rules.py | Baseline evaluator passes basic tests; exhaustive tests pending |
| English wording, quoted data, all keyword meanings; RL 1.7, 2 | compiler | Baseline supports few patterns; replacement pending |
| Priority/ID, enabled, stop, defaults; RL 1.2 | compiler + engine | Independent tests pending |
| Compile only start/update, cached 422; RL 1.8 | engine.py | Baseline failed update passes; failed start pending |
| Every built-in and feature; RL 1.5–1.6, 2 | features.py | Registry present; independent audit/tests pending |
| Historical windows, grouping, inclusion, missing, pre-update data | features.py | Exhaustive boundary tests pending |
| Exact facts projection and explanations; PS 8.2 | engine.py | Night 0 passes; broad projection tests pending |
| Incoming, freeze, funds, rules, capacity, freeze, effects; PS 10.2 | engine.py | Baseline ledger/hold passes; all paths pending |
| Internal credits, verdict idempotence, fraud payees; PS 10.1, 10.4 | engine.py | Broad synthetic tests pending |
| Dhaka hourly capacity never restored; permanent freeze; PS 10.3–10.5 | engine.py | Boundary tests pending |
| Exact public replay including wave [4,3]; PS 14 | scripts/replay.py | Baseline 7/7 passed on fresh local HTTP API |
| Nine scoring dimensions and Taka penalties; PS 11 | exact prescribed behavior | No extra fraud decisions; no score prediction |
| Container, versions, one worker/replica; PS 12 | Dockerfile / requirements | Prepare and validate startup; Docker absent locally |
| Stable HTTPS and unchanged availability | deployment preparation | No deployment authorized; keep live through 14 Dec 22:00 +06 |
| Preserve history, regular commits within build window | feat/competition-ready | Baseline ancestry preserved in isolated clone |
| No secrets/materials, no fake outputs/hidden tests | .gitignore / review | Final tracked-file review pending |
| Credits and actual AI disclosure | README | Update with OpenAI Codex use and all dependencies |
| Team explanation and video; PS 13 | docs/demo.md | Pending |
| Branch pushed by 10 Dec 22:00 +06 | Git | Pending; no main merge or deployment without approval |

## Explicit interpretations requiring organizer clarification

1. Neither technical document specifies how multiple matched decisions combine or
   whether duplicate reason codes repeat. Retain the baseline interpretation:
   strongest decision DECLINE > HOLD > APPROVE, unique reasons in evaluation order.
   Stop cuts off later evaluation; freeze only comes from matched DECLINE rules.
2. General rulebook requires unchanged availability through 14 December 22:00;
   technical statement says 12 December 22:00. Plan for the longer period.
3. No email, chat, or other message has been sent to organizers or competitors.
   The team must obtain clarification through authorized official channels.

## Baseline evidence

Baseline `6b928377a0589b98b84c38041b5bc248e2870ee8`; clean original checkout.
Initial test attempt failed collection because FastAPI was not installed.
After installing the declared requirements in an isolated environment:
`python -m pytest -q`: **6 passed** (one dependency deprecation warning).
Fresh Uvicorn process, original `scripts/replay.py`: **7/7 deliveries passed**.
These baseline results establish only the small existing suite and public sample.
