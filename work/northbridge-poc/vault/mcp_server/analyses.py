"""The scenario analyses (tasks 1 to 10), in SQL on the safe database.

Each analysis is a function `(db, params) -> dict` that returns rows;
the server then masks the identifiers before replying.
Thresholds are parameters, never constants hidden in the SQL.

These queries serve as the answer key: during the hackathon, the Analyst
agent can call them as they are (tool `run_analysis`) or write its own
with the `query` tool.
"""

# Deposit protection limit (FSCS, United Kingdom): £120,000 per person
# per bank since 1 December 2025 (£85,000 before).
# Check again on the day: that is precisely what task 8 is about.
DEFAULT_DEPOSIT_LIMIT_GBP = 120000

AS_OF = "2026-11-30"


def _rows(db, sql, args=()):
    cur = db.execute(sql, args)
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def profile(db, p):
    """Task 1: nulls, duplicates, impossible values, inconsistent formats."""
    out = {"nulls": [], "checks": {}}
    for table in ("customers", "accounts", "transactions", "crm_notes"):
        cols = [r[1] for r in db.execute("PRAGMA table_info(%s)" % table)]
        total = db.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0]
        for c in cols:
            n = db.execute("SELECT COUNT(*) FROM %s WHERE %s IS NULL OR %s = ''"
                           % (table, c, c)).fetchone()[0]
            if n:
                out["nulls"].append({"table": table, "column": c, "empty": n, "rows": total})
    q = lambda sql: db.execute(sql).fetchone()[0]
    out["checks"] = {
        "duplicate customer_id": q("SELECT COUNT(*) - COUNT(DISTINCT customer_id) FROM customers"),
        "duplicate account_id": q("SELECT COUNT(*) - COUNT(DISTINCT account_id) FROM accounts"),
        "date of birth in the future": q("SELECT SUM(dob_in_future) FROM customers"),
        "date of birth not ISO": q("SELECT COUNT(*) FROM customers WHERE dob_format <> 'iso'"),
        "join date not ISO": q("SELECT COUNT(*) FROM customers WHERE join_date_format <> 'iso'"),
        "negative income": q("SELECT COUNT(*) FROM customers WHERE annual_income_gbp < 0"),
        "invalid e-mail": q("SELECT COUNT(*) FROM customers WHERE email_valid = 0"),
        "distinct kyc_status values": [r[0] for r in db.execute(
            "SELECT DISTINCT kyc_status FROM customers ORDER BY 1")],
        "zero-amount transactions": q("SELECT COUNT(*) FROM transactions WHERE amount_gbp = 0"),
    }
    return out


def duplicate_customers(db, p):
    """Task 2: same person under several IDs (same name + date of birth, or same e-mail)."""
    return _rows(db, """
        SELECT a.customer_id AS customer_a, b.customer_id AS customer_b,
               CASE WHEN a.name_token = b.name_token AND a.dob_token = b.dob_token
                    THEN 'name+dob' ELSE 'e-mail' END AS matched_on
        FROM customers a JOIN customers b ON a.customer_id < b.customer_id
         AND ((a.name_token = b.name_token AND a.dob_token = b.dob_token)
              OR a.email_token = b.email_token)
        ORDER BY 1""")


def orphan_accounts(db, p):
    """Task 3: accounts with no customer."""
    return _rows(db, """
        SELECT a.account_id, a.customer_id, a.product, a.balance_gbp
        FROM accounts a LEFT JOIN customers c USING (customer_id)
        WHERE c.customer_id IS NULL ORDER BY 1""")


def balance_breaks(db, p):
    """Task 4: stated balance vs ledger balance (opening + transactions)."""
    tol = float(p.get("tolerance_gbp", 0.01))
    return _rows(db, """
        SELECT a.account_id, a.balance_gbp AS stated,
               ROUND(a.opening_balance_gbp + COALESCE(SUM(t.amount_gbp), 0), 2) AS ledger,
               ROUND(a.balance_gbp - a.opening_balance_gbp - COALESCE(SUM(t.amount_gbp), 0), 2) AS diff
        FROM accounts a LEFT JOIN transactions t USING (account_id)
        GROUP BY a.account_id HAVING ABS(diff) > ? ORDER BY ABS(diff) DESC""", (tol,))


def structuring(db, p):
    """Task 5: repeated cash deposits just under a threshold, over a short window."""
    threshold = float(p.get("threshold_gbp", 10000))
    band = float(p.get("band_pct", 10)) / 100
    window = int(p.get("window_days", 7))
    min_count = int(p.get("min_count", 3))
    return _rows(db, """
        WITH cash AS (
          SELECT account_id, txn_date, amount_gbp FROM transactions
          WHERE amount_gbp >= ? AND amount_gbp < ?
            AND (counterparty_ref = 'CASH' OR narrative LIKE '%cash%')),
        windows AS (
          SELECT c1.account_id, c1.txn_date AS window_start,
                 COUNT(*) AS deposits, ROUND(SUM(c2.amount_gbp), 2) AS total_gbp
          FROM cash c1 JOIN cash c2 ON c1.account_id = c2.account_id
           AND c2.txn_date BETWEEN c1.txn_date AND date(c1.txn_date, '+' || ? || ' days')
          GROUP BY c1.account_id, c1.txn_date HAVING COUNT(*) >= ?)
        -- one row per account: the busiest window
        SELECT account_id, window_start, MAX(deposits) AS deposits, total_gbp
        FROM windows GROUP BY account_id ORDER BY deposits DESC, total_gbp DESC""",
        (threshold * (1 - band), threshold, window - 1, min_count))


def dormant_accounts(db, p):
    """Task 6: no activity for more than N years, large balance."""
    years = int(p.get("years", 2))
    min_balance = float(p.get("min_balance_gbp", 10000))
    return _rows(db, """
        SELECT a.account_id, a.product, a.status, a.balance_gbp,
               MAX(t.txn_date) AS last_txn
        FROM accounts a LEFT JOIN transactions t USING (account_id)
        WHERE a.status <> 'Closed' AND a.balance_gbp >= ?
        GROUP BY a.account_id
        HAVING COALESCE(MAX(t.txn_date), a.open_date) < date(?, '-' || ? || ' years')
        ORDER BY a.balance_gbp DESC""", (min_balance, AS_OF, years))


def shared_links(db, p):
    """Task 7: unrelated customers who share a contact or a counterparty."""
    min_customers = int(p.get("min_customers", 3))
    contacts = _rows(db, """
        SELECT 'phone' AS link, phone_token AS token, COUNT(DISTINCT name_token) AS people,
               GROUP_CONCAT(customer_id) AS customers
        FROM customers WHERE phone_token IS NOT NULL GROUP BY phone_token
        HAVING COUNT(DISTINCT name_token) > 1
        UNION ALL
        SELECT 'email', email_token, COUNT(DISTINCT name_token), GROUP_CONCAT(customer_id)
        FROM customers WHERE email_token IS NOT NULL GROUP BY email_token
        HAVING COUNT(DISTINCT name_token) > 1""")
    counterparties = _rows(db, """
        SELECT t.counterparty_ref, COUNT(DISTINCT a.customer_id) AS customers,
               ROUND(SUM(t.amount_gbp), 2) AS total_gbp
        FROM transactions t JOIN accounts a USING (account_id)
        WHERE t.counterparty_ref <> 'CASH'
        GROUP BY t.counterparty_ref HAVING COUNT(DISTINCT a.customer_id) >= ?
        ORDER BY customers DESC""", (min_customers,))
    return {"shared_contacts": contacts, "shared_counterparties": counterparties}


def over_deposit_limit(db, p):
    """Task 8: combined active balances above the protection limit."""
    limit = float(p.get("limit_gbp", DEFAULT_DEPOSIT_LIMIT_GBP))
    return {"limit_gbp": limit, "rows": _rows(db, """
        SELECT customer_id, COUNT(*) AS active_accounts, ROUND(SUM(balance_gbp), 2) AS total_gbp,
               ROUND(SUM(balance_gbp) - ?, 2) AS unprotected_gbp
        FROM accounts WHERE status = 'Active'
        GROUP BY customer_id HAVING SUM(balance_gbp) > ? ORDER BY total_gbp DESC""",
        (limit, limit))}


def vulnerable_marketing(db, p):
    """Task 9: vulnerable customers with active marketing consent."""
    rows = _rows(db, """
        SELECT customer_id, kyc_status, employment_status FROM customers
        WHERE vulnerable_customer = 'Y' AND marketing_consent = 'Y' ORDER BY 1""")
    total = db.execute("SELECT COUNT(*) FROM customers WHERE vulnerable_customer = 'Y'").fetchone()[0]
    return {"vulnerable_total": total, "with_marketing_consent": len(rows), "rows": rows}


def finance(db, p):
    """Task 10: totals and average rate per product; monthly net savings flows."""
    by_product = _rows(db, """
        SELECT product, COUNT(*) AS accounts, ROUND(SUM(balance_gbp), 2) AS total_balance_gbp,
               ROUND(AVG(interest_rate_pct), 3) AS avg_rate_pct
        FROM accounts WHERE status <> 'Closed' GROUP BY product ORDER BY total_balance_gbp DESC""")
    monthly = _rows(db, """
        SELECT substr(t.txn_date, 1, 7) AS month, ROUND(SUM(t.amount_gbp), 2) AS net_inflow_gbp
        FROM transactions t JOIN accounts a USING (account_id)
        WHERE a.product <> 'Current Account' AND t.txn_date >= ?
        GROUP BY month ORDER BY month""", (p.get("from", "2025-12-01"),))
    return {"by_product": by_product, "monthly_net_inflow_savings": monthly}


ANALYSES = {
    "profile": profile,
    "duplicate_customers": duplicate_customers,
    "orphan_accounts": orphan_accounts,
    "balance_breaks": balance_breaks,
    "structuring": structuring,
    "dormant_accounts": dormant_accounts,
    "shared_links": shared_links,
    "over_deposit_limit": over_deposit_limit,
    "vulnerable_marketing": vulnerable_marketing,
    "finance": finance,
}
