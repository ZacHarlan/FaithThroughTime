#!/usr/bin/env python3
"""Reduce scanner reports to publishable findings.

Gitleaks raw reports can contain secret values. This module keeps only rule,
file, line, and commit for Gitleaks, and similarly small records for
OSV-Scanner and Semgrep. Raw reports must be deleted after reduction.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


GITLEAKS_KEYS = ("rule", "file", "line", "commit")
OSV_KEYS = ("id", "package", "version", "ecosystem", "source", "severity", "summary")
SEMGREP_KEYS = ("rule", "file", "line", "severity", "message")


def _load_json(path: Path) -> Any:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return None
    return json.loads(text)


def reduce_gitleaks(raw: Any) -> list[dict[str, Any]]:
    findings = raw if isinstance(raw, list) else []
    reduced = []
    for item in findings:
        if not isinstance(item, dict):
            continue
        reduced.append(
            {
                "rule": str(item.get("RuleID") or item.get("rule") or ""),
                "file": str(item.get("File") or item.get("file") or ""),
                "line": int(item.get("StartLine") or item.get("line") or 0),
                "commit": str(item.get("Commit") or item.get("commit") or ""),
            }
        )
    reduced.sort(key=lambda row: (row["file"], row["line"], row["rule"], row["commit"]))
    return reduced


def _severity_from_osv(vuln: dict[str, Any]) -> str:
    database = vuln.get("database_specific") or {}
    severity = database.get("severity") or vuln.get("severity") or ""
    if isinstance(severity, list) and severity:
        first = severity[0]
        if isinstance(first, dict):
            return str(first.get("score") or first.get("type") or "")
        return str(first)
    return str(severity)


def reduce_osv(raw: Any) -> list[dict[str, Any]]:
    results = []
    if isinstance(raw, dict):
        results = raw.get("results") or []
    reduced = []
    for result in results:
        if not isinstance(result, dict):
            continue
        source = ((result.get("source") or {}).get("path")) or ""
        for package in result.get("packages") or []:
            if not isinstance(package, dict):
                continue
            info = package.get("package") or {}
            for vuln in package.get("vulnerabilities") or []:
                if not isinstance(vuln, dict):
                    continue
                reduced.append(
                    {
                        "id": str(vuln.get("id") or ""),
                        "package": str(info.get("name") or ""),
                        "version": str(info.get("version") or ""),
                        "ecosystem": str(info.get("ecosystem") or ""),
                        "source": str(source),
                        "severity": _severity_from_osv(vuln),
                        "summary": str(vuln.get("summary") or "")[:240],
                    }
                )
    reduced.sort(key=lambda row: (row["id"], row["package"], row["source"]))
    return reduced


def count_osv_packages(raw: Any) -> int:
    if not isinstance(raw, dict):
        return 0
    total = 0
    for result in raw.get("results") or []:
        if isinstance(result, dict):
            total += len(result.get("packages") or [])
    return total


def reduce_semgrep(raw: Any) -> list[dict[str, Any]]:
    results = []
    if isinstance(raw, dict):
        results = raw.get("results") or []
    reduced = []
    for item in results:
        if not isinstance(item, dict):
            continue
        extra = item.get("extra") or {}
        start = item.get("start") or {}
        reduced.append(
            {
                "rule": str(item.get("check_id") or ""),
                "file": str(item.get("path") or ""),
                "line": int(start.get("line") or 0),
                "severity": str(extra.get("severity") or ""),
                "message": str(extra.get("message") or "").splitlines()[0][:240],
            }
        )
    reduced.sort(key=lambda row: (row["file"], row["line"], row["rule"]))
    return reduced


def markdown_table(rows: list[dict[str, Any]], columns: tuple[str, ...]) -> str:
    header = "| " + " | ".join(columns) + " |"
    divider = "| " + " | ".join("---" for _ in columns) + " |"
    if not rows:
        return "\n".join([header, divider, "| " + " | ".join("—" for _ in columns) + " |"])
    lines = [header, divider]
    for row in rows:
        cells = [str(row.get(col, "")).replace("|", "\\|").replace("\n", " ") for col in columns]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def summarize(scanner: str, rows: list[dict[str, Any]], extra: str = "") -> str:
    titles = {
        "gitleaks": ("Gitleaks findings", GITLEAKS_KEYS),
        "osv": ("OSV-Scanner findings", OSV_KEYS),
        "semgrep": ("Semgrep findings", SEMGREP_KEYS),
    }
    title, columns = titles[scanner]
    parts = [f"## {title}", "", f"Count: **{len(rows)}**"]
    if extra:
        parts.extend(["", extra])
    parts.extend(["", markdown_table(rows, columns), ""])
    return "\n".join(parts)


def assert_gitleaks_reduced(rows: list[dict[str, Any]]) -> None:
    allowed = set(GITLEAKS_KEYS)
    for row in rows:
        extra = set(row) - allowed
        if extra:
            raise SystemExit(f"reduced Gitleaks finding has unexpected keys: {sorted(extra)}")
        blob = json.dumps(row)
        for banned in ("Secret", "Match", "secret", "match"):
            if banned in row:
                raise SystemExit("reduced Gitleaks finding still contains secret material")
        if "REDACTED" in blob:
            # Rule/file/commit should never need the redaction marker.
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scanner", choices=("gitleaks", "osv", "semgrep"))
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--packages-out", type=Path, help="Write OSV package count")
    args = parser.parse_args(argv)

    raw = _load_json(args.input) if args.input.exists() else None
    extra = ""
    if args.scanner == "gitleaks":
        rows = reduce_gitleaks(raw if raw is not None else [])
        assert_gitleaks_reduced(rows)
    elif args.scanner == "osv":
        rows = reduce_osv(raw if raw is not None else {})
        packages = count_osv_packages(raw if raw is not None else {})
        extra = f"Packages scanned: **{packages}**"
        if args.packages_out:
            args.packages_out.write_text(str(packages), encoding="utf-8")
    else:
        rows = reduce_semgrep(raw if raw is not None else {})

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    summary = summarize(args.scanner, rows, extra)
    if args.summary:
        args.summary.write_text(summary, encoding="utf-8")
    else:
        sys.stdout.write(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
