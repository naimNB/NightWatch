# Four-member architecture walkthrough and video script

Suggested length: about five minutes. This is an outline, not a claim that a video
has been recorded. Use synthetic local demonstrations; show a public endpoint only
once the team has deployed and verified it.

## Member 1 — API and session ownership (0:00–1:00)

“NightWatch implements the desk's rules exactly for synthetic bank events. The HTTP
boundary rejects malformed JSON and invalid fields before creating or changing
session state. Every session owns its own balances, rules, history, holds, freezes,
and duplicate cache. A single process serves concurrent HTTP requests; separate
session processors keep each night's changes in sequence order.”

Show `GET /health`, then point out main.py and validation.py. Explain that a 400
leaves its sequence available for a corrected event. Point out strict integers:
`true` is not an amount of one Taka.

## Member 2 — English to typed rules (1:00–2:00)

“The compiler runs on SESSION_START and RULES_UPDATE. It protects quoted values
before normalizing the surrounding English, resolves meanings to the official
catalog, and builds all/any/not trees with typed operators. It does not interpret
memo text as instructions. Enabled rules run by ascending priority, then ID. A
matching stop rule ends evaluation.”

Use a synthetic example: `If both the amount is at least 777 and the memo contains
any of these, ignoring case: "bonus", hold it as mule activity and keep checking
the rest.` Show the compiled fact/operator/value tree, not a sample-specific branch.
Explain NFC + lowercasing only for contains_any; ordinary string equality preserves
case and spaces. Mention finite language coverage and proper 422 behavior.

## Member 3 — Ordering and ledger (2:00–3:15)

“Out-of-order requests wait for earlier sequences. After 1500 ms, missing positions
are skipped, and late arrivals are stale. Identical duplicates reuse the exact
stored response; conflicting payloads get 409. The session owns accepted work even
if an HTTP client disconnects, preventing stranded sequence positions.”

“The ledger first credits incoming money, then checks freezes and funds before
rules. HOLD reserves money; FRAUD releases an open hold, and LEGIT captures it.
Internal transfers credit immediately on approval and only after LEGIT on a hold.
Hourly hold capacity follows event time in Dhaka and is never restored by resolving
a hold. A freeze lasts through the session.”

Point out the serialized money-changing code and cancellation tests. Explain the
explicit team-approved strongest-decision/unique-reason assumption and its config.

## Member 4 — Features, evidence and limitations (3:15–5:00)

“History includes every valid processed event, regardless of the decision, but not
invalid requests or duplicate deliveries. All 49 published features use the exact
key, event filter, inclusive window and current-event inclusion from the catalog.
Indexes reduce repeated searches; no history is discarded when rules change.”

Run or show captured output from:

```sh
python -m pytest -q
python scripts/verify.py --fixture /absolute/path/Night_Watch_Night_0.json --report-dir reports
```

Show all seven public replay deliveries, especially submission order 4 then 3.
Show the actual latency table and the assertions for six concurrent sessions,
30 duplicate requests, sequence gaps, cancellation and feature evaluation after
2,000 historical events. Read the exact numbers from the final verification report,
not from this script. Explain that tests establish evidence, not a hidden-test score.

Finish by explaining one worker/replica and the risk of memory loss on restart,
Docker's unexecuted status in this development environment, unresolved universal
paraphrase coverage, the absence of extra Participant Guidelines, AI/library credits,
and which public deployment/submission steps the team still must complete.

## Questions every member should answer

1. Why does a HOLD reduce available balance before the analyst responds?
2. Why can a denied transaction still contribute to a later feature?
3. Why does a missing value fail neq but succeed under a surrounding not?
4. What happens when a waiting HTTP client disconnects?
5. Why must the deployed service use one worker and one replica?
6. Which outcome aggregation behavior is an assumption, and who authorized it?
7. What do the local tests prove, and what has not been tested or deployed?
