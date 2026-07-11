from __future__ import annotations

from io import BytesIO
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError

from modelops.reference_workloads.image_classification.adapter import (
    ImageClassificationPrediction,
)
from modelops.reference_workloads.image_classification.contract import (
    DEFAULT_MAX_DECODED_PIXELS,
    DEFAULT_MAX_UPLOAD_BYTES,
    IMAGE_ADAPTER_NAME,
    SUPPORTED_IMAGE_MIME_TYPES,
    ImageAdapterInput,
)
from modelops.reference_workloads.image_classification.schemas import (
    ImagePredictionRequest,
    ImagePredictionResponse,
)
from modelops.serving.contracts import ServingCapability, ServingContract


class ImageClassificationServingContract(
    ServingContract[
        ImagePredictionRequest,
        None,
        list[ImageAdapterInput],
        ImagePredictionResponse,
        None,
    ]
):
    def __init__(
        self,
        *,
        max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
        max_decoded_pixels: int = DEFAULT_MAX_DECODED_PIXELS,
    ) -> None:
        self.max_upload_bytes = max_upload_bytes
        self.max_decoded_pixels = max_decoded_pixels

    @property
    def contract_name(self) -> str:
        return IMAGE_ADAPTER_NAME

    @property
    def supported_capabilities(self) -> tuple[ServingCapability, ...]:
        return (ServingCapability.SINGLE_PREDICTION,)

    def single_request_to_adapter_input(
        self,
        request: ImagePredictionRequest,
    ) -> list[ImageAdapterInput]:
        self.require_capability(ServingCapability.SINGLE_PREDICTION)
        if request.content_type not in SUPPORTED_IMAGE_MIME_TYPES:
            raise ValueError(f"Unsupported image MIME type: {request.content_type}")
        if not request.content:
            raise ValueError("Image upload is empty.")
        if len(request.content) > self.max_upload_bytes:
            raise ValueError("Image upload exceeds maximum upload size.")

        try:
            with Image.open(BytesIO(request.content)) as raw_image:
                image = ImageOps.exif_transpose(raw_image)
                width, height = image.size
                mode = image.mode
                if width * height > self.max_decoded_pixels:
                    raise ValueError("Image decoded pixel count exceeds maximum allowed.")
                rgb_image = image.convert("RGB").copy()
        except ValueError:
            raise
        except (OSError, UnidentifiedImageError) as exc:
            raise ValueError("Image upload is corrupted or unsupported.") from exc

        return [
            ImageAdapterInput(
                image=rgb_image,
                encoded_byte_size=len(request.content),
                content_type=request.content_type,
                image_width=width,
                image_height=height,
                image_mode=mode,
            )
        ]

    def batch_request_to_adapter_input(self, request: None) -> list[ImageAdapterInput]:
        raise NotImplementedError("JSON batch is not supported for image classification.")

    def file_content_to_batch_request(self, content: bytes) -> None:
        raise NotImplementedError("File batch is not supported for image classification.")

    def serialize_single_response(self, **kwargs: Any) -> ImagePredictionResponse:
        prediction_result = kwargs["prediction_result"]
        if not isinstance(prediction_result, ImageClassificationPrediction):
            raise TypeError("prediction_result must be an ImageClassificationPrediction.")
        image_input = kwargs["image_input"]
        if not isinstance(image_input, ImageAdapterInput):
            raise TypeError("image_input must be an ImageAdapterInput.")
        return ImagePredictionResponse(
            request_id=str(kwargs["request_id"]),
            prediction=prediction_result.prediction,
            prediction_label=prediction_result.prediction_label,
            probabilities=prediction_result.probabilities,
            top_k=list(prediction_result.top_k) or None,
            model_name=str(kwargs["model_name"]),
            model_alias=str(kwargs["model_alias"]),
            model_uri=str(kwargs["model_uri"]),
            image_width=image_input.image_width,
            image_height=image_input.image_height,
            image_mode=image_input.image_mode,
            latency_ms=float(kwargs["latency_ms"]),
        )
