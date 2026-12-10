# NightWatch — Epoch Zero

A synchronous banking-rule API for RUET CSE FEST 2K27 BYTE CITY, Mission 01.
It compiles the desk's English rules, orders concurrent events within each night,
computes the published facts, and maintains integer-Taka balances, holds and freezes.
All data is synthetic. There is no frontend, runtime AI API, paid model dependency,
or added fraud policy.

Phase 2 candidate: **715 tests passed**, including all previous 619 tests and 96
independent compiler regressions. Official Night 0: **7/7**; maximum measured local
HTTP latency **1703.767 ms**. See [Phase 2 audit and verification](docs/phase2-audit.md).
The recommended branch is `fix/compiler-correctness`; the previous verified
`feat/competition-ready` branch remains unchanged for rollback.

This is a verified development candidate, not a deployed or submitted entry.
The team requested Docker preparation only. No merge to `main`, deployment or
submission has been performed. Organizer materials and credentials are not in Git.

## Run

Python **3.14.4** was used for verification. Dependencies are pinned, including
transitive dependencies. The Docker base pins that Python version and image digest.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip check
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

```sh
curl -fsS http://127.0.0.1:8000/health
```

Expected: HTTP 200, `{"status":"ok"}`. Production needs only `requirements.txt`.
Use exactly **one worker and one replica**, with automatic deploys, scale-to-zero
and rolling replacements disabled throughout evaluation. A restart loses state.

## Architecture

```text
HTTP JSON -> strict validation -> session admission / duplicate identity
           -> sequence queue and gap timer -> compile or bank pipeline
           -> indexed history + ledger + cached response -> HTTP JSON
```

- `app/main.py`: health and decide routes, strict JSON decoding, graceful shutdown.
- `app/validation.py`: all 15 event types, required and nullable fields, enums,
  strict integer/boolean checks, timestamps/dates, applicable-field projection.
- `app/compiler.py`: protects quoted literals, resolves English meanings against
  the official keyword catalog, and builds typed all/any/not comparison trees.
- `app/rules.py`: DSL validation, strict comparisons, Unicode contains-any,
  enabled-rule compilation in ascending priority and ID order.
- `app/features.py`: all **49 history features**, **8 built-ins**, and **36 event
  fields** in the keyword table. Session-owned indexes narrow history by grouping
  key, event type and inclusive time window; all valid processed events are retained.
- `app/engine.py`: one serialized processor per session, cancellable HTTP waiters
  shielded from shared work, duplicate cache, balances, held funds, fraud payees,
  permanent freezes, hourly hold counters and response explanations.
- `tests/`: independent synthetic language, feature, API, ordering and ledger cases.
- `scripts/replay.py`: external fixture replay with declared concurrent waves and
  strict JSON-type comparisons; never called by the service.
- `scripts/verify.py`: launches a fresh local API, replays Night 0 and asserts
  concurrent HTTP behavior, cancellation, large history and response latency.
- `docs/coverage.md`: requirement matrix and per-feature audit.
- `docs/verification.md`: actual results and limitations.
- `docs/deployment.md`, `docs/demo.md`, `docs/credits.md`: deployment preparation,
  four-member walkthrough and dependency/tool credits.

The money pipeline is incoming credit → frozen-account check → funds check → rule
engine → hourly hold override → freeze action → money effect/cache. Incoming money
always credits; approved internal transfers credit immediately; held internal
transfers credit only on an eligible LEGIT verdict. FRAUD releases an open hold and
marks the referenced transfer's payee as confirmed fraud. Resolved holds never
restore hourly capacity. No extra fraud checks are added.

## API contract

`POST /decide` accepts one JSON object. Every event requires `session_id` (string),
`seq` (positive integer), `type` (recognized string), `ts` and `received_at`.
Timestamps use `YYYY-MM-DDTHH:MM:SS+06:00`; received time cannot precede event time.
Integers are strict: booleans, floats and numeric strings are not integers.

| Type | Additional required fields |
|---|---|
| SESSION_START | config |
| SESSION_END | none |
| RULES_UPDATE | rules |
| ANALYST_VERDICT | ref_seq, verdict |
| LOGIN | customer, device_id, geo, success |
| SIM_SWAP | customer |
| DEVICE_CHANGE | customer, old_device_id, new_device_id |
| PASSWORD_RESET | customer, device_id, method |
| BENEFICIARY_ADD | customer, beneficiary |
| TRANSFER | customer, account_id, amount, rail, device_id, geo, counterparty |
| MFS_CASHOUT | customer, account_id, amount, agent_id, geo |
| CARD_TXN | customer, account_id, amount, card_id, merchant, entry_mode |
| BILL_PAY | customer, account_id, amount, biller_category |
| SALARY_CREDIT | customer, account_id, amount, source |
| REMITTANCE_IN | customer, account_id, amount, source_country |

`memo` is optional/nullable on TRANSFER and MFS_CASHOUT. `counterparty.first_seen`
is a required key accepting a `YYYY-MM-DD` date or null. Other required fields
cannot be null. Unknown extra fields do not participate in execution or history.
The full submitted JSON, with object-key order normalized, identifies duplicates;
changing an extra field still changes the payload identity. This distinction is
an explicit interpretation of “ignore extra fields” versus “same payload.”

The customer block requires `id`, `segment`, `age_band`, `account_age_days`,
`last_active_days`, `avg_monthly_out` and `home_geo`. Counterparty requires
`account_id`, `bank`, `name`, `first_seen`; beneficiary requires `account_id`,
`bank`, `name`; merchant requires `id`, `category`, `country`. Configuration
requires `night_start`, `night_end`, `hold_capacity_per_hour`, `gap_timeout_ms`,
`accounts` (account_id/customer_id/balance), and `rules`.

Non-money events return the plain ACK object with reason `NONE`, no matched rules
and no actions. Money events include decision, reasons, matched rules, actions,
available `balance_after`, and a faithful human-readable explanation. Responses
that reach the rule engine echo only the enabled rules' referenced built-in and
feature facts, with null for missing; event fields are not echoed.

| HTTP | Error code |
|---|---|
| 400 | MALFORMED_JSON, MISSING_FIELD, INVALID_FIELD, UNKNOWN_TYPE, UNKNOWN_SESSION, UNKNOWN_ACCOUNT |
| 409 | PAYLOAD_MISMATCH, STALE_SEQ |
| 422 | COMPILATION_FAILED |

Every error body is `{"error":"CODE"}`. A 400 neither enters history nor consumes
its sequence. Compilation failure consumes/caches the sequence: a failed start
creates the configured accounts with default-only rules; a failed update preserves
the previous ruleset. Identical duplicates return the original status and body.

The queue waits 1500 ms for a missing position in official nights, using monotonic
wall time rather than event timestamps. Already buffered requests share elapsed
waiting time across multiple missing positions; late skipped positions are stale.
An admitted event remains owned by the session after an HTTP caller disconnects,
so cancellation cannot strand a pending slot or cause duplicate money effects.
Compilation runs only at start/update, with a 5.5-second ceiling reduced by time
already spent queued, reserving response overhead within the 8-second limit.

## Explicit aggregation assumption

The supplied documents do not specify how conflicting matched outcomes combine or
whether repeated reasons are retained. The team explicitly authorized continuing
with **DECLINE > HOLD > APPROVE**, and **unique reasons in evaluation order**.
Priority, ID tie-breaking, enabled flags and stop semantics apply before aggregation.
A default applies only when no rule matches; freeze requires a final DECLINE and a
matched DECLINE rule that requests freezing.

Configuration, captured when the process starts:

| Variable | Default | Accepted values |
|---|---|---|
| PORT | 8000 | host's listening port |
| RULE_DECISION_POLICY | strongest | strongest, first, last |
| RULE_REASON_POLICY | unique | unique, all |

The alternatives exist for an official clarification, not score tuning. Do not
change code, configuration or deployment after the deadline. `.env.example`
documents these variables; the app reads the process environment, not an `.env`
file automatically. No runtime API key is needed.

## Testing

Obtain the official files from the team's authorized ZIP and keep them outside Git.
Do not alter the fixture or its expected responses.

```sh
python -m pytest -q
python scripts/verify.py --fixture /absolute/path/Night_Watch_Night_0.json --report-dir reports
```

The second command starts and stops a fresh local service itself. For a separately
started fresh local service:

```sh
python scripts/replay.py /absolute/path/Night_Watch_Night_0.json --url http://127.0.0.1:8000 --report reports/night0.json
```

The replay respects wave `[4,3]`, checks every expected graded field with strict
JSON types, and separately checks explanation presence, decision and rule IDs.
Explanation wording is not compared verbatim. `docs/verification.md` records the
final test count, measured latencies, source revision and any environment limitations.
No hidden tests were accessed, and no score or universal paraphrase correctness
is claimed.

## Docker and submission

See [deployment instructions](docs/deployment.md) for exact build/run commands,
health checks and the outstanding public-HTTPS submission fields. Docker is absent
in the development environment, so the container build/run remains a team check;
the pinned image tag and digest were verified against Docker's registry.

The build window ends **10 December 2026, 22:00 Asia/Dhaka**. No commits, pushes or
redeployments after that time. The technical statement asks for availability through
12 December; the general rulebook requires unchanged availability through
**14 December 2026, 22:00 Asia/Dhaka**, so plan for the longer period.

## Credits and AI disclosure

**ChatGPT** was disclosed by the baseline implementation. **OpenAI Codex / ChatGPT Work** assisted
with specification review, implementation, testing and documentation. **Claude**
performed the team's independent read-only technical audit; it is not credited with
implementing these fixes. Codex reproduced and checked the supplied findings against
the official specifications before changing the compiler. No runtime model/API was
invoked and no project implementation was imported. The team must add any tools it used outside
this session. Every member should be able to explain the actual submitted code.

Runtime: Python, FastAPI, Starlette, Uvicorn, Pydantic and their pinned dependencies.
Testing: pytest and HTTPX; formatting: Black. See the [full credits](docs/credits.md)
for every installed dependency, version and upstream link. The organizer PDFs and
Night 0 were local specification/replay inputs only, not committed datasets.

## Known limits

- The English compiler is deterministic and has finite tested semantic aliases.
  Unseen paraphrases can still fail or be misinterpreted; unsupported syntax returns
  the specified 422. Tested grammar/keyword coverage is not proof of arbitrary
  English or hidden-test correctness. There is no external-model fallback.
- State and caches are in memory and retained for the process lifetime. Restart,
  multiple workers/replicas, autoscaling or host sleep can invalidate a night.
- No Participant Guidelines were present in the current official ZIP or found on
  the official event page/portal; the team confirmed it has no additional copy.
- There is no verified public URL, deployed commit or submitted video yet.
