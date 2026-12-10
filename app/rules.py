"""Typed DSL evaluator and a conservative, extensible English compiler."""

import unicodedata
from .features import FEATURES, BUILTINS, EVENT_FIELDS

REASONS = {
    "ACCOUNT_TAKEOVER",
    "MULE_ACTIVITY",
    "SOCIAL_ENGINEERING_SCAM",
    "CARD_TESTING",
    "DORMANT_REACTIVATION",
    "NONE",
}
DECISIONS = {"APPROVE", "HOLD", "DECLINE"}
OPS = {
    "eq",
    "neq",
    "gt",
    "gte",
    "lt",
    "lte",
    "in",
    "not_in",
    "contains_any",
    "is_missing",
}


def leaf(f, o, v=None):
    return {"fact": f, "op": o, "value": v}


def names(c):
    if "fact" in c:
        return {c["fact"]}
    if "not" in c:
        return names(c["not"])
    return set().union(*(names(x) for x in c.get("all", c.get("any", []))))


def match(c, values):
    if "all" in c:
        return all(match(x, values) for x in c["all"])
    if "any" in c:
        return any(match(x, values) for x in c["any"])
    if "not" in c:
        return not match(c["not"], values)
    a, b, o = values.get(c["fact"]), c.get("value"), c["op"]
    if o == "is_missing":
        return a is None
    if a is None:
        return False
    if o in ("eq", "neq"):
        return type(a) is type(b) and ((a == b) if o == "eq" else (a != b))
    if o in ("gt", "gte", "lt", "lte"):
        if type(a) is not int or type(b) is not int:
            return False
        return {"gt": a > b, "gte": a >= b, "lt": a < b, "lte": a <= b}[o]
    if o in ("in", "not_in"):
        if not isinstance(b, list):
            return False
        found = any(type(a) is type(x) and a == x for x in b)
        return found if o == "in" else not found
    if o == "contains_any":
        norm = lambda s: unicodedata.normalize("NFC", s).lower()
        return (
            isinstance(a, str)
            and isinstance(b, list)
            and any(isinstance(x, str) and norm(x) in norm(a) for x in b)
        )
    return False


def validate(c, depth=0):
    if not isinstance(c, dict) or depth > 8:
        raise ValueError("condition")
    if "fact" in c:
        if not isinstance(c["fact"], str) or c.get("op") not in OPS:
            raise ValueError("leaf")
        return
    if len(c) != 1:
        raise ValueError("group")
    k = next(iter(c))
    if k == "not":
        validate(c[k], depth + 1)
    elif k in ("all", "any") and isinstance(c[k], list):
        for x in c[k]:
            validate(x, depth + 1)
    else:
        raise ValueError("group")


def compile_one(rule):
    from .compiler import compile_text

    condition, then, stop = compile_text(rule["text"])
    validate(condition)
    return {"id": rule["id"], "when": condition, "then": then, "stop": stop}


def compile_rules(rules):
    return [
        compile_one(r)
        for r in sorted(rules["rules"], key=lambda r: (r["priority"], r["id"]))
        if r["enabled"]
    ]
