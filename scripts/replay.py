"""Replay external official deliveries, including their declared concurrent order."""

import argparse
import asyncio
import json
import time
from pathlib import Path
import httpx


MONEY = {
    "TRANSFER",
    "MFS_CASHOUT",
    "CARD_TXN",
    "BILL_PAY",
    "SALARY_CREDIT",
    "REMITTANCE_IN",
}


def exact(actual, expected):
    """JSON equality with booleans distinct from numbers and absent keys distinct from null."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            exact(actual[k], v) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            exact(a, b) for a, b in zip(actual, expected)
        )
    return actual == expected


async def replay(path, url, report=None):
    data = json.loads(Path(path).read_text())
    deliveries = data["deliveries"]
    records = []
    async with httpx.AsyncClient(base_url=url, timeout=8) as client:

        async def send(index, d):
            begin = time.perf_counter()
            r = await client.post("/decide", json=d["event"])
            elapsed = (time.perf_counter() - begin) * 1000
            actual = r.json()
            expected = d["body"]
            diffs = {
                k: {"expected": v, "actual": actual.get(k)}
                for k, v in expected.items()
                if k != "explanation" and (k not in actual or not exact(actual[k], v))
            }
            explanation_ok = True
            if d["event"]["type"] in MONEY and r.status_code == 200:
                explanation = actual.get("explanation")
                explanation_ok = isinstance(explanation, str) and bool(
                    explanation.strip()
                )
                if explanation_ok:
                    explanation_ok = actual["decision"].lower() in explanation.lower()
                    explanation_ok = explanation_ok and all(
                        x in explanation for x in actual["matched_rules"]
                    )
            ok = (
                r.status_code == d["status"]
                and not diffs
                and explanation_ok
                and elapsed < 8000
            )
            record = {
                "delivery": index + 1,
                "seq": d["event"]["seq"],
                "type": d["event"]["type"],
                "wave": d["wave"],
                "http_status": r.status_code,
                "latency_ms": round(elapsed, 3),
                "graded_fields_pass": not diffs and r.status_code == d["status"],
                "explanation_checked": d["event"]["type"] in MONEY,
                "explanation_pass": explanation_ok,
                "pass": ok,
                "actual": actual,
                "differences": diffs,
            }
            records.append(record)
            print(
                f"delivery={index+1} seq={record['seq']} status={r.status_code} {elapsed:.2f}ms {'PASS' if ok else 'FAIL'}"
            )

        i = 0
        while i < len(deliveries):
            d = deliveries[i]
            if d["wave"] == "seq":
                await send(i, d)
                i += 1
                continue
            block = d.get("block")
            group = []
            while (
                i < len(deliveries)
                and deliveries[i]["wave"] != "seq"
                and deliveries[i].get("block") == block
            ):
                group.append((i, deliveries[i]))
                i += 1
            waves = data.get("waves", [])
            order = (
                waves[block].get("order", [])
                if isinstance(block, int) and block < len(waves)
                else []
            )
            if order:
                group.sort(
                    key=lambda x: (
                        order.index(x[1]["event"]["seq"])
                        if x[1]["event"]["seq"] in order
                        else len(order)
                    )
                )
            tasks = []
            for index, item in group:
                tasks.append(asyncio.create_task(send(index, item)))
                await asyncio.sleep(0.025)
            await asyncio.gather(*tasks)
    records.sort(key=lambda r: r["delivery"])
    summary = {
        "night": data.get("night"),
        "passed": sum(r["pass"] for r in records),
        "total": len(records),
        "deliveries": records,
    }
    print(f"{summary['passed']}/{summary['total']} deliveries passed")
    if report:
        Path(report).write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
        )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("fixture")
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--report")
    args = p.parse_args()
    result = asyncio.run(replay(args.fixture, args.url, args.report))
    raise SystemExit(0 if result["passed"] == result["total"] else 1)
