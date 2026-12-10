"""Fresh-process public replay and independently asserted local HTTP load checks.

Never points at a deployed service. The fixture and reports remain outside Git.
"""

import argparse
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import platform
import random
import socket
import statistics
import subprocess
import sys
import time
import httpx
from replay import replay, exact

BASE = datetime.fromisoformat("2026-12-10T22:00:00+06:00")
CUSTOMER = {
    "id": "C-local",
    "segment": "GENERAL",
    "age_band": "26-35",
    "account_age_days": 100,
    "last_active_days": 1,
    "avg_monthly_out": 1000,
    "home_geo": "Dhaka",
}


def event(sid, n, typ, **kw):
    ts = (BASE + timedelta(seconds=n)).isoformat()
    return dict(session_id=sid, seq=n, type=typ, ts=ts, received_at=ts, **kw)


def rule_set(items=()):
    return {
        "version": "synthetic",
        "default": {"decision": "APPROVE", "reason": "NONE"},
        "rules": list(items),
    }


def start(sid, balance=10000, items=()):
    return event(
        sid,
        1,
        "SESSION_START",
        config={
            "night_start": BASE.isoformat(),
            "night_end": (BASE + timedelta(hours=6)).isoformat(),
            "hold_capacity_per_hour": 5,
            "gap_timeout_ms": 1500,
            "accounts": [
                {"account_id": "A-local", "customer_id": "C-local", "balance": balance},
                {
                    "account_id": "A-destination",
                    "customer_id": "C-destination",
                    "balance": 0,
                },
            ],
            "rules": rule_set(items),
        },
    )


def transfer(sid, n, amount=7):
    return event(
        sid,
        n,
        "TRANSFER",
        customer=deepcopy(CUSTOMER),
        account_id="A-local",
        amount=amount,
        rail="INTERNAL",
        device_id="D-local",
        geo="Dhaka",
        counterparty={
            "account_id": "A-destination",
            "bank": "B",
            "name": "Payee",
            "first_seen": None,
        },
    )


def distribution(samples):
    values = sorted(samples)
    return {
        key: round(value, 3)
        for key, value in {
            "min_ms": values[0],
            "median_ms": statistics.median(values),
            "p95_ms": values[min(len(values) - 1, int(0.95 * (len(values) - 1)))],
            "p99_ms": values[min(len(values) - 1, int(0.99 * (len(values) - 1)))],
            "max_ms": values[-1],
        }.items()
    } | {"requests": len(values)}


async def verify(url, fixture, outdir):
    report = {
        "python": platform.python_version(),
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "checks": [],
    }
    if fixture:
        result = await replay(fixture, url, outdir / "night0.json")
        assert result["passed"] == result["total"], "public replay failed"
        report["night0"] = {"passed": result["passed"], "total": result["total"]}
    samples = {}
    async with httpx.AsyncClient(
        base_url=url,
        timeout=8,
        limits=httpx.Limits(max_connections=200, max_keepalive_connections=200),
    ) as c:

        async def send(e, group="normal", status=200):
            begin = time.perf_counter()
            r = await c.post("/decide", json=e)
            ms = (time.perf_counter() - begin) * 1000
            samples.setdefault(group, []).append(ms)
            assert ms < 8000
            assert r.status_code == status, (e["seq"], r.status_code, r.text)
            return r.json()

        # Six isolated sessions deliberately reuse the account/customer identifiers.
        for i in range(6):
            await send(start(f"load-{i}"))
        tasks = []
        for i in range(6):
            seqs = list(range(2, 32))
            random.Random(i).shuffle(seqs)
            tasks.extend((f"load-{i}", n) for n in seqs)
        results = await asyncio.gather(
            *(send(transfer(sid, n), "concurrent_180") for sid, n in tasks)
        )
        for (_, n), r in zip(tasks, results):
            assert r["decision"] == "APPROVE" and r["balance_after"] == 10000 - 7 * (
                n - 1
            )
        report["checks"].append(
            "180 simultaneous deliveries across six isolated sessions; sequence-specific balances exact"
        )
        # Same-sequence burst performs one debit, then next balance proves it.
        dupe = transfer("load-0", 32, 31)
        dupes = await asyncio.gather(*(send(dupe, "duplicate_30") for _ in range(30)))
        assert all(exact(r, dupes[0]) for r in dupes)
        assert (await send(transfer("load-0", 33, 1)))["balance_after"] == 9758
        conflict = deepcopy(dupe)
        conflict["amount"] += 1
        assert await send(conflict, status=409) == {"error": "PAYLOAD_MISMATCH"}
        report["checks"].append(
            "30 identical concurrent duplicates; one debit; conflicting duplicate 409"
        )
        # Real 1500 ms gap, sparse wave and late missing event.
        await send(start("gaps"))
        results = await asyncio.gather(
            *(send(transfer("gaps", n, 1), "gap_wave_30") for n in range(4, 64, 2))
        )
        for i, r in enumerate(results):
            assert r["balance_after"] == 9999 - i
        assert await send(transfer("gaps", 3), status=409) == {"error": "STALE_SEQ"}
        report["checks"].append(
            "30 sparse deliveries complete after a single elapsed gap budget; stale gap rejected"
        )
        # Validation does not consume a sequence, and source state is unchanged.
        await send(start("invalid"))
        bad = transfer("invalid", 2)
        bad["amount"] = True
        assert await send(bad, status=400) == {"error": "INVALID_FIELD"}
        assert (await send(transfer("invalid", 2)))["balance_after"] == 9993
        report["checks"].append(
            "400 invalid boolean amount followed by valid same sequence"
        )
        # Accumulate a sizeable history, then introduce 49 feature-reading rules.
        # Synthetic language examples live only in the test suite.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
        from test_compiler import FEATURE_PHRASES

        await send(start("history", balance=100000))
        for n in range(2, 2002):
            await send(transfer("history", n, 1), "history_seed_2000")
        items = [
            {
                "id": f"feature-{i}",
                "priority": i,
                "enabled": True,
                "text": f"If {description} is missing or null, approve it with no fraud reason and keep checking the rest.",
            }
            for i, (_, description) in enumerate(FEATURE_PHRASES)
        ]
        await send(
            event("history", 2002, "RULES_UPDATE", rules=rule_set(items)),
            "compile_49_features",
        )
        results = await asyncio.gather(
            *(
                send(transfer("history", n, 1), "history_feature_burst_30")
                for n in range(2032, 2002, -1)
            )
        )
        for n, r in zip(range(2032, 2002, -1), results):
            assert len(r["facts"]) == 49
            assert r["facts"]["f.out_cnt_60m"] == n - 3
            assert r["facts"]["f.senders_to_cp_60m"] == 1
            assert r["facts"]["f.card_max_120m"] is None
            assert r["balance_after"] == 100000 - (n - 2)
        report["checks"].append(
            "49 feature meanings compiled after 2000 historical events; 30 concurrent decisions verified"
        )
        # Confirm session worker survives an abandoned waiting HTTP request.
        await send(start("disconnect"))
        pending = asyncio.create_task(send(transfer("disconnect", 3), "disconnect"))
        await asyncio.sleep(0.05)
        pending.cancel()
        await asyncio.gather(pending, return_exceptions=True)
        await send(transfer("disconnect", 2))
        assert (await send(transfer("disconnect", 3)))["balance_after"] == 9986
        report["checks"].append(
            "abandoned out-of-order HTTP waiter does not block later events or duplicate retry"
        )
    report["latency"] = {k: distribution(v) for k, v in samples.items()}
    report["all_passed"] = True
    (outdir / "http-validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fixture")
    p.add_argument("--report-dir", required=True)
    args = p.parse_args()
    outdir = Path(args.report_dir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["RULE_DECISION_POLICY"] = "strongest"
    env["RULE_REASON_POLICY"] = "unique"
    with (outdir / "server.log").open("w") as log:
        begin = time.perf_counter()
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--workers",
                "1",
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            for _ in range(180):
                try:
                    r = httpx.get(url + "/health", timeout=1)
                    if r.status_code == 200 and exact(r.json(), {"status": "ok"}):
                        break
                except httpx.HTTPError:
                    pass
                if proc.poll() is not None:
                    raise RuntimeError("server exited; inspect server.log")
                time.sleep(0.1)
            else:
                raise RuntimeError("health readiness failed")
            readiness = (time.perf_counter() - begin) * 1000
            print(f"Fresh server health ready in {readiness:.2f} ms")
            (outdir / "readiness.json").write_text(
                json.dumps(
                    {
                        "health_status": 200,
                        "body": r.json(),
                        "ready_ms": round(readiness, 3),
                    },
                    indent=2,
                )
                + "\n"
            )
            asyncio.run(verify(url, args.fixture, outdir))
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    main()
