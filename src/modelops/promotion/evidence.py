"""Explicit, redacted evidence collection for promotion evaluation."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from modelops.promotion.models import PromotionEvidence, PromotionRequest
from modelops.promotion.registry import PromotionRegistry


class PromotionEvidenceCollector:
    def __init__(
        self,
        registry: PromotionRegistry,
        *,
        evaluation_report_path: str = "reports/evaluation/baseline_random_forest_val.json",
        smoke_report_path: str = "reports/evaluation/smoke_report.txt",
        drift_report_path: str = "reports/drift/latest_drift_report.json",
    ) -> None:
        self.registry = registry
        self.evaluation_report_path = Path(evaluation_report_path)
        self.smoke_report_path = Path(smoke_report_path)
        self.drift_report_path = Path(drift_report_path)

    def collect(self, request: PromotionRequest) -> PromotionEvidence:
        candidate_exists = self.registry.model_version_exists(
            request.model_name, request.candidate_version
        )
        if not candidate_exists:
            return PromotionEvidence(
                candidate_exists=False,
                evaluation_report_present=False,
                evaluation_dataset_fingerprint=None,
            )
        metadata = self.registry.version_metadata(request.model_name, request.candidate_version)
        evaluation = self._read_json(self.evaluation_report_path)
        drift = self._read_json(self.drift_report_path)
        metrics = self._metrics(evaluation)
        current_version = self.registry.alias_version(request.model_name, "champion")
        current_metrics = (
            self._metrics(evaluation) if current_version == request.candidate_version else {}
        )
        smoke_passed = self._smoke_passed()
        return PromotionEvidence(
            candidate_exists=candidate_exists,
            evaluation_report_present=evaluation is not None,
            evaluation_dataset_fingerprint=self._fingerprint(evaluation),
            metrics=metrics,
            current_champion_metrics=current_metrics,
            signature_present=self._optional_bool(metadata.get("signature_present")),
            model_schema_matches=self._optional_bool(metadata.get("model_schema_matches")),
            artifact_readable=self._optional_bool(metadata.get("artifact_readable")),
            model_checksum=self._safe_string(metadata.get("model_checksum")),
            smoke_test_passed=smoke_passed,
            drift_severity=self._safe_string(drift.get("drift_severity")) if drift else None,
            drift_insufficient_data=(
                bool(drift.get("insufficient_data")) if drift is not None else None
            ),
        )

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any] | None:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return None
        return value if isinstance(value, dict) else None

    def _smoke_passed(self) -> bool | None:
        try:
            content = self.smoke_report_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            return None
        return "completed successfully" in content.lower()

    @staticmethod
    def _metrics(report: Mapping[str, Any] | None) -> dict[str, float]:
        raw = report.get("metrics") if report else None
        if not isinstance(raw, Mapping):
            return {}
        metrics: dict[str, float] = {}
        for key, value in raw.items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                metrics[str(key)] = float(value)
        return metrics

    @staticmethod
    def _fingerprint(report: Mapping[str, Any] | None) -> str | None:
        import hashlib

        if not report:
            return None
        data = report.get("data")
        if not isinstance(data, Mapping):
            return None
        canonical = json.dumps(data, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _safe_string(value: Any) -> str | None:
        return str(value) if isinstance(value, (str, int, float)) and str(value).strip() else None

    @staticmethod
    def _optional_bool(value: Any) -> bool | None:
        return value if isinstance(value, bool) else None


EvidenceCollector = PromotionEvidenceCollector
