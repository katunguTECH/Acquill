"""Made-up bank and ledger data with known problems planted in it."""
import csv
import io
from pathlib import Path

from reconcile import COLUMNS

BANK = [
    ("2026-11-02", "Office rent", "CHQ101", "-2200.00"),
    ("2026-11-03", "Customer payment - Acme", "INV201", "4500.00"),
    ("2026-11-05", "Utility bill", "UT55", "-318.40"),
    ("2026-11-09", "Customer payment - Birch", "INV202", "1250.00"),
    ("2026-11-10", "Customer payment - Cedar", "INV203", "3000.00"),
    ("2026-11-12", "Software subscription", "SUB9", "-99.00"),
    ("2026-11-16", "Supplier - Delta Paper", "PO77", "-865.00"),
    ("2026-11-20", "Bank service charge", "", "-25.00"),
    ("2026-11-24", "Instalment 1 - Elm", "INV204", "400.00"),
    ("2026-11-25", "Instalment 2 - Elm", "INV204", "350.00"),
    ("2026-11-23", "Cash deposit", "", "600.00"),
    ("2026-11-27", "Payroll", "PAY11", "-7400.00"),
]
LEDGER = [
    ("2026-11-02", "Rent November", "CHQ101", "-2200.00"),
    ("2026-11-02", "Invoice 201 Acme", "INV201", "4500.00"),
    ("2026-11-05", "Electricity", "UT55", "-318.40"),
    ("2026-11-09", "Invoice 202 Birch", "INV202", "1520.00"),
    ("2026-11-10", "Invoice 203a Cedar", "INV203", "1800.00"),
    ("2026-11-10", "Invoice 203b Cedar", "INV203", "1200.00"),
    ("2026-11-12", "Subscription", "SUB9", "-99.00"),
    ("2026-11-16", "Delta Paper", "PO77", "-865.00"),
    ("2026-11-16", "Delta Paper", "PO77", "-865.00"),
    ("2026-11-23", "Cash sales", "", "600.00"),
    ("2026-11-24", "Invoice 204 Elm", "INV204", "750.00"),
    ("2026-11-27", "Payroll November", "PAY11", "-7400.00"),
    ("2026-11-30", "Cheque to consultant", "CHQ102", "-450.00"),
]


def to_csv(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)
    return out.getvalue()


if __name__ == "__main__":
    folder = Path(__file__).parent / "sample_files"
    folder.mkdir(exist_ok=True)
    (folder / "bank.csv").write_text(to_csv(BANK))
    (folder / "ledger.csv").write_text(to_csv(LEDGER))
    print(f"Wrote bank.csv and ledger.csv to {folder}")
