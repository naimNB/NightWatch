import asyncio
import copy
import time
import pytest
from app.engine import Engine
from app.validation import Invalid
from test_engine import start, event, transfer, rules


def run(coro):
    return asyncio.run(coro)


def test_cancelled_waiter_does_not_strand_pending_event():
    async def scenario():
        eng = Engine()
        await eng.decide(start())
        waiting = asyncio.create_task(eng.decide(transfer(3, 200)))
        await asyncio.sleep(0.005)
        waiting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiting
        # The admitted request still has an owner and must complete exactly once.
        await eng.decide(transfer(2, 100))
        response = await asyncio.wait_for(eng.decide(transfer(3, 200)), 0.5)
        assert response[1]["balance_after"] == 700
        assert (await eng.decide(transfer(4, 50)))[1]["balance_after"] == 650
        assert len(eng.sessions["S-test"].history) == 4
        assert not eng.sessions["S-test"].pending
        await eng.close()

    run(scenario())


def test_cancel_one_of_many_duplicate_waiters():
    async def scenario():
        eng = Engine()
        await eng.decide(start())
        calls = [asyncio.create_task(eng.decide(transfer(3, 100))) for _ in range(30)]
        await asyncio.sleep(0.005)
        calls[0].cancel()
        await eng.decide(transfer(2, 100))
        results = await asyncio.gather(*calls, return_exceptions=True)
        assert isinstance(results[0], asyncio.CancelledError)
        assert all(r == results[1] for r in results[1:])
        assert eng.sessions["S-test"].balances == {"A-1": 800, "A-2": 200}
        assert len(eng.sessions["S-test"].history) == 3

    run(scenario())


def test_pending_conflict_and_atomic_burst():
    async def scenario():
        eng = Engine()
        s = start()
        s["config"]["accounts"][0]["balance"] = 1500
        await eng.decide(s)
        call = asyncio.create_task(eng.decide(transfer(3, 100)))
        await asyncio.sleep(0.005)
        with pytest.raises(Invalid) as exc:
            await eng.decide(transfer(3, 101))
        assert (exc.value.status, exc.value.code) == (409, "PAYLOAD_MISMATCH")
        events = [transfer(n, 100) for n in list(range(31, 3, -1)) + [2]]
        results = await asyncio.gather(*(eng.decide(e) for e in events), call)
        assert sum(r[1]["decision"] == "APPROVE" for r in results) == 15
        assert eng.sessions["S-test"].balances == {"A-1": 0, "A-2": 1500}
        assert len(eng.sessions["S-test"].history) == 31

    run(scenario())


def test_multiple_gaps_share_elapsed_wait_budget():
    async def scenario():
        eng = Engine()
        s = start()
        s["config"]["gap_timeout_ms"] = 1500
        await eng.decide(s)
        begin = time.perf_counter()
        results = await asyncio.gather(
            *(eng.decide(transfer(n, 1)) for n in range(4, 60, 2))
        )
        elapsed = time.perf_counter() - begin
        assert 1.45 <= elapsed < 3
        assert len(results) == 28
        assert eng.sessions["S-test"].balances["A-1"] == 972
        with pytest.raises(Invalid) as exc:
            await eng.decide(transfer(3))
        assert exc.value.code == "STALE_SEQ"

    run(scenario())


def test_gap_reset_after_long_idle_not_from_event_timestamp():
    async def scenario():
        eng = Engine()
        s = start()
        s["config"]["gap_timeout_ms"] = 80
        await eng.decide(s)
        await asyncio.sleep(0.1)
        begin = time.perf_counter()
        await eng.decide(transfer(3))
        assert time.perf_counter() - begin >= 0.075

    run(scenario())


def test_compilation_failure_start_defaults_and_update_preservation():
    async def scenario():
        eng = Engine()
        bad = {"id": "bad", "priority": 1, "enabled": True, "text": "unparseable"}
        s = start([bad])
        s["config"]["rules"]["default"] = {"decision": "HOLD", "reason": "CARD_TESTING"}
        fail = (422, {"error": "COMPILATION_FAILED"})
        assert await eng.decide(s) == fail
        assert await eng.decide(copy.deepcopy(s)) == fail
        assert (await eng.decide(transfer(2)))[1]["decision"] == "HOLD"
        new = rules(
            [
                {
                    "id": "ok",
                    "priority": 2,
                    "enabled": True,
                    "text": "If the amount is at least 1, decline it as mule activity and keep checking the rest.",
                }
            ]
        )
        assert (await eng.decide(event(3, "RULES_UPDATE", rules=new)))[0] == 200
        assert (await eng.decide(transfer(4)))[1]["decision"] == "DECLINE"
        assert await eng.decide(event(5, "RULES_UPDATE", rules=rules([bad]))) == fail
        assert (await eng.decide(transfer(6)))[1]["matched_rules"] == ["ok"]
        assert len(eng.sessions["S-test"].history) == 6

    run(scenario())


def test_cached_response_is_defensive_copy_and_survives_updates():
    async def scenario():
        eng = Engine()
        await eng.decide(start())
        response = await eng.decide(transfer(2))
        response[1]["decision"] = "CORRUPTED"
        await eng.decide(event(3, "RULES_UPDATE", rules=rules()))
        repeat = await eng.decide(transfer(2))
        assert repeat[1]["decision"] == "APPROVE"
        assert repeat[1]["balance_after"] == 900

    run(scenario())


def test_unknown_session_and_account_do_not_admit():
    async def scenario():
        eng = Engine()
        with pytest.raises(Invalid) as exc:
            await eng.decide(transfer(2))
        assert exc.value.code == "UNKNOWN_SESSION" and eng.sessions == {}
        await eng.decide(start())
        e = transfer(2)
        e["counterparty"]["account_id"] = "A-missing"
        with pytest.raises(Invalid) as exc:
            await eng.decide(e)
        assert exc.value.code == "UNKNOWN_ACCOUNT"
        s = eng.sessions["S-test"]
        assert s.next == 2 and not s.pending and len(s.history) == 1
        assert (await eng.decide(transfer(2)))[1]["balance_after"] == 900

    run(scenario())


def test_compiler_timeout_cannot_apply_a_late_result(monkeypatch):
    import app.engine as module
    from app.engine import Session
    from test_ledger import rule

    original = module.compile_rules

    def slow(ruleset):
        time.sleep(0.08)
        return original(ruleset)

    async def scenario():
        session = Session(start()["config"])
        monkeypatch.setattr(module, "compile_rules", slow)
        update = event(2, "RULES_UPDATE", rules=rules([rule(decision="DECLINE")]))
        result = await session.process(update, compile_budget=0.01)
        assert result == (422, {"error": "COMPILATION_FAILED"})
        await asyncio.sleep(0.1)
        assert session.rules == [] and session.default["decision"] == "APPROVE"
        assert len(session.history) == 1

    run(scenario())


def test_exhausted_compile_budget_consumes_update_without_launching_work(monkeypatch):
    import app.engine as module
    from app.engine import Session

    def should_not_run(_):
        raise AssertionError("compiler started after budget")

    async def scenario():
        session = Session(start()["config"])
        monkeypatch.setattr(module, "compile_rules", should_not_run)
        assert await session.process(
            event(2, "RULES_UPDATE", rules=rules()), compile_budget=0
        ) == (422, {"error": "COMPILATION_FAILED"})
        assert len(session.history) == 1

    run(scenario())
