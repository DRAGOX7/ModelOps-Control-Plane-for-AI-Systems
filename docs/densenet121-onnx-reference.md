# DenseNet121 ONNX Reference Profile

The platform supports a real DenseNet121 ONNX model profile while retaining a
small deterministic fixture for offline CI. The real model must be exported or
supplied explicitly and is not bundled as a production model artifact.

## Profiles

| Profile | Purpose | Input | Labels | CI behavior |
| --- | --- | --- | --- | --- |
| `fixture` | deterministic architecture and contract tests | 64 x 64 RGB | red/blue fixture labels | default, offline |
| `real` / `densenet121` | local ImageNet reference inference | 224 x 224 RGB | supplied ImageNet labels | opt-in, artifact required |

Both profiles use the same image ModelAdapter, serving contract, monitoring
contract, route, and CPU ONNX Runtime execution. The fixture remains available
because it is small, deterministic, and does not require network access.

## Export

Install export-only dependencies in an environment where downloading the
pretrained weights is acceptable:

```powershell
python -m pip install -e ".[image,image-export]"
python scripts/export_densenet121_onnx.py
```

The script writes:

- `artifacts/models/densenet121.onnx`
- `artifacts/models/imagenet_classes.json`
- `artifacts/models/densenet121.metadata.json`

The ONNX model uses input `input`, output `logits`, dynamic batch size, and
opset 17 by default. DenseNet121 exports are commonly tens of megabytes; the
exact file size depends on exporter/runtime versions and is not assumed here.
The metadata records framework versions, preprocessing, class count, export
time, Git commit when available, and a SHA-256 checksum. Model binaries remain
ignored by Git.

## Preprocessing And Output

The real profile converts inputs to RGB, resizes/crops to 224 x 224, converts to
float32, scales to `[0, 1]`, normalizes with ImageNet mean
`[0.485, 0.456, 0.406]` and standard deviation `[0.229, 0.224, 0.225]`, then
converts HWC to NCHW. Logits use stable softmax. Responses keep the existing
image response fields and add bounded sorted `top_k` results for the real
profile; a full 1000-element probability vector is not returned by default.

Runtime is CPU-only with 0 GB GPU VRAM. No latency, throughput, or process
memory number is claimed until the optional benchmark is run on a supplied
artifact:

```powershell
python scripts/benchmark_image_model.py
```

## Registration

Validate and register locally with:

```powershell
python scripts/register_image_model.py --assign-staging
```

The script registers model name `image-classifier`, logs the ONNX artifact,
labels, metadata, preprocessing parameters, and checksum, and can assign only
the `staging` alias by default. Assigning `champion` requires both
`--promote-champion` and `--confirm-champion`; it never overwrites champion
silently.

## Template Usage And Limits

Template v2 exposes `image_model_profile=fixture|densenet121`. The default is
`fixture`, and generated CI never downloads weights. A real generated project
requires explicit model and labels paths and fails readiness when they are
missing or the metadata checksum does not match. Export dependencies are
separate from API runtime dependencies.

DenseNet121 is a reference workload, not a claim that it is optimal for every
computer-vision project. This phase does not add object detection,
segmentation, video, GPU serving, cloud deployment, or model-quality
certification.
