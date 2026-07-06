from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

IMAGE_ADAPTER_NAME = "image_classification"
IMAGE_CLASS_LABELS: tuple[str, str] = ("red_dominant", "blue_dominant")
IMAGE_INPUT_SIZE: tuple[int, int] = (64, 64)
IMAGE_MODEL_INPUT_NAME = "image"
IMAGE_MODEL_OUTPUT_NAME = "logits"
SUPPORTED_IMAGE_MIME_TYPES = frozenset({"image/jpeg", "image/png"})
DEFAULT_MAX_UPLOAD_BYTES = 1_048_576
DEFAULT_MAX_DECODED_PIXELS = 16_000_000


@dataclass(frozen=True)
class ImageAdapterInput:
    image: Image.Image
    encoded_byte_size: int
    content_type: str
    image_width: int
    image_height: int
    image_mode: str
