from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_kubernetes_readiness_decision_documents_deferment_and_triggers() -> None:
    assessment = (REPO_ROOT / "docs" / "kubernetes-readiness-assessment.md").read_text(
        encoding="utf-8"
    )

    assert "KUBERNETES_DEFERRED" in assessment
    assert "Docker Compose" in assessment
    for trigger in (
        "more than one host",
        "Independent scaling",
        "automatic recovery after host loss",
        "managed Kubernetes",
    ):
        assert trigger in assessment
