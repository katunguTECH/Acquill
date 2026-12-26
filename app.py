from datetime import timedelta

import pandas as pd
import streamlit as st

import quickbooks
from reconcile import MATCHED, MAX_DAYS, convert, difference, effect, read_rows, reconcile, table
from samples import BANK, LEDGER, to_csv

FORMATS = {"2026-11-30": "%Y-%m-%d", "30/11/2026": "%d/%m/%Y", "11/30/2026": "%m/%d/%Y"}
NONE = "(none)"


def read_file(file, label):
    """Let the user say which column is which, so accounting exports can be read."""
    header, rows = read_rows(file.getvalue().decode("utf-8-sig"))
    with st.expander(f"{label}: columns", expanded=not {"date", "amount"} <= set(header)):
        def pick(title, guess, optional=False):
            options = ([NONE] if optional else []) + header
            found = next((i for i, o in enumerate(options) if guess in o.lower()), 0)
            return st.selectbox(title, options, index=found, key=f"{label}-{title}")

        day = pick("Date", "date")
        description = pick("Description", "desc", optional=True)
        reference = pick("Reference", "ref", optional=True)
        style = st.radio("Amounts are in", ["One signed column", "Money in / money out columns"],
                         index=0 if any("amount" in h.lower() for h in header) else 1,
                         key=f"{label}-style")
        if style == "One signed column":
            money = dict(amount=pick("Amount (money out is negative)", "amount"))
        else:
            money = dict(money_in=pick("Money in", "in"), money_out=pick("Money out", "out"))
        date_format = FORMATS[st.selectbox("Date style", list(FORMATS), key=f"{label}-format")]
    entries, skipped = convert(rows, day, description, reference, date_format=date_format, **money)
    if skipped:
        st.warning(f"{label}: rows without a date were left out: {', '.join(map(str, skipped))}")
    return entries


def sample(rows):
    header, data = read_rows(to_csv(rows))
    return convert(data, "date", "description", "reference", amount="amount")[0]


st.set_page_config(page_title="Reconciliation Demo", layout="wide")
st.title("Bank Reconciliation Review")
st.caption("Independent demo. Use made-up data only. A person reviews every exception. Nothing is posted to any books.")

sources = ["CSV file (including exports from accounting software)"]
if quickbooks.configured():
    sources.append("QuickBooks Online sandbox")
source = st.radio("Ledger source", sources) if len(sources) > 1 else sources[0]

left, right = st.columns(2)
bank_file = left.file_uploader("Bank statement CSV", type="csv")
left.download_button("Download sample bank CSV", to_csv(BANK), "bank.csv")
ledger_file = None
if source.startswith("CSV"):
    ledger_file = right.file_uploader("Ledger CSV", type="csv")
    right.download_button("Download sample ledger CSV", to_csv(LEDGER), "ledger.csv")

try:
    if source.startswith("CSV"):
        if bool(bank_file) != bool(ledger_file):
            st.info("Upload both files, or remove the one you added to see the sample.")
            st.stop()
        if bank_file:
            bank, ledger = read_file(bank_file, "Bank"), read_file(ledger_file, "Ledger")
        else:
            st.info("Showing the built-in sample.")
            bank, ledger = sample(BANK), sample(LEDGER)
    else:
        if not bank_file:
            st.info("Upload a bank statement CSV to compare with QuickBooks.")
            st.stop()
        bank = read_file(bank_file, "Bank")
        if not bank:
            raise ValueError("The bank file has no transactions.")
        accounts = quickbooks.bank_accounts()
        if not accounts:
            raise ValueError("No bank accounts were found in the sandbox company.")
        account = right.selectbox("QuickBooks bank account", list(accounts))
        ledger = quickbooks.ledger_entries(
            accounts[account],
            min(e.day for e in bank) - timedelta(days=MAX_DAYS),
            max(e.day for e in bank) + timedelta(days=MAX_DAYS))
        right.write(f"{len(ledger)} entries read from QuickBooks.")
        right.download_button("Download these ledger entries", to_csv(
            [(e.day.isoformat(), e.description, e.reference, f"{e.amount:.2f}") for e in ledger]),
            "quickbooks_ledger.csv")
except (ValueError, RuntimeError) as error:
    st.error(str(error))
    st.stop()

results = reconcile(bank, ledger)
exceptions = [r for r in results if r[0] not in MATCHED]

a, b, c = st.columns(3)
a.metric("Matched (including splits)", len(results) - len(exceptions))
b.metric("Items to review", len(exceptions))
c.metric("Bank minus ledger", f"{difference(bank, ledger):,.2f}")

if sum(effect(x, y) for _, x, y, _ in results) == difference(bank, ledger):
    st.success("Every line is accounted for in the results below.")
else:
    st.error("The results do not account for the full difference.")

st.subheader("Items to review")
if exceptions:
    frame = pd.DataFrame(table(exceptions))
    st.dataframe(frame, hide_index=True)
    st.download_button("Download items to review", frame.to_csv(index=False), "to_review.csv")
else:
    st.write("None.")

with st.expander("Matched transactions, including split payments"):
    st.dataframe(pd.DataFrame(table([r for r in results if r[0] in MATCHED])), hide_index=True)
