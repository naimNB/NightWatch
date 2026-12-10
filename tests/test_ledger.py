import asyncio
from copy import deepcopy
from app.engine import Engine
from app.rules import match
from test_engine import start, event, transfer, rules, customer


def rule(
    id="r",
    priority=1,
    decision="HOLD",
    reason="mule activity",
    stop=False,
    freeze=False,
    condition="the amount is at least 1",
    enabled=True,
):
    return {
        "id": id,
        "priority": priority,
        "enabled": enabled,
        "text": f"If {condition}, {decision.lower()} it "
        + ("with no fraud reason" if reason == "NONE" else "as " + reason)
        + (", and freeze the account" if freeze else "")
        + ", and "
        + ("don't check any further rules." if stop else "keep checking the rest."),
    }


def test_verdicts_release_capture_credit_only_once():
    async def run():
        eng = Engine()
        await eng.decide(start([rule()], capacity=10))
        assert (await eng.decide(transfer(2, 200)))[1]["balance_after"] == 800
        s = eng.sessions["S-test"]
        assert s.balances["A-2"] == 0
        await eng.decide(event(3, "ANALYST_VERDICT", ref_seq=2, verdict="LEGIT"))
        assert s.balances == {"A-1": 800, "A-2": 200}
        await eng.decide(event(4, "ANALYST_VERDICT", ref_seq=2, verdict="LEGIT"))
        await eng.decide(event(5, "ANALYST_VERDICT", ref_seq=2, verdict="FRAUD"))
        assert s.balances == {"A-1": 800, "A-2": 200} and "A-2" in s.fraud
        await eng.decide(transfer(6, 150))
        verdict = event(7, "ANALYST_VERDICT", ref_seq=6, verdict="FRAUD")
        await eng.decide(verdict)
        await eng.decide(deepcopy(verdict))
        await eng.decide(event(8, "ANALYST_VERDICT", ref_seq=6, verdict="LEGIT"))
        assert s.balances == {"A-1": 800, "A-2": 200} and not s.holds
        assert sum(s.used.values()) == 2

    asyncio.run(run())


def test_ineligible_verdicts_and_confirmed_fraud_even_for_declined_transfer():
    async def run():
        eng = Engine()
        await eng.decide(start())
        await eng.decide(transfer(2, 2000))
        for n, ref in [(3, 2), (4, 1), (5, 100), (6, 0 + 4)]:
            await eng.decide(event(n, "ANALYST_VERDICT", ref_seq=ref, verdict="FRAUD"))
        s = eng.sessions["S-test"]
        assert s.balances == {"A-1": 1000, "A-2": 0} and s.fraud == {"A-2"}
        await eng.decide(
            event(
                7,
                "RULES_UPDATE",
                rules=rules(
                    [
                        rule(
                            decision="DECLINE",
                            condition="whether the bank's analysts have confirmed this payee as a fraudster equals true",
                        )
                    ]
                ),
            )
        )
        r = (await eng.decide(transfer(8, 1)))[1]
        assert r["decision"] == "DECLINE" and r["facts"] == {
            "counterparty.confirmed_fraud": True
        }

    asyncio.run(run())


def test_freeze_pipeline_and_incoming_credit():
    async def run():
        eng = Engine()
        await eng.decide(start([rule(decision="DECLINE", freeze=True)]))
        first = (await eng.decide(transfer(2, 2000)))[1]
        assert (
            first["reason_codes"] == ["INSUFFICIENT_FUNDS"] and first["actions"] == []
        )
        second = (await eng.decide(transfer(3, 100)))[1]
        assert second["actions"] == [{"type": "FREEZE", "account_id": "A-1"}]
        assert second["balance_after"] == 1000
        third = (await eng.decide(transfer(4, 10000)))[1]
        assert (
            third["reason_codes"] == ["ACCOUNT_FROZEN"]
            and third["matched_rules"] == []
            and third["facts"] == {}
        )
        for n, t, field in [
            (5, "SALARY_CREDIT", "source"),
            (6, "REMITTANCE_IN", "source_country"),
        ]:
            r = (
                await eng.decide(
                    event(
                        n,
                        t,
                        customer=customer(),
                        account_id="A-1",
                        amount=250,
                        **{field: "value"},
                    )
                )
            )[1]
            assert (
                r["decision"] == "APPROVE"
                and r["reason_codes"] == ["NONE"]
                and r["matched_rules"] == []
            )
        assert eng.sessions["S-test"].balances["A-1"] == 1500
        assert (await eng.decide(transfer(7, 1)))[1]["reason_codes"] == [
            "ACCOUNT_FROZEN"
        ]

    asyncio.run(run())


def test_hour_capacity_uses_event_time_and_does_not_return_after_verdict():
    async def run():
        eng = Engine()
        await eng.decide(start([rule()], capacity=1))
        a = transfer(2, 100)
        a["ts"] = "2026-12-10T22:59:59+06:00"
        a["received_at"] = "2026-12-11T02:00:00+06:00"
        assert (await eng.decide(a))[1]["decision"] == "HOLD"
        await eng.decide(event(3, "ANALYST_VERDICT", ref_seq=2, verdict="FRAUD"))
        b = transfer(4, 100)
        b["ts"] = b["received_at"] = "2026-12-10T23:00:00+06:00"
        assert (await eng.decide(b))[1]["decision"] == "HOLD"
        await eng.decide(event(5, "ANALYST_VERDICT", ref_seq=4, verdict="FRAUD"))
        c = transfer(6, 100)
        c["ts"] = c["received_at"] = "2026-12-10T23:02:00+06:00"
        r = (await eng.decide(c))[1]
        assert r["decision"] == "APPROVE" and r["reason_codes"] == [
            "HOLD_CAPACITY_EXCEEDED"
        ]
        assert r["matched_rules"] == ["r"] and r["actions"] == []
        assert eng.sessions["S-test"].balances == {"A-1": 900, "A-2": 100}
        assert sum(eng.sessions["S-test"].used.values()) == 2

    asyncio.run(run())


def test_priority_ties_stop_and_facts_from_enabled_unreached_rules():
    async def run():
        eng = Engine()
        items = [
            rule(id="z", priority=1, condition="the available balance is at least 1"),
            rule(id="b", priority=1, decision="APPROVE", reason="NONE", stop=True),
            rule(
                id="a",
                priority=1,
                decision="DECLINE",
                condition="the amount is at least 2000",
            ),
            rule(
                id="disabled",
                priority=0,
                condition="the hour a clock in Dhaka showed is at least 0",
                enabled=False,
            ),
        ]
        await eng.decide(start(items))
        r = (await eng.decide(transfer(2)))[1]
        assert r["matched_rules"] == ["b"] and r["decision"] == "APPROVE"
        assert r["facts"] == {"account.balance": 1000}
        assert "event.amount" not in r["facts"] and "txn.hour" not in r["facts"]

    asyncio.run(run())


def test_explicit_documented_aggregation_assumption():
    async def run():
        eng = Engine()
        await eng.decide(
            start(
                [
                    rule(id="hold", priority=1),
                    rule(
                        id="decline",
                        priority=2,
                        decision="DECLINE",
                        reason="card testing",
                        freeze=True,
                    ),
                    rule(
                        id="approve",
                        priority=3,
                        decision="APPROVE",
                        reason="mule activity",
                    ),
                ]
            )
        )
        r = (await eng.decide(transfer(2)))[1]
        assert r["decision"] == "DECLINE"
        assert r["reason_codes"] == ["MULE_ACTIVITY", "CARD_TESTING"]
        assert r["matched_rules"] == ["hold", "decline", "approve"]
        assert r["actions"] == [{"type": "FREEZE", "account_id": "A-1"}]

    asyncio.run(run())


def test_pre_update_history_includes_declines_and_credits_but_not_duplicates():
    async def run():
        eng = Engine()
        await eng.decide(start())
        e = transfer(2, 2000)
        await eng.decide(e)
        await eng.decide(e)
        await eng.decide(
            event(
                3,
                "SALARY_CREDIT",
                customer=customer(),
                account_id="A-1",
                amount=500,
                source="S",
            )
        )
        new = rule(
            condition="the number of outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 10 minutes before this event is at least 1"
        )
        await eng.decide(event(4, "RULES_UPDATE", rules=rules([new])))
        r = (await eng.decide(transfer(5)))[1]
        assert r["decision"] == "HOLD" and r["facts"]["f.out_count_10m"] == 1
        assert r["balance_after"] == 1400
        assert len(eng.sessions["S-test"].history) == 5

    asyncio.run(run())


def test_configurable_aggregation_retains_priority_and_stop():
    async def run():
        for policy, expected in [
            ("strongest", "DECLINE"),
            ("first", "HOLD"),
            ("last", "APPROVE"),
        ]:
            eng = Engine(decision_policy=policy, reason_policy="all")
            await eng.decide(
                start(
                    [
                        rule(id="first", priority=1),
                        rule(id="second", priority=2, decision="DECLINE"),
                        rule(id="third", priority=3, decision="APPROVE", stop=True),
                        rule(
                            id="ignored",
                            priority=4,
                            decision="DECLINE",
                            reason="card testing",
                        ),
                    ]
                )
            )
            r = (await eng.decide(transfer(2)))[1]
            assert r["decision"] == expected
            assert r["matched_rules"] == ["first", "second", "third"]
            assert r["reason_codes"] == ["MULE_ACTIVITY"] * 3

    asyncio.run(run())
