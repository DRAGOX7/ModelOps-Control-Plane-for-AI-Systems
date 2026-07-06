from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image


def _image_bytes(
    color: tuple[int, ...] | int,
    *,
    mode: str = "RGB",
    image_format: str = "PNG",
    size: tuple[int, int] = (32, 24),
) -> bytes:
    image = Image.new(mode, size, color)
    buffer = BytesIO()
    image.save(buffer, format=image_format)
    return buffer.getvalue()


def test_fixture_model_generates_deterministic_onnx_file(tmp_path: Path) -> None:
    from modelops.reference_workloads.image_classification.model_fixture import (
        generate_fixture_model,
    )

    model_path = tmp_path / "fixture.onnx"
    first = generate_fixture_model(model_path)
    first_bytes = model_path.read_bytes()
    second = generate_fixture_model(model_path)

    assert first == model_path
    assert second == model_path
    assert model_path.read_bytes() == first_bytes
    assert len(first_bytes) > 0


def test_adapter_predicts_red_and_blue_dominant_images(tmp_path: Path) -> None:
    from modelops.reference_workloads.image_classification.adapter import (
        ImageClassificationAdapter,
    )
    from modelops.reference_workloads.image_classification.api_contract import (
        ImageClassificationServingContract,
    )
    from modelops.reference_workloads.image_classification.model_fixture import (
        generate_fixture_model,
    )
    from modelops.reference_workloads.image_classification.schemas import (
        ImagePredictionRequest,
    )

    model_path = generate_fixture_model(tmp_path / "fixture.onnx")
    adapter = ImageClassificationAdapter(model_path=model_path)
    contract = ImageClassificationServingContract(max_upload_bytes=1024 * 1024)

    requests = [
        ImagePredictionRequest(
            content=_image_bytes((255, 0, 0), image_format="PNG"),
            content_type="image/png",
            filename="red.png",
        ),
        ImagePredictionRequest(
            content=_image_bytes((0, 0, 255), image_format="JPEG"),
            content_type="image/jpeg",
            filename="blue.jpg",
        ),
    ]
    adapter_input = [
        item for request in requests for item in contract.single_request_to_adapter_input(request)
    ]

    outputs = adapter.postprocess(adapter.predict(adapter.preprocess(adapter_input)))

    assert [output.prediction_label for output in outputs] == ["red_dominant", "blue_dominant"]
    assert outputs[0].probabilities["red_dominant"] > outputs[0].probabilities["blue_dominant"]
    assert outputs[1].probabilities["blue_dominant"] > outputs[1].probabilities["red_dominant"]


def test_adapter_reuses_cached_onnx_session(tmp_path: Path) -> None:
    from modelops.reference_workloads.image_classification.adapter import (
        ImageClassificationAdapter,
    )
    from modelops.reference_workloads.image_classification.model_fixture import (
        generate_fixture_model,
    )

    adapter = ImageClassificationAdapter(
        model_path=generate_fixture_model(tmp_path / "fixture.onnx")
    )

    first = adapter.load_model()
    second = adapter.load_model()

    assert first is second


def test_adapter_readiness_fails_when_model_is_missing(tmp_path: Path) -> None:
    from modelops.reference_workloads.image_classification.adapter import (
        ImageClassificationAdapter,
    )

    adapter = ImageClassificationAdapter(model_path=tmp_path / "missing.onnx")

    assert adapter.readiness_details()["model_loaded"] is False


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        (_image_bytes(128, mode="L"), "image/png"),
        (_image_bytes((255, 0, 0, 128), mode="RGBA"), "image/png"),
    ],
)
def test_serving_contract_converts_grayscale_and_rgba_to_rgb(
    content: bytes,
    content_type: str,
) -> None:
    from modelops.reference_workloads.image_classification.api_contract import (
        ImageClassificationServingContract,
    )
    from modelops.reference_workloads.image_classification.schemas import (
        ImagePredictionRequest,
    )

    contract = ImageClassificationServingContract()

    adapter_input = contract.single_request_to_adapter_input(
        ImagePredictionRequest(content=content, content_type=content_type)
    )

    assert adapter_input[0].image.mode == "RGB"


@pytest.mark.parametrize(
    ("content", "content_type", "message"),
    [
        (b"", "image/png", "empty"),
        (b"not an image", "image/png", "corrupted"),
        (_image_bytes((255, 0, 0)), "text/plain", "Unsupported image MIME type"),
    ],
)
def test_serving_contract_rejects_invalid_uploads(
    content: bytes,
    content_type: str,
    message: str,
) -> None:
    from modelops.reference_workloads.image_classification.api_contract import (
        ImageClassificationServingContract,
    )
    from modelops.reference_workloads.image_classification.schemas import (
        ImagePredictionRequest,
    )

    contract = ImageClassificationServingContract()

    with pytest.raises(ValueError, match=message):
        contract.single_request_to_adapter_input(
            ImagePredictionRequest(content=content, content_type=content_type)
        )


def test_serving_contract_rejects_oversized_encoded_and_decoded_images() -> None:
    from modelops.reference_workloads.image_classification.api_contract import (
        ImageClassificationServingContract,
    )
    from modelops.reference_workloads.image_classification.schemas import (
        ImagePredictionRequest,
    )

    encoded_contract = ImageClassificationServingContract(max_upload_bytes=10)
    decoded_contract = ImageClassificationServingContract(max_decoded_pixels=100)
    content = _image_bytes((255, 0, 0), size=(32, 32))

    with pytest.raises(ValueError, match="exceeds maximum upload size"):
        encoded_contract.single_request_to_adapter_input(
            ImagePredictionRequest(content=content, content_type="image/png")
        )

    with pytest.raises(ValueError, match="decoded pixel count"):
        decoded_contract.single_request_to_adapter_input(
            ImagePredictionRequest(content=content, content_type="image/png")
        )


def test_monitoring_contract_builds_observation_summary_and_drift_report() -> None:
    from modelops.reference_workloads.image_classification.adapter import (
        ImageClassificationPrediction,
    )
    from modelops.reference_workloads.image_classification.api_contract import (
        ImageClassificationServingContract,
    )
    from modelops.reference_workloads.image_classification.monitoring_contract import (
        ImageClassificationMonitoringContract,
    )
    from modelops.reference_workloads.image_classification.schemas import (
        ImagePredictionRequest,
    )

    serving_contract = ImageClassificationServingContract()
    monitoring_contract = ImageClassificationMonitoringContract()
    image_input = serving_contract.single_request_to_adapter_input(
        ImagePredictionRequest(
            content=_image_bytes((255, 0, 0)),
            content_type="image/png",
            filename="ignored-local-path.png",
        )
    )[0]

    observation = monitoring_contract.create_observation(
        request_id="request-1",
        model_name="image-classifier",
        model_alias="champion",
        model_uri="models:/image-classifier@champion",
        image_input=image_input,
        prediction_result=ImageClassificationPrediction(
            prediction=0,
            prediction_label="red_dominant",
            probabilities={"red_dominant": 0.9, "blue_dominant": 0.1},
        ),
        latency_ms=12.0,
    )
    summary = monitoring_contract.summarize_predictions([observation])
    drift = monitoring_contract.build_drift_report(records=[observation])

    assert "filename" not in observation
    assert observation["prediction_label"] == "red_dominant"
    assert observation["confidence"] == 0.9
    assert observation["mean_red"] > observation["mean_blue"]
    assert summary["total_predictions"] == 1
    assert summary["prediction_distribution"] == {"red_dominant": 1}
    assert drift["method"] == "image_fixture_channel_stats"
    assert drift["record_count"] == 1


def test_image_reference_composition_pairs_selected_contracts(tmp_path: Path) -> None:
    from modelops.reference_workloads.image_classification.composition import (
        get_image_workload_components,
    )
    from modelops.reference_workloads.image_classification.model_fixture import (
        generate_fixture_model,
    )

    components = get_image_workload_components(
        model_path=generate_fixture_model(tmp_path / "fixture.onnx")
    )

    assert components.adapter.adapter_name == "image_classification"
    assert components.serving_contract.contract_name == "image_classification"
    assert components.monitoring_contract.monitoring_name == "image_classification"
