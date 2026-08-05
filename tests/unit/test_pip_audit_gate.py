from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT))

from scripts import run_pip_audit_gate as gate  # noqa: E402


def write_exceptions(path: Path, *, review_by: str = "2026-10-31") -> None:
    path.write_text(
        json.dumps(
            {
                "exceptions": [
                    {
                        "id": "CVE-2025-69872",
                        "package": "diskcache",
                        "justification": "No fixed version is available.",
                        "mitigation": "Review DVC and diskcache releases.",
                        "owner": "ModelOps maintainers",
                        "review_by": review_by,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


def report_with(*vulnerabilities: dict[str, object]) -> dict[str, object]:
    return {
        "dependencies": [
            {
                "name": "diskcache",
                "version": "5.6.3",
                "vulns": list(vulnerabilities),
            }
        ],
        "fixes": [],
    }


def runner_writing(
    report: object, status: int
) -> tuple[list[list[str]], Callable[[Sequence[str]], int]]:
    commands: list[list[str]] = []

    def runner(command: Sequence[str]) -> int:
        commands.append(list(command))
        output = Path(command[command.index("--output") + 1])
        output.write_text(json.dumps(report), encoding="utf-8")
        return status

    return commands, runner


def test_gate_passes_with_no_vulnerabilities(tmp_path: Path) -> None:
    exceptions_path = tmp_path / "exceptions.json"
    output_path = tmp_path / "pip-audit.json"
    write_exceptions(exceptions_path)
    commands, runner = runner_writing(report_with(), 0)

    assert (
        gate.run_gate(
            output_path=output_path,
            ignored_vulnerabilities=["CVE-2025-69872"],
            exceptions_path=exceptions_path,
            runner=runner,
        )
        == 0
    )
    assert commands[0][1:4] == ["-m", "pip_audit", "--format"]
    assert json.loads(output_path.read_text(encoding="utf-8"))["dependencies"]


def test_gate_accepts_exit_one_when_only_documented_vulnerability_is_ignored(
    tmp_path: Path,
) -> None:
    exceptions_path = tmp_path / "exceptions.json"
    write_exceptions(exceptions_path)
    _, runner = runner_writing(
        report_with({"id": "CVE-2025-69872", "aliases": [], "fix_versions": []}),
        1,
    )

    assert (
        gate.run_gate(
            output_path=tmp_path / "report.json",
            ignored_vulnerabilities=["CVE-2025-69872"],
            exceptions_path=exceptions_path,
            runner=runner,
        )
        == 0
    )


def test_gate_rejects_new_vulnerability(tmp_path: Path) -> None:
    exceptions_path = tmp_path / "exceptions.json"
    write_exceptions(exceptions_path)
    _, runner = runner_writing(
        report_with({"id": "CVE-2099-00001", "aliases": [], "fix_versions": ["9.9.9"]}),
        1,
    )

    with pytest.raises(gate.PipAuditGateError, match="CVE-2099-00001"):
        gate.run_gate(
            output_path=tmp_path / "report.json",
            ignored_vulnerabilities=["CVE-2025-69872"],
            exceptions_path=exceptions_path,
            runner=runner,
        )


def test_gate_rejects_malformed_json(tmp_path: Path) -> None:
    exceptions_path = tmp_path / "exceptions.json"
    output_path = tmp_path / "report.json"
    write_exceptions(exceptions_path)

    def runner(command: Sequence[str]) -> int:
        Path(command[command.index("--output") + 1]).write_text("not json", encoding="utf-8")
        return 1

    with pytest.raises(gate.PipAuditGateError, match="JSON report is invalid"):
        gate.run_gate(
            output_path=output_path,
            ignored_vulnerabilities=["CVE-2025-69872"],
            exceptions_path=exceptions_path,
            runner=runner,
        )


def test_gate_rejects_missing_report(tmp_path: Path) -> None:
    exceptions_path = tmp_path / "exceptions.json"
    write_exceptions(exceptions_path)

    with pytest.raises(gate.PipAuditGateError, match="did not produce"):
        gate.run_gate(
            output_path=tmp_path / "report.json",
            ignored_vulnerabilities=["CVE-2025-69872"],
            exceptions_path=exceptions_path,
            runner=lambda _: 1,
        )


def test_gate_rejects_unexpected_pip_audit_exit_status(tmp_path: Path) -> None:
    exceptions_path = tmp_path / "exceptions.json"
    write_exceptions(exceptions_path)
    _, runner = runner_writing(report_with(), 2)

    with pytest.raises(gate.PipAuditGateError, match="exit code 2"):
        gate.run_gate(
            output_path=tmp_path / "report.json",
            ignored_vulnerabilities=["CVE-2025-69872"],
            exceptions_path=exceptions_path,
            runner=runner,
        )


def test_exception_metadata_requires_all_fields_and_unexpired_review(tmp_path: Path) -> None:
    exceptions_path = tmp_path / "exceptions.json"
    write_exceptions(exceptions_path, review_by="2026-01-01")

    with pytest.raises(gate.PipAuditGateError, match="expired"):
        gate.load_exception_records(exceptions_path, today=date(2026, 7, 18))

    payload = json.loads(exceptions_path.read_text(encoding="utf-8"))
    del payload["exceptions"][0]["owner"]
    exceptions_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(gate.PipAuditGateError, match="owner"):
        gate.load_exception_records(exceptions_path, today=date(2026, 7, 18))


def test_gate_requires_exact_reviewed_exception_set(tmp_path: Path) -> None:
    exceptions_path = tmp_path / "exceptions.json"
    write_exceptions(exceptions_path)

    with pytest.raises(gate.PipAuditGateError, match="exactly match"):
        gate.run_gate(
            output_path=tmp_path / "report.json",
            ignored_vulnerabilities=[],
            exceptions_path=exceptions_path,
            runner=lambda _: 0,
        )


def test_version_controlled_exception_record_has_only_reviewed_findings() -> None:
    assert gate.load_exception_records(gate.DEFAULT_EXCEPTIONS_PATH) == {
        "CVE-2025-69872",
        "PYSEC-2026-3552",
    }
