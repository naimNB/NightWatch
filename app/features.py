"""History features from Rule Language section 2."""

from datetime import datetime, date, timedelta
from bisect import bisect_left, bisect_right
from collections import defaultdict

OUT = {"TRANSFER", "MFS_CASHOUT", "CARD_TXN", "BILL_PAY"}
IN = {"SALARY_CREDIT", "REMITTANCE_IN"}
MONEY = OUT | IN
A, C, D, K, P = (
    "account_id",
    "customer.id",
    "device_id",
    "card_id",
    "counterparty.account_id",
)


def get(obj, path):
    for part in path.split("."):
        if not isinstance(obj, dict):
            return None
        obj = obj.get(part)
    return obj


def time(e):
    return datetime.fromisoformat(e["ts"])


# key, event types, window, aggregation, include current, optional filter, value path
FEATURES = {}


def add(name, key, types, window, agg="count", inc=False, filt=None, field="amount"):
    FEATURES["f." + name] = (
        key,
        set(types.split()) if isinstance(types, str) else types,
        window,
        agg,
        inc,
        filt,
        field,
    )


for n in (10, 15, 20, 25, 30):
    add(f"out_count_{n}m", A, OUT, n)
add("out_cnt_60m", A, OUT, 60)
for n in (15, 30, 60, 90):
    add(f"out_sum_{n}m", A, OUT, n, "sum")
add("out_sum_30m_inc", A, OUT, 30, "sum", True)
add(
    "out_new_sum_90m",
    A,
    "TRANSFER",
    90,
    "sum",
    filt=lambda e: get(e, "counterparty.first_seen") is None,
)
add("agents_90m", A, "MFS_CASHOUT", 90, "distinct", True, field="agent_id")
add("bills_20m", A, "BILL_PAY", 20)
for name, n in [
    ("card_30m", 30),
    ("card_cnt_5m", 5),
    ("card_count_10m", 10),
    ("card_txn_15m", 15),
]:
    add(name, K, "CARD_TXN", n)
add("card_max_120m", K, "CARD_TXN", 120, "max", True)
add("card_max_30m", K, "CARD_TXN", 30, "max")
add("small_card_10m", K, "CARD_TXN", 10, filt=lambda e: e["amount"] <= 100)
add("cash_count_60m", C, "MFS_CASHOUT", 60)
add("cash_max_45m", A, "MFS_CASHOUT", 45, "max")
add("cashouts_10m", A, "MFS_CASHOUT", 10)
for name, n, inc in [
    ("cp_senders_30m", 30, True),
    ("payers_60m", 60, False),
    ("senders_15m", 15, True),
    ("senders_to_cp_60m", 60, True),
]:
    add(name, P, "TRANSFER", n, "distinct", inc, field=A)
add("cust_amt_60m", C, "TRANSFER LOGIN", 60, "sum")
add("dev_big_60m", D, "TRANSFER MFS_CASHOUT", 60, filt=lambda e: e["amount"] >= 10000)
failed = lambda e: e.get("success") is False
add("dev_fail_30m", D, "LOGIN", 30, filt=failed)
add("dev_people_60m", D, "LOGIN TRANSFER", 60, "distinct", field=C)
add("devices_60m", C, "LOGIN", 60, "distinct", field=D)
add("failed_25m", C, "LOGIN", 25, filt=failed)
for n in (20, 30, 45, 60):
    add(f"failed_logins_{n}m", C, "LOGIN", n, filt=failed)
for name, key, types, filt in [
    ("device_change", C, "DEVICE_CHANGE", None),
    ("fail", C, "LOGIN", failed),
    ("login", C, "LOGIN", lambda e: e.get("success") is True),
    ("out", A, OUT, None),
    ("reset", C, "PASSWORD_RESET", None),
    ("sim_swap", C, "SIM_SWAP", None),
]:
    add("mins_since_" + name, key, types, None, "minutes", filt=filt)
for name, key, types, field in [
    ("last_memo", A, "TRANSFER", "memo"),
    ("last_out_memo", A, "TRANSFER MFS_CASHOUT", "memo"),
    ("last_reset_method", C, "PASSWORD_RESET", "method"),
    ("new_device", C, "DEVICE_CHANGE", "new_device_id"),
]:
    add(name, key, types, None, "last", field=field)
add("tr_max_60m", A, "TRANSFER", 60, "max")

BUILTINS = {
    "account.balance",
    "txn.hour",
    "txn.geo_is_home",
    "txn.amount_pct_of_monthly_avg",
    "counterparty.is_new",
    "counterparty.first_seen_days",
    "counterparty.confirmed_fraud",
    "counterparty.mins_since_beneficiary_add",
}
EVENT_FIELDS = set(
    """type amount account_id customer.id customer.segment customer.age_band customer.account_age_days customer.last_active_days customer.avg_monthly_out customer.home_geo geo device_id rail memo counterparty.account_id counterparty.bank counterparty.name counterparty.first_seen agent_id card_id merchant.id merchant.category merchant.country entry_mode biller_category source source_country success old_device_id new_device_id method beneficiary.account_id beneficiary.bank beneficiary.name ref_seq verdict""".split()
)


class HistoryIndex:
    """Session-owned indexes; historical timestamps are parsed only once.

    Each bucket is time-ordered because accepted events are processed by seq and
    the contract guarantees ts increases with seq. All decisions enter the index.
    """

    def __init__(self):
        self.buckets = defaultdict(lambda: ([], []))

    def append(self, event):
        stamp = time(event)
        for key in (A, C, D, K, P):
            value = get(event, key)
            if value is not None:
                times, events = self.buckets[(key, type(value), value, event["type"])]
                times.append(stamp)
                events.append(event)

    def select(self, key, value, types, now, window=None):
        for typ in types:
            times, events = self.buckets.get((key, type(value), value, typ), ([], []))
            left = (
                bisect_left(times, now - timedelta(minutes=window))
                if window is not None
                else 0
            )
            right = bisect_right(times, now)
            for i in range(left, right):
                yield times[i], events[i]


def history_rows(session, key, value, types, now, window=None):
    if hasattr(session, "history_index"):
        yield from session.history_index.select(key, value, types, now, window)
    else:
        # Small standalone evaluator tests can supply a plain history list.
        for row in session.history:
            prior = get(row, key)
            if (
                row["type"] not in types
                or type(prior) is not type(value)
                or prior != value
            ):
                continue
            stamp = time(row)
            if stamp <= now and (
                window is None or stamp >= now - timedelta(minutes=window)
            ):
                yield stamp, row


def fact(name, e, s):
    if name.startswith("event."):
        return get(e, name[6:]) if name[6:] in EVENT_FIELDS else None
    t = time(e)
    if name in FEATURES:
        key, types, window, agg, inc, filt, field = FEATURES[name]
        value = get(e, key)
        if value is None:
            return None
        rows = [
            (stamp, x)
            for stamp, x in history_rows(s, key, value, types, t, window)
            if filt is None or filt(x)
        ]
        if inc and e["type"] in types and (filt is None or filt(e)):
            rows.append((t, e))
        if agg == "count":
            return len(rows)
        if agg in {"last", "minutes"}:
            if not rows:
                return None
            stamp, latest = max(rows, key=lambda pair: pair[0])
            return (
                int((t - stamp).total_seconds() // 60)
                if agg == "minutes"
                else get(latest, field)
            )
        vals = [value for _, x in rows if (value := get(x, field)) is not None]
        if agg == "sum":
            return sum(vals)
        if agg == "max":
            return max(vals, default=None)
        if agg == "distinct":
            return len({(type(v).__name__, v) for v in vals})
    if name in BUILTINS and e["type"] not in OUT:
        return None
    if name == "account.balance":
        return s.balances[e["account_id"]]
    if name == "txn.hour":
        return t.hour
    if name == "txn.geo_is_home":
        return e["geo"] == e["customer"]["home_geo"] if "geo" in e else None
    if name == "txn.amount_pct_of_monthly_avg":
        return e["amount"] * 100 // max(1, e["customer"]["avg_monthly_out"])
    if e["type"] == "TRANSFER" and name.startswith("counterparty."):
        cp = e["counterparty"]
        if name == "counterparty.is_new":
            return cp["first_seen"] is None
        if name == "counterparty.first_seen_days":
            return (
                (t.date() - date.fromisoformat(cp["first_seen"])).days
                if cp["first_seen"]
                else None
            )
        if name == "counterparty.confirmed_fraud":
            return cp["account_id"] in s.fraud
        if name == "counterparty.mins_since_beneficiary_add":
            rows = [
                stamp
                for stamp, x in history_rows(s, C, get(e, C), {"BENEFICIARY_ADD"}, t)
                if get(x, "beneficiary.account_id") == cp["account_id"]
            ]
            return int((t - max(rows)).total_seconds() // 60) if rows else None
    return None
