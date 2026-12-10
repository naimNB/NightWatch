"""Deterministic semantic compiler for the published spoken-rule conventions.

Quoted literals are replaced before any language processing. The resolver maps
meanings to the finite official catalog; it never creates new history features.
Unsupported or ambiguous grammar raises CompileError, triggering the specified 422.
"""

import json
import re
from functools import lru_cache

from .features import FEATURES


class CompileError(ValueError):
    pass


def leaf(fact, op="eq", value=True):
    return {"fact": fact, "op": op, "value": value}


EVENT_NAMES = {
    "login": "LOGIN",
    "log in": "LOGIN",
    "device change": "DEVICE_CHANGE",
    "sim swap": "SIM_SWAP",
    "password reset": "PASSWORD_RESET",
    "beneficiary add": "BENEFICIARY_ADD",
    "beneficiary addition": "BENEFICIARY_ADD",
    "transfer": "TRANSFER",
    "mfs cash-out": "MFS_CASHOUT",
    "mfs cashout": "MFS_CASHOUT",
    "card payment": "CARD_TXN",
    "bill payment": "BILL_PAY",
    "salary credit": "SALARY_CREDIT",
    "incoming remittance": "REMITTANCE_IN",
    "analyst verdict": "ANALYST_VERDICT",
    "session start": "SESSION_START",
    "session end": "SESSION_END",
    "rules update": "RULES_UPDATE",
}
ENUMS = {
    **EVENT_NAMES,
    "npsb": "NPSB",
    "beftn": "BEFTN",
    "rtgs": "RTGS",
    "internal": "INTERNAL",
    "internal transfer": "INTERNAL",
    "at this bank": "INTERNAL",
    "within this bank": "INTERNAL",
    "student": "STUDENT",
    "students": "STUDENT",
    "salaried": "SALARIED",
    "salaried customers": "SALARIED",
    "business": "BUSINESS",
    "business customers": "BUSINESS",
    "elderly": "ELDERLY",
    "elderly customers": "ELDERLY",
    "expat family": "EXPAT_FAMILY",
    "expat families": "EXPAT_FAMILY",
    "expatriate family": "EXPAT_FAMILY",
    "expatriate families": "EXPAT_FAMILY",
    "general": "GENERAL",
    "general customers": "GENERAL",
    "online": "ONLINE",
    "pos": "POS",
    "point of sale": "POS",
    "at a point of sale": "POS",
    "fraud": "FRAUD",
    "fraudulent": "FRAUD",
    "legit": "LEGIT",
    "legitimate": "LEGIT",
    "60+": "60+",
    "aged 60 or more": "60+",
    "60 or more": "60+",
}
for band in ("18-25", "26-35", "36-45", "46-59"):
    ENUMS[band] = band
    ENUMS["aged " + band] = band
    ENUMS["aged " + band.replace("-", " to ")] = band


# Meaning aliases, deliberately independent of rule IDs, thresholds and fixtures.
FIELD_ALIASES = [
    (
        "event.counterparty.first_seen",
        r"(?:date.*(?:first paid|first payment).*payee|payee.*first.*(?:date|paid)|date.*first.*payee)",
    ),
    (
        "event.counterparty.account_id",
        r"(?:payee|counterparty|recipient)'?s? account(?: identifier| id)?",
    ),
    ("event.counterparty.bank", r"(?:payee|counterparty|recipient)'?s? bank"),
    ("event.counterparty.name", r"(?:payee|counterparty|recipient)'?s? name"),
    (
        "event.beneficiary.account_id",
        r"(?:saved payee|beneficiary)'?s? account(?: identifier| id)?|account saved as a payee",
    ),
    ("event.beneficiary.bank", r"(?:saved payee|beneficiary)'?s? bank"),
    ("event.beneficiary.name", r"(?:saved payee|beneficiary)'?s? name"),
    ("event.merchant.country", r"merchant'?s? country"),
    ("event.merchant.category", r"merchant'?s? category|what the merchant sells"),
    ("event.merchant.id", r"merchant(?: identifier| id)?"),
    (
        "event.customer.account_age_days",
        r"(?:number of )?days since (?:the )?(?:customer'?s? )?account was opened|(?:customer'?s? )?account age(?: in days)?|how many days.*account.*opened",
    ),
    (
        "event.customer.last_active_days",
        r"(?:number of )?days since (?:the )?customer was last active(?: before tonight)?|(?:customer'?s? )?last active days|days (?:inactive|since last activity)(?: before tonight)?",
    ),
    (
        "event.customer.avg_monthly_out",
        r"(?:customer'?s? )?average monthly outgoing (?:amount|payments?)(?: in taka)?|(?:customer'?s? )?monthly outgoing average",
    ),
    (
        "event.customer.home_geo",
        r"(?:customer'?s? )?(?:usual|home) (?:city|district|place|location)(?: or district)?",
    ),
    ("event.customer.segment", r"(?:customer'?s? )?segment"),
    ("event.customer.age_band", r"(?:customer'?s? )?age (?:band|group)"),
    ("event.customer.id", r"customer(?: identifier| id)?"),
    (
        "event.account_id",
        r"(?:customer'?s? )?(?:own |source )?account(?: at (?:the|this) bank)?(?: identifier| id)?",
    ),
    (
        "event.old_device_id",
        r"(?:old|previous) device(?: identifier| id)?|device before the change",
    ),
    ("event.new_device_id", r"new device(?: identifier| id)?|device after the change"),
    ("event.device_id", r"(?:current )?device(?: used)?(?: identifier| id)?"),
    ("event.entry_mode", r"(?:card'?s? )?entry mode|how the card was used"),
    ("event.card_id", r"card(?: used)?(?: identifier| id)?"),
    (
        "event.agent_id",
        r"(?:mfs )?agent(?: who paid (?:the )?cash[- ]?out)?(?: identifier| id)?",
    ),
    (
        "event.biller_category",
        r"biller category|(?:what )?(?:kind|category) of (?:the )?bill",
    ),
    (
        "event.source_country",
        r"(?:remittance'?s? )?source country|country (?:the )?remittance came from|where the remittance came from",
    ),
    ("event.source", r"(?:salary'?s? )?source|who paid the salary|salary payer"),
    (
        "event.success",
        r"(?:whether )?(?:the )?login (?:worked|succeeded)|login success",
    ),
    ("event.method", r"(?:password )?reset method|how the password was reset"),
    (
        "event.ref_seq",
        r"(?:sequence number|seq) of (?:the )?(?:earlier )?event (?:the )?verdict is about|referenced sequence(?: number)?",
    ),
    ("event.verdict", r"(?:analyst'?s? )?verdict"),
    ("event.rail", r"(?:transfer )?rail"),
    (
        "event.memo",
        r"(?:customer'?s? )?memo|free text (?:the )?customer wrote|payment memo",
    ),
    (
        "event.geo",
        r"where (?:this|the) event was made|(?:event'?s? |current )?(?:city|district|location|place)|geo",
    ),
    (
        "event.type",
        r"(?:event|payment|transaction) (?:type|kind)|kind of (?:event|payment|transaction)",
    ),
    (
        "event.amount",
        r"(?:payment'?s? |transaction'?s? |current )?amount(?: in (?:whole )?taka)?",
    ),
]


def clean(s):
    s = s.strip(" ,;:.")
    return re.sub(r"^(?:(?:the|this|their|its|our)\s+)+", "", s).strip()


def structural_words(s):
    """Hide conjunctions belonging to a fact description, not a condition group."""
    kind = r"(?:transfers?|logins?|mfs cash-outs?|card payments?|bill payments?)"
    s = re.sub(rf"{kind}(?:\s*(?:,\s*(?:and|or)?|or|and)\s*{kind})+", "event kinds", s)
    s = re.sub(r"city or district", "place", s)
    s = re.sub(
        r"(?:,?\s*and)?\s*,?\s*including (?:the )?current event|and (?:the current|this event|this one)",
        "",
        s,
    )
    return s


def resolve_fact(description):
    """Resolve a complete fact description. None denotes an unknown keyword."""
    s = clean(description)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"^(?:value of |whether )", "", s)
    if re.fullmatch(r"(?:customer's )?account was opened", s):
        return "event.customer.account_age_days"
    if re.fullmatch(r"customer was last active(?: before tonight)?", s):
        return "event.customer.last_active_days"
    # Built-ins, before event field aliases.
    if re.search(
        r"(?:could still spend|available balance|spendable balance|balance.*before (?:this|the) event)",
        s,
    ):
        return "account.balance"
    if re.search(r"(?:hour.*(?:dhaka|clock)|dhaka.*hour)", s):
        return "txn.hour"
    if re.search(
        r"(?:geo|location|place|city|district).*(?:equals?|matches?|same as|is exactly).*(?:home|usual)",
        s,
    ):
        return "txn.geo_is_home"
    if re.search(
        r"(?:percentage|percent|pct|amount.*100).*(?:monthly|average)|amount.*(?:as a|percentage of|percent of).*monthly",
        s,
    ):
        return "txn.amount_pct_of_monthly_avg"
    if not re.search(r"sum|count|number|total", s) and re.search(
        r"(?:payee.*(?:is new|never paid before)|new payee|never paid.*payee)", s
    ):
        return "counterparty.is_new"
    if re.search(
        r"(?:confirmed.*(?:payee|fraudster)|payee.*confirmed|payee.*known.*fraud)", s
    ):
        return "counterparty.confirmed_fraud"
    if (
        re.search(r"(?:days.*first paid|first paid.*days|days.*first payment).*", s)
        and "payee" in s
    ):
        return "counterparty.first_seen_days"
    if "beneficiar" in s and re.search(r"minute|ago|since", s):
        return "counterparty.mins_since_beneficiary_add"

    if re.search(r"sim (?:was |has been )?(?:swapped|replaced)|latest sim swap", s):
        return "f.mins_since_sim_swap"
    # Historical features are identified by aggregation, grouping and window.
    history = bool(
        re.search(
            r"earlier|previous|latest|last |before this|before the|already|minutes? (?:ago|since)|number of|count of|sum of|largest|maximum|different|distinct",
            s,
        )
    )
    if history:
        outgoing = "outgoing payment" in s
        cash = bool(re.search(r"cash[- ]?outs?", s))
        card = "card payment" in s or "card transaction" in s
        transfer = "transfer" in s
        login = bool(re.search(r"logins?|log in", s))
        failure = bool(re.search(r"fail|unsuccessful|success.*false", s))
        device_key = bool(
            re.search(
                r"same device|on this device|using this device|from this device|device has",
                s,
            )
        )
        customer_key = bool(
            re.search(r"same customer|customer has|customer'?s?|their", s)
        )
        payee_key = bool(
            re.search(r"same payee|same counterparty|to this payee|to the payee", s)
        )
        distinct = bool(re.search(r"different|distinct|unique", s))
        include = bool(
            re.search(
                r"(?:including|includes?|also counts?|counting) (?:the |this )?current|including this (?:one|event|payment)|this (?:event|one) (?:also )?(?:counts|included)|current (?:event|one|payment) (?:also )?counts",
                s,
            )
        )
        # Exclusion wording overrides an incidental mention of 'current event'.
        if re.search(
            r"current .*does not count|exclud(?:e|es|ing).*current|not including", s
        ):
            include = False
        wm = re.search(
            r"(?:last|past|preceding|previous)\s+(-?\d+)\s+minutes?|(?:in|during|over) (?:the )?(-?\d+) minutes? (?:before|preceding)|window of (-?\d+) minutes?",
            s,
        )
        window = int(next(x for x in wm.groups() if x is not None)) if wm else None
        if window is not None:
            agg = (
                "distinct"
                if distinct
                else (
                    "sum"
                    if re.search(
                        r"sum|total (?:amount|taka)|total.*sent|amount.*total", s
                    )
                    else (
                        "max"
                        if re.search(r"largest|maximum|biggest|highest", s)
                        else "count"
                    )
                )
            )
            name = None
            if outgoing:
                if agg == "sum":
                    name = f"out_sum_{window}m" + ("_inc" if include else "")
                elif agg == "count":
                    name = "out_cnt_60m" if window == 60 else f"out_count_{window}m"
            elif login and device_key:
                if distinct and ("customer" in s or "people" in s):
                    name = f"dev_people_{window}m"
                elif failure:
                    name = f"dev_fail_{window}m"
            elif device_key and (transfer or cash) and not distinct:
                # This feature's filter is part of its meaning, not a tunable threshold.
                if re.search(r"(?:at least 10000|10000(?: taka)? or more)", s):
                    name = f"dev_big_{window}m"
            elif payee_key and transfer and distinct:
                name = (
                    {
                        (15, True): "senders_15m",
                        (30, True): "cp_senders_30m",
                        (60, True): "senders_to_cp_60m",
                        (60, False): "payers_60m",
                    }
                ).get((window, include))
            elif login and distinct and "device" in s:
                name = f"devices_{window}m"
            elif transfer and login and agg == "sum":
                name = f"cust_amt_{window}m"
            elif login and failure:
                name = "failed_25m" if window == 25 else f"failed_logins_{window}m"
            elif card:
                if agg == "max":
                    name = f"card_max_{window}m"
                elif re.search(
                    r"(?:at most 100|no more than 100|100(?: taka)? or less)", s
                ):
                    name = f"small_card_{window}m"
                else:
                    name = {
                        5: "card_cnt_5m",
                        10: "card_count_10m",
                        15: "card_txn_15m",
                        30: "card_30m",
                    }.get(window)
            elif cash:
                if distinct and "agent" in s:
                    name = f"agents_{window}m"
                elif agg == "max":
                    name = f"cash_max_{window}m"
                elif customer_key and "same account" not in s:
                    name = f"cash_count_{window}m"
                else:
                    name = f"cashouts_{window}m"
            elif "bill payment" in s:
                name = f"bills_{window}m"
            elif transfer:
                if agg == "max":
                    name = f"tr_max_{window}m"
                elif agg == "sum" and re.search(
                    r"never paid|new payee|first.*(?:missing|null)", s
                ):
                    name = f"out_new_sum_{window}m"
            if name and "f." + name in FEATURES:
                definition = FEATURES["f." + name]
                # Explicit grouping and filters must match the published feature.
                # Similar-looking undefined features read missing instead of borrowing
                # a catalog feature with a different grouping key or threshold.
                described_key = (
                    "device_id"
                    if device_key
                    else (
                        "counterparty.account_id"
                        if payee_key
                        else (
                            "card_id"
                            if "same card" in s or "this card" in s
                            else (
                                "account_id"
                                if "same account" in s
                                or "this account" in s
                                or "account has" in s
                                else "customer.id" if customer_key else None
                            )
                        )
                    )
                )
                if described_key is not None and definition[0] != described_key:
                    return None
                described_types = set()
                if outgoing:
                    described_types = {
                        "TRANSFER",
                        "MFS_CASHOUT",
                        "CARD_TXN",
                        "BILL_PAY",
                    }
                else:
                    if transfer:
                        described_types.add("TRANSFER")
                    if cash:
                        described_types.add("MFS_CASHOUT")
                    if card:
                        described_types.add("CARD_TXN")
                    if login:
                        described_types.add("LOGIN")
                    if "bill payment" in s:
                        described_types.add("BILL_PAY")
                if described_types and described_types != definition[1]:
                    return None
                filter_amounts = re.findall(
                    r"(?:at least|no more than|at most|more than|less than) (-?\d+)|(-?\d+)(?: taka)? or (?:more|less)",
                    s,
                )
                filter_values = [int(a or b) for a, b in filter_amounts]
                required_filter = (
                    10000
                    if name == "dev_big_60m"
                    else 100 if name == "small_card_10m" else None
                )
                if filter_values and (
                    required_filter is None or filter_values != [required_filter]
                ):
                    return None
                if definition[4] == include:
                    return "f." + name
            return None  # Never invent an unsupported window/filter/inclusion variant.
        if re.search(r"minutes?|ago|since", s):
            suffix = None
            if "sim" in s and re.search(r"swap|replace", s):
                suffix = "sim_swap"
            elif "device" in s and re.search(r"chang|moved", s):
                suffix = "device_change"
            elif "reset" in s:
                suffix = "reset"
            elif login:
                suffix = "fail" if failure else "login"
            elif outgoing:
                suffix = "out"
            if suffix:
                return "f.mins_since_" + suffix
        if re.search(r"latest|last |most recent", s):
            if "memo" in s:
                if cash and transfer:
                    return "f.last_out_memo"
                if transfer:
                    return "f.last_memo"
            if "reset" in s and "method" in s:
                return "f.last_reset_method"
            if "device" in s and re.search(r"new|after|moved to", s):
                return "f.new_device"
    for name, pattern in FIELD_ALIASES:
        if re.fullmatch(pattern, s):
            return name
    return None


class Compiler:
    def __init__(self, text):
        self.literals = []

        def mask(m):
            token = f"@q{len(self.literals)}@"
            self.literals.append(json.loads(m[0]))
            return token

        # JSON escaping is supported, while exact spaces, case and Unicode survive.
        self.text = re.sub(r'"(?:[^"\\]|\\.)*"', mask, text)
        if '"' in self.text:
            raise CompileError("unclosed quoted literal")
        self.text = re.sub(
            r"\s+", " ", self.text.lower().replace("’", "'").replace("−", "-")
        ).strip()

    def value(self, s):
        s = s.strip(" ,:;.")
        s = re.sub(r"^(?:(?:the )?(?:number|integer|boolean|string|value)\s+)", "", s)
        m = re.fullmatch(r"@q(\d+)@", s)
        if m:
            return self.literals[int(m[1])]
        if s in ("true", "false", "null"):
            return {"true": True, "false": False, "null": None}[s]
        if re.fullmatch(r"-?\d+", s):
            return int(s)
        s = re.sub(r"^(?:an? |the )", "", s)
        if s in ENUMS:
            return ENUMS[s]
        raise CompileError("unrecognized value")

    def values(self, s):
        s = re.sub(
            r"^(?:these(?: values)?\s*:?\s*|the following(?: values)?\s*:?\s*)",
            "",
            s.strip(),
        )
        if re.fullmatch(
            r"(?:an? )?empty list(?: of (?:values|strings))?(?:,? which is (?:always|never) true)?",
            s.strip(" ."),
        ):
            return []
        parts = re.split(r"\s*[,;]\s*(?:(?:and|or)\s+)?|\s+(?:and|or)\s+", s)
        return [self.value(p) for p in parts if p.strip()]

    def atom(self, s):
        s = s.strip(" ,;:.")
        # RL 1.7 supplies whole-group NOT and excludes ambiguous extra syntax.
        # These must not degrade into a missing keyword or a partial known fact.
        if re.search(
            r"\bbut\b|\b(?:is|are|was|were) not (?:at least|more than|less than)\b", s
        ):
            raise CompileError("unsupported connective or inline negation")
        # Empty boolean groups explicitly state their identity.
        if re.fullmatch(
            r"all of (?:an? )?empty (?:list|group) of conditions(?: are met)?(?:,? which is always true)?",
            s,
        ):
            return {"all": []}
        if re.fullmatch(
            r"(?:any(?: one)? of|either of) (?:an? )?empty (?:list|group) of conditions(?: (?:is|are) met)?(?:,? which is never true)?",
            s,
        ):
            return {"any": []}

        if re.search(
            r"\b(?:both|either|all of these|any one of these|it is not the case that|things come together)\b",
            s,
        ):
            raise CompileError("group is not a leaf")
        # Remove only descriptive event-kind parentheses, never logical groups.
        s = re.sub(
            r"\((?:a )?transfers?, (?:an? )?mfs cash-outs?, (?:a )?card payments? or (?:a )?bill payments?\)",
            "",
            s,
        )
        s = re.sub(r"\s+", " ", s).strip()
        # Prefer operators with explicit left and right sides; reverse search avoids
        # treating a historical filter as the comparison of the feature itself.
        patterns = [
            ("is_missing", r"\s+(?:is|are) missing or null$"),
            ("contains_any", r"\s+contains? any of these,? ignoring case\s*:\s*"),
            ("not_in", r"\s+(?:is|are) none of\s+"),
            ("in", r"\s+(?:is|are) one of\s+"),
            ("neq", r"\s+(?:is|are) (?:not equal to|something other than)\s+"),
            ("gte", r"\s+(?:(?:is|are|was|were|equals?)\s+)?at least\s+"),
            (
                "lte",
                r"\s+(?:(?:is|are|was|were|equals?)\s+)?(?:no more than|at most)\s+",
            ),
            ("gt", r"(?<!no)\s+(?:(?:is|are|was|were)\s+)?more than\s+"),
            ("lt", r"\s+(?:(?:is|are|was|were)\s+)?less than\s+"),
            ("eq", r"\s+(?:equals?|is equal to|are equal to|is|are|was|were)\s+"),
        ]
        candidates = []
        for op, pattern in patterns:
            for m in re.finditer(pattern, s):
                candidates.append((m.start(), m.end(), op))
        for begin, end, op in sorted(candidates, reverse=True):
            desc, rhs = s[:begin], s[end:]
            try:
                if op == "is_missing":
                    value = None
                elif op in ("in", "not_in", "contains_any"):
                    value = self.values(rhs)
                else:
                    suffix = re.fullmatch(
                        r"(.+?)(?:\s+(?:taka|minutes?|days|times|percent))?(?:\s+ago)?\s+or (more|less)",
                        rhs,
                    )
                    if resolve_fact(desc) == "event.customer.age_band" and rhs in ENUMS:
                        suffix = None
                    if suffix and op == "eq":
                        op, rhs = ("gte" if suffix[2] == "more" else "lte"), suffix[1]
                    rhs = re.sub(
                        r"\s+(?:taka|minutes?|days|percent)(?:\s+ago)?$", "", rhs
                    )
                    value = self.value(rhs)
            except (ValueError, IndexError):
                continue
            structural = structural_words(desc)
            if re.search(
                r"\b(?:and|or|both|either|all of|any one|not the case)\b|[,;:]",
                structural,
            ):
                continue
            fact = resolve_fact(desc)
            if (
                clean(desc) in {"it", "event", "this event", "this"}
                and value in EVENT_NAMES.values()
            ):
                fact = "event.type"
            if clean(desc) == "customer" and "@q" not in rhs:
                if isinstance(value, str) and value in {
                    "STUDENT",
                    "SALARIED",
                    "BUSINESS",
                    "ELDERLY",
                    "EXPAT_FAMILY",
                    "GENERAL",
                }:
                    fact = "event.customer.segment"
            if fact is None:
                # Unknown *atomic* meanings are missing. Do not swallow a group as
                # an unknown leaf just because it ends with a valid comparison.
                if not desc.strip():
                    continue
                fact = "unknown." + clean(desc)
            return leaf(fact, op, value)

        # A verb phrase cannot consume a sibling condition. Feature-kind lists
        # use 'or'; their complete meaning is resolved before this fallback.
        structural = re.sub(r"\bor (?:more|less)\b", "", structural_words(s))
        compound = bool(re.search(r",|;|\b(?:and|or)\b", structural))
        # Verb phrases place the comparison inside a feature description.
        for m in re.finditer(
            r"(?:(at least|no more than|at most|more than|less than)\s+(-?\d+)|(-?\d+)\s+(?:taka\s+|(?:minutes?|days)\s+(?:ago\s+)?|times\s+)?or (more|less))",
            s,
        ):
            if compound:
                continue
            op = {
                "at least": "gte",
                "no more than": "lte",
                "at most": "lte",
                "more than": "gt",
                "less than": "lt",
            }.get(m[1]) or ("gte" if m[4] == "more" else "lte")
            value = int(m[2] or m[3])
            desc = s[: m.start()] + " " + s[m.end() :]
            fact = resolve_fact(desc)
            if fact:
                return leaf(fact, op, value)

        # Boolean facts and enum-valued conditions spoken without 'equals'.
        if re.fullmatch(
            r"(?:it's|it is|this is|this event is|the event is) (?:an? )?transfer to a payee .+never paid before",
            s,
        ):
            return leaf("counterparty.is_new")
        if re.fullmatch(
            r"(?:the |this )?(?:payee (?:is new|has been confirmed as a fraudster)|(?:bank'?s? )?analysts have confirmed this payee as a fraudster)",
            s,
        ):
            return leaf(
                "counterparty.confirmed_fraud"
                if "fraud" in s
                else "counterparty.is_new"
            )
        if re.fullmatch(
            r"(?:the )?(?:event'?s? )?(?:geo|location|place|city|district) (?:is|matches|equals) (?:exactly )?(?:the )?customer'?s? (?:home|usual) (?:city|district|place|location)",
            s,
        ):
            return leaf("txn.geo_is_home")
        m = re.fullmatch(r"(?:it's|it is|this is|this event is|the event is) (.+)", s)
        if m:
            try:
                return leaf("event.type", "eq", self.value(m[1]))
            except CompileError:
                pass
        m = re.fullmatch(r"(?:the )?(?:transfer is )?sent (?:by|via|over) (.+)", s)
        if m:
            try:
                return leaf("event.rail", "eq", self.value(m[1]))
            except CompileError:
                pass
        m = re.fullmatch(r"(?:the )?customer (?:is|belongs to) (.+)", s)
        if m:
            try:
                v = self.value(m[1])
                return leaf(
                    (
                        "event.customer.age_band"
                        if v in {"18-25", "26-35", "36-45", "46-59", "60+"}
                        else "event.customer.segment"
                    ),
                    "eq",
                    v,
                )
            except CompileError:
                pass
        if s in (
            "elderly customers",
            "salaried customers",
            "business customers",
            "students",
        ):
            return leaf("event.customer.segment", "eq", ENUMS[s])
        raise CompileError("unsupported atomic wording")

    def parse(self, text):
        calls = 0

        @lru_cache(maxsize=4096)
        def rec(s, depth=0):
            nonlocal calls
            calls += 1
            if calls > 4000 or depth > 128:
                raise CompileError("condition complexity")
            s = s.strip(" ,;:.")
            # Unwrap a complete logical parenthesis pair.
            if s.startswith("(") and s.endswith(")"):
                balance = 0
                for i, c in enumerate(s):
                    balance += (c == "(") - (c == ")")
                    if balance == 0:
                        break
                if i == len(s) - 1:
                    return rec(s[1:-1], depth + 1)
            try:
                return self.atom(s)
            except CompileError:
                pass
            prefix = "it is not the case that "
            if s.startswith(prefix):
                return {"not": rec(s[len(prefix) :], depth + 1)}
            # Explicit binary groups bind nested children without boolean precedence guesses.
            for word, conjunction, key in (
                ("both ", "and", "all"),
                ("either ", "or", "any"),
            ):
                if s.startswith(word):
                    tail = s[len(word) :]
                    for m in separators(tail, conjunction):
                        try:
                            return combine(
                                key,
                                [
                                    rec(tail[: m.start()], depth + 1),
                                    rec(tail[m.end() :], depth + 1),
                                ],
                            )
                        except CompileError:
                            continue
                    raise CompileError("incomplete binary group")
            m = re.match(
                r"(?:all of these|all these conditions|any one of these|any of these|(?:two|three|four|five|\d+) (?:things|conditions)(?: come together)?):\s*",
                s,
            )
            key = "all"
            if m:
                key = "any" if s.startswith("any") else "all"
                s = s[m.end() :]
                try:
                    return {key: [self.atom(s)]}
                except CompileError:
                    pass
            # Spoken lists use semicolons/commas; homogeneous unambiguous conjunctions
            # are allowed. Commas in quoted strings and operator lists remain masked.
            kinds = (
                ("punct", "and" if key == "all" else "or")
                if m
                else ("punct", "and", "or")
            )
            for sep in kinds:
                for split in separators(s, sep):
                    left, right = s[: split.start()], s[split.end() :]
                    split_key = (
                        key
                        if m
                        else ("any" if re.search(r"\bor\b", split[0]) else "all")
                    )
                    if m and re.search(r"\b(?:and|or)\b", split[0]):
                        if ("or" in split[0]) != (key == "any"):
                            continue
                    right = re.sub(r"^(?:and|or)\s+", "", right)
                    right = re.sub(r"^on top of both of those\s+", "", right)
                    try:
                        a = rec(left, depth + 1)
                        b = rec(
                            ("any one of these: " if m and key == "any" else "")
                            + right,
                            depth + 1,
                        )
                        if not m:
                            opposite = "all" if split_key == "any" else "any"
                            for raw, child in ((left, a), (right, b)):
                                explicit = re.match(
                                    r"\s*(?:\(|both |either |all of these:|any one of these:|any of these:|all these conditions:)",
                                    raw,
                                )
                                if opposite in child and not explicit:
                                    raise CompileError("bare mixed AND/OR is ambiguous")
                        return combine(split_key, [a, b])
                    except CompileError:
                        continue
            raise CompileError("unsupported group wording")

        return rec(text)

    def compile(self):
        s = self.text
        outcomes = list(re.finditer(r"\b(approve|hold|decline) it\b", s))
        if len(outcomes) != 1:
            raise CompileError("one outcome required")
        decision = outcomes[0][1].upper()
        reasons = re.findall(
            r"\bas (?:an? )?(account takeover|mule activity|social engineering scam|card testing|dormant reactivation)\b|\bwith (no fraud reason)\b",
            s,
        )
        if len(reasons) != 1:
            raise CompileError("one reason required")
        reason = reasons[0][0].upper().replace(" ", "_") if reasons[0][0] else "NONE"
        stop_true = (
            "don't check any further rules" in s
            or "do not check any further rules" in s
        )
        stop_false = "keep checking the rest" in s
        if stop_true == stop_false:
            raise CompileError("one stop flag required")
        freeze = "freeze the account" in s
        if freeze and decision != "DECLINE":
            raise CompileError("freeze on non-decline")
        start = outcomes[0].start()
        if re.match(r"^(?:if|when)\s", s):
            condition = re.sub(r"^(?:if|when)\s+", "", s[:start]).strip(" ,;:.")
            condition = re.sub(r"(?:,?\s*(?:then|we should|we must))$", "", condition)
        else:
            m = re.search(r"\b(?:when|if)\s+", s[outcomes[0].end() :])
            if not m:
                raise CompileError("condition placement")
            condition = s[outcomes[0].end() + m.end() :]
            condition = re.split(
                r"\.\s*(?:once (?:that|it) matches,?\s*)?(?:and )?(?:don't|do not|keep)\b|,\s*(?:and )?(?:don't|do not) check any further rules|,\s*(?:and )?keep checking the rest",
                condition,
            )[0]
        condition = re.sub(r"\s+and on top of both of those\s+", " and ", condition)
        return (
            self.parse(condition),
            {"decision": decision, "reason": reason, "freeze": freeze},
            stop_true,
        )


def combine(key, children):
    """Associative flattening keeps spoken lists at their semantic nesting depth."""
    flat = []
    for child in children:
        flat.extend(child[key] if set(child) == {key} else [child])
    return {key: flat}


def separators(s, kind):
    pattern = (
        r"[,;]\s*(?:(?:and|or)\s+)?" if kind == "punct" else r"\s+" + kind + r"\s+"
    )
    for m in re.finditer(pattern, s):
        # Don't split inside a parenthesized description/group.
        prefix = s[: m.start()]
        if prefix.count("(") != prefix.count(")"):
            continue
        if kind == "or" and re.match(r"(?:more|less)\b", s[m.end() :]):
            continue
        yield m


def compile_text(text):
    return Compiler(text).compile()
