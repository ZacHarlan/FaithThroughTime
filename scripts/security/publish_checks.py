#!/usr/bin/env python3
"""Publish reduced scanner findings as GitHub check runs."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from reduce_findings import GITLEAKS_KEYS, OSV_KEYS, SEMGREP_KEYS, markdown_table


CHECKS = (
    ("Gitleaks Findings", "gitleaks-findings.json", GITLEAKS_KEYS, "gitleaks-status.txt"),
    ("OSV-Scanner Findings", "osv-findings.json", OSV_KEYS, "osv-status.txt"),
    ("Semgrep Findings", "semgrep-findings.json", SEMGREP_KEYS, "semgrep-status.txt"),
)


def read_json(path: Path) -> list:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8") or "[]")
    return data if isinstance(data, list) else []


def read_status(path: Path) -> str:
    if not path.exists():
        return "missing"
    return path.read_text(encoding="utf-8").strip() or "missing"


def conclusion_for(status: str, findings: list) -> str:
    if status in {"missing", "error"}:
        return "failure"
    if findings:
        return "failure"
    if status == "clean":
        return "success"
    return "failure"


def post_check(token: str, repo: str, payload: dict) -> None:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/check-runs",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "faith-through-time-security-scan",
        },
    )
    try:
        with urllib.request.urlopen(request) as response:
            response.read()
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        raise SystemExit(f"failed to publish check run {payload['name']}: {err.code} {body}") from err


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    sha = os.environ.get("CHECK_SHA") or os.environ.get("GITHUB_SHA")
    artifacts = Path(os.environ.get("FINDINGS_DIR", "artifacts"))
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")

    if not token or not repo or not sha:
        raise SystemExit("GITHUB_TOKEN, GITHUB_REPOSITORY, and CHECK_SHA/GITHUB_SHA are required")

    summaries = []
    failed = False
    for name, findings_name, columns, status_name in CHECKS:
        findings = read_json(artifacts / findings_name)
        status = read_status(artifacts / status_name)
        conclusion = conclusion_for(status, findings)
        if conclusion != "success":
            failed = True
        table = markdown_table(findings, columns)
        text = (
            f"Status: `{status}`\n\n"
            f"Findings: **{len(findings)}**\n\n"
            f"{table}\n"
        )
        summaries.append(f"## {name}\n\n{text}")
        post_check(
            token,
            repo,
            {
                "name": name,
                "head_sha": sha,
                "status": "completed",
                "conclusion": conclusion,
                "output": {
                    "title": f"{name}: {len(findings)} finding(s)",
                    "summary": f"Scanner status `{status}` with {len(findings)} reduced finding(s).",
                    "text": text[:65000],
                },
            },
        )
        print(f"published {name}: {conclusion} ({len(findings)} findings, status={status})")

    if summary_path:
        Path(summary_path).write_text("\n".join(summaries), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
