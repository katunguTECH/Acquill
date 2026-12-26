# Bank Reconciliation Review Demo

An independent prototype. It is not affiliated with or endorsed by Acquill. All data is made up.

## What it does
- Compares a bank statement CSV with a ledger CSV
- Matches split payments (2 to 4 lines adding up to one)
- Reads CSV exports by letting you choose the columns and date style
- Can read bank accounts from a QuickBooks Online sandbox (set QBO_ACCESS_TOKEN and QBO_REALM_ID)
- Flags different amounts, missing entries, possible duplicates and uncertain matches
- Shows the source row for every item and lets you download the list
- Checks that the listed items account for the difference between the totals

## Run (Windows PowerShell)
    py -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\.venv\Scripts\python -m pytest -q
    .\.venv\Scripts\python -m streamlit run app.py

## Limits
- Splits of more than 4 lines, or with fees deducted, are not matched.
- Matching is greedy and uses a 4-day window.
- QuickBooks: sandbox only, read only, with a short-lived token you paste in yourself.
- Sage: CSV export only, with no direct connection. Not yet tried on a real Sage export.
- Tests use the demo's own data, so they do not show accuracy on real books.
