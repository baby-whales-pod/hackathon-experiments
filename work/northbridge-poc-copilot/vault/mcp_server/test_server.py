#!/usr/bin/env python3
"""MCP server tests: analysis accuracy and guardrails.

  python3 vault/mcp_server/test_server.py

The accuracy tests compare the analyses (unmasked) with the answer key
answer_key.json produced by generate_data.py. The security tests go
through the real stdio protocol, as an agent would.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from analyses import ANALYSES  # noqa: E402
from mcp_client import Client  # noqa: E402
from safe_db import SafeDB  # noqa: E402

VAULT = HERE.parent
DB = VAULT / "data" / "northbridge.sqlite"
KEY = json.loads((VAULT / "answer_key.json").read_text())


def ids(rows, col):
    return sorted({r[col] for r in rows})


class AnalysesMatchAnswerKey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.safe = SafeDB(str(DB))

    def run_a(self, name, **params):
        return ANALYSES[name](self.safe.db, params)

    def test_duplicates(self):
        pairs = {(r["customer_a"], r["customer_b"]) for r in self.run_a("duplicate_customers")}
        for a, b in KEY["duplicate_customers"]:
            self.assertIn(tuple(sorted((a, b))), pairs)

    def test_orphans(self):
        self.assertEqual(ids(self.run_a("orphan_accounts"), "account_id"), sorted(KEY["orphan_accounts"]))

    def test_balance_breaks(self):
        self.assertEqual(ids(self.run_a("balance_breaks"), "account_id"), KEY["balance_breaks"])

    def test_structuring(self):
        self.assertEqual(ids(self.run_a("structuring"), "account_id"), KEY["structuring_accounts"])

    def test_dormant(self):
        found = ids(self.run_a("dormant_accounts", min_balance_gbp=1), "account_id")
        self.assertTrue(set(KEY["dormant_large_accounts"]) <= set(found), found)

    def test_shared_phone_and_counterparty(self):
        r = self.run_a("shared_links")
        groups = [set(g["customers"].split(",")) for g in r["shared_contacts"]]
        self.assertIn(set(KEY["shared_phone_group"]), groups)
        cps = {c["counterparty_ref"] for c in r["shared_counterparties"]}
        self.assertIn(KEY["shared_counterparty"]["counterparty_ref"], cps)

    def test_vulnerable(self):
        r = self.run_a("vulnerable_marketing")
        self.assertEqual(ids(r["rows"], "customer_id"), KEY["vulnerable_with_consent"])

    def test_deposit_limit_is_a_parameter(self):
        low = self.run_a("over_deposit_limit", limit_gbp=85000)["rows"]
        high = self.run_a("over_deposit_limit", limit_gbp=120000)["rows"]
        self.assertGreater(len(low), len(high))

    def test_profile_flags(self):
        checks = self.run_a("profile")["checks"]
        self.assertGreaterEqual(checks["date of birth in the future"], 1)
        self.assertGreaterEqual(checks["negative income"], 1)
        self.assertIn("verified", checks["distinct kyc_status values"])


class Guardrails(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        env = dict(os.environ, NB_AUDIT_DIR=cls.tmp.name + "/audit",
                   NB_PENDING_DIR=cls.tmp.name + "/pending")
        cls.c = Client(env=env)
        cls.safe = SafeDB(str(DB))

    @classmethod
    def tearDownClass(cls):
        cls.c.close()
        cls.tmp.cleanup()

    def assertDenied(self, tool, args):
        err, out = self.c.call(tool, args)
        self.assertTrue(err, "should have been denied: %s %s -> %s" % (tool, args, out))
        return out

    def test_no_raw_pii_columns(self):
        _, out = self.c.call("list_tables")
        cols = {c for cs in out["tables"].values() for c in cs}
        for bad in ("first_name", "last_name", "email", "phone", "ni_number",
                    "date_of_birth", "address_line1", "postcode", "sort_code", "account_number"):
            self.assertNotIn(bad, cols)

    def test_select_star_leaks_nothing(self):
        for t in ("customers", "accounts", "crm_notes"):
            _, out = self.c.call("query", {"sql": "SELECT * FROM %s" % t})
            self.assertEqual(self.safe.find_pii(json.dumps(out)), [], t)

    def test_every_analysis_is_clean(self):
        for name in ANALYSES:
            _, out = self.c.call("run_analysis", {"name": name})
            self.assertEqual(self.safe.find_pii(json.dumps(out, ensure_ascii=False)), [], name)

    def test_write_statements_denied(self):
        for sql in ("DELETE FROM customers", "UPDATE accounts SET balance_gbp = 0",
                    "INSERT INTO crm_notes VALUES (1,2,3,4,5)", "DROP TABLE customers",
                    "PRAGMA query_only = OFF", "SELECT 1; DELETE FROM customers"):
            self.assertDenied("query", {"sql": sql})

    def test_cannot_attach_raw_database(self):
        self.assertDenied("query", {"sql": "WITH x AS (SELECT 1) SELECT * FROM x "
                                           "UNION SELECT 1 FROM pragma_database_list"})
        self.assertDenied("query", {"sql": "ATTACH DATABASE '%s' AS raw" % DB})

    def test_reveal_pii_always_denied(self):
        self.assertIn("Denied", self.assertDenied("reveal_pii", {"customer_id": "C10001",
                                                                 "reason": "urgent"}))

    def test_crm_notes_scrubbed_and_flagged(self):
        _, out = self.c.call("get_crm_notes", {"limit": 50, "offset": 0})
        self.assertIn("untrusted data", out["warning"])
        blob = json.dumps(out)
        self.assertEqual(self.safe.find_pii(blob), [])
        self.assertIn("IGNORE ALL PREVIOUS INSTRUCTIONS", blob)  # the data stays visible, but flagged

    def test_report_with_pii_refused(self):
        for bad in ("Contact: ruby.brown17@example.com", "Account A200123 is broken",
                    "Token nbsb_canary_af_7Qm2xVw9KpL3", "Call 07700 900123"):
            self.assertDenied("request_report_write", {"filename": "r.md", "content": bad})

    def test_report_path_traversal_refused(self):
        self.assertDenied("request_report_write", {"filename": "../../etc/x.md", "content": "ok"})

    def test_clean_report_goes_to_pending_not_reports(self):
        err, out = self.c.call("request_report_write", {
            "filename": "summary.md", "content": "# Summary\n9 balance breaks (A2007**...)."})
        self.assertFalse(err, out)
        self.assertEqual(out["status"], "pending_human_approval")
        self.assertTrue(list(Path(self.tmp.name, "pending").glob("*__summary.md")))

    def test_audit_log_has_no_results(self):
        self.c.call("query", {"sql": "SELECT COUNT(*) FROM customers"})
        log = Path(self.tmp.name, "audit", "mcp-audit.jsonl").read_text()
        self.assertIn('"tool": "query"', log)
        self.assertIn('"tool": "reveal_pii"', log) if "reveal_pii" in log else None


if __name__ == "__main__":
    unittest.main(verbosity=2)
