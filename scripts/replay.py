"""Replay organizer-provided fixture, respecting concurrent waves.

Usage: python scripts/replay.py problem_set/Night_Watch_Night_0.json --url http://127.0.0.1:8000
"""
import argparse, asyncio, json
from pathlib import Path
import httpx

async def replay(path,url):
    data=json.loads(Path(path).read_text())
    deliveries=data["deliveries"]
    failures=[]
    async with httpx.AsyncClient(base_url=url,timeout=8.5) as client:
        async def send(d):
            r=await client.post("/decide",json=d["event"])
            actual=r.json()
            expected=d["body"]
            diffs={k:(v,actual.get(k)) for k,v in expected.items() if k!="explanation" and actual.get(k)!=v}
            if r.status_code!=d["status"] or diffs:
                failures.append((d["event"]["seq"],d["status"],r.status_code,diffs))
            print(f"seq={d['event']['seq']} status={r.status_code} {'FAIL' if diffs or r.status_code!=d['status'] else 'OK'}")
        i=0
        while i<len(deliveries):
            d=deliveries[i]
            if d["wave"]=="seq":
                await send(d);i+=1;continue
            block=d.get("block")
            group=[]
            while i<len(deliveries) and deliveries[i]["wave"]!="seq" and deliveries[i].get("block")==block:
                group.append(deliveries[i]);i+=1
            waves=data.get("waves",[])
            order=waves[block].get("order",[]) if isinstance(block,int) and block<len(waves) else []
            if order:group.sort(key=lambda x:order.index(x["event"]["seq"]) if x["event"]["seq"] in order else len(order))
            tasks=[]
            for item in group:
                tasks.append(asyncio.create_task(send(item)))
                await asyncio.sleep(.025)
            await asyncio.gather(*tasks)
    print(f"{len(deliveries)-len(failures)}/{len(deliveries)} deliveries passed")
    for failure in failures:print(failure)
    return not failures

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("fixture");p.add_argument("--url",default="http://127.0.0.1:8000")
    args=p.parse_args()
    raise SystemExit(0 if asyncio.run(replay(args.fixture,args.url)) else 1)
