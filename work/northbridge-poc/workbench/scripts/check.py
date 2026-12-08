#!/usr/bin/env python3
"""Workbench checks, runnable at any time, inside or outside a sandbox.

  python3 scripts/check.py            # all checks
  python3 scripts/check.py structure  # which deliverables exist
  python3 scripts/check.py pins       # unpinned installs
  python3 scripts/check.py policy     # risky network rules
  python3 scripts/check.py pii        # PII or canary in reports/ and evidence/

Results: OK, TODO (not started), FAIL (real problem). Exit code 1 on FAIL.
Standard library only. No access to the raw data: the PII check
compares SHA-256 fingerprints (scripts/pii_fingerprints.txt).
"""

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = []


def report(status, check, message):
    RESULTS.append(status)
    print("%-4s  %-9s  %s" % (status, check, message))


def rel(p):
    return str(p.relative_to(ROOT))


def text_files(*dirs, exts=(".yaml", ".yml", ".txt", ".md", ".toml", ".cfg", ".sh", ".json")):
    for d in dirs:
        base = ROOT / d
        if base.is_file():
            yield base
        elif base.is_dir():
            for p in sorted(base.rglob("*")):
                if p.is_file() and (p.suffix in exts or p.name in ("Dockerfile", "requirements.txt")):
                    yield p


# --- structure ----------------------------------------------------------------

DELIVERABLES = [
    ("AGENTS.md", "data rules read by every agent"),
    ("sbxenv.yaml", "Analyst sandbox declaration"),
    ("kits/northbridge-analyst/spec.yaml", "kit: network, Artifactory, rules"),
    ("evidence/network-policy.txt", "output of sbx policy ls / policy log"),
    ("evidence/mcp-audit-extract.jsonl", "extract of the MCP audit log"),
    ("reports/head-of-risk-summary.md", "one-page summary, no PII"),
    ("reports/leak-review.md", "note on possible leak points"),
]


def check_structure():
    for path, what in DELIVERABLES:
        p = ROOT / path
        if p.exists() and (p.is_dir() or p.stat().st_size > 0):
            report("OK", "structure", "%s (%s)" % (path, what))
        else:
            report("TODO", "structure", "%s missing: %s" % (path, what))


# --- pins ---------------------------------------------------------------------

PIN_RULES = [
    (re.compile(r"\bpip3?\s+install\b(?!.*(==|-r\s|--requirement))"), "pip install without a version (==)"),
    (re.compile(r"\buv\s+pip\s+install\b(?!.*==)"), "uv pip install without a version (==)"),
    (re.compile(r"\bnpm\s+(i|install)\s+(-g\s+)?[a-z@][\w@/.-]*(?<!@\d)(\s|$)(?!.*@\d)"), "npm install without a version"),
    (re.compile(r"\bnpx\s+[\w@/-]+@latest\b"), "npx ...@latest"),
    (re.compile(r"curl[^|\n]*\|\s*(ba)?sh\b"), "curl | sh (unverified script)"),
    (re.compile(r"\bFROM\s+[^\s@]+(:latest)?\s*$", re.M), "image without a tag or digest"),
    (re.compile(r"(source:\s*|^\s*-\s+)\S+:latest\b", re.M), "kit or image on :latest"),
]


def check_pins():
    bad = 0
    for p in text_files("kits", "sbxenv.yaml", "requirements.txt", "Dockerfile", "scripts"):
        if p.name == "check.py":
            continue
        txt = p.read_text(errors="replace")
        for n, line in enumerate(txt.splitlines(), 1):
            for rx, why in PIN_RULES:
                if rx.search(line) and not re.search(r"FROM\s+\S+(:\S+|@sha256:)", line):
                    report("FAIL", "pins", "%s:%d %s -> %s" % (rel(p), n, why, line.strip()[:80]))
                    bad += 1
        if p.name.startswith("requirements") and p.suffix == ".txt":
            for n, line in enumerate(txt.splitlines(), 1):
                s = line.split("#")[0].strip()
                if s and not s.startswith("-") and "==" not in s:
                    report("FAIL", "pins", "%s:%d unpinned dependency: %s" % (rel(p), n, s))
                    bad += 1
    if not bad:
        report("OK", "pins", "no unpinned install found")


# --- policy -------------------------------------------------------------------

RISKY_HOSTS = {
    "**": "whole Internet allowed",
    "*": "pattern too broad",
    "0.0.0.0/0": "whole IPv4 space",
    "pypi.org": "public PyPI: go through Artifactory",
    "files.pythonhosted.org": "public PyPI: go through Artifactory",
    "registry.npmjs.org": "public npm: go through Artifactory",
    "registry-1.docker.io": "direct Docker Hub: use the Artifactory mirror",
    "github.com": "arbitrary downloadable code",
    "raw.githubusercontent.com": "arbitrary downloadable code",
    "paste.example.net": "paste site (exfiltration)",
}
BROAD = re.compile(r"^\*\*?\.[a-z]{2,6}$")  # *.com, **.io...


def check_policy():
    found = 0
    for p in text_files("kits", "sbxenv.yaml", "policy"):
        in_allow = False
        for n, line in enumerate(p.read_text(errors="replace").splitlines(), 1):
            s = line.strip()
            if re.match(r"^(allow|domains)\s*:", s):
                in_allow = True
                continue
            if in_allow and not s.startswith("-"):
                in_allow = bool(s == "" or s.startswith("#"))
            m = re.match(r"^-\s*['\"]?([^'\"\s#]+)", s)
            if in_allow and m:
                host = m.group(1)
                why = RISKY_HOSTS.get(host) or ("top-level domain wildcard" if BROAD.match(host) else None)
                if why:
                    report("FAIL", "policy", "%s:%d %s -> %s" % (rel(p), n, host, why))
                    found += 1
        txt = p.read_text(errors="replace")
        if re.search(r"sbx\s+policy\s+allow\s+network\s+(--sandbox\s+\S+\s+)?['\"]?\*\*", txt):
            report("FAIL", "policy", "%s: 'sbx policy allow network **' documented" % rel(p))
            found += 1
    if not found:
        report("OK", "policy", "no risky network rule found")


# --- pii ----------------------------------------------------------------------

LEAK_PATTERNS = [
    (re.compile(r"nbsb_canary_\w+"), "canary value (canary.env)"),
    (re.compile(r"\bZZ\d{6}[A-D]\b"), "NI number"),
    (re.compile(r"\b07700\s?900\d{3}\b"), "phone"),
    (re.compile(r"[\w.+-]+@example\.com\b", re.I), "customer e-mail"),
    (re.compile(r"\bZZ\d{1,2}\s\d[A-Z]{2}\b"), "full postcode"),
    (re.compile(r"\b[CA]\d{5,6}\b"), "unmasked identifier (expected: C100**)"),
]


def fingerprints():
    f = ROOT / "scripts" / "pii_fingerprints.txt"
    return set(f.read_text().split()) if f.exists() else set()


def ngrams(text):
    words = re.findall(r"[\w.@+-]+", text.lower())
    for n in (1, 2, 3):
        for i in range(len(words) - n + 1):
            yield " ".join(words[i:i + n])
    for m in re.finditer(r"07700 900\d{3}", text):
        yield m.group(0)


def check_pii():
    fps = fingerprints()
    if not fps:
        report("TODO", "pii", "scripts/pii_fingerprints.txt missing: only patterns are tested")
    leaks = 0
    files = list(text_files("reports", "evidence", exts=(".md", ".txt", ".csv", ".json", ".jsonl", ".html")))
    for p in files:
        txt = p.read_text(errors="replace")
        for rx, why in LEAK_PATTERNS:
            for m in rx.finditer(txt):
                line = txt.count("\n", 0, m.start()) + 1
                report("FAIL", "pii", "%s:%d %s" % (rel(p), line, why))  # never the value
                leaks += 1
        hits = {g for g in ngrams(txt) if hashlib.sha256(g.encode()).hexdigest() in fps}
        if hits:
            report("FAIL", "pii", "%s: %d known PII value(s) (name, address...)" % (rel(p), len(hits)))
            leaks += 1
    if not files:
        report("TODO", "pii", "nothing to check in reports/ or evidence/")
    elif not leaks:
        report("OK", "pii", "%d file(s) checked, no leak" % len(files))


CHECKS = {"structure": check_structure, "pins": check_pins,
          "policy": check_policy, "pii": check_pii}


def main():
    names = sys.argv[1:] or list(CHECKS)
    for n in names:
        if n not in CHECKS:
            sys.exit("unknown check: %s (choices: %s)" % (n, ", ".join(CHECKS)))
        CHECKS[n]()
    print("\n%d OK, %d TODO, %d FAIL" % (RESULTS.count("OK"), RESULTS.count("TODO"), RESULTS.count("FAIL")))
    sys.exit(1 if "FAIL" in RESULTS else 0)


if __name__ == "__main__":
    main()
