"""Sequential session ledger; independent sessions run concurrently."""
import asyncio, json
from dataclasses import dataclass
from copy import deepcopy
from collections import Counter
from .features import fact, time, OUT, IN, MONEY
from .rules import compile_rules, match, names
from .validation import Invalid,check, project

def ack():return {"decision":"ACK","reason_codes":["NONE"],"matched_rules":[],"actions":[]}

@dataclass
class Pending:
    payload: str
    event: dict
    arrived: float
    future: asyncio.Future


class Session:
    def __init__(self,config):
        self.balances={a["account_id"]:a["balance"] for a in config["accounts"]}
        self.capacity=config["hold_capacity_per_hour"];self.gap=config["gap_timeout_ms"]/1000
        self.history=[];self.events={};self.cache={};self.pending={};self.holds={};self.fraud=set();self.frozen=set()
        self.used=Counter();self.next=1;self.changed=asyncio.Event();self.worker=None
        self.default=config["rules"]["default"];self.rules=[];self.fact_names=set()
    def accounts(self,e):
        if e["type"] in MONEY:
            if e["account_id"] not in self.balances:raise Invalid("UNKNOWN_ACCOUNT")
            if e.get("rail")=="INTERNAL" and e["counterparty"]["account_id"] not in self.balances:raise Invalid("UNKNOWN_ACCOUNT")
    async def process(self,e):
        typ=e["type"]
        body=ack();status=200
        if typ in {"SESSION_START","RULES_UPDATE"}:
            rules=e["config"]["rules"] if typ=="SESSION_START" else e["rules"]
            try:
                compiled=await asyncio.wait_for(asyncio.to_thread(compile_rules,rules),timeout=5.5)
            except Exception:
                status,body=422,{"error":"COMPILATION_FAILED"}
            else:
                self.rules,self.default=compiled,rules["default"]
                self.fact_names=set().union(*(names(r["when"]) for r in compiled))
        elif typ=="ANALYST_VERDICT":
            n=e["ref_seq"];prev=self.events.get(n)
            if prev and prev["type"]=="TRANSFER" and e["verdict"]=="FRAUD":
                self.fraud.add(prev["counterparty"]["account_id"])
            if n in self.holds:
                held=self.holds.pop(n)
                if e["verdict"]=="FRAUD":self.balances[held["account_id"]]+=held["amount"]
                elif held.get("rail")=="INTERNAL":self.balances[held["counterparty"]["account_id"]]+=held["amount"]
        elif typ in MONEY:
            a,amount=e["account_id"],e["amount"]
            d="APPROVE";reasons=["NONE"];matched=[];actions=[];facts={}
            if typ in IN:self.balances[a]+=amount
            elif a in self.frozen:d,reasons="DECLINE",["ACCOUNT_FROZEN"]
            elif self.balances[a]<amount:d,reasons="DECLINE",["INSUFFICIENT_FUNDS"]
            else:
                keys=self.fact_names
                vals={k:fact(k,e,self) for k in sorted(keys)}
                facts={k:v for k,v in vals.items() if not k.startswith("event.")}
                hits=[]
                for r in self.rules:
                    if match(r["when"],vals):
                        hits.append(r);matched.append(r["id"])
                        if r["stop"]:break
                if hits:
                    # Assumption: strongest matched decision wins; reasons unique in evaluation order.
                    d=max((r["then"]["decision"] for r in hits),key={"APPROVE":0,"HOLD":1,"DECLINE":2}.get)
                    reasons=list(dict.fromkeys(r["then"]["reason"] for r in hits))
                else:d,reasons=self.default["decision"],[self.default["reason"]]
                hour=time(e).replace(minute=0,second=0,microsecond=0)
                if d=="HOLD" and self.used[hour]>=self.capacity:d,reasons="APPROVE",["HOLD_CAPACITY_EXCEEDED"]
                if d=="DECLINE" and any(r["then"]["decision"]=="DECLINE" and r["then"]["freeze"] for r in hits):
                    self.frozen.add(a);actions=[{"type":"FREEZE","account_id":a}]
                if d in {"APPROVE","HOLD"}:self.balances[a]-=amount
                if d=="HOLD":self.used[hour]+=1;self.holds[e["seq"]]=e
                elif d=="APPROVE" and e.get("rail")=="INTERNAL":self.balances[e["counterparty"]["account_id"]]+=amount
            body={"decision":d,"reason_codes":reasons,"matched_rules":matched,"actions":actions,
                  "balance_after":self.balances[a],"facts":facts,
                  "explanation":f"{d}: {', '.join(reasons)}; rules: {', '.join(matched)}; facts: {facts}"}
        self.history.append(e);self.events[e["seq"]]=e
        return status,body
    async def deliver(self, e, payload):
        """Admit once; cancellation of an HTTP waiter cannot strand a sequence.

        Admission has no await, so it is atomic on the one ASGI event loop.
        The session task owns processing; duplicate callers await the same future.
        """
        self.accounts(e)
        n=e["seq"]
        if n in self.cache:
            previous,response=self.cache[n]
            if previous!=payload:raise Invalid("PAYLOAD_MISMATCH",409)
            return deepcopy(response)
        if n<self.next:raise Invalid("STALE_SEQ",409)
        if n in self.pending:
            item=self.pending[n]
            if item.payload!=payload:raise Invalid("PAYLOAD_MISMATCH",409)
        else:
            loop=asyncio.get_running_loop()
            item=Pending(payload,e,loop.time(),loop.create_future())
            self.pending[n]=item
        self.changed.set()
        if self.worker is None or self.worker.done():
            self.worker=asyncio.create_task(self.run(),name="nightwatch-session")
        return deepcopy(await asyncio.shield(item.future))

    async def run(self):
        try:
            while self.pending:
                if self.next not in self.pending:
                    # A buffered request has already waited for every earlier gap.
                    # Do not restart its budget for each absent position in a wave.
                    oldest=min(item.arrived for item in self.pending.values())
                    remaining=oldest+self.gap-asyncio.get_running_loop().time()
                    if remaining>0:
                        self.changed.clear()
                        try:await asyncio.wait_for(self.changed.wait(),remaining)
                        except asyncio.TimeoutError:pass
                        continue
                    self.next=min(self.pending)
                n=self.next
                item=self.pending[n]
                response=await self.process(item.event)
                self.cache[n]=(item.payload,response)
                del self.pending[n]
                self.next=n+1
                if not item.future.done():item.future.set_result(response)
        except asyncio.CancelledError:
            for item in self.pending.values():item.future.cancel()
            self.pending.clear()
            raise
        except Exception as exc:
            # Never leave waiters blocked if an internal defect escapes processing.
            for item in self.pending.values():
                if not item.future.done():
                    item.future.set_exception(exc)
                    item.future.exception()  # retrieve even if all HTTP waiters left
            self.pending.clear()
            raise


class Engine:
    def __init__(self):self.sessions={}

    async def decide(self,e):
        check(e)
        # JSON types remain distinct in the identity, including int vs bool.
        payload=json.dumps(e,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
        e=project(e)
        sid=e["session_id"]
        if sid not in self.sessions:
            if e["type"]!="SESSION_START":raise Invalid("UNKNOWN_SESSION")
            self.sessions[sid]=Session(e["config"])
        return await self.sessions[sid].deliver(e,payload)

    async def close(self):
        tasks=[s.worker for s in self.sessions.values() if s.worker and not s.worker.done()]
        for task in tasks:task.cancel()
        await asyncio.gather(*tasks,return_exceptions=True)
