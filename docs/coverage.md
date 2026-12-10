# Requirements coverage and competition compliance

Reviewed: all 17 Problem Statement pages, all 16 Rule Language pages, every Night 0
delivery and expected response, and all 10 general-rulebook pages. Selected dense
language/pipeline pages were also rendered and visually checked. The current ZIP
linked by the official portal matches the supplied local files and contains no
Participant Guidelines. The team confirmed it has no additional guidelines or
aggregation clarification. Organizer files remain outside Git.

Sources: [official event page](https://csefest.ruet.ac.bd/events/hackathon),
[linked contest portal](https://ruetcsefest2k27.xyz/), and
[general rulebook](https://csefest.ruet.ac.bd/media/documents/2026-12/968f6c68-e94f-43de-a58d-06efd47c7ff7.pdf).
PS means Problem Statement; RL means Rule Language. “Verified” means the named
local tests passed, not that hidden tests or all possible English have been proven.

## Technical coverage

| Requirement / source | Implementation | Evidence and limits |
|---|---|---|
| GET /health 200 exact body; synchronous POST /decide; PS 5 | main.py | test_engine; fresh-process HTTP health/replay |
| All 15 types and required/nested fields; PS 7 | validation.py | test_event_schemas covers every required path absent/null/wrong type |
| Amount/sequence/ref integer types; booleans distinct | validation.py | test_validation, test_event_schemas |
| Enums, dates, +06:00 whole-second timestamps, receipt order | validation.py | Invalid enum/calendar/format tests; future first-seen and reversed-night checks |
| Optional memo, required nullable first_seen | validation.py | Missing/null/type tests |
| Unknown extra fields ignored | project() | Extra rail cannot create internal credit; login amount excluded from history |
| All six 400 codes, both 409 codes, 422 | main/validation/engine | Schema/ordering tests and live HTTP error assertions |
| Invalid 400 no state/history/sequence consumption | check before admission | Invalid retry, unknown-account and owner tests |
| Session isolation; PS 6 | Engine -> Session | Six HTTP sessions reuse identifiers without shared balances |
| Sequence order; out-of-order waves | Session.run | Reverse/shuffled bursts and official [4,3] wave |
| 1500 ms missing-position timeout and late rejection | monotonic queue deadlines | Sparse 30-request HTTP gap wave, stale retry and idle-gap tests |
| Cached identical duplicates, conflicting payload rejection | cache + shared pending Future | 30 duplicates, pending conflict, post-update original response |
| Cancellation and pending cleanup | session-owned task; shielded waiters | Cancelled direct/HTTP waiters, duplicate caller cancellation, empty pending check |
| Atomic ledger and no double spending | one serialized task per session | Burst exhausts exact balance; one credit per approved debit |
| English outcome-first/last, paraphrases, literal protection | compiler.py | test_compiler; all catalog meanings; quoted Bangla, punctuation and instruction-like text |
| all/any/not, empty lists/groups, depth five | compiler.py + rules.py | Explicit nesting; 250 generated trees checked against independent boolean oracles |
| All 10 operators, strict types, missing semantics | rules.match | test_operators; negative/large integers and mismatched booleans |
| Unicode NFC + lowercasing for contains_any only | rules.match | Composed/decomposed Unicode, Bangla, empty string, sharp-s lower/casefold distinction |
| Published enum paraphrases; exact open strings | compiler.py | Rails/segments/age-band/card modes; no trim/case conversion of quoted values |
| Unknown keywords/windows/groupings/filters are missing | finite feature resolver | Undefined variants do not borrow known features |
| Priority and ID order, enabled rules, stop, defaults | compile_rules + pipeline | Disabled/unreached fact projection, stop nonmatch/match, policy tests |
| Compile only start/update; replace rules; RL 1.8 | Session.process | Cached failed start/default-only; failed update preserves old rules |
| Compilation time bounded and late result cannot apply | queue-aware 5.5 s max budget | Timeout and exhausted-budget regression tests; live 49-feature compilation measurement |
| All built-ins/features; RL 1.5–1.6, 2 | features.py | 49-feature independent audit below; 8 built-ins and 36 event fields tested |
| History contains valid processed events regardless of decision | append after processing | Decline/credit/pre-update history; no duplicate/invalid history |
| Inclusive windows, keys, filters, current inclusion, missing | HistoryIndex and fact() | Independent boundaries and indexed/plain equivalence for every feature |
| Facts only from enabled-rule references; PS 8.2 | precomputed fact_names | Stop does not hide required facts; disabled/unused/event fields absent |
| Money explanation and plain non-money ACK | explain()/ack() | Replay plus synthetic pipeline tests; explanations checked separately |
| Incoming -> freeze -> funds -> rules -> capacity -> freeze -> effects; PS 10.2 | engine.py | test_ledger verifies bypasses, reason codes, actions and balances |
| Internal immediate/deferred credits; hold release/capture | ledger + holds | Eligible/ineligible/repeated/conflicting verdict tests; no double credit/release |
| Fraud payees regardless of prior transfer decision | fraud set | Declined transfer then FRAUD and subsequent rule evaluation |
| Permanent freezes; incoming to frozen accounts | frozen set + incoming-first | Subsequent outflow denied; salary/remittance still credit |
| Dhaka-hour capacity, only final HOLD counts, no restoration | used counter | Hour boundary and post-resolution capacity override tests |
| Nine dimensions and Taka scoring; PS 11 | exact specified mechanics | No extra fraud decisions or decline-maximizing heuristic |
| 90 s readiness, 8 s replies, ~30-request bursts; PS 12 | local service | Actual fresh-process/HTTP measurements in verification.md; not a host guarantee |
| Dependency/startup/container preparation | pinned requirements/Dockerfile | pip check; local startup; registry digest verified; Docker execution unavailable |
| Stable HTTPS and unchanged availability | deployment.md | Team requested instructions only; public deployment remains outstanding |

## Explicit interpretations

1. **Authorized by the team:** strongest matched decision (DECLINE > HOLD > APPROVE),
   unique reasons in evaluation order. `RULE_DECISION_POLICY` and `RULE_REASON_POLICY`
   make it configurable. Priority/ID and stop are respected first. No official
   clarification was found, so this is not represented as a quoted organizer rule.
2. Use the longer unchanged-availability period: 14 December 22:00 +06:00.
3. Execution ignores extra fields, but full JSON participates in duplicate identity.
   Thus an altered extra field is a different payload. Object-key order is ignored.
4. A request already buffered has waited for all missing lower positions; its gap
   budget does not restart for each hole. This avoids serial 1500 ms waits exceeding
   the 8-second response limit in a sparse wave.
5. Admitted work survives a disconnected caller. This ensures deterministic retries;
   no claim is made that a network-lost response was received by the grader.

## Competition compliance

| Rule / deliverable | Status |
|---|---|
| Preserve repository and genuine history | Original checkout untouched; branch descends from baseline 6b928377 |
| Develop within build window; meaningful commits | New commits dated during 10 Dec 18:00–22:00 +06; no backdating |
| No imported project implementation or hardcoded official answers | Service never reads fixture; independent synthetic tests; no hidden-test access |
| AI disclosure | Baseline ChatGPT disclosure retained; OpenAI Codex revision disclosed |
| Third-party credits | docs/credits.md lists runtime, test and formatting dependencies |
| No credentials or organizer materials committed | Narrow file review and Docker context; external fixture/report paths |
| No competing-team contact or unauthorized assistance | No messages sent to other teams or organizers |
| Team must understand code | Formatted source and four-member demo/walkthrough prepared |
| No main merge, deployment or submission without approval | None performed; team chose Docker instructions only |
| No post-deadline commit/push/redeploy | Work pushed before deadline; team must keep final deployment unchanged |
| Public URL, deployed SHA, public health, video | Still require team hosting/recording/submission; never fabricated |
| Missing Participant Guidelines | Searched official release/portal; team confirmed none available |

## Baseline and verification provenance

Baseline: `6b928377a0589b98b84c38041b5bc248e2870ee8`. Initial test collection failed
because FastAPI was absent. After isolated dependency installation, all six baseline
tests passed and Night 0 passed 7/7 on a fresh API. Later runs expanded the suite;
actual final counts, measurements, defects and remaining limits are in verification.md.

## Per-feature audit (all 49)

Each row has compiler-meaning tests, window/grouping/current-event tests and indexed/plain-history equivalence checks. Last-value rows separately test that a missing latest value does not fall back to an older event. The current grouping key being absent always yields missing.

| Feature | Group key | Events | Window (min) | Aggregate/value | Current | Filter | Empty |
|---|---|---|---|---|---|---|---|
| f.agents_90m | account_id | MFS_CASHOUT | 90 | distinct: agent_id | yes | none | 0 |
| f.bills_20m | account_id | BILL_PAY | 20 | count: amount | no | none | 0 |
| f.card_30m | card_id | CARD_TXN | 30 | count: amount | no | none | 0 |
| f.card_cnt_5m | card_id | CARD_TXN | 5 | count: amount | no | none | 0 |
| f.card_count_10m | card_id | CARD_TXN | 10 | count: amount | no | none | 0 |
| f.card_max_120m | card_id | CARD_TXN | 120 | max: amount | yes | none | missing |
| f.card_max_30m | card_id | CARD_TXN | 30 | max: amount | no | none | missing |
| f.card_txn_15m | card_id | CARD_TXN | 15 | count: amount | no | none | 0 |
| f.cash_count_60m | customer.id | MFS_CASHOUT | 60 | count: amount | no | none | 0 |
| f.cash_max_45m | account_id | MFS_CASHOUT | 45 | max: amount | no | none | missing |
| f.cashouts_10m | account_id | MFS_CASHOUT | 10 | count: amount | no | none | 0 |
| f.cp_senders_30m | counterparty.account_id | TRANSFER | 30 | distinct: account_id | yes | none | 0 |
| f.cust_amt_60m | customer.id | LOGIN, TRANSFER | 60 | sum: amount | no | none | 0 |
| f.dev_big_60m | device_id | MFS_CASHOUT, TRANSFER | 60 | count: amount | no | amount >= 10000 | 0 |
| f.dev_fail_30m | device_id | LOGIN | 30 | count: amount | no | success = false | 0 |
| f.dev_people_60m | device_id | LOGIN, TRANSFER | 60 | distinct: customer.id | no | none | 0 |
| f.devices_60m | customer.id | LOGIN | 60 | distinct: device_id | no | none | 0 |
| f.failed_25m | customer.id | LOGIN | 25 | count: amount | no | success = false | 0 |
| f.failed_logins_20m | customer.id | LOGIN | 20 | count: amount | no | success = false | 0 |
| f.failed_logins_30m | customer.id | LOGIN | 30 | count: amount | no | success = false | 0 |
| f.failed_logins_45m | customer.id | LOGIN | 45 | count: amount | no | success = false | 0 |
| f.failed_logins_60m | customer.id | LOGIN | 60 | count: amount | no | success = false | 0 |
| f.last_memo | account_id | TRANSFER | all earlier | last: memo | no | none | missing |
| f.last_out_memo | account_id | MFS_CASHOUT, TRANSFER | all earlier | last: memo | no | none | missing |
| f.last_reset_method | customer.id | PASSWORD_RESET | all earlier | last: method | no | none | missing |
| f.mins_since_device_change | customer.id | DEVICE_CHANGE | all earlier | minutes: amount | no | none | missing |
| f.mins_since_fail | customer.id | LOGIN | all earlier | minutes: amount | no | success = false | missing |
| f.mins_since_login | customer.id | LOGIN | all earlier | minutes: amount | no | success = true | missing |
| f.mins_since_out | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | all earlier | minutes: amount | no | none | missing |
| f.mins_since_reset | customer.id | PASSWORD_RESET | all earlier | minutes: amount | no | none | missing |
| f.mins_since_sim_swap | customer.id | SIM_SWAP | all earlier | minutes: amount | no | none | missing |
| f.new_device | customer.id | DEVICE_CHANGE | all earlier | last: new_device_id | no | none | missing |
| f.out_cnt_60m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 60 | count: amount | no | none | 0 |
| f.out_count_10m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 10 | count: amount | no | none | 0 |
| f.out_count_15m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 15 | count: amount | no | none | 0 |
| f.out_count_20m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 20 | count: amount | no | none | 0 |
| f.out_count_25m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 25 | count: amount | no | none | 0 |
| f.out_count_30m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 30 | count: amount | no | none | 0 |
| f.out_new_sum_90m | account_id | TRANSFER | 90 | sum: amount | no | first_seen missing/null | 0 |
| f.out_sum_30m_inc | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 30 | sum: amount | yes | none | 0 |
| f.out_sum_15m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 15 | sum: amount | no | none | 0 |
| f.out_sum_30m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 30 | sum: amount | no | none | 0 |
| f.out_sum_60m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 60 | sum: amount | no | none | 0 |
| f.out_sum_90m | account_id | BILL_PAY, CARD_TXN, MFS_CASHOUT, TRANSFER | 90 | sum: amount | no | none | 0 |
| f.payers_60m | counterparty.account_id | TRANSFER | 60 | distinct: account_id | no | none | 0 |
| f.senders_15m | counterparty.account_id | TRANSFER | 15 | distinct: account_id | yes | none | 0 |
| f.senders_to_cp_60m | counterparty.account_id | TRANSFER | 60 | distinct: account_id | yes | none | 0 |
| f.small_card_10m | card_id | CARD_TXN | 10 | count: amount | no | amount <= 100 | 0 |
| f.tr_max_60m | account_id | TRANSFER | 60 | max: amount | no | none | missing |

Built-ins tested: `account.balance`, `counterparty.confirmed_fraud`, `counterparty.first_seen_days`, `counterparty.is_new`, `counterparty.mins_since_beneficiary_add`, `txn.amount_pct_of_monthly_avg`, `txn.geo_is_home`, `txn.hour`.

Event fields tested (36): `event.account_id`, `event.agent_id`, `event.amount`, `event.beneficiary.account_id`, `event.beneficiary.bank`, `event.beneficiary.name`, `event.biller_category`, `event.card_id`, `event.counterparty.account_id`, `event.counterparty.bank`, `event.counterparty.first_seen`, `event.counterparty.name`, `event.customer.account_age_days`, `event.customer.age_band`, `event.customer.avg_monthly_out`, `event.customer.home_geo`, `event.customer.id`, `event.customer.last_active_days`, `event.customer.segment`, `event.device_id`, `event.entry_mode`, `event.geo`, `event.memo`, `event.merchant.category`, `event.merchant.country`, `event.merchant.id`, `event.method`, `event.new_device_id`, `event.old_device_id`, `event.rail`, `event.ref_seq`, `event.source`, `event.source_country`, `event.success`, `event.type`, `event.verdict`.


## Phase 2 compiler remediation

See [phase2-audit.md](phase2-audit.md) for findings F-01–F-10 and exact evidence.
The 619-test baseline is preserved; 96 independent tests add exact-tree, threshold,
missing/NOT, operator-composition, quoted-Unicode and real transaction checks.
Only app/compiler.py changed at runtime. History, ledger, session ordering, schema
validation and aggregation policies retain their verified behavior. The team-provided
Claude audit is credited as read-only review, with official specifications controlling
which recommendations were accepted.
