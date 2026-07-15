"""Deterministic quality and operational policy for the tabular classifier."""

from __future__ import annotations

from dataclasses import dataclass

from modelops.promotion.contracts import PromotionPolicy
from modelops.promotion.models import (
    PolicyRuleResult,
    PromotionContext,
    PromotionDecision,
    PromotionDecisionStatus,
)


@dataclass(frozen=True)
class TabularClassifierPromotionPolicy(PromotionPolicy):
    policy_id: str = "tabular-classifier-v1"
    version: str = "1.0.0"
    min_accuracy: float = 0.90
    min_precision: float = 0.90
    min_recall: float = 0.90
    min_f1: float = 0.90
    max_f1_regression: float = 0.02
    require_signature: bool = True
    require_smoke_test: bool = True
    require_manual_approval_for_champion: bool = True
    block_on_high_drift: bool = True

    def evaluate(self, context: PromotionContext) -> PromotionDecision:
        request = context.request
        evidence = context.evidence
        rules: list[PolicyRuleResult] = []
        rules.append(
            self._rule(
                "lifecycle_transition",
                request.source_alias == "candidate"
                and request.target_alias == "staging"
                or request.source_alias == "staging"
                and request.target_alias == "champion",
                True,
                "Transition is explicitly supported."
                if request.source_alias in {"candidate", "staging"}
                else "Only candidate-to-staging and staging-to-champion transitions are allowed.",
            )
        )
        rules.append(
            self._rule(
                "candidate_version_exists",
                evidence.candidate_exists,
                True,
                "Candidate version exists.",
            )
        )
        rules.append(
            self._rule(
                "evaluation_report",
                evidence.evaluation_report_present,
                True,
                "Evaluation report is available.",
            )
        )
        rules.append(
            self._rule(
                "evaluation_dataset_fingerprint",
                bool(evidence.evaluation_dataset_fingerprint),
                True,
                "Evaluation dataset fingerprint is available.",
            )
        )
        rules.append(
            self._rule(
                "artifact_readable",
                evidence.artifact_readable is True,
                True,
                "Candidate artifact is readable."
                if evidence.artifact_readable is True
                else "Candidate artifact readability evidence is missing.",
            )
        )
        rules.append(
            self._rule(
                "model_checksum",
                bool(evidence.model_checksum),
                True,
                "Candidate model checksum is available."
                if evidence.model_checksum
                else "Candidate model checksum evidence is missing.",
            )
        )
        for metric_name, threshold in (
            ("accuracy", self.min_accuracy),
            ("precision", self.min_precision),
            ("recall", self.min_recall),
            ("f1", self.min_f1),
        ):
            actual = evidence.metrics.get(metric_name)
            rules.append(
                self._rule(
                    f"min_{metric_name}",
                    actual is not None and actual >= threshold,
                    True,
                    f"{metric_name} meets the configured minimum."
                    if actual is not None and actual >= threshold
                    else f"{metric_name} is missing or below the configured minimum.",
                    actual=actual,
                    expected=threshold,
                )
            )

        if self.require_signature:
            rules.append(
                self._rule(
                    "model_signature",
                    evidence.signature_present is True,
                    True,
                    "Model signature is present."
                    if evidence.signature_present is True
                    else "Required model signature is missing.",
                )
            )
        if self.require_smoke_test:
            rules.append(
                self._rule(
                    "inference_smoke_test",
                    evidence.smoke_test_passed is True,
                    True,
                    "Inference smoke test passed."
                    if evidence.smoke_test_passed is True
                    else "Required inference smoke test is missing or failed.",
                )
            )

        rules.append(
            self._rule(
                "model_input_schema",
                evidence.model_schema_matches is True,
                True,
                "Model input schema matches the serving contract."
                if evidence.model_schema_matches is True
                else "Required model input schema evidence is missing or mismatched.",
            )
        )
        if evidence.ci_status is not None:
            rules.append(
                self._rule(
                    "ci_status",
                    evidence.ci_status.lower() == "passed",
                    True,
                    "Trusted CI evidence passed."
                    if evidence.ci_status.lower() == "passed"
                    else "Trusted CI evidence did not pass.",
                )
            )
        critical_findings = {finding.lower() for finding in evidence.security_findings}
        if critical_findings:
            has_critical = any("critical" in finding for finding in critical_findings)
            rules.append(
                self._rule(
                    "security_findings",
                    not has_critical,
                    True,
                    "No critical security findings were supplied."
                    if not has_critical
                    else "Critical security findings block promotion.",
                )
            )

        if request.target_alias == "champion" and self.block_on_high_drift:
            if evidence.drift_severity == "high":
                rules.append(
                    self._rule("drift_guard", False, True, "High drift blocks champion promotion.")
                )
            elif evidence.drift_insufficient_data:
                rules.append(
                    self._rule(
                        "drift_guard", False, False, "Insufficient drift data requires review."
                    )
                )
            else:
                rules.append(self._rule("drift_guard", True, True, "Drift guard passed."))

        if (
            evidence.current_champion_metrics.get("f1") is not None
            and evidence.metrics.get("f1") is not None
        ):
            current_f1 = evidence.current_champion_metrics["f1"]
            candidate_f1 = evidence.metrics["f1"]
            passed = candidate_f1 >= current_f1 - self.max_f1_regression
            rules.append(
                self._rule(
                    "f1_regression",
                    passed,
                    True,
                    "F1 regression is within the configured bound."
                    if passed
                    else "F1 regression exceeds the configured bound.",
                    actual=current_f1 - candidate_f1,
                    expected=self.max_f1_regression,
                )
            )

        failures = [rule.reason for rule in rules if not rule.passed and rule.required]
        review_reasons = [rule.reason for rule in rules if not rule.passed and not rule.required]
        if failures:
            status = PromotionDecisionStatus.REJECTED
            reasons = tuple(failures)
        elif review_reasons or (
            request.target_alias == "champion" and self.require_manual_approval_for_champion
        ):
            status = PromotionDecisionStatus.MANUAL_REVIEW_REQUIRED
            reasons = tuple(review_reasons) + (
                "Manual approval is required for champion promotion.",
            )
        else:
            status = PromotionDecisionStatus.APPROVED
            reasons = ("All configured promotion rules passed.",)

        return PromotionDecision(
            decision_id=context.decision_id,
            request=request,
            policy_version=self.version,
            status=status,
            reasons=reasons,
            rules=tuple(rules),
            evidence=evidence,
            evidence_fingerprint=evidence.fingerprint(),
            registry_state_fingerprint=context.registry_state_fingerprint,
            current_target_version=context.current_target_version,
            evaluated_at=context.evaluated_at,
            requester_identity=context.requester_identity,
        )

    @staticmethod
    def _rule(
        rule_id: str,
        passed: bool,
        required: bool,
        reason: str,
        *,
        actual: object = None,
        expected: object = None,
    ) -> PolicyRuleResult:
        return PolicyRuleResult(rule_id, passed, required, reason, actual, expected)
