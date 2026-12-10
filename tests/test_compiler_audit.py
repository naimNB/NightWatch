"""Independent phase-2 counterexamples; exact trees and decision boundaries."""

import asyncio
import itertools

import pytest

from app.compiler import CompileError, compile_text
from app.engine import Engine
from app.rules import match
from test_engine import event, rules, start, transfer
from test_ledger import rule


def condition(phrase):
    return compile_text(
        f"If {phrase}, hold it as mule activity and keep checking the rest."
    )[0]


def leaf(fact, op="eq", value=True):
    return {"fact": fact, "op": op, "value": value}


AMOUNT = leaf("event.amount", "gte", 5000)
NEW = leaf("counterparty.is_new")


@pytest.mark.parametrize("separator", [" or ", ", or ", "; or "])
@pytest.mark.parametrize(
    "amount,new", list(itertools.product([4999, 5000, 5001], [False, True]))
)
def test_disjunction_preserves_both_conditions(separator, amount, new):
    c = condition("the amount is at least 5000 taka" + separator + "the payee is new")
    assert c == {"any": [AMOUNT, NEW]}
    assert match(c, {"event.amount": amount, "counterparty.is_new": new}) is (
        amount >= 5000 or new
    )


@pytest.mark.parametrize("separator", [" and ", ", and ", ", ", "; "])
def test_and_lists_remain_conjunctions(separator):
    c = condition("the amount is at least 5000" + separator + "the payee is new")
    assert c == {"all": [AMOUNT, NEW]}
    for amount, new in itertools.product([4999, 5000, 5001], [False, True]):
        assert match(c, {"event.amount": amount, "counterparty.is_new": new}) is (
            amount >= 5000 and new
        )


@pytest.mark.parametrize("comparison", ["at least", "more than", "less than"])
@pytest.mark.parametrize("outer_not", [False, True])
def test_unsupported_inline_negation_is_not_an_unknown_fact(comparison, outer_not):
    # RL 1.7 prescribes an explicit whole-group NOT, not these inline negations.
    text = f"the amount is not {comparison} 5000"
    if outer_not:
        text = "it is not the case that " + text
    with pytest.raises(CompileError):
        condition(text)


@pytest.mark.parametrize(
    "comparison,op", [("at least", "gte"), ("more than", "gt"), ("less than", "lt")]
)
def test_documented_not_keeps_known_fact_and_missing_semantics(comparison, op):
    c = condition(f"it is not the case that the amount is {comparison} 5000")
    assert c == {"not": leaf("event.amount", op, 5000)}
    for amount in [None, True, "5000", 4999, 5000, 5001]:
        positive = False
        if type(amount) is int:
            positive = {
                "gte": amount >= 5000,
                "gt": amount > 5000,
                "lt": amount < 5000,
            }[op]
        assert match(c, {"event.amount": amount}) is (not positive)


@pytest.mark.parametrize(
    "phrase",
    [
        "the amount is at least 5000 but the payee is new",
        'the amount is at least 5000 and the payee is new or the memo equals "x"',
        'the amount is at least 5000 or the payee is new and the memo equals "x"',
    ],
)
def test_unsupported_or_ambiguous_compounds_are_not_silently_accepted(phrase):
    # RL 1.7 excludes bare mixed AND/OR; "but" is outside its grouping forms.
    with pytest.raises(CompileError):
        condition(phrase)


@pytest.mark.parametrize("separator", [" or ", ", or "])
def test_outer_not_preserves_disjunction_and_genuine_unknown(separator):
    c = condition(
        "it is not the case that (the amount is at least 5000"
        + separator
        + "the risk score is at least 9)"
    )
    assert c == {"not": {"any": [AMOUNT, leaf("unknown.risk score", "gte", 9)]}}
    for amount in [None, 4999, 5000, 5001]:
        assert match(c, {"event.amount": amount}) is (amount is None or amount < 5000)
    missing = condition("the risk score is missing or null")
    assert missing == leaf("unknown.risk score", "is_missing", None)
    assert match(missing, {})


@pytest.mark.parametrize(
    "prefix,key,separator",
    [
        ("either ", "any", ", or "),
        ("any one of these: ", "any", ", or "),
        ("both ", "all", ", and "),
        ("all of these: ", "all", ", and "),
    ],
)
def test_explicit_groups_and_punctuation(prefix, key, separator):
    c = condition(
        prefix + "the amount is at least 5000" + separator + "the payee is new"
    )
    assert c == {key: [AMOUNT, NEW]}


def test_nested_group_boundaries_and_quoted_logical_words():
    text = 'both (the amount is 5000 taka or more, or the payee is new) and (either the memo equals "বাংলা, and or but not" or the amount is -5 or less)'
    c = condition(text)
    assert c == {
        "all": [
            {"any": [AMOUNT, NEW]},
            {
                "any": [
                    leaf("event.memo", "eq", "বাংলা, and or but not"),
                    leaf("event.amount", "lte", -5),
                ]
            },
        ]
    }
    assert match(
        c,
        {
            "event.amount": 5000,
            "counterparty.is_new": False,
            "event.memo": "বাংলা, and or but not",
        },
    )
    assert not match(
        c,
        {
            "event.amount": 4999,
            "counterparty.is_new": False,
            "event.memo": "বাংলা, and or but not",
        },
    )
    assert not match(
        c, {"event.amount": 5000, "counterparty.is_new": False, "event.memo": "other"}
    )


@pytest.mark.parametrize(
    "amount,new", list(itertools.product([4999, 5000, 5001], [False, True]))
)
def test_or_rule_changes_real_transaction_decision(amount, new):
    async def scenario():
        eng = Engine()
        try:
            first = start(
                [
                    rule(
                        condition="the amount is at least 5000 taka, or the payee is new"
                    )
                ]
            )
            first["config"]["accounts"][0]["balance"] = 20000
            assert (await eng.decide(first))[0] == 200
            tx = transfer(2, amount)
            tx["counterparty"]["first_seen"] = None if new else "2026-01-01"
            status, body = await eng.decide(tx)
            assert status == 200
            expected = "HOLD" if amount >= 5000 or new else "APPROVE"
            assert body["decision"] == expected
            assert body["matched_rules"] == (["r"] if expected == "HOLD" else [])
            assert body["balance_after"] == 20000 - amount
            assert (await eng.decide(tx)) == (status, body)
        finally:
            await eng.close()

    asyncio.run(scenario())


def test_rejected_malformed_update_keeps_previous_rules_and_caches_422():
    async def scenario():
        eng = Engine()
        try:
            await eng.decide(start([rule(decision="DECLINE")]))
            update = event(
                2,
                "RULES_UPDATE",
                rules=rules([rule(condition="the amount is not at least 5000")]),
            )
            failed = (422, {"error": "COMPILATION_FAILED"})
            assert await eng.decide(update) == failed
            assert await eng.decide(update) == failed
            assert (await eng.decide(transfer(3)))[1]["decision"] == "DECLINE"
        finally:
            await eng.close()

    asyncio.run(scenario())


# Cross-operator composition checks use independently stated trees and truth values.
COMPARISONS = [
    (
        "the amount equals 5000",
        leaf("event.amount", "eq", 5000),
        [4999, 5000, None],
        [False, True, False],
    ),
    (
        "the amount is not equal to 5000",
        leaf("event.amount", "neq", 5000),
        [4999, 5000, None],
        [True, False, False],
    ),
    (
        "the amount is more than 5000",
        leaf("event.amount", "gt", 5000),
        [5000, 5001, None],
        [False, True, False],
    ),
    ("the amount is 5000 or more", AMOUNT, [4999, 5000, None], [False, True, False]),
    (
        "the amount is less than 5000",
        leaf("event.amount", "lt", 5000),
        [4999, 5000, None],
        [True, False, False],
    ),
    (
        "the amount is 5000 or less",
        leaf("event.amount", "lte", 5000),
        [5000, 5001, None],
        [True, False, False],
    ),
    (
        "the amount is one of 4999, 5001",
        leaf("event.amount", "in", [4999, 5001]),
        [4999, 5000, None],
        [True, False, False],
    ),
    (
        "the amount is none of 4999, 5001",
        leaf("event.amount", "not_in", [4999, 5001]),
        [4999, 5000, None],
        [False, True, False],
    ),
    (
        'the memo contains any of these, ignoring case: "É", "and or but"',
        leaf("event.memo", "contains_any", ["É", "and or but"]),
        ["e\u0301", "none", None],
        [True, False, False],
    ),
    (
        "the memo is missing or null",
        leaf("event.memo", "is_missing", None),
        ["", "text", None],
        [False, False, True],
    ),
    (
        'the risk score is not equal to the string "and or but"',
        leaf("unknown.risk score", "neq", "and or but"),
        [None],
        [False],
    ),
]


@pytest.mark.parametrize("phrase,expected,values,truths", COMPARISONS)
@pytest.mark.parametrize(
    "separator,key",
    [(" or ", "any"), (", or ", "any"), (" and ", "all"), (", and ", "all")],
)
def test_every_operator_composes_without_stealing_a_sibling(
    phrase, expected, values, truths, separator, key
):
    c = condition(phrase + separator + "the payee is new")
    assert c == {key: [expected, NEW]}
    for value, truth in zip(values, truths):
        for new in [False, True]:
            result = truth or new if key == "any" else truth and new
            facts = {expected["fact"]: value, "counterparty.is_new": new}
            assert match(c, facts) is result
            assert match({"not": c}, facts) is (not result)


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "the customer has failed to log in 3 or more times in the 30 minutes before this event or their SIM was swapped 19 minutes ago or less",
            {
                "any": [
                    leaf("f.failed_logins_30m", "gte", 3),
                    leaf("f.mins_since_sim_swap", "lte", 19),
                ]
            },
        ),
        (
            "the available balance is at least 5000 or the hour a clock in Dhaka showed is at least 22",
            {
                "any": [
                    leaf("account.balance", "gte", 5000),
                    leaf("txn.hour", "gte", 22),
                ]
            },
        ),
        (
            "any one of these: the amount equals 1, the amount equals 2, or the amount equals 3",
            {"any": [leaf("event.amount", "eq", n) for n in (1, 2, 3)]},
        ),
    ],
)
def test_verbal_features_builtins_and_spoken_or_list(text, expected):
    assert condition(text) == expected
    assert condition("it is not the case that (" + text + ")") == {"not": expected}


def test_rejected_malformed_start_uses_default_and_consumes_sequence():
    async def scenario():
        eng = Engine()
        try:
            first = start(
                [rule(condition="the amount is at least 5000 but the payee is new")]
            )
            assert await eng.decide(first) == (422, {"error": "COMPILATION_FAILED"})
            assert await eng.decide(first) == (422, {"error": "COMPILATION_FAILED"})
            assert (await eng.decide(transfer(2)))[1]["decision"] == "APPROVE"
        finally:
            await eng.close()

    asyncio.run(scenario())
