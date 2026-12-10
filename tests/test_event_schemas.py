"""Required fields taken from PS 7, independent of the production schema map."""

from copy import deepcopy
import pytest
from app.validation import check, Invalid
from test_engine import event, customer, start, transfer, rules


def examples():
    c = {"customer": customer()}
    money = dict(c, account_id="A-1", amount=1)
    return [
        start(),
        event(2, "SESSION_END"),
        event(2, "RULES_UPDATE", rules=rules()),
        event(2, "ANALYST_VERDICT", ref_seq=1, verdict="FRAUD"),
        event(2, "LOGIN", **c, device_id="D", geo="Dhaka", success=False),
        event(2, "SIM_SWAP", **c),
        event(2, "DEVICE_CHANGE", **c, old_device_id="D-old", new_device_id="D-new"),
        event(2, "PASSWORD_RESET", **c, device_id="D", method="method"),
        event(
            2,
            "BENEFICIARY_ADD",
            **c,
            beneficiary={"account_id": "X", "bank": "Bank", "name": "Payee"}
        ),
        transfer(2),
        event(2, "MFS_CASHOUT", **money, agent_id="Agent", geo="Dhaka"),
        event(
            2,
            "CARD_TXN",
            **money,
            card_id="Card",
            merchant={"id": "Merchant", "category": "Goods", "country": "BD"},
            entry_mode="POS"
        ),
        event(2, "BILL_PAY", **money, biller_category="Water"),
        event(2, "SALARY_CREDIT", **money, source="Employer"),
        event(2, "REMITTANCE_IN", **money, source_country="SA"),
    ]


def paths(obj, prefix=()):
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield prefix + (key,), value
            # Rulesets are guaranteed well-formed by RL 1.1; no extra schema invented.
            if key != "rules":
                yield from paths(value, prefix + (key,))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            yield from paths(value, prefix + (index,))


CASES = [(e, path, value) for e in examples() for path, value in paths(e)]


@pytest.mark.parametrize(
    "e,path,value",
    CASES,
    ids=[e["type"] + ":" + ".".join(map(str, p)) for e, p, _ in CASES],
)
def test_all_required_fields_absent_and_null_and_wrong_type(e, path, value):
    for kind in ["absent", "null", "wrong"]:
        if kind == "null" and path[-1] == "first_seen":
            continue
        copy = deepcopy(e)
        parent = copy
        for p in path[:-1]:
            parent = parent[p]
        if kind == "absent":
            del parent[path[-1]]
        elif kind == "null":
            parent[path[-1]] = None
        else:
            parent[path[-1]] = False if type(value) is not bool else 0
        with pytest.raises(Invalid) as exc:
            check(copy)
        assert exc.value.status == 400
        assert exc.value.code == (
            "INVALID_FIELD" if kind == "wrong" else "MISSING_FIELD"
        )


@pytest.mark.parametrize(
    "typ,field,value",
    [
        ("TRANSFER", "rail", "WIRE"),
        ("CARD_TXN", "entry_mode", "CHIP"),
        ("ANALYST_VERDICT", "verdict", "MAYBE"),
        ("LOGIN", "success", 1),
        ("ANALYST_VERDICT", "ref_seq", True),
        ("ANALYST_VERDICT", "ref_seq", 0),
    ],
)
def test_event_specific_enum_and_scalar_constraints(typ, field, value):
    e = next(x for x in examples() if x["type"] == typ)
    e[field] = value
    with pytest.raises(Invalid) as exc:
        check(e)
    assert exc.value.code == "INVALID_FIELD"
