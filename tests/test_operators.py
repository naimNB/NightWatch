import pytest
from app.rules import match


def compare(a, op, b=None):
    return match({"fact": "v", "op": op, "value": b}, {"v": a})


@pytest.mark.parametrize(
    "op", ["eq", "neq", "gt", "gte", "lt", "lte", "in", "not_in", "contains_any"]
)
def test_missing_leaf_always_false_even_negative_operators(op):
    assert not compare(None, op, [1] if op in {"in", "not_in", "contains_any"} else 1)
    assert match({"not": {"fact": "absent", "op": op, "value": 1}}, {})


@pytest.mark.parametrize(
    "a,b", [(True, 1), (False, 0), ("1", 1), (1, "1"), ("True", True), (True, "True")]
)
def test_eq_and_neq_wrong_types_both_false(a, b):
    assert not compare(a, "eq", b) and not compare(a, "neq", b)


@pytest.mark.parametrize("op", ["gt", "gte", "lt", "lte"])
@pytest.mark.parametrize(
    "a,b", [(True, 0), (0, False), ("100", 1), (1, "100"), (None, 0)]
)
def test_numeric_operators_type_rejection(op, a, b):
    assert not compare(a, op, b)


def test_integer_boundaries_and_large_values():
    for n in [-(2**80), -1, 0, 1, 2**80]:
        assert compare(n, "eq", n) and compare(n, "gte", n) and compare(n, "lte", n)
        assert not compare(n, "gt", n) and not compare(n, "lt", n)
        assert compare(n, "gt", n - 1) and compare(n, "lt", n + 1)
        assert compare(n, "neq", n + 1)


def test_lists_strict_types_and_empty_semantics():
    assert compare(True, "not_in", [1]) and not compare(True, "in", [1])
    assert compare(True, "in", [1, True])
    assert compare("", "not_in", []) and not compare("", "in", [])
    assert not compare(None, "not_in", [])


def test_unicode_case_spacing_empty_strings_and_literals():
    assert compare("e\u0301 বাংলা CASH", "contains_any", ["É", "নেই"])
    assert compare("বাংলা পাঠ", "contains_any", ["বাংলা"])
    assert compare("", "contains_any", [""])
    assert not compare("", "contains_any", [])
    assert not compare(4, "contains_any", ["4"])
    assert not compare("Cash", "eq", "cash")
    assert not compare(" Cash ", "eq", "Cash")
    assert compare("Cash", "neq", "cash")
    assert compare("", "eq", "") and not compare("", "is_missing")
    assert compare(None, "is_missing")
    # lower(), not Unicode casefold(): German sharp s must not become ss.
    assert not compare("Straße", "contains_any", ["STRASSE"])
