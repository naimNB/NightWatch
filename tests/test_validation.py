import asyncio
from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.engine import Engine
from app.validation import check, Invalid
from test_engine import start, event, transfer, customer


@pytest.mark.parametrize(
    "path,value,code",
    [
        ("seq", True, "INVALID_FIELD"),
        ("seq", 2.0, "INVALID_FIELD"),
        ("seq", 0, "INVALID_FIELD"),
        ("amount", True, "INVALID_FIELD"),
        ("amount", 0, "INVALID_FIELD"),
        ("amount", -1, "INVALID_FIELD"),
        ("amount", 1.5, "INVALID_FIELD"),
        ("amount", "3", "INVALID_FIELD"),
        ("amount", None, "MISSING_FIELD"),
        ("type", "UNKNOWN", "UNKNOWN_TYPE"),
        ("type", 1, "INVALID_FIELD"),
        ("type", None, "MISSING_FIELD"),
        ("rail", "SWIFT", "INVALID_FIELD"),
        ("customer.age_band", "65+", "INVALID_FIELD"),
        ("customer.segment", "VIP", "INVALID_FIELD"),
        ("customer.account_age_days", False, "INVALID_FIELD"),
        ("customer.avg_monthly_out", -1, "INVALID_FIELD"),
        ("counterparty.first_seen", "2026-02-30", "INVALID_FIELD"),
        ("counterparty.first_seen", "2026-2-01", "INVALID_FIELD"),
        ("counterparty.first_seen", False, "INVALID_FIELD"),
        ("ts", "2026-12-10T22:02:00Z", "INVALID_FIELD"),
        ("ts", "2026-12-10T22:02:00.1+06:00", "INVALID_FIELD"),
        ("ts", "2026-12-10T24:02:00+06:00", "INVALID_FIELD"),
        ("ts", "2026-02-29T22:02:00+06:00", "INVALID_FIELD"),
        ("received_at", "2026-12-10T22:01:59+06:00", "INVALID_FIELD"),
        ("memo", 3, "INVALID_FIELD"),
    ],
)
def test_invalid_fields(path, value, code):
    e = transfer(2)
    obj = e
    parts = path.split(".")
    for part in parts[:-1]:
        obj = obj[part]
    obj[parts[-1]] = value
    with pytest.raises(Invalid) as exc:
        check(e)
    assert (exc.value.status, exc.value.code) == (400, code)


@pytest.mark.parametrize(
    "path",
    [
        "session_id",
        "seq",
        "type",
        "ts",
        "received_at",
        "customer",
        "customer.id",
        "customer.home_geo",
        "customer.account_age_days",
        "customer.last_active_days",
        "customer.avg_monthly_out",
        "customer.age_band",
        "customer.segment",
        "account_id",
        "amount",
        "rail",
        "device_id",
        "geo",
        "counterparty",
        "counterparty.bank",
        "counterparty.name",
        "counterparty.account_id",
        "counterparty.first_seen",
    ],
)
def test_required_fields(path):
    e = transfer(2)
    obj = e
    parts = path.split(".")
    for part in parts[:-1]:
        obj = obj[part]
    del obj[parts[-1]]
    with pytest.raises(Invalid) as exc:
        check(e)
    assert exc.value.code == "MISSING_FIELD"


@pytest.mark.parametrize(
    "body",
    [
        "{",
        "null",
        "[]",
        "true",
        "1",
        '"event"',
        '{"amount":NaN}',
        '{"x":Infinity}',
        '{"x":-Infinity}',
    ],
)
def test_strict_http_json(body):
    with TestClient(app) as c:
        r = c.post("/decide", content=body)
        assert (r.status_code, r.json()) == (400, {"error": "MALFORMED_JSON"})


def test_all_event_types_validate():
    common = {"customer": customer()}
    examples = [
        start(),
        transfer(2),
        event(3, "SESSION_END"),
        event(4, "SIM_SWAP", **common),
        event(5, "ANALYST_VERDICT", ref_seq=999, verdict="LEGIT"),
        event(
            6,
            "BENEFICIARY_ADD",
            **common,
            beneficiary={"account_id": "X-5", "bank": "B", "name": "Name"}
        ),
        event(
            7, "BILL_PAY", **common, account_id="A-1", amount=5, biller_category="GAS"
        ),
        event(
            8,
            "CARD_TXN",
            **common,
            account_id="A-1",
            amount=1,
            card_id="K-1",
            merchant={"id": "M", "category": "X", "country": "BD"},
            entry_mode="ONLINE"
        ),
        event(9, "DEVICE_CHANGE", **common, old_device_id="D1", new_device_id="D2"),
        event(10, "LOGIN", **common, device_id="D1", geo="Dhaka", success=True),
        event(
            11,
            "MFS_CASHOUT",
            **common,
            account_id="A-1",
            amount=1,
            agent_id="Agent",
            geo="Dhaka",
            memo=None
        ),
        event(12, "PASSWORD_RESET", **common, device_id="D1", method="Any open string"),
        event(
            13,
            "REMITTANCE_IN",
            **common,
            account_id="A-1",
            amount=3,
            source_country="SA"
        ),
        event(
            14, "SALARY_CREDIT", **common, account_id="A-1", amount=3, source="Company"
        ),
        event(
            15,
            "RULES_UPDATE",
            rules={
                "version": "x",
                "default": {"decision": "APPROVE", "reason": "NONE"},
                "rules": [],
            },
        ),
    ]
    for e in examples:
        check(e)


def test_ignored_fields_do_not_change_rules_ledger_or_history_features():
    async def run():
        eng = Engine()
        await eng.decide(start())
        login = event(
            2,
            "LOGIN",
            customer=customer(),
            device_id="D",
            geo="Dhaka",
            success=False,
            amount=9999,
            rail="INTERNAL",
            memo="ignored",
        )
        assert (await eng.decide(login))[1]["decision"] == "ACK"
        assert "amount" not in eng.sessions["S-test"].history[-1]
        bill = event(
            3,
            "BILL_PAY",
            customer=customer(),
            account_id="A-1",
            amount=100,
            biller_category="GAS",
            rail="INTERNAL",
            counterparty={"account_id": "A-2"},
        )
        assert (await eng.decide(bill))[1]["balance_after"] == 900
        assert eng.sessions["S-test"].balances["A-2"] == 0

    asyncio.run(run())


@pytest.mark.parametrize(
    "change",
    ["future_first_seen", "reversed_night", "duplicate_account", "duplicate_customer"],
)
def test_impossible_dates_and_config(change):
    e = transfer(2) if change == "future_first_seen" else start()
    if change == "future_first_seen":
        e["counterparty"]["first_seen"] = "2026-12-11"
    elif change == "reversed_night":
        e["config"]["night_end"] = e["config"]["night_start"]
    elif change == "duplicate_account":
        e["config"]["accounts"][1]["account_id"] = "A-1"
    else:
        e["config"]["accounts"][1]["customer_id"] = "C-1"
    with pytest.raises(Invalid) as exc:
        check(e)
    assert exc.value.code == "INVALID_FIELD"


def test_wrong_account_owner_is_invalid_without_state_change():
    async def run():
        eng = Engine()
        await eng.decide(start())
        e = transfer(2)
        e["customer"]["id"] = "C-2"
        with pytest.raises(Invalid) as exc:
            await eng.decide(e)
        assert exc.value.code == "INVALID_FIELD"
        assert (
            eng.sessions["S-test"].next == 2
            and len(eng.sessions["S-test"].history) == 1
        )
        assert (await eng.decide(transfer(2)))[1]["balance_after"] == 900

    asyncio.run(run())
