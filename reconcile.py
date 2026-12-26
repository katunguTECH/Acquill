"""Match a bank statement to a ledger. Plain rules, no language model."""
import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from itertools import combinations

COLUMNS = ["date", "description", "reference", "amount"]
MAX_DAYS = 4
MAX_PARTS = 4        # most lines that can make up one split payment
MAX_CANDIDATES = 20  # keeps the search for splits fast
MATCHED = {"Matched", "Split match"}


@dataclass(frozen=True)
class Entry:
    day: date
    description: str
    reference: str
    amount: Decimal
    row: int  # row number in the source file (header is row 1)


def parse_money(text):
    """Read amounts such as 1,200.50, $45 or (318.40). Blank means zero."""
    cleaned = re.sub(r"[,\s$\u00a3\u20ac]|KSh", "", text or "")
    if not cleaned:
        return Decimal(0)
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    value = Decimal(cleaned)
    if not value.is_finite():
        raise InvalidOperation
    return value


def read_rows(text):
    """Return (column names, rows). Skips report titles above the header line."""
    lines = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    for index, line in enumerate(lines):
        if any("date" in cell.lower() for cell in line) and len([c for c in line if c.strip()]) >= 3:
            header = [c.strip() for c in line]
            return header, [(n, dict(zip(header, row))) for n, row in enumerate(lines[index + 1:], index + 2)]
    raise ValueError("No header row with a date column was found.")


def convert(rows, day, description, reference, amount=None, money_in=None, money_out=None,
            date_format="%Y-%m-%d"):
    """Turn rows into entries using the chosen columns. Returns (entries, skipped row numbers)."""
    entries, skipped = [], []
    for number, row in rows:
        if not (row.get(day) or "").strip():
            if any((v or "").strip() for v in row.values()):
                skipped.append(number)
            continue
        try:
            if amount:
                if not (row.get(amount) or "").strip():
                    raise ValueError
                value = parse_money(row[amount])
            else:
                if not ((row.get(money_in) or "").strip() or (row.get(money_out) or "").strip()):
                    raise ValueError
                value = abs(parse_money(row.get(money_in))) - abs(parse_money(row.get(money_out)))
            entries.append(Entry(datetime.strptime(row[day].strip(), date_format).date(),
                                 (row.get(description) or "").strip(),
                                 (row.get(reference) or "").strip(), value, number))
        except (ValueError, InvalidOperation):
            raise ValueError(f"Row {number} has a date or amount that could not be read.")
    return entries, skipped


def load(text):
    header, rows = read_rows(text)
    if not set(COLUMNS) <= set(header):
        raise ValueError("The file needs these columns: " + ", ".join(COLUMNS))
    return convert(rows, *COLUMNS[:3], amount="amount")[0]


def close(a, b):
    return abs((a.day - b.day).days) <= MAX_DAYS


def find_parts(total, others):
    """Sets of 2 to MAX_PARTS lines that add up to one line. Returns at most two."""
    near = [o for o in others if close(total, o) and o.amount * total.amount > 0
            and abs(o.amount) < abs(total.amount)]
    near.sort(key=lambda o: (o.reference != total.reference, abs((o.day - total.day).days)))
    found = []
    for size in range(2, MAX_PARTS + 1):
        for group in combinations(near[:MAX_CANDIDATES], size):
            if sum(o.amount for o in group) == total.amount:
                found.append(list(group))
                if len(found) == 2:
                    return found
    return found


def reconcile(bank, ledger):
    """Return a list of (status, bank entries, ledger entries, reason)."""
    open_bank, open_ledger = list(bank), list(ledger)
    results = []

    def pair(rule, status, note):
        for b in list(open_bank):
            options = [l for l in open_ledger if close(b, l) and rule(b, l)]
            if options:
                best = min(options, key=lambda l: abs((l.day - b.day).days))
                results.append((status, [b], [best], note))
                open_bank.remove(b)
                open_ledger.remove(best)

    def split(totals, parts, total_is_bank):
        # Splits confirmed by references go first, so guesses cannot take their lines.
        for confirmed_only in (True, False):
            for total in list(totals):
                found = find_parts(total, parts)
                if not found:
                    continue
                sure = [g for g in found
                        if total.reference and all(p.reference == total.reference for p in g)]
                if confirmed_only and not sure:
                    continue
                group = (sure or found)[0]
                if sure:
                    status, note = "Split match", "Parts share the reference and add up exactly"
                else:
                    status, note = "Check split", "Parts add up, but references do not confirm it"
                    if len(found) > 1:
                        note = "More than one combination adds up; showing one of them"
                if total_is_bank:
                    results.append((status, [total], group, note))
                else:
                    results.append((status, group, [total], note))
                totals.remove(total)
                for item in group:
                    parts.remove(item)

    def same_ref(b, l):
        return b.reference != "" and b.reference == l.reference

    pair(lambda b, l: same_ref(b, l) and b.amount == l.amount, "Matched", "Same reference and amount")
    split(open_bank, open_ledger, True)
    split(open_ledger, open_bank, False)
    pair(same_ref, "Amount differs", "Same reference, different amount")
    pair(lambda b, l: b.amount == l.amount and not (b.reference and l.reference),
         "Check match", "Same amount and close date, but no reference to confirm it")

    for b in open_bank:
        results.append(("Missing from ledger", [b], [], "On the bank statement only"))
    for l in open_ledger:
        twin = any(o is not l and o.reference and o.reference == l.reference
                   and o.amount == l.amount for o in ledger)
        if twin:
            results.append(("Possible duplicate", [], [l], "Entered in the ledger more than once"))
        else:
            results.append(("Not on bank", [], [l], "In the ledger only"))
    return results


def total(entries):
    return sum((e.amount for e in entries), Decimal(0))


def difference(bank, ledger):
    return total(bank) - total(ledger)


def effect(bank_side, ledger_side):
    """How much one result contributes to the bank minus ledger difference."""
    return total(bank_side) - total(ledger_side)


def table(results):
    rows = []
    for status, bank_side, ledger_side, note in results:
        first = (bank_side or ledger_side)[0]
        rows.append({
            "status": status, "date": first.day.isoformat(), "description": first.description,
            "reference": first.reference,
            "bank amount": " + ".join(f"{e.amount:.2f}" for e in bank_side),
            "ledger amount": " + ".join(f"{e.amount:.2f}" for e in ledger_side),
            "bank row": ", ".join(str(e.row) for e in bank_side),
            "ledger row": ", ".join(str(e.row) for e in ledger_side),
            "reason": note,
        })
    return rows
