from __future__ import annotations

from typing import Any

import pytest

from modelops.monitoring.drift import generate_drift_report
from modelops.monitoring.summary import get_prediction_summary


def test_summary_wrapper_uses_selected_monitoring_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SpyMonitoringContract:
        def __init__(self) -> None:
            self.records_seen: list[dict[str, Any]] | None = None

        def summarize_predictions(self, records: list[dict[str, Any]]) -> dict[str, Any]:
            self.records_seen = records
            return {
                "total_predictions": len(records),
                "average_latency_ms": None,
                "prediction_distribution": {},
                "latest_timestamp_utc": None,
                "model_uri": None,
            }

    spy_contract = SpyMonitoringContract()
    records = [{"prediction": 1}]
    monkeypatch.setattr("modelops.monitoring.summary.read_prediction_logs", lambda: records)
    monkeypatch.setattr(
        "modelops.serving.adapters.get_monitoring_contract",
        lambda: spy_contract,
    )

    summary = get_prediction_summary()

    assert spy_contract.records_seen == records
    assert summary["total_predictions"] == 1


def test_drift_wrapper_uses_selected_monitoring_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SpyMonitoringContract:
        def __init__(self) -> None:
            self.called = False

        def build_drift_report(self, **kwargs: Any) -> dict[str, Any]:
            self.called = True
            return {
                "reference_data_path": str(kwargs["reference_data_path"]),
                "inference_record_count": 0,
                "checked_feature_count": 0,
                "drifted_feature_count": 0,
                "drift_detected": False,
                "drift_severity": "none",
                "insufficient_data": True,
                "method": "psi+relative_mean",
                "thresholds": {
                    "psi_low": kwargs["psi_threshold_low"],
                    "psi_high": kwargs["psi_threshold_high"],
                    "ks_p_value": kwargs["ks_p_value_threshold"],
                    "min_records": kwargs["min_records"],
                    "relative_mean_difference": 0.25,
                },
                "relative_mean_diff_threshold": 0.25,
                "drifted_features": [],
                "top_drifted_features": [],
                "feature_results": [],
            }

    spy_contract = SpyMonitoringContract()
    monkeypatch.setattr("modelops.monitoring.drift.pd.read_csv", lambda path: object())
    monkeypatch.setattr("modelops.monitoring.drift.read_prediction_logs", lambda: [])
    monkeypatch.setattr(
        "modelops.monitoring.drift.build_inference_feature_frame",
        lambda records: object(),
    )
    monkeypatch.setattr(
        "modelops.monitoring.drift.write_drift_report",
        lambda report, output_path: output_path,
    )
    monkeypatch.setattr(
        "modelops.serving.adapters.get_monitoring_contract",
        lambda: spy_contract,
    )

    report = generate_drift_report()

    assert spy_contract.called is True
    assert report["drift_detected"] is False


def test_application_composition_pairs_selected_monitoring_contract() -> None:
    from modelops.serving.adapters import get_workload_components

    adapter, serving_contract, monitoring_contract = get_workload_components()

    assert adapter.adapter_name == "tabular_breast_cancer"
    assert serving_contract.contract_name == "tabular_breast_cancer"
    assert monitoring_contract.monitoring_name == "tabular_breast_cancer"
