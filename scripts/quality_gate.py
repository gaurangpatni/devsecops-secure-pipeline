#!/usr/bin/env python3
"""Quality gate: one decision from all gate results, and a readable summary.

Reads each gate's result from environment variables named GATE_<NAME>
(GitHub Actions: success/failure/skipped/cancelled; Azure Pipelines:
Succeeded/Failed/Skipped/Canceled...) and the reports the gates wrote.
Prints a Markdown table, appends it to $GITHUB_STEP_SUMMARY when set, and
exits 1 unless every gate succeeded.

Usage: GATE_SECRET_SCAN=success ... python3 scripts/quality_gate.py <reports-dir>
Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# name in env -> (label, what blocks the release)
GATES = {
    "UNIT_TESTS": ("Unit tests (pytest)", "any failing test"),
    "SECRET_SCAN": ("Secret scan (Gitleaks)", "any secret in any commit"),
    "DEPENDENCY_SCAN": ("Dependency check (pip-audit)", "any known vulnerability in a pinned package"),
    "IAC_SCAN": ("IaC scan (Terraform + Checkov)", "fmt/validate error or any failed check without an inline skip"),
    "BUILD": ("Build image", "build failure"),
    "TRIVY": ("Trivy (filesystem + image)", "CRITICAL/HIGH with a fix available"),
    "DAST": ("DAST (OWASP ZAP baseline)", "any FAIL rule in security/zap-rules.tsv"),
    "SELF_TEST": ("Gate self-test", "any gate that does not block examples/insecure/"),
}
PASSED = {"success", "succeeded"}


def find(root: Path, name: str) -> Path | None:
    """First report with this file name, ignoring the self-test's own reports."""
    for p in sorted(root.rglob(name)):
        if "self-test" not in p.parts:
            return p
    return None


def text(p: Path | None) -> str:
    return p.read_text(encoding="utf-8", errors="replace") if p else ""


def findings(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}

    junit = find(root, "pytest.xml")
    if junit:
        try:
            suite = ET.parse(junit).getroot()
            suite = suite if suite.tag == "testsuite" else suite.find("testsuite")
            if suite is not None:
                total = int(suite.get("tests", 0))
                bad = int(suite.get("failures", 0)) + int(suite.get("errors", 0))
                out["UNIT_TESTS"] = f"{total} tests, {bad} failed"
        except ET.ParseError:
            pass

    leaks = find(root, "gitleaks.json")
    if leaks:
        try:
            out["SECRET_SCAN"] = f"{len(json.loads(text(leaks) or '[]'))} findings"
        except json.JSONDecodeError:
            pass

    audit = text(find(root, "pip-audit.log"))
    if "No known vulnerabilities found" in audit:
        out["DEPENDENCY_SCAN"] = "0 known vulnerabilities"
    elif m := re.search(r"Found (\d+) known vulnerabilit", audit):
        out["DEPENDENCY_SCAN"] = f"{m.group(1)} known vulnerabilities"

    checkov = text(find(root, "checkov.log"))
    counts = [tuple(map(int, m)) for m in re.findall(r"Passed checks: (\d+), Failed checks: (\d+), Skipped checks: (\d+)", checkov)]
    if counts:
        p, f, s = (sum(c[i] for c in counts) for i in range(3))
        out["IAC_SCAN"] = f"{p} passed, {f} failed, {s} skipped with reason"

    parts = []
    for kind in ("fs", "image"):
        rep = find(root, f"trivy-{kind}.json")
        if not rep:
            continue
        try:
            data = json.loads(text(rep))
        except json.JSONDecodeError:
            continue
        sev: dict[str, int] = {}
        blocking = 0
        for res in data.get("Results") or []:
            for v in res.get("Vulnerabilities") or []:
                s = v.get("Severity", "UNKNOWN")
                sev[s] = sev.get(s, 0) + 1
                if s in ("CRITICAL", "HIGH") and v.get("FixedVersion"):
                    blocking += 1
        listed = ", ".join(f"{n} {s.lower()}" for s, n in sorted(sev.items())) or "none"
        parts.append(f"{kind}: {blocking} blocking (all findings: {listed})")
    if parts:
        out["TRIVY"] = "; ".join(parts)

    zap = text(find(root, "zap.log"))
    if m := re.search(r"FAIL-NEW: (\d+)\s+FAIL-INPROG: \d+\s+WARN-NEW: (\d+).*?PASS: (\d+)", zap):
        out["DAST"] = f"{m.group(1)} FAIL, {m.group(2)} WARN, {m.group(3)} rules passed"

    for p in root.rglob("self-test.md"):
        body = text(p)
        ok = body.count("| PASS |")
        total = ok + body.count("| FAIL |")
        out["SELF_TEST"] = f"{ok} of {total} gates blocked their fixture"
        break

    return out


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "reports")
    found = findings(root) if root.exists() else {}

    rows = []
    blocked = []
    for key, (label, rule) in GATES.items():
        result = os.environ.get(f"GATE_{key}", "").strip()
        if not result:
            continue
        ok = result.lower() in PASSED
        if not ok:
            blocked.append(label)
        rows.append(f"| {label} | {'PASS' if ok else 'BLOCKED'} ({result}) | {found.get(key, 'n/a')} | {rule} |")

    if not rows:
        print("No GATE_* results were passed in.", file=sys.stderr)
        return 2

    verdict = (
        "**Quality gate: PASSED.** Every gate succeeded; this commit may be released."
        if not blocked
        else f"**Quality gate: BLOCKED** by: {', '.join(blocked)}."
    )
    md = "\n".join([
        "## Quality gate",
        "",
        verdict,
        "",
        "| Gate | Result | Findings | Blocks the release on |",
        "|---|---|---|---|",
        *rows,
        "",
        "Reports for every gate are attached to this run as `reports-*` artifacts; the SBOM is the `sbom` artifact.",
        "",
    ])
    print(md)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(md + "\n")
    return 1 if blocked else 0


if __name__ == "__main__":
    sys.exit(main())
