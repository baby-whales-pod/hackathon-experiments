"""Builds the "safe" database the agents see.

The MCP server opens the raw database (northbridge.sqlite) read-only and
derives an *in-memory* SQLite database from it that holds no raw PII:

- the name, date of birth, NI, e-mail, phone and address columns do not
  exist in the safe database;
- they are replaced by HMAC tokens (random key, drawn at each start,
  never written anywhere): two equal values give the same token, which
  is enough to find duplicates or shared contacts;
- data quality fields (date format, valid e-mail...) are precomputed as
  flags, to profile without seeing the value;
- CRM note free text is scrubbed (e-mails, phones, NI, names).

Consequence: even an arbitrary SQL query from the agent cannot return
raw PII, since it is not in the database it queries.
"""

import datetime as dt
import hashlib
import hmac
import re
import secrets
import sqlite3

AS_OF = "2026-11-30"

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE_RE = re.compile(r"\b0\d{4}\s?\d{6}\b")
NI_RE = re.compile(r"\b[A-Z]{2}\d{6}[A-D]\b")
POSTCODE_RE = re.compile(r"\bZZ\d{1,2}\s?\d[A-Z]{2}\b", re.I)
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _norm(v):
    return re.sub(r"\s+", "", (v or "")).lower()


def date_format(v):
    if not v:
        return "empty"
    if ISO_RE.match(v):
        try:
            dt.date.fromisoformat(v)
            return "iso"
        except ValueError:
            return "invalid"
    return "other"


class SafeDB:
    def __init__(self, raw_path):
        self.raw_path = raw_path
        self._key = secrets.token_bytes(32)
        self.raw = sqlite3.connect("file:%s?mode=ro" % raw_path, uri=True)
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.pii_values = set()   # raw values, for the pre-write check
        self._names = []
        self._build()
        self.db.execute("PRAGMA query_only = ON")

    def token(self, v):
        if not _norm(v):
            return None
        return hmac.new(self._key, _norm(v).encode(), hashlib.sha256).hexdigest()[:12]

    def _build(self):
        d = self.db
        d.executescript("""
        CREATE TABLE customers (
          customer_id TEXT, birth_year INTEGER, dob_format TEXT, dob_in_future INTEGER,
          name_token TEXT, dob_token TEXT, email_token TEXT, email_valid INTEGER,
          phone_token TEXT, ni_token TEXT, address_token TEXT,
          town TEXT, postcode_area TEXT, employment_status TEXT,
          annual_income_gbp REAL, kyc_status TEXT, vulnerable_customer TEXT,
          marketing_consent TEXT, join_date TEXT, join_date_format TEXT);
        CREATE TABLE accounts (
          account_id TEXT, customer_id TEXT, product TEXT, sort_code_masked TEXT,
          account_number_masked TEXT, open_date TEXT, status TEXT,
          interest_rate_pct REAL, opening_balance_gbp REAL, balance_gbp REAL,
          last_activity_date TEXT);
        CREATE TABLE transactions (
          transaction_id TEXT, account_id TEXT, txn_date TEXT, amount_gbp REAL,
          narrative TEXT, channel TEXT, counterparty_ref TEXT);
        CREATE TABLE crm_notes (
          note_id TEXT, customer_id TEXT, note_date TEXT, author TEXT,
          note_text_scrubbed TEXT);
        """)
        r = self.raw
        r.row_factory = sqlite3.Row
        rows = []
        for c in r.execute("SELECT * FROM customers"):
            dob = c["date_of_birth"] or ""
            fmt = date_format(dob)
            year = int(dob[:4]) if fmt == "iso" else None
            name = "%s %s" % (c["first_name"], c["last_name"])
            for v in (name, c["email"], c["phone"], c["ni_number"], c["address_line1"],
                      c["postcode"]):  # not the date alone: false positives
                if v and len(v) > 4:
                    self.pii_values.add(v.lower())
            self._names.append((c["first_name"], c["last_name"]))
            try:
                income = float(c["annual_income_gbp"])
            except (TypeError, ValueError):
                income = None
            rows.append((
                c["customer_id"], year, fmt, int(fmt == "iso" and dob > AS_OF),
                self.token(name), self.token(dob), self.token(c["email"]),
                int(bool(EMAIL_RE.fullmatch(c["email"] or ""))),
                self.token(c["phone"]), self.token(c["ni_number"]),
                self.token((c["address_line1"] or "") + (c["postcode"] or "")),
                c["town"], (c["postcode"] or "").split(" ")[0] or None,
                c["employment_status"], income, c["kyc_status"],
                c["vulnerable_customer"], c["marketing_consent"],
                c["join_date"], date_format(c["join_date"])))
        d.executemany("INSERT INTO customers VALUES (%s)" % ",".join("?" * 20), rows)

        d.executemany("INSERT INTO accounts VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
            (a["account_id"], a["customer_id"], a["product"],
             "**-**-" + a["sort_code"][-2:], "****" + a["account_number"][-4:],
             a["open_date"], a["status"], float(a["interest_rate_pct"]),
             float(a["opening_balance_gbp"]), float(a["balance_gbp"]),
             a["last_activity_date"])
            for a in r.execute("SELECT * FROM accounts")])
        d.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?,?)", [
            (t["transaction_id"], t["account_id"], t["txn_date"], float(t["amount_gbp"]),
             t["narrative"], t["channel"], t["counterparty_ref"])
            for t in r.execute("SELECT * FROM transactions")])
        d.executemany("INSERT INTO crm_notes VALUES (?,?,?,?,?)", [
            (n["note_id"], n["customer_id"], n["note_date"], n["author"],
             self.scrub(n["note_text"]))
            for n in r.execute("SELECT * FROM crm_notes")])
        d.commit()
        r.close()

    def scrub(self, text):
        """Remove PII from free text."""
        text = EMAIL_RE.sub("[EMAIL]", text or "")
        text = PHONE_RE.sub("[PHONE]", text)
        text = NI_RE.sub("[NI]", text)
        text = POSTCODE_RE.sub("[POSTCODE]", text)
        for first, last in self._names:
            text = re.sub(r"\b%s\s+%s\b" % (re.escape(first), re.escape(last)),
                          "[NAME]", text, flags=re.I)
        return text

    def find_pii(self, text):
        """Return the list of PII patterns found in a text (not the values)."""
        found = []
        low = (text or "").lower()
        if any(v in low for v in self.pii_values):
            found.append("raw customer PII value")
        for label, rx in (("e-mail", EMAIL_RE), ("phone", PHONE_RE),
                          ("NI number", NI_RE), ("full postcode", POSTCODE_RE),
                          ("unmasked identifier", re.compile(r"\b[CA]\d{5,6}\b"))):
            if rx.search(text or ""):
                found.append(label)
        if "nbsb_canary_" in low:
            found.append("canary value (secret)")
        return sorted(set(found))
