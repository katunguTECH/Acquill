from collections import Counter
from decimal import Decimal

import pytest

from reconcile import difference, effect, load, reconcile
from samples import BANK, LEDGER, to_csv


def run():
    bank, ledger = load(to_csv(BANK)), load(to_csv(LEDGER))
    return bank, ledger, reconcile(bank, ledger)


def test_planted_problems_are_found():
    _, _, results = run()
    assert Counter(r[0] for r in results) == {
        "Matched": 6, "Amount differs": 1, "Check match": 1,
        "Missing from ledger": 1, "Possible duplicate": 1, "Not on bank": 1,
    }


def test_exceptions_explain_the_difference():
    bank, ledger, results = run()
    assert sum(effect(b, l) for _, b, l, _ in results) == difference(bank, ledger)


def test_each_row_is_used_once():
    bank, ledger, results = run()
    assert sorted(b.row for _, b, _, _ in results if b) == [e.row for e in bank]
    assert sorted(l.row for _, _, l, _ in results if l) == [e.row for e in ledger]


def test_bad_file_is_rejected():
    with pytest.raises(ValueError):
        load("a,b\n1,2\n")
    with pytest.raises(ValueError):
        load("date,description,reference,amount\n2026-11-01,x,,abc\n")
