"""Read bank-account entries from a QuickBooks Online SANDBOX company (read only).

Needs two environment variables: QBO_ACCESS_TOKEN and QBO_REALM_ID.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

from reconcile import Entry, parse_money

BASE = "https://sandbox-quickbooks.api.intuit.com/v3/company"


def configured():
    return bool(os.getenv("QBO_ACCESS_TOKEN") and os.getenv("QBO_REALM_ID"))


def get(path, params):
    url = f"{BASE}/{os.environ['QBO_REALM_ID']}/{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {os.environ['QBO_ACCESS_TOKEN']}",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as error:
        hint = " The access token may have expired; get a new one." if error.code == 401 else ""
        raise RuntimeError(f"QuickBooks returned error {error.code}.{hint}")
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not reach QuickBooks: {error.reason}")


def bank_accounts():
    data = get("query", {"query": "select Id, Name from Account where AccountType = 'Bank'"})
    return {a["Name"]: a["Id"] for a in data.get("QueryResponse", {}).get("Account", [])}


def data_rows(rows):
    for row in rows.get("Row", []):
        if "ColData" in row:
            yield row["ColData"]
        if "Rows" in row:
            yield from data_rows(row["Rows"])


def parse_report(report):
    keys = []
    for column in report.get("Columns", {}).get("Column", []):
        meta = {m["Name"]: m["Value"] for m in column.get("MetaData", [])}
        keys.append(meta.get("ColKey") or column.get("ColType", ""))
    amount_key = next((k for k in keys if k in ("subt_nat_amount", "subt_nat_home_amount")), None)
    entries = []
    for cells in data_rows(report.get("Rows", {})):
        row = {k: c.get("value", "") for k, c in zip(keys, cells)}
        try:
            day = date.fromisoformat(row.get("tx_date", ""))
        except ValueError:
            continue  # heading rows such as the beginning balance
        if amount_key is None:
            raise RuntimeError("QuickBooks sent no amount column.")
        entries.append(Entry(day, row.get("name") or row.get("memo", ""), row.get("doc_num", ""),
                             parse_money(row.get(amount_key, "")), len(entries) + 1))
    return entries


def ledger_entries(account_id, start, end):
    return parse_report(get("reports/GeneralLedger", {
        "account": account_id, "start_date": start.isoformat(), "end_date": end.isoformat(),
        "columns": "tx_date,doc_num,name,memo,subt_nat_amount",
    }))
