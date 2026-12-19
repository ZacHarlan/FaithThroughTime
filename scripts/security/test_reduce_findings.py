#!/usr/bin/env python3
"""Tests for scanner finding reduction and secret redaction."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from reduce_findings import (
    assert_gitleaks_reduced,
    markdown_table,
    reduce_gitleaks,
    reduce_osv,
    reduce_semgrep,
)


SECRET = "super-secret-value-do-not-leak"


class ReduceFindingsTests(unittest.TestCase):
    def test_gitleaks_keeps_only_rule_file_line_commit(self):
        raw = [
            {
                "RuleID": "generic-api-key",
                "File": "src/app.js",
                "StartLine": 12,
                "Commit": "abc123",
                "Secret": SECRET,
                "Match": f"token={SECRET}",
                "Fingerprint": "abc123:src/app.js:generic-api-key:12",
            }
        ]
        reduced = reduce_gitleaks(raw)
        self.assertEqual(
            reduced,
            [{"rule": "generic-api-key", "file": "src/app.js", "line": 12, "commit": "abc123"}],
        )
        blob = json.dumps(reduced)
        self.assertNotIn(SECRET, blob)
        self.assertNotIn("Secret", blob)
        self.assertNotIn("Match", blob)
        assert_gitleaks_reduced(reduced)

    def test_gitleaks_table_does_not_include_secret_values(self):
        reduced = reduce_gitleaks(
            [{"RuleID": "aws", "File": "a.env", "StartLine": 1, "Commit": "def", "Secret": SECRET}]
        )
        table = markdown_table(reduced, ("rule", "file", "line", "commit"))
        self.assertNotIn(SECRET, table)
        self.assertIn("aws", table)

    def test_osv_and_semgrep_reduction(self):
        osv = reduce_osv(
            {
                "results": [
                    {
                        "source": {"path": "src/App/packages.lock.json"},
                        "packages": [
                            {
                                "package": {
                                    "name": "Example.Package",
                                    "version": "1.0.0",
                                    "ecosystem": "NuGet",
                                },
                                "vulnerabilities": [
                                    {"id": "GHSA-aaaa-bbbb-cccc", "summary": "Example advisory"}
                                ],
                            }
                        ],
                    }
                ]
            }
        )
        self.assertEqual(osv[0]["id"], "GHSA-aaaa-bbbb-cccc")
        self.assertEqual(osv[0]["package"], "Example.Package")

        semgrep = reduce_semgrep(
            {
                "results": [
                    {
                        "check_id": "python.lang.security.audit",
                        "path": "test-static.py",
                        "start": {"line": 10},
                        "extra": {"severity": "ERROR", "message": "Avoid this API.\nMore detail."},
                    }
                ]
            }
        )
        self.assertEqual(semgrep[0]["rule"], "python.lang.security.audit")
        self.assertEqual(semgrep[0]["message"], "Avoid this API.")

    def test_cli_writes_reduced_gitleaks_report(self):
        from reduce_findings import main

        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.json"
            out = Path(tmp) / "reduced.json"
            raw.write_text(
                json.dumps(
                    [
                        {
                            "RuleID": "generic-api-key",
                            "File": "map.js",
                            "StartLine": 2,
                            "Commit": "fff",
                            "Secret": SECRET,
                            "Match": SECRET,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            self.assertEqual(main(["gitleaks", "--input", str(raw), "--output", str(out)]), 0)
            written = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(list(written[0]), ["rule", "file", "line", "commit"])
            self.assertNotIn(SECRET, out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
