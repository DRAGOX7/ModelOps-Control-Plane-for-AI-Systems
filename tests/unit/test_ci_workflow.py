from pathlib import Path


def test_compose_smoke_waits_for_v1_readiness_before_k6() -> None:
    workflow = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")

    wait_step_start = workflow.index("- name: Wait for model-serving readiness")
    k6_step_start = workflow.index("- name: Run k6 API smoke load test")
    wait_step = workflow[wait_step_start:k6_step_start]

    assert "http://localhost:8000/v1/health/ready" in wait_step
    assert "http://localhost:8000/v1/predictions" not in wait_step
