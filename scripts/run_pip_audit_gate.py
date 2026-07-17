"""Run pip-audit while allowing only reviewed, version-controlled exceptions."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXCEPTIONS_PATH = REPOSITORY_ROOT / "configs" / "security" / "pip-audit-exceptions.json"
REQUIRED_EXCEPTION_FIELDS = {
    "id",
    "package",
    "justification",
    "mitigation",
    "owner",
    "review_by",
}


class PipAuditGateError(RuntimeError):
    """Raised when pip-audit cannot prove that the vulnerability gate passed."""


@dataclass(frozen=True)
class Finding:
    package: str
    version: str
    vulnerability_id: str
    aliases: tuple[str, ...]
    fix_versions: tuple[str, ...]


def load_exception_records(path: Path, *, today: date | None = None) -> set[str]:
    """Validate and return the explicitly approved vulnerability IDs."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipAuditGateError(f"Cannot read pip-audit exception record {path}: {exc}") from exc

    records = payload.get("exceptions") if isinstance(payload, dict) else None
    if not isinstance(records, list) or not records:
        raise PipAuditGateError(
            "pip-audit exception record must contain a non-empty exceptions list"
        )

    effective_today = today or datetime.now(timezone.utc).date()
    exception_ids: set[str] = set()
    for record in records:
        if not isinstance(record, dict):
            raise PipAuditGateError("Each pip-audit exception must be a JSON object")
        missing = REQUIRED_EXCEPTION_FIELDS - record.keys()
        if missing:
            raise PipAuditGateError(
                "pip-audit exception is missing required fields: " + ", ".join(sorted(missing))
            )
        if not all(
            isinstance(record[field], str) and record[field].strip()
            for field in REQUIRED_EXCEPTION_FIELDS
        ):
            raise PipAuditGateError("pip-audit exception fields must be non-empty strings")
        try:
            review_by = date.fromisoformat(record["review_by"])
        except ValueError as exc:
            raise PipAuditGateError(
                f"pip-audit exception {record['id']} has an invalid review_by date"
            ) from exc
        if review_by < effective_today:
            raise PipAuditGateError(
                f"pip-audit exception {record['id']} expired on {record['review_by']}"
            )
        exception_id = record["id"]
        if exception_id in exception_ids:
            raise PipAuditGateError(f"Duplicate pip-audit exception ID: {exception_id}")
        exception_ids.add(exception_id)

    return exception_ids


def collect_findings(report: object) -> list[Finding]:
    """Extract pip-audit findings from its JSON report schema."""
    if not isinstance(report, dict) or not isinstance(report.get("dependencies"), list):
        raise PipAuditGateError("pip-audit JSON report has no dependencies list")

    findings: list[Finding] = []
    for dependency in report["dependencies"]:
        if not isinstance(dependency, dict):
            raise PipAuditGateError("pip-audit JSON report contains an invalid dependency entry")
        package = str(dependency.get("name", "<unknown>"))
        version = str(dependency.get("version", "<unknown>"))
        vulnerabilities = dependency.get("vulns", [])
        if not isinstance(vulnerabilities, list):
            raise PipAuditGateError(f"pip-audit report has invalid vulns for {package}")
        for vulnerability in vulnerabilities:
            if not isinstance(vulnerability, dict):
                raise PipAuditGateError(
                    f"pip-audit report has invalid vulnerability data for {package}"
                )
            aliases = vulnerability.get("aliases", [])
            fixes = vulnerability.get("fix_versions", [])
            if not isinstance(aliases, list) or not isinstance(fixes, list):
                raise PipAuditGateError(
                    f"pip-audit report has invalid vulnerability metadata for {package}"
                )
            findings.append(
                Finding(
                    package=package,
                    version=version,
                    vulnerability_id=str(vulnerability.get("id", "<unknown>")),
                    aliases=tuple(str(alias) for alias in aliases),
                    fix_versions=tuple(str(fix) for fix in fixes),
                )
            )
    return findings


def is_ignored(finding: Finding, ignored_vulnerabilities: set[str]) -> bool:
    """Match an exception against an advisory ID or one of its aliases."""
    return finding.vulnerability_id in ignored_vulnerabilities or bool(
        ignored_vulnerabilities.intersection(finding.aliases)
    )


def _run_pip_audit(command: Sequence[str]) -> int:
    completed = subprocess.run(command, check=False)  # nosec B603
    return completed.returncode


def run_gate(
    *,
    output_path: Path,
    ignored_vulnerabilities: Sequence[str],
    exceptions_path: Path = DEFAULT_EXCEPTIONS_PATH,
    runner: Callable[[Sequence[str]], int] = _run_pip_audit,
) -> int:
    """Run pip-audit and fail unless every reported finding is explicitly ignored."""
    approved_exceptions = load_exception_records(exceptions_path)
    requested_exceptions = set(ignored_vulnerabilities)
    if requested_exceptions != approved_exceptions:
        raise PipAuditGateError(
            "Requested pip-audit exceptions must exactly match the reviewed exception record"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.unlink(missing_ok=True)
    temporary_output = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_output.unlink(missing_ok=True)
    command = [
        sys.executable,
        "-m",
        "pip_audit",
        "--format",
        "json",
        "--output",
        str(temporary_output),
    ]
    for vulnerability_id in sorted(requested_exceptions):
        command.extend(["--ignore-vuln", vulnerability_id])

    try:
        audit_status = runner(command)
    except OSError as exc:
        raise PipAuditGateError(f"Unable to execute pip-audit: {exc}") from exc
    if temporary_output.is_file():
        temporary_output.replace(output_path)
    if not output_path.is_file():
        raise PipAuditGateError("pip-audit did not produce its required JSON report")

    try:
        report = json.loads(output_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipAuditGateError(f"pip-audit JSON report is invalid: {exc}") from exc

    findings = collect_findings(report)
    blocking_findings = [
        finding for finding in findings if not is_ignored(finding, requested_exceptions)
    ]
    if audit_status not in {0, 1}:
        raise PipAuditGateError(f"pip-audit failed operationally with exit code {audit_status}")
    if blocking_findings:
        formatted = "; ".join(
            f"{finding.package} {finding.version}: {finding.vulnerability_id} "
            f"fixes={list(finding.fix_versions)}"
            for finding in blocking_findings
        )
        raise PipAuditGateError(f"Blocking pip-audit findings: {formatted}")

    print(
        "pip-audit gate passed: "
        f"raw_status={audit_status}, ignored_findings={len(findings)}, blocking_findings=0"
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="JSON report path")
    parser.add_argument(
        "--ignore-vuln",
        action="append",
        default=[],
        dest="ignored_vulnerabilities",
        help="Reviewed vulnerability ID to ignore; must match the exception record exactly.",
    )
    parser.add_argument(
        "--exceptions-path",
        type=Path,
        default=DEFAULT_EXCEPTIONS_PATH,
        help="Version-controlled exception record path.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        return run_gate(
            output_path=args.output,
            ignored_vulnerabilities=args.ignored_vulnerabilities,
            exceptions_path=args.exceptions_path,
        )
    except PipAuditGateError as exc:
        print(f"pip-audit gate failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
