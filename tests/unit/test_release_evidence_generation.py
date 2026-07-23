from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load_release_evidence_generator() -> ModuleType:
    module_path = ROOT / "scripts" / "generate_release_evidence.py"
    spec = importlib.util.spec_from_file_location("generate_release_evidence", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("summary", "expected"),
    [
        ("438 passed, 1 skipped, 1 warning in 1.00s", (438, 1, 1)),
        ("439 passed, 1 warning in 1.00s", (439, 0, 1)),
        ("440 passed in 1.00s", (440, 0, 0)),
    ],
)
def test_verification_summary_accepts_valid_pytest_summary_variants(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    summary: str,
    expected: tuple[int, int, int],
) -> None:
    generator = _load_release_evidence_generator()
    verification = tmp_path / "reports" / "releases" / "v0.4.0" / "verification"
    verification.mkdir(parents=True)
    (verification / "pytest.txt").write_text(summary, encoding="utf-8")
    (verification / "mypy.txt").write_text(
        "Success: no issues found in 269 source files", encoding="utf-8"
    )
    monkeypatch.setattr(generator, "ROOT", tmp_path)

    result = generator._verification_summary("0.4.0")

    assert result["pytest"] == {
        "status": "LOCALLY_VERIFIED",
        "passed": expected[0],
        "skipped": expected[1],
        "warnings": expected[2],
    }
    assert result["mypy"] == {"status": "LOCALLY_VERIFIED", "source_files": 269}


def test_verification_summary_isolated_by_release_version(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    generator = _load_release_evidence_generator()
    old_verification = tmp_path / "reports" / "releases" / "v0.4.0" / "verification"
    current_verification = tmp_path / "reports" / "releases" / "v0.4.1" / "verification"
    old_verification.mkdir(parents=True)
    current_verification.mkdir(parents=True)
    (old_verification / "pytest.txt").write_text("1 passed in 1.00s", encoding="utf-8")
    (current_verification / "pytest.txt").write_text("2 passed in 1.00s", encoding="utf-8")
    (current_verification / "mypy.txt").write_text(
        "Success: no issues found in 2 source files", encoding="utf-8"
    )
    monkeypatch.setattr(generator, "ROOT", tmp_path)

    result = generator._verification_summary("0.4.1")

    assert result["pytest"]["passed"] == 2
    assert result["mypy"]["source_files"] == 2
