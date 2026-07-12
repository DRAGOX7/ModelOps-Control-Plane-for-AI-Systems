from __future__ import annotations

from pathlib import Path

import pytest


def test_tokenizer_is_deterministic_and_tracks_truncation() -> None:
    from modelops.reference_workloads.text_classification.tokenizer import build_default_tokenizer

    tokenizer = build_default_tokenizer(max_length=2)
    result = tokenizer.tokenize("I love mystery words")

    assert result.input_ids[:2] == (2, 3)
    assert result.attention_mask[:2] == (1, 1)
    assert result.token_count == 2
    assert result.truncated is True
    assert result.unknown_token_count == 0


def test_fixture_model_predicts_positive_and_negative(tmp_path: Path) -> None:
    from modelops.reference_workloads.text_classification.adapter import TextClassificationAdapter
    from modelops.reference_workloads.text_classification.model_fixture import (
        generate_fixture_model,
    )

    adapter = TextClassificationAdapter(generate_fixture_model(tmp_path / "text.onnx"))
    validated = adapter.validate_input(["I love this product", "I hate this product"])
    predictions = adapter.postprocess(adapter.predict(adapter.preprocess(validated)))

    assert [item.label for item in predictions] == ["positive", "negative"]
    assert all(sum(item.probabilities.values()) == pytest.approx(1.0) for item in predictions)


def test_adapter_reuses_session_and_readiness_is_safe(tmp_path: Path) -> None:
    from modelops.reference_workloads.text_classification.adapter import TextClassificationAdapter
    from modelops.reference_workloads.text_classification.model_fixture import (
        generate_fixture_model,
    )

    adapter = TextClassificationAdapter(generate_fixture_model(tmp_path / "text.onnx"))
    assert adapter.load_model() is adapter.load_model()
    assert adapter.readiness_details()["model_loaded"] is True

    missing = TextClassificationAdapter(tmp_path / "missing.onnx")
    assert missing.readiness_details()["model_loaded"] is False


def test_serving_contract_rejects_invalid_text_and_file_batch() -> None:
    from modelops.reference_workloads.text_classification.api_contract import (
        TextClassificationServingContract,
    )
    from modelops.reference_workloads.text_classification.schemas import TextPredictionRequest

    contract = TextClassificationServingContract(max_characters=4, max_batch_size=1)
    with pytest.raises(ValueError, match="whitespace"):
        contract.single_request_to_adapter_input(TextPredictionRequest(text="   "))
    with pytest.raises(ValueError, match="character"):
        contract.single_request_to_adapter_input(TextPredictionRequest(text="hello"))
    with pytest.raises(NotImplementedError, match="File batch"):
        contract.file_content_to_batch_request(b"text")


def test_monitoring_does_not_store_raw_text() -> None:
    from modelops.reference_workloads.text_classification.adapter import (
        TextClassificationPrediction,
    )
    from modelops.reference_workloads.text_classification.monitoring_contract import (
        TextClassificationMonitoringContract,
    )
    from modelops.reference_workloads.text_classification.tokenizer import build_default_tokenizer

    text = "private text must not be logged"
    observation = TextClassificationMonitoringContract().create_observation(
        request_id="request-1",
        model_name="sentiment-classifier",
        model_alias="champion",
        model_uri="models:/sentiment-classifier@champion",
        text_input=build_default_tokenizer().tokenize(text),
        prediction_result=TextClassificationPrediction(
            prediction=1,
            label="positive",
            confidence=0.9,
            probabilities={"negative": 0.1, "positive": 0.9},
        ),
        latency_ms=1.0,
    )

    assert text not in str(observation)
    assert observation["label"] == "positive"
