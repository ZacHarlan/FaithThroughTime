# Security scan helpers

These scripts support `.github/workflows/security-scan.yml`.

| Script | Purpose |
|--------|---------|
| `install-gitleaks.sh` | Download Gitleaks 8.30.1 and verify SHA-256 |
| `install-osv-scanner.sh` | Download OSV-Scanner 2.8.0 and verify SHA-256 |
| `run-gitleaks.sh` | Scan added commits with `--redact` and remerge diffs |
| `run-osv-scanner.sh` | Scan NuGet lock files and other manifests |
| `run-semgrep.sh` | Run Semgrep 1.190.0 with community rules |
| `reduce_findings.py` | Strip raw reports down to publishable fields |
| `publish_checks.py` | Create the three GitHub check runs |
| `test_reduce_findings.py` | Guard the redaction rules |

Gitleaks raw JSON can contain secret values. The run script deletes that file after reduction and never uploads it.
