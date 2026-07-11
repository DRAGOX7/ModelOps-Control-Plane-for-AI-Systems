# ONNX Image-Classification Reference Workload

Phase 67 adds a lightweight image-classification reference workload for the
platform and Template v2. It is deliberately small: a deterministic ONNX model
classifies synthetic images as `red_dominant` or `blue_dominant` from global RGB
channel means.

This is not a production computer-vision model. It is a reference workload used
to prove that the platform boundaries can support a non-tabular adapter,
serving contract, and monitoring contract without changing the existing
breast-cancer API behavior.

## Supported Combination

Template v2 now supports this second generated project shape:

| Setting | Value |
| --- | --- |
| `task_modality` | `image` |
| `task_type` | `classification` |
| `model_framework` | `onnx` |
| `serving_mode` | `synchronous` |
| `hardware_target` | `cpu` |
| `enable_json_batch` | `false` |
| `enable_file_batch` | `false` |
| `enable_drift_monitoring` | `true` |

The workload runs on CPU only. Expected GPU VRAM usage is **0 GB** because the
fixture uses ONNX Runtime `CPUExecutionProvider`.

## Fixture Model

The fixture generator creates a deterministic ONNX model with:

- input tensor shape: `[N, 3, 64, 64]`
- preprocessing: RGB conversion, resize to `64x64`, scale to `[0, 1]`,
  channel-first layout
- model logic: global channel means followed by a two-class linear projection
- labels: `red_dominant`, `blue_dominant`

The model is generated locally; no model download is required.

## Serving Contract

The image serving contract validates:

- JPEG and PNG MIME types only
- non-empty encoded content
- maximum encoded byte size
- maximum decoded pixel count
- corrupted or unsupported image bytes
- EXIF orientation handling
- RGB conversion for grayscale/RGBA inputs

It does not trust or persist uploaded filenames.

The generated image endpoint is a single multipart upload endpoint. JSON batch
and file batch are intentionally disabled for this reference workload.

The generated image project is also started in a clean Linux CI runner. The
runtime smoke test generates the local ONNX fixture, verifies red/blue PNG
predictions and probabilities, and rejects malformed or unsupported uploads.
See [generated-runtime-ci.md](generated-runtime-ci.md).

## Response Contract

Image prediction responses include:

- `request_id`
- `prediction`
- `prediction_label`
- `probabilities`
- `model_name`
- `model_alias`
- `model_uri`
- `image_width`
- `image_height`
- `image_mode`
- `latency_ms`

## Monitoring Contract

The monitoring contract records lightweight observation fields:

- prediction, label, probabilities, confidence
- image dimensions and mode
- red, green, and blue channel means
- inference latency

Drift reporting is intentionally simple and based on image statistics. It is
not a substitute for production CV quality monitoring, annotation review, or
dataset-shift analysis.

## Limits

- No object detection, segmentation, OCR, video, NLP, or LLM adapter is added.
- No CUDA path is implemented.
- No production DenseNet, YOLO, or transformer CV model is claimed.
- The existing tabular breast-cancer API and OpenAPI surface remain unchanged.

The generated image project receives a workload-aware CI workflow that builds
its API image, runs baseline security checks, and verifies the fixture with
red/blue, corrupt-image, and MIME rejection requests. This remains a CPU
reference workload, not deployment automation.

The concrete image reference now also supports an opt-in DenseNet121 ONNX
profile with ImageNet preprocessing and dynamic labels. The fixture remains the
default for deterministic tests and CI. See
[densenet121-onnx-reference.md](densenet121-onnx-reference.md) for export,
checksum, and registration instructions.
