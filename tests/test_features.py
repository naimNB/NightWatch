from copy import deepcopy
from datetime import datetime, timedelta
from types import SimpleNamespace
import pytest
from app.features import fact, FEATURES, BUILTINS
from feature_cases import CASES

NOW = datetime.fromisoformat("2026-12-11T00:00:00+06:00")


def row(typ="TRANSFER", seconds=0):
    return {
        "type": typ,
        "ts": (NOW - timedelta(seconds=seconds)).isoformat(),
        "account_id": "A",
        "customer": {"id": "C", "home_geo": "Dhaka", "avg_monthly_out": 300},
        "device_id": "D",
        "card_id": "K",
        "counterparty": {"account_id": "X", "first_seen": None},
        "amount": 10000,
        "success": False,
        "agent_id": "G",
        "memo": "first",
        "method": "SMS",
        "new_device_id": "NEW",
        "geo": "Dhaka",
    }


def setpath(obj, path, value):
    parts = path.split(".")
    for p in parts[:-1]:
        obj = obj[p]
    obj[parts[-1]] = value


def state(history=()):
    return SimpleNamespace(history=list(history), balances={"A": 1000}, fraud=set())


def eligible(typ, filt, seconds):
    e = row(typ, seconds)
    if filt == "small":
        e["amount"] = 100
    if filt == "success":
        e["success"] = True
    return e


@pytest.mark.parametrize("case", CASES, ids=lambda c: c[0])
def test_each_feature_boundaries_grouping_and_current(case):
    name, key, types, window, agg, inc, filt, valuefield = case
    typ = sorted(types)[0]
    now = eligible(typ, filt, 0)
    if agg == "last":
        setpath(now, valuefield, "CURRENT")
    if agg == "distinct":
        setpath(now, valuefield, "CURRENT")
    if window is None:
        older = eligible(typ, filt, 180)
        latest = eligible(typ, filt, 119)
        setpath(older, valuefield, "old") if agg == "last" else None
        setpath(latest, valuefield, "latest") if agg == "last" else None
        history = [older, latest]
        expected = "latest" if agg == "last" else 1
    else:
        boundary = eligible(typ, filt, window * 60)
        just_inside = eligible(typ, filt, window * 60 - 1)
        # Include the right boundary independently of strictly increasing fixture times.
        right = eligible(typ, filt, 0)
        outside = eligible(typ, filt, window * 60 + 1)
        wrong = eligible(typ, filt, 1)
        setpath(wrong, key, "OTHER")
        wrongtype = eligible("SESSION_END", filt, 1)
        history = [outside, boundary, just_inside, wrongtype, wrong, right]
        accepted = [boundary, just_inside, right] + ([now] if inc else [])
        if agg == "count":
            expected = len(accepted)
        elif agg == "sum":
            expected = sum(x["amount"] for x in accepted)
        elif agg == "max":
            expected = max(x["amount"] for x in accepted)
        elif agg == "distinct":
            expected = 2 if inc else 1
    assert fact("f." + name, now, state(history)) == expected
    missing = deepcopy(now)
    setpath(missing, key, None)
    assert fact("f." + name, missing, state(history)) is None
    # Counts/sums/distinct use zero on empty history unless current qualifies.
    empty = fact("f." + name, now, state())
    if not inc:
        assert empty == (None if agg in {"max", "minutes", "last"} else 0)


@pytest.mark.parametrize("case", [c for c in CASES if c[6]], ids=lambda c: c[0])
def test_filters_exclude_nonqualifying_events(case):
    name, key, types, window, agg, inc, filt, valuefield = case
    e = eligible(sorted(types)[0], filt, 1)
    if filt == "big":
        e["amount"] = 9999
    elif filt == "small":
        e["amount"] = 101
    elif filt == "fail":
        e["success"] = True
    elif filt == "success":
        e["success"] = False
    elif filt == "new":
        e["counterparty"]["first_seen"] = "2026-12-01"
    current = eligible("BILL_PAY", None, 0)
    assert fact("f." + name, current, state([e])) == (None if agg == "minutes" else 0)


@pytest.mark.parametrize(
    "case", [c for c in CASES if c[4] == "last"], ids=lambda c: c[0]
)
def test_latest_missing_value_does_not_fall_back(case):
    name, key, types, window, agg, inc, filt, field = case
    first = row(sorted(types)[0], 120)
    last = row(sorted(types)[0], 60)
    setpath(last, field, None)
    assert fact("f." + name, row(), state([first, last])) is None


def test_catalog_is_exact():
    assert set(FEATURES) == {"f." + c[0] for c in CASES}
    assert fact("f.out_count_17m", row(), state()) is None
    assert fact("risk_score", row(), state()) is None


def test_builtins_and_calendar_dates_and_rounding():
    e = row()
    e["counterparty"]["first_seen"] = "2026-12-10"
    addition = row("BENEFICIARY_ADD", 119)
    addition["beneficiary"] = {"account_id": "X"}
    s = state([addition])
    s.fraud.add("X")
    expected = {
        "account.balance": 1000,
        "txn.hour": 0,
        "txn.geo_is_home": True,
        "txn.amount_pct_of_monthly_avg": 3333,
        "counterparty.is_new": False,
        "counterparty.first_seen_days": 1,
        "counterparty.confirmed_fraud": True,
        "counterparty.mins_since_beneficiary_add": 1,
    }
    assert set(expected) == BUILTINS
    assert {k: fact(k, e, s) for k in BUILTINS} == expected
    e["customer"]["avg_monthly_out"] = 0
    e["amount"] = 2**63
    assert fact("txn.amount_pct_of_monthly_avg", e, s) == (2**63) * 100
    e["geo"] = "dhaka"
    assert fact("txn.geo_is_home", e, s) is False
    e["counterparty"]["first_seen"] = None
    assert fact("counterparty.first_seen_days", e, s) is None
    assert fact("counterparty.is_new", e, s) is True
    del e["geo"]
    assert fact("txn.geo_is_home", e, s) is None


def test_missing_event_field_and_array_paths():
    e = row()
    e["memo"] = ""
    assert fact("event.memo", e, state()) == ""
    assert fact("event.merchant.category", e, state()) is None
    assert fact("event.customer.id.0", e, state()) is None
    e["extraneous"] = "ignored"
    assert fact("event.extraneous", e, state()) is None


def test_distinct_types_and_missing_key_do_not_match():
    a = row("LOGIN", 10)
    a["device_id"] = 1
    b = row("LOGIN", 5)
    b["device_id"] = True
    c = row("LOGIN", 3)
    c["device_id"] = None
    assert fact("f.devices_60m", row(), state([a, b, c])) == 2


@pytest.mark.parametrize("case", CASES, ids=lambda c: c[0])
def test_indexed_and_plain_history_agree(case):
    from app.features import HistoryIndex

    name, key, types, window, agg, inc, filt, valuefield = case
    history = []
    for i in range(10):
        for typ in sorted(types):
            history.append(eligible(typ, filt, 600 - i * 60))
    plain = state(history)
    indexed = state(history)
    indexed.history_index = HistoryIndex()
    for e in history:
        indexed.history_index.append(e)
    now = eligible(sorted(types)[0], filt, 0)
    assert fact("f." + name, now, indexed) == fact("f." + name, now, plain)


def test_inapplicable_builtins_are_missing():
    for typ in ["LOGIN", "SESSION_END", "SALARY_CREDIT", "REMITTANCE_IN"]:
        assert all(fact(name, row(typ), state()) is None for name in BUILTINS)
