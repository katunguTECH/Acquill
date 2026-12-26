"""Match a bank statement to a ledger. Plain rules, no language model."""
import csv
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

COLUMNS = ["date", "description", "reference", "amount"]
MAX_DAYS = 4


@dataclass(frozen=True)
class Entry:
    day: date
    description: str
    reference: str
    amount: Decimal
    row: int  # row number in the source file (header is row 1)


def load(text):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames or not set(COLUMNS) <= set(reader.fieldnames):
        raise ValueError("The file needs these columns: " + ", ".join(COLUMNS))
    entries = []
    for number, r in enumerate(reader, 2):
        try:
            amount = Decimal(r["amount"].replace(",", ""))
            if not amount.is_finite():
                raise ValueError
            entries.append(Entry(date.fromisoformat(r["date"]), r["description"].strip(),
                                 r["reference"].strip(), amount, number))
        except (ValueError, InvalidOperation, AttributeError):
            raise ValueError(f"Row {number} has a bad date (use YYYY-MM-DD) or amount.")
    return entries


def reconcile(bank, ledger):
    open_bank, open_ledger = list(bank), list(ledger)
    results = []

    def pair(rule, status, note):
        for b in list(open_bank):
            options = [l for l in open_ledger if rule(b, l)]
            if options:
                best = min(options, key=lambda l: abs((l.day - b.day).days))
                results.append((status, b, best, note))
                open_bank.remove(b)
                open_ledger.remove(best)

    def close(b, l):
        return abs((l.day - b.day).days) <= MAX_DAYS

    def same_ref(b, l):
        return b.reference != "" and b.reference == l.reference

    pair(lambda b, l: same_ref(b, l) and b.amount == l.amount and close(b, l),
         "Matched", "Same reference and amount")
    pair(lambda b, l: same_ref(b, l) and close(b, l),
         "Amount differs", "Same reference, different amount")
    pair(lambda b, l: b.amount == l.amount and close(b, l) and not (b.reference and l.reference),
         "Check match", "Same amount and close date, but no reference to confirm it")

    for b in open_bank:
        results.append(("Missing from ledger", b, None, "On the bank statement only"))
    for l in open_ledger:
        twin = any(o is not l and o.reference and o.reference == l.reference
                   and o.amount == l.amount for o in ledger)
        if twin:
            results.append(("Possible duplicate", None, l, "Entered in the ledger more than once"))
        else:
            results.append(("Not on bank", None, l, "In the ledger only"))
    return results


def difference(bank, ledger):
    return sum((e.amount for e in bank), Decimal(0)) - sum((e.amount for e in ledger), Decimal(0))


def effect(b, l):
    """How much one result contributes to the bank minus ledger difference."""
    return (b.amount if b else Decimal(0)) - (l.amount if l else Decimal(0))


def table(results):
    rows = []
    for status, b, l, note in results:
        e = b or l
        rows.append({
            "status": status, "date": e.day.isoformat(), "description": e.description,
            "reference": e.reference,
            "bank amount": f"{b.amount:.2f}" if b else "",
            "ledger amount": f"{l.amount:.2f}" if l else "",
            "bank row": str(b.row) if b else "", "ledger row": str(l.row) if l else "",
            "reason": note,
        })
    return rows
