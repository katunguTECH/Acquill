from collections import Counter
from decimal import Decimal

import pytest

from quickbooks import parse_report
from reconcile import convert, difference, effect, load, read_rows, reconcile
from samples import BANK, LEDGER, to_csv


def run():
    bank, ledger = load(to_csv(BANK)), load(to_csv(LEDGER))
    return bank, ledger, reconcile(bank, ledger)


def test_planted_problems_are_found():
    _, _, results = run()
    assert Counter(r[0] for r in results) == {
        "Matched": 6, "Split match": 2, "Amount differs": 1, "Check match": 1,
        "Missing from ledger": 1, "Possible duplicate": 1, "Not on bank": 1,
    }


def test_exceptions_explain_the_difference():
    bank, ledger, results = run()
    assert sum(effect(b, l) for _, b, l, _ in results) == difference(bank, ledger)


def test_each_row_is_used_once():
    bank, ledger, results = run()
    assert sorted(b.row for _, side, _, _ in results for b in side) == [e.row for e in bank]
    assert sorted(l.row for _, _, side, _ in results for l in side) == [e.row for e in ledger]


def test_bad_file_is_rejected():
    with pytest.raises(ValueError):
        load("a,b\n1,2\n")
    with pytest.raises(ValueError):
        load("date,description,reference,amount\n2026-11-01,x,,abc\n")


HEAD = "date,description,reference,amount\n"


def statuses(bank, ledger):
    return [r[0] for r in reconcile(load(HEAD + bank), load(HEAD + ledger))]


def test_split_without_references_needs_review():
    assert statuses("2026-11-01,x,,100\n", "2026-11-01,a,,60\n2026-11-01,b,,40\n") == ["Check split"]


def test_parts_that_do_not_add_up_are_not_a_split():
    found = statuses("2026-11-01,x,R,100\n", "2026-11-01,a,R,60\n2026-11-01,b,R,30\n")
    assert "Split match" not in found and "Check split" not in found


def test_export_with_title_lines_and_two_amount_columns():
    text = 'My Company\n\nDate,Details,Ref,Paid In,Paid Out\n30/11/2026,Sale,S1,"1,200.00",\n30/11/2026,Rent,R1,,(500.00)\n,Total,,1200.00,500.00\n'
    _, rows = read_rows(text)
    entries, skipped = convert(rows, "Date", "Details", "Ref", money_in="Paid In",
                               money_out="Paid Out", date_format="%d/%m/%Y")
    assert [e.amount for e in entries] == [Decimal("1200.00"), Decimal("-500.00")]
    assert len(skipped) == 1


def test_quickbooks_report_is_read():
    """Uses a hand-written reply in the expected shape, not a real QuickBooks reply."""
    keys = ["tx_date", "doc_num", "name", "memo", "subt_nat_amount"]
    cells = lambda values: {"ColData": [{"value": v} for v in values]}
    report = {
        "Columns": {"Column": [{"MetaData": [{"Name": "ColKey", "Value": k}]} for k in keys]},
        "Rows": {"Row": [{"Rows": {"Row": [
            cells(["Beginning Balance", "", "", "", ""]),
            cells(["2026-11-02", "101", "Landlord", "", "-2200.00"]),
        ]}}]},
    }
    entries = parse_report(report)
    assert [(e.reference, e.amount) for e in entries] == [("101", Decimal("-2200.00"))]
