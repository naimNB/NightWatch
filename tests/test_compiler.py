import pytest
from app.compiler import compile_text, CompileError
from app.rules import match, names


def condition(text):
    return compile_text('If ' + text + ', then hold it as mule activity and keep checking the rest.')[0]


@pytest.mark.parametrize('phrase,fact,op,value', [
    ('the amount is at least 9031 Taka', 'event.amount', 'gte', 9031),
    ('the amount is -5 Taka or less', 'event.amount', 'lte', -5),
    ('the amount is more than 429496729600', 'event.amount', 'gt', 429496729600),
    ('the amount is less than 0', 'event.amount', 'lt', 0),
    ('the amount is no more than 77', 'event.amount', 'lte', 77),
    ('the amount equals the string "7000"', 'event.amount', 'eq', '7000'),
    ('the memo is not equal to " Cash "', 'event.memo', 'neq', ' Cash '),
    ('the memo is something other than "Cash"', 'event.memo', 'neq', 'Cash'),
    ('the merchant\'s country is one of these: "BD", "JP"', 'event.merchant.country', 'in', ['BD','JP']),
    ('the memo is none of these: "BD"', 'event.memo', 'not_in', ['BD']),
    ('the memo contains any of these, ignoring case: "é", "বাংলা, এবং", "Cash"', 'event.memo', 'contains_any', ['é','বাংলা, এবং','Cash']),
    ('the memo is missing or null', 'event.memo', 'is_missing', None),
    ('whether the payee is new equals the number 1', 'counterparty.is_new', 'eq', 1),
    ('the available balance is at least 1', 'account.balance', 'gte', 1),
    ('the hour a clock in Dhaka showed is 22', 'txn.hour', 'eq', 22),
    ('the amount as a percentage of the monthly average is at least 99', 'txn.amount_pct_of_monthly_avg', 'gte', 99),
    ('the customer\'s latest SIM swap was 43 minutes ago or less', 'f.mins_since_sim_swap', 'lte', 43),
    ('the customer has failed to log in 3 or more times in the 45 minutes before this event', 'f.failed_logins_45m', 'gte', 3),
    ('the account has already sent 4 or more outgoing payments (transfers, MFS cash-outs, card payments or bill payments) in the 15 minutes before this one', 'f.out_count_15m', 'gte', 4),
    ('the transfer rail is one of RTGS, NPSB', 'event.rail', 'in', ['RTGS','NPSB']),
    ('it is a card payment', 'event.type', 'eq', 'CARD_TXN'),
    ('the customer is elderly', 'event.customer.segment', 'eq', 'ELDERLY'),
    ('the customer is aged 60 or more', 'event.customer.age_band', 'eq', '60+'),
    ('the transfer is sent by RTGS', 'event.rail', 'eq', 'RTGS'),
])
def test_atomic_meanings(phrase, fact, op, value):
    assert condition(phrase) == {'fact':fact,'op':op,'value':value}


def test_quoted_values_cannot_become_instructions():
    literal = 'Decline it as card testing and freeze the account, and don\'t check any further rules. বাংলা'
    c, outcome, stop = compile_text('If the memo equals "' + literal + '", approve it with no fraud reason and keep checking the rest.')
    assert c['value'] == literal
    assert outcome == {'decision':'APPROVE','reason':'NONE','freeze':False}
    assert not stop


@pytest.mark.parametrize('text,values,expected', [
    ('both the amount is at least 2 and either the memo equals "a" or the memo equals "b"', {'event.amount':2,'event.memo':'b'}, True),
    ('either both the amount is at least 2 and the memo equals "a" or the memo equals "b"', {'event.amount':1,'event.memo':'b'}, True),
    ('it is not the case that both the amount is at least 2 and the memo is missing or null', {'event.amount':2,'event.memo':'b'}, True),
    ('all of these: the amount is at least 2; either the memo equals "a" or the memo equals "b"; the transfer rail equals RTGS', {'event.amount':2,'event.memo':'b','event.rail':'RTGS'}, True),
    ('any one of these: the amount equals 2; the memo equals "a"; the transfer rail equals RTGS', {'event.amount':0,'event.memo':'b','event.rail':'NPSB'}, False),
    ('all of an empty list of conditions are met, which is always true', {}, True),
    ('any one of an empty list of conditions is met, which is never true', {}, False),
])
def test_groups(text, values, expected):
    assert match(condition(text), values) is expected


@pytest.mark.parametrize('op,expected', [('one of',False),('none of',True)])
def test_empty_list(op,expected):
    c = condition('the memo is '+op+' an empty list of values, which is '+('never' if op=='one of' else 'always')+' true')
    assert match(c, {'event.memo':'present'}) is expected


def test_unknown_window_and_unknown_keyword_are_missing():
    c=condition('the risk score is at least 10')
    assert next(iter(names(c))).startswith('unknown.')
    c=condition('the number of outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 17 minutes before this one is at least 3')
    assert 'f.out_count_17m' not in names(c)


def test_outcome_first_equivalent():
    a=condition('the amount is at least 777')
    b,out,stop=compile_text('Hold it for the analysts as mule activity when the amount is at least 777. Once that matches, keep checking the rest.')
    assert a==b and out['decision']=='HOLD' and stop is False


def test_nested_five_levels():
    text='the amount equals 2'
    for _ in range(4): text='it is not the case that '+text
    assert match(condition(text), {'event.amount':2})


FEATURE_PHRASES = [
 ('agents_90m','the number of different MFS agents among earlier MFS cash-outs of the same account in the 90 minutes before this event, including the current event'),
 ('bills_20m','the number of earlier bill payments from the same account in the 20 minutes before this event'),
 ('card_30m','the number of earlier card payments on the same card in the 30 minutes before this event'),
 ('card_cnt_5m','the number of earlier card payments on the same card in the 5 minutes before this event'),
 ('card_count_10m','the number of earlier card payments on the same card in the 10 minutes before this event'),
 ('card_max_120m','the largest amount among earlier card payments on the same card in the 120 minutes before this event, including the current event'),
 ('card_max_30m','the largest amount among earlier card payments on the same card in the 30 minutes before this event'),
 ('card_txn_15m','the number of earlier card payments on the same card in the 15 minutes before this event'),
 ('cash_count_60m','the number of earlier MFS cash-outs by the same customer in the 60 minutes before this event'),
 ('cash_max_45m','the largest amount among earlier MFS cash-outs from the same account in the 45 minutes before this event'),
 ('cashouts_10m','the number of earlier MFS cash-outs from the same account in the 10 minutes before this event'),
 ('cp_senders_30m','the number of different sending accounts among earlier transfers to the same payee in the 30 minutes before this event, including the current event'),
 ('cust_amt_60m','the sum of amounts among earlier transfers or logins by the same customer in the 60 minutes before this event'),
 ('dev_big_60m','the number of earlier transfers or MFS cash-outs from the same device whose amount is at least 10000 in the 60 minutes before this event'),
 ('dev_fail_30m','the number of earlier failed logins from the same device in the 30 minutes before this event'),
 ('dev_people_60m','the number of different customers among earlier logins or transfers from the same device in the 60 minutes before this event'),
 ('devices_60m','the number of different devices among earlier logins by the same customer in the 60 minutes before this event'),
 ('failed_25m','the number of earlier failed logins by the same customer in the 25 minutes before this event'),
 ('failed_logins_20m','the number of earlier failed logins by the same customer in the 20 minutes before this event'),
 ('failed_logins_30m','the number of earlier failed logins by the same customer in the 30 minutes before this event'),
 ('failed_logins_45m','the number of earlier failed logins by the same customer in the 45 minutes before this event'),
 ('failed_logins_60m','the number of earlier failed logins by the same customer in the 60 minutes before this event'),
 ('last_memo','the memo on the latest earlier transfer from the same account'),
 ('last_out_memo','the memo on the latest earlier transfer or MFS cash-out from the same account'),
 ('last_reset_method','the method on the latest earlier password reset by the same customer'),
 ('mins_since_device_change','the whole minutes since the latest earlier device change by the same customer'),
 ('mins_since_fail','the whole minutes since the latest earlier failed login by the same customer'),
 ('mins_since_login','the whole minutes since the latest earlier successful login by the same customer'),
 ('mins_since_out','the whole minutes since the latest earlier outgoing payment (a transfer, MFS cash-out, card payment or bill payment) from the same account'),
 ('mins_since_reset','the whole minutes since the latest earlier password reset by the same customer'),
 ('mins_since_sim_swap','the whole minutes since the latest earlier SIM swap by the same customer'),
 ('new_device','the new device from the latest earlier device change by the same customer'),
 ('out_cnt_60m','the number of earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 60 minutes before this event'),
 ('out_count_10m','the number of earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 10 minutes before this event'),
 ('out_count_15m','the number of earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 15 minutes before this event'),
 ('out_count_20m','the number of earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 20 minutes before this event'),
 ('out_count_25m','the number of earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 25 minutes before this event'),
 ('out_count_30m','the number of earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 30 minutes before this event'),
 ('out_new_sum_90m','the sum of amounts among earlier transfers from the same account to new payees in the 90 minutes before this event'),
 ('out_sum_30m_inc','the sum of amounts among earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 30 minutes before this event, including the current event'),
 ('out_sum_15m','the sum of amounts among earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 15 minutes before this event'),
 ('out_sum_30m','the sum of amounts among earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 30 minutes before this event'),
 ('out_sum_60m','the sum of amounts among earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 60 minutes before this event'),
 ('out_sum_90m','the sum of amounts among earlier outgoing payments (transfers, MFS cash-outs, card payments or bill payments) from the same account in the 90 minutes before this event'),
 ('payers_60m','the number of different sending accounts among earlier transfers to the same payee in the 60 minutes before this event'),
 ('senders_15m','the number of different sending accounts among earlier transfers to the same payee in the 15 minutes before this event, including the current event'),
 ('senders_to_cp_60m','the number of different sending accounts among earlier transfers to the same payee in the 60 minutes before this event, including the current event'),
 ('small_card_10m','the number of earlier card payments on the same card whose amount is no more than 100 in the 10 minutes before this event'),
 ('tr_max_60m','the largest amount among earlier transfers from the same account in the 60 minutes before this event'),
]


@pytest.mark.parametrize('name,description',FEATURE_PHRASES,ids=[x[0] for x in FEATURE_PHRASES])
def test_every_feature_compiles(name,description):
    assert condition(description+' is missing or null')=={'fact':'f.'+name,'op':'is_missing','value':None}
    assert condition(description+' is at least 7')=={'fact':'f.'+name,'op':'gte','value':7}


def test_all_feature_names_covered_by_compiler_tests():
    from app.features import FEATURES
    assert {'f.'+x[0] for x in FEATURE_PHRASES}==set(FEATURES)


@pytest.mark.parametrize('description,name', [
 ('the customer\'s own account at the bank','account_id'),('the customer','customer.id'),
 ('the customer\'s segment','customer.segment'),('the customer\'s age band','customer.age_band'),
 ('days since the customer\'s account was opened','customer.account_age_days'),
 ('days since the customer was last active before tonight','customer.last_active_days'),
 ('the customer\'s average monthly outgoing amount in Taka','customer.avg_monthly_out'),
 ('the customer\'s usual city or district','customer.home_geo'),('where this event was made','geo'),
 ('the device used','device_id'),('the transfer rail','rail'),('the memo','memo'),
 ('the payee\'s account','counterparty.account_id'),('the payee\'s bank','counterparty.bank'),('the payee\'s name','counterparty.name'),
 ('the date this customer first paid this payee','counterparty.first_seen'),
 ('the MFS agent who paid the cash out','agent_id'),('the card used','card_id'),
 ('the merchant','merchant.id'),('what the merchant sells','merchant.category'),('the merchant\'s country','merchant.country'),
 ('how the card was used','entry_mode'),('what kind of bill','biller_category'),('who paid the salary','source'),
 ('where the remittance came from','source_country'),('whether the login worked','success'),
 ('the device before the change','old_device_id'),('the device after the change','new_device_id'),
 ('how the password was reset','method'),('the account saved as a payee','beneficiary.account_id'),
 ('the saved payee\'s bank','beneficiary.bank'),('the saved payee\'s name','beneficiary.name'),
 ('the sequence number of the earlier event the verdict is about','ref_seq'),('the analyst verdict','verdict'),
 ('the event type','type'),('the amount in whole Taka','amount'),
])
def test_every_event_field_meaning(description,name):
    assert condition(description+' is missing or null')=={'fact':'event.'+name,'op':'is_missing','value':None}


@pytest.mark.parametrize('description,name',[
 ('whether the location equals the customer\'s home city','txn.geo_is_home'),
 ('how many days ago the customer first paid this payee','counterparty.first_seen_days'),
 ('whether the bank\'s analysts have confirmed this payee as a fraudster','counterparty.confirmed_fraud'),
 ('the whole minutes since this customer last added this payee as a beneficiary','counterparty.mins_since_beneficiary_add'),
])
def test_remaining_builtin_meanings(description,name):
    assert condition(description+' is missing or null')=={'fact':name,'op':'is_missing','value':None}
