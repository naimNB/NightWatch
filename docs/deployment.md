# Docker preparation and submission handoff

The team requested Docker instructions only. Nothing has been deployed or submitted.
Docker/Podman is not installed in the verification environment; do not interpret the
local Uvicorn results as proof that the container has been built or run.

## Build the exact reviewed revision

On a machine with Docker, before 10 December 2026 at 22:00 Asia/Dhaka:

```sh
git clone https://github.com/naimNB/NightWatch.git
cd NightWatch
git switch fix/compiler-correctness
git rev-parse HEAD
# Record this full SHA; use it as the immutable image tag.
COMMIT_SHA=$(git rev-parse HEAD)
docker build --pull --tag "nightwatch:$COMMIT_SHA" .
docker run --detach --name nightwatch --restart unless-stopped \
  --publish 8000:8000 --env PORT=8000 \
  --env RULE_DECISION_POLICY=strongest --env RULE_REASON_POLICY=unique \
  "nightwatch:$COMMIT_SHA"
curl --fail --silent --show-error http://127.0.0.1:8000/health
docker inspect --format '{{json .State.Health}}' nightwatch
```

The expected health response is HTTP 200 with `{"status":"ok"}`. The Dockerfile
uses one Uvicorn worker, a non-root user, pinned dependencies, a pinned official
Python 3.14.4 slim image digest, and a health check that follows `PORT`.
The build context permits only runtime source and requirements; no `.env`, Git
history, tests, organizer ZIP/PDF/JSON files or generated reports are copied.

Run tests in a separate local/test instance; never replay a fixture into an active
evaluation instance. Keep exactly one persistent container/process and one replica.
Disable platform scale-to-zero, autoscaling, auto-deploy hooks, watch/reload modes,
rolling restarts and scheduled maintenance. A restart policy restores reachability
but cannot restore in-memory sessions. Monitor health without modifying state.

## Public HTTPS requirements

Use an existing always-on host with stable HTTPS termination (provider-managed TLS
or a configured reverse proxy). Point it to this one container's `PORT`. Ensure
`POST /decide` bodies pass through unchanged and upstream request timeouts exceed
8 seconds. Do not use localhost or an expiring tunnel as the submitted URL.
No provider account, hostname, payment or deployment was selected or authorized here.

After deployment approval and before the deadline, record and verify:

```sh
API_BASE_URL='https://your-stable-hostname.example'
curl --fail --silent --show-error "$API_BASE_URL/health"
```

The hostname above is a placeholder, not a deployed service. Retain the image and
configuration unchanged through **14 December 2026 at 22:00 +06:00**, the longer
availability period in the official general rulebook. Do not commit, push, change
configuration, rebuild/redeploy or submit after 10 December at 22:00 +06:00.

## Submission record — incomplete until team deployment

| Field | Status |
|---|---|
| Public HTTPS API base URL | Not deployed / team must supply |
| Repository | https://github.com/naimNB/NightWatch |
| Development branch | fix/compiler-correctness |
| Exact deployed commit SHA | None; record the reviewed SHA actually built and deployed |
| Verified public health endpoint | None; local health was verified only |
| Explanation video | Outline in docs/demo.md; team must record/upload |
| Official submission | Not performed; team approval and form completion required |

The official event page links the contest portal at https://ruetcsefest2k27.xyz/.
Use the submission form linked there; do not infer successful submission from a
repository push. The general rulebook is linked at
https://csefest.ruet.ac.bd/media/documents/2026-12/968f6c68-e94f-43de-a58d-06efd47c7ff7.pdf.


## Phase 2 container verification before public deployment

Docker was unavailable to the implementation agent. On the team's Docker machine,
use a fresh container and a non-default internal port to check PORT handling as well
as readiness. Set FIXTURE to the local, unchanged official Night 0 file. The replay
script needs the already documented development Python dependencies.

```sh
COMMIT_SHA=$(git rev-parse HEAD)
FIXTURE='/absolute/path/Night_Watch_Night_0.json'
docker build --pull --tag "nightwatch:$COMMIT_SHA" .
docker run --detach --name nightwatch-check --publish 18080:8087 \
  --env PORT=8087 --env RULE_DECISION_POLICY=strongest \
  --env RULE_REASON_POLICY=unique "nightwatch:$COMMIT_SHA"
# Wait for healthy; startup must finish within 90 seconds.
docker inspect --format '{{json .State.Health}}' nightwatch-check
curl --fail --silent --show-error http://127.0.0.1:18080/health
# Exact body must be {"status":"ok"}; no extra worker may be started.
docker exec nightwatch-check id -u
docker top nightwatch-check
python scripts/replay.py "$FIXTURE" --url http://127.0.0.1:18080 --report reports/docker-night0.json
# After inspecting all seven passes, remove this test-only container.
docker stop nightwatch-check
docker rm nightwatch-check
```

Expected UID is 10001. The process list must contain a single Uvicorn worker.
Use a fresh production container after the test; do not reuse a fixture-populated
instance for evaluation. Public deployment still requires team approval.

## Rollback before submission lock

The preserved baseline is `c2eef992fb436fc656aae7fa40c35bf41e40250e` on
`feat/competition-ready`. To build it without changing either branch:

```sh
git worktree add --detach ../NightWatch-baseline c2eef992fb436fc656aae7fa40c35bf41e40250e
docker build --pull --tag nightwatch:c2eef992fb436fc656aae7fa40c35bf41e40250e ../NightWatch-baseline
```

Selecting that image for an approved deployment is a pre-deadline team decision.
Neither candidate supports restoring in-memory sessions after replacement. Never
switch/redeploy after the competition lock, including as a purported rollback.
