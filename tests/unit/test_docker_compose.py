from pathlib import Path

import yaml


def test_api_service_has_healthcheck() -> None:
    compose_path = Path("docker-compose.yml")
    compose_config = yaml.safe_load(compose_path.read_text(encoding="utf-8"))

    api_healthcheck = compose_config["services"]["api"].get("healthcheck")

    assert api_healthcheck is not None
    assert api_healthcheck["test"][0] == "CMD-SHELL"
    assert "http://localhost:8000/v1/health/ready" in api_healthcheck["test"][1]
    assert api_healthcheck["interval"] == "10s"
    assert api_healthcheck["timeout"] == "5s"
    assert api_healthcheck["retries"] == 5
    assert api_healthcheck["start_period"] == "20s"


def test_api_service_has_stop_grace_period() -> None:
    compose_path = Path("docker-compose.yml")
    compose_config = yaml.safe_load(compose_path.read_text(encoding="utf-8"))

    api_service = compose_config["services"]["api"]

    assert api_service["stop_grace_period"] == "30s"
