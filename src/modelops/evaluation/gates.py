from dataclasses import dataclass, field


@dataclass(frozen=True)
class GateResult:
    passed: bool
    failures: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "passed": self.passed,
            "failures": self.failures,
        }


DEFAULT_CLASSIFICATION_THRESHOLDS: dict[str, float] = {
    "accuracy": 0.90,
    "precision": 0.90,
    "recall": 0.90,
    "f1": 0.90,
}


def evaluate_metric_gates(
    metrics: dict[str, float],
    thresholds: dict[str, float] = DEFAULT_CLASSIFICATION_THRESHOLDS,
) -> GateResult:
    failures: list[str] = []

    for metric_name, minimum_value in thresholds.items():
        metric_value = metrics.get(metric_name)

        if metric_value is None:
            failures.append(f"Missing required metric: {metric_name}")
            continue

        if metric_value < minimum_value:
            failures.append(
                f"{metric_name}={metric_value:.4f} is below required minimum {minimum_value:.4f}"
            )

    return GateResult(
        passed=len(failures) == 0,
        failures=failures,
    )
