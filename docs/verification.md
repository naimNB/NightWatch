# NightWatch final implementation and verification report

Team Epoch Zero • 10 December 2026 • branch feat/competition-ready

The requested implementation, verification and Docker preparation are complete.
The verified code revision is `a4d3370a2e8eba7d79d1ed578eb736b83492ca29`. The following documentation-only commit
records these results without changing that code. Final handoff revision is recorded
in the exported report and can be obtained with `git rev-parse HEAD`.

Repository: https://github.com/naimNB/NightWatch
Branch: https://github.com/naimNB/NightWatch/tree/feat/competition-ready
Baseline: `6b928377a0589b98b84c38041b5bc248e2870ee8`. The original checkout and genuine
history were preserved. There was no main merge, deployment or submission.

## Actual verification

Python 3.14.4. Final live run recorded at 2026-12-10T13:30:01.247505+00:00 UTC.
The following commands were executed from the task workspace (the virtual environment
is isolated from the original repository):

```sh
work/venv/bin/python -m pytest -q work/NightWatch/tests --junitxml=work/final-tests.xml
work/venv/bin/python work/NightWatch/scripts/verify.py --fixture work/official/problem_set/Night_Watch_Night_0.json --report-dir outputs/verification
work/venv/bin/python -m pip check
work/venv/bin/python -m black --check work/NightWatch/app work/NightWatch/tests work/NightWatch/scripts
```

Results: **619 passed in 2.61 seconds**, with one upstream Starlette warning about
the HTTPX TestClient adapter. No test failure. Dependency check: no broken requirements.
Formatting check: all 18 Python files unchanged. Git whitespace checks passed.
The live verification completed successfully with all assertions passing.

Initial baseline: six existing tests and all seven Night 0 deliveries passed after
installing dependencies. This did not establish feature completeness; the expanded
synthetic tests found the defects described below. No fixture expectation was changed.

## Official Night 0, every delivery

A fresh API process returned HTTP 200 and exact health JSON in **281.047 ms**.
All seven expected statuses and graded response fields matched with strict JSON types.
The concurrent wave was submitted in official order 4 then 3; results below are listed
by delivery number. The money explanation was checked separately for presence,
decision and matched-rule names and inspected for its balance, hold and fact wording.

| Delivery | Seq | Event | HTTP | Latency ms | Result |
|---|---|---|---|---|---|
| 1 | 1 | SESSION_START | 200 | 27.235 | PASS |
| 2 | 2 | LOGIN | 200 | 1.580 | PASS |
| 3 | 3 | LOGIN | 200 | 2.415 | PASS |
| 4 | 4 | SIM_SWAP | 200 | 27.904 | PASS |
| 5 | 5 | RULES_UPDATE | 200 | 3.873 | PASS |
| 6 | 6 | TRANSFER | 200 | 1.477 | PASS |
| 7 | 7 | SESSION_END | 200 | 1.075 | PASS |

No differences were found. The detailed exported JSON includes every actual response,
comparison outcome and explanation check; it is not part of the public Git repository.

## HTTP concurrency and latency

All measurements are local wall-clock HTTP round trips, in milliseconds. They are
measured observations on this machine, not a guarantee for an untested hosting service.
The slowest measured request was **1746.279 ms**, including
the real 1500 ms sequence-gap wait; this is below the 8-second target.

| Scenario | Requests | Median ms | P95 ms | Max ms |
|---|---|---|---|---|
| normal | 17 | 2.042 | 4.708 | 5.554 |
| concurrent_180 | 180 | 273.096 | 352.145 | 361.463 |
| duplicate_30 | 30 | 151.219 | 203.737 | 224.467 |
| gap_wave_30 | 30 | 1599.859 | 1739.135 | 1746.279 |
| history_seed_2000 | 2000 | 1.554 | 4.214 | 7.019 |
| compile_49_features | 1 | 7.893 | 7.893 | 7.893 |
| history_feature_burst_30 | 30 | 384.500 | 393.536 | 394.674 |

Verified assertions:

- 180 simultaneous deliveries across six isolated sessions; sequence-specific balances exact.
- 30 identical concurrent duplicates; one debit; conflicting duplicate 409.
- 30 sparse deliveries complete after a single elapsed gap budget; stale gap rejected.
- 400 invalid boolean amount followed by valid same sequence.
- 49 feature meanings compiled after 2000 historical events; 30 concurrent decisions verified.
- abandoned out-of-order HTTP waiter does not block later events or duplicate retry.

The 49-feature burst ran after 2,000 history events and checked all returned values.
An earlier unindexed run took up to 1546.83 ms for that feature burst; the final indexed
run took 394.674 ms. These are separate local runs,
not a controlled cross-machine benchmark. All 49 feature definitions also have independent
boundary/filter/grouping/current-event checks, including indexed/plain-history equivalence.

## Defects fixed

- Caller cancellation could strand a pending sequence. Shared session-owned processing
  now survives disconnected waiters and completes/caches admitted work exactly once.
- Repeated missing positions could restart gap waits. Buffered requests now share elapsed
  waiting time, with stale positions rejected and the interpretation documented.
- Extra/non-applicable fields could influence internal-transfer credits and history facts.
  Execution and history use a documented-field projection; full JSON remains duplicate identity.
- Non-standard JSON NaN/Infinity and boolean-as-integer values were insufficiently rejected.
  Strict parsing and exhaustive required/nested/nullable-field cases now enforce the contract.
- Cached dictionaries could be changed by a caller. Responses are copied defensively.
- English parsing could swallow a condition, flatten nested groups incorrectly, or borrow
  a similar feature with the wrong key/window/filter. Semantic resolution, protected quoted
  literals and generated truth-table composition tests address these defects.
- Feature evaluation repeatedly scanned unrelated history. Session indexes select matching
  key, event type and inclusive timestamps while preserving the full valid history.
- Compilation did not account for queue time. Its ceiling is now reduced by elapsed queue
  time; exhausted budgets return the specified cached 422, and late results cannot apply.
- Reproducibility and Docker packaging were incomplete. Runtime/test dependencies and image
  digest are pinned; the Docker context is restricted, health checks and non-root startup added.

## Requirements, assumptions and remaining limits

The complete requirement-to-implementation matrix and independent 49-feature audit are in
[coverage.md](coverage.md). It covers all 15 event schemas, 36 event-field keywords, 8 built-ins,
49 historical features, 10 operators, compilation failure behavior, sequence semantics,
ledger consequences, concurrency, nine scoring dimensions and competition obligations.
The compiler suite includes 250 generated expression trees checked against independent
truth-table expectations, plus published wording and deliberate mismatch/unknown cases.

The team authorized **DECLINE > HOLD > APPROVE**, unique reasons in evaluation order,
with priority/ID ordering and stop semantics. README documents the ambiguity and environment
configuration for alternate aggregation. Extra-field duplicate identity and shared elapsed
gap waiting are also explicit interpretations, not fabricated organizer clarifications.

The deterministic compiler has finite tested paraphrase coverage. Unseen English can fail
or be misinterpreted. There is no runtime model fallback, hidden-test access, guaranteed score,
or proof of every possible rule sentence. State is in memory; one worker/replica and an
always-on process are essential. Arbitrary unbounded workload latency is not guaranteed.

Both supplied PDFs (17 and 16 pages), all Night 0 deliveries, and the 10-page official general
rulebook were reviewed. The current official ZIP and portal did not supply separate Participant
Guidelines, and the team confirmed none are available. This remains a source limitation.

## Competition compliance and team action

- Genuine baseline history preserved; meaningful development commits were made within the
  10 December 18:00–22:00 Asia/Dhaka build window. No imported project implementation.
- No official problem materials, credentials or generated fixture reports were committed.
  The service never reads Night 0 and does not hardcode its answers or rule identifiers.
- No hidden tests, grader attacks, other-team contact or unauthorized human assistance.
- Baseline ChatGPT disclosure retained; OpenAI Codex disclosed for this revision. All actual
  runtime/testing/formatting packages and tools are credited in credits.md.
- Four-member architecture/video script prepared in demo.md. Team must record/upload the
  real demonstration and add any tools used outside this session to its disclosure.
- **Docker instructions only**, as requested. Docker/Podman is unavailable here, so the image
  was not built or run. The pinned official image tag/digest was checked with its registry;
  local dependency installation, startup and health were tested.
- Public HTTPS URL, exact deployed SHA and public health endpoint remain unfilled because
  deployment was excluded. Before a competition submission, the team must build/run Docker,
  approve deployment, verify public health, record the actual deployed revision and submit.
- No commits, pushes, configuration changes or redeployments after **10 December 22:00 +06**.
  Plan unchanged uptime until **14 December 22:00 +06**, the longer stated evaluation period.

Deployment commands and the honest submission-status table are in [deployment.md](deployment.md).
There is no implementation blocker requiring another clarification; hosting and the final
video/submission remain team actions outside the authorized Docker-only scope.

## Files changed from baseline

```text
A	.dockerignore
M	.env.example
M	.gitignore
M	Dockerfile
M	README.md
A	app/compiler.py
M	app/engine.py
M	app/features.py
M	app/main.py
M	app/rules.py
M	app/validation.py
A	docs/coverage.md
A	docs/credits.md
A	docs/demo.md
A	docs/deployment.md
M	requirements-dev.txt
M	requirements.txt
M	scripts/replay.py
A	scripts/verify.py
A	tests/feature_cases.py
A	tests/test_compiler.py
M	tests/test_engine.py
A	tests/test_event_schemas.py
A	tests/test_features.py
A	tests/test_ledger.py
A	tests/test_operators.py
A	tests/test_ordering.py
A	tests/test_validation.py
A	docs/verification.md
```

The exported handoff contains this report, coverage matrix, Docker instructions, video outline,
credits, exact source archive and machine-readable verification evidence. The source archive
excludes local organizer materials, virtual environments, logs and secrets.
