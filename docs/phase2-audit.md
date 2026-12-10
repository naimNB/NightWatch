# Phase 2 — independent audit remediation and final candidate

**Executive verdict: READY TO DEPLOY as a verified code candidate.** The team must
still build/test the Docker image and approve public deployment. This is not a claim
of an already tested container, public service, submission, or guaranteed hidden score.

Recommended branch: [fix/compiler-correctness](https://github.com/naimNB/NightWatch/tree/fix/compiler-correctness).
Verified code commit: `4a82f5f41010285e6740afa2f5226adb31df43e3`. The subsequent documentation-only commit records this
report; the exported report identifies its exact final pushed SHA. The previous branch
and revision `feat/competition-ready` / `c2eef992fb436fc656aae7fa40c35bf41e40250e` remain
preserved for rollback. No merge, deployment or submission was performed.

## Sources and scope

The original locally retained Problem Statement (PS, all 17 pages), Rule Language
(RL, all 16 pages), unchanged Night 0 and previously reviewed official general rulebook
remain authoritative. The sections below were re-read for this audit. The team supplied
Claude's findings F-01–F-10 in its Phase 2 request; no separate audit attachment was
located, so the reproduced counterexamples and that finding summary are the audit inputs.
No additional clarification was needed. Organizer materials remain outside Git.

Only **app/compiler.py** changed at runtime: 51 added and 19 removed lines. No change
was made to the ledger, session engine, indexing, schema validation, dependencies or
Dockerfile. Existing aggregation settings and behavior are preserved.

## Findings F-01 through F-10

| Finding | Revised assessment and action | Authoritative support |
|---|---|---|
| F-01 — OR becomes AND | Confirmed. Comma/semicolon plus OR lost the connective and became all. Preserve the explicit OR and compile any. Plain homogeneous OR is also supported; explicit nested groups and comma AND lists retain their semantics. | RL §1.3 all/any; §1.7 free wording and explicit grouping, p. 7. No arbitrary precedence is introduced. |
| F-02 — lost compound conditions | Confirmed. An unpunctuated OR could become counterparty.is_new gte 5000; other known built-ins and verbal features could steal the comparison. Check compound structure before both known and unknown fact resolution and verb fallback. "But" is not a published grouping form and now fails compilation rather than silently losing a condition. | RL §1.7 grouping and nothing-extra conventions; §1.8 compilation failure. |
| F-03 — inline negated comparisons | Reproduced, but those forms are not official NOT wording. Reject "is not at least/more than/less than" rather than invent inverse comparisons. The prescribed "it is not the case that" retains exact NOT semantics, including missing and wrong-type facts. | RL §1.7 Not and missing; §1.4 strict missing semantics. |
| F-04 — known fact becomes unknown under NOT | Reject malformed inline-negative expressions before they can become unknown facts; preserve complete compound children under outer NOT. Genuine unknown keywords still compile as missing, support is_missing, and become true under NOT of a false leaf. Claude's blanket unknown-fact rejection is explicitly not adopted. | RL §1.4 missing/null rules; §1.6 item 5; §1.7 prescribed NOT. |
| F-05 — non-monotonic timestamps | No fix. Such inputs violate the documented workload guarantee; index redesign or new validation would be unjustified. | PS §7.2: timestamps strictly increase with seq. |
| F-06 — MFS cash-out device grouping | No fix. Keep the specified TRANSFER/MFS_CASHOUT feature types. MFS_CASHOUT has no documented device_id, so a current missing key means missing and a past missing key never counts. Do not add a field or remove a feature type. | PS §7.3–7.4 event schema; RL §1.6 item 3; §2 f.dev_big_60m, p. 12. |
| F-07 — declined history | Existing behavior is required. Retain every valid processed non-duplicate event regardless of decision. | RL §1.6 items 1–2, p. 6. |
| F-08 — analyst FRAUD verdict | Existing behavior is required. A FRAUD verdict on a processed transfer marks its payee regardless of prior decision; money changes only for an eligible open hold. | PS §10.4, p. 14. |
| F-09 — background compile thread | Deferred as requested. No reproduced violation under documented workloads. Existing bounded wait, queue budget, pure compilation and late-result regression remain. Python cancellation does not forcibly terminate a running thread; this residual theoretical resource concern is not concealed. | PS §12 response budget; RL §1.8 failure handling. |
| F-10 — account ownership | Existing ownership validation agrees with the schema: money account_id is always the event customer's account. No change. Existing wrong-owner/no-state-change test passes. | PS §7.4 account_id definition; §8.4 INVALID_FIELD. |

The official desk excludes bare mixed "A and B or C". A further reproduced robustness
issue was that these ambiguous forms could be accepted using an accidental parse.
They now fail compilation. This is defensive handling of out-of-contract text, not a
new interpretation of valid rules. Additional supported counterexamples extend F-02
to balance/hour built-ins and verbal login/SIM features joined by OR. They share the
same structural fix; they are not presented as dozens of distinct bugs.

## Independent before-and-after evidence

The final new test file was copied unchanged into a separate archive of the exact
baseline commit and run there. No baseline source was modified. Exact compiled trees,
truth values and real transaction decisions provide independent assertions.

| Run | Result |
|---|---|
| Original existing suite at c2eef99 | 619 passed, 1 upstream warning, 2.56 s |
| Same 96 new tests at c2eef99 | 59 failed, 37 passed, 1 upstream warning, 0.68 s |
| Same 96 new tests in candidate | 96 passed as part of final suite |
| Final complete candidate suite | **715 passed**, 1 upstream warning, **2.63 s** |

Every previously failing new test passes; none of the original 619 assertions was
weakened or changed. A machine-readable per-test comparison, both test outputs and
JUnit reports are exported with the handoff. The warning is Starlette's deprecated
HTTPX TestClient adapter, not a failed test or new dependency requirement.

New tests cover OR punctuation, bare homogeneous conjunctions, amount boundaries
4999/5000/5001, all 10 operators, literal "or more/or less", wrong types, genuine
unknowns, missing under NOT, nested groups, quoted logical words and Unicode,
verbal features, and resulting HOLD/APPROVE decisions with duplicate retries.
Malformed starts/updates exercise default-only start, previous-rule preservation,
sequence consumption and repeated cached 422 responses through the actual engine.
Existing tests recheck all 49 features, 8 built-ins, 36 event fields, 15 schemas,
priority/stop/default behavior, ledger and concurrency.

Actual final commands (shown with `python` standing for the absolute isolated
interpreter used in the candidate checkout; fixture recovered from the previous workspace):

```sh
python -m pytest -q --junitxml=../../outputs/phase2/verification/tests.xml
python -m pip check
python -m black --check app tests scripts
python scripts/verify.py --fixture ../official/problem_set/Night_Watch_Night_0.json --report-dir ../../outputs/phase2/verification
git diff --check
```

The HTTP command was invoked from the task root with equivalent full relative paths:
`work/venv/bin/python work/NightWatch/scripts/verify.py --fixture work/official/problem_set/Night_Watch_Night_0.json --report-dir outputs/phase2/verification`.
No broken requirements were found; all 19 Python files passed the formatting check;
Git whitespace checks passed. The test runner used the absolute isolated interpreter.

## Night 0 and live HTTP verification

Run recorded at **2026-12-10T13:55:33.673714+00:00**. Fresh process readiness: **259.184 ms**,
HTTP 200, exactly `{"status":"ok"}`. Official expected output was unchanged.
All statuses and graded fields matched; explanation checks passed separately.
The official out-of-order wave was submitted in order 4 then 3.

| Delivery | Seq | Event | HTTP | Latency ms | Result |
|---|---|---|---|---|---|
| 1 | 1 | SESSION_START | 200 | 27.809 | PASS |
| 2 | 2 | LOGIN | 200 | 1.522 | PASS |
| 3 | 3 | LOGIN | 200 | 2.690 | PASS |
| 4 | 4 | SIM_SWAP | 200 | 28.569 | PASS |
| 5 | 5 | RULES_UPDATE | 200 | 3.987 | PASS |
| 6 | 6 | TRANSFER | 200 | 1.579 | PASS |
| 7 | 7 | SESSION_END | 200 | 1.222 | PASS |

All **7/7** deliveries passed. Detailed actual bodies and empty differences are in
night0.json. No fixture-derived runtime logic or hardcoded answer was introduced.

| Scenario | Requests | Median ms | P95 ms | Max ms |
|---|---|---|---|---|
| normal | 17 | 2.116 | 4.964 | 5.741 |
| concurrent_180 | 180 | 240.550 | 432.598 | 446.815 |
| duplicate_30 | 30 | 122.163 | 170.026 | 188.017 |
| gap_wave_30 | 30 | 1585.058 | 1699.465 | 1703.767 |
| history_seed_2000 | 2000 | 1.578 | 3.614 | 5.854 |
| compile_49_features | 1 | 8.476 | 8.476 | 8.476 |
| history_feature_burst_30 | 30 | 371.153 | 381.533 | 383.032 |

All HTTP assertions passed: 180 simultaneous deliveries across six isolated sessions,
30 identical duplicate deliveries causing one debit, conflicting duplicate 409,
30 sparse sequence requests sharing the real 1500 ms gap wait, stale rejection,
invalid-400/same-sequence retry, 49-feature evaluation after 2,000 historical events,
and an abandoned HTTP waiter followed by successful processing/retry. The maximum
measured request was **1703.767 ms**. These are actual local observations, not a
hosting performance guarantee or a promise for unbounded workloads.

## Exact modified files

- app/compiler.py — preserve connective structure and protect atomic resolution.
- tests/test_compiler_audit.py — 96 independent regression cases.
- README.md — candidate results, branch and accurate AI disclosure.
- docs/credits.md — ChatGPT, OpenAI Codex / ChatGPT Work, and Claude audit roles.
- docs/coverage.md — Phase 2 requirement coverage addendum.
- docs/deployment.md — candidate branch, fresh-container/custom-PORT checks, rollback.
- docs/phase2-audit.md — this report and the recorded verification evidence.

## Docker and deployment readiness

Docker and Podman are unavailable in this environment. No installation or environment
modification was attempted, and no container result is claimed. The existing pinned
image, dependencies, non-root UID 10001, PORT-aware health check and single-worker
command were reviewed and preserved. Local process startup and health were verified.

[deployment.md](deployment.md) contains exact build/run/check commands, including a
fresh test container on internal PORT 8087, exact health JSON, UID and process checks,
and the unchanged Night 0 replay. The exported report additionally supplies commands
pinned to the final pushed commit. Verify Docker first, then use a fresh instance for
any approved public deployment. No public URL, deployed SHA or public health endpoint
exists from this work. Do not confuse a Git push with deployment or submission.

## Limitations, compliance and remaining team actions

- The compiler is deterministic with finite tested language coverage. Arbitrary English
  and hidden-test correctness remain unproven; there is no promised evaluation score.
- Preserve the team-approved DECLINE > HOLD > APPROVE aggregation and unique reasons
  in evaluation order, with priority/ID and stop semantics. Environment overrides remain.
- Unknown keywords remain missing. No new feature, fraud policy, field, dependency,
  external model, paid API, or runtime fallback was introduced.
- State is in memory. Deploy one worker and one replica, always on, without automatic
  redeploys, scale-to-zero or rolling replacement. Restart loses evaluation state.
- Genuine Git history and the baseline branch are preserved. Verified commits/pushes
  occur within the competition window. No official materials, credentials, temporary
  artifacts or verification outputs are committed. No grader/hidden-test access.
- ChatGPT is credited for the baseline, OpenAI Codex / ChatGPT Work for implementation
  and verification, and Claude for the team's read-only independent audit. Existing
  third-party dependency credits remain. No claim that Claude implemented the fixes.
- No team contact, main merge, public deployment or submission was performed.
- Participant Guidelines remain unavailable; no unsupported rule is attributed to them.
- Team actions: run Docker verification, approve and deploy the final candidate, verify
  public HTTPS health, record the actual deployed SHA, record/upload the four-person
  video and submit the actual URL/repository/SHA/video before the deadline.
- Stop commits, pushes and redeployments at **10 December 2026, 22:00 Asia/Dhaka**.
  Keep the approved deployment unchanged and available conservatively through
  **14 December 2026, 22:00 Asia/Dhaka**. Do not perform even a rollback after the lock.

## Recommended candidate and rollback

Use the verified `fix/compiler-correctness` candidate rather than the baseline with
reproduced silent miscompilations. The code revision is `4a82f5f41010285e6740afa2f5226adb31df43e3`; the final report commit
only adds documentation. The prior candidate remains available at full SHA
`c2eef992fb436fc656aae7fa40c35bf41e40250e` and its unchanged branch. If Docker validation
reveals a blocking environment problem before the lock, compare/rebuild the baseline
in a detached worktree using deployment.md, without resetting either branch or rewriting
history. Rollback/replacement cannot recover in-memory sessions and requires approval
for an existing deployment. No rollback or public deployment was performed here.
