import pandas as pd
import streamlit as st

from reconcile import difference, effect, load, reconcile, table
from samples import BANK, LEDGER, to_csv

st.set_page_config(page_title="Reconciliation Demo", layout="wide")
st.title("Bank Reconciliation Review")
st.caption("Independent demo on made-up data. A person reviews every exception. Nothing is posted to any books.")

left, right = st.columns(2)
bank_file = left.file_uploader("Bank statement CSV", type="csv")
ledger_file = right.file_uploader("Ledger CSV", type="csv")
left.download_button("Download sample bank CSV", to_csv(BANK), "bank.csv")
right.download_button("Download sample ledger CSV", to_csv(LEDGER), "ledger.csv")

if bool(bank_file) != bool(ledger_file):
    st.info("Upload both files, or remove the one you added to see the sample.")
    st.stop()
if not bank_file:
    st.info("Showing the built-in sample.")

try:
    bank = load(bank_file.getvalue().decode("utf-8") if bank_file else to_csv(BANK))
    ledger = load(ledger_file.getvalue().decode("utf-8") if ledger_file else to_csv(LEDGER))
except (ValueError, UnicodeDecodeError) as error:
    st.error(str(error))
    st.stop()

results = reconcile(bank, ledger)
exceptions = [r for r in results if r[0] != "Matched"]

a, b, c = st.columns(3)
a.metric("Matched", len(results) - len(exceptions))
b.metric("Items to review", len(exceptions))
c.metric("Bank minus ledger", f"{difference(bank, ledger):,.2f}")

explained = sum(effect(x, y) for _, x, y, _ in exceptions)
if explained == difference(bank, ledger):
    st.success("The items below account for the full difference between the totals.")
else:
    st.error("The items below do not account for the full difference.")

st.subheader("Items to review")
if exceptions:
    frame = pd.DataFrame(table(exceptions))
    st.dataframe(frame, hide_index=True)
    st.download_button("Download items to review", frame.to_csv(index=False), "to_review.csv")
else:
    st.write("None.")

with st.expander("Matched transactions"):
    st.dataframe(pd.DataFrame(table([r for r in results if r[0] == "Matched"])), hide_index=True)
