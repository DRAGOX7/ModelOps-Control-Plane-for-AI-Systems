# Template Conditional Rendering

Template v2 renders only the code, dependencies, and API capabilities supported
by the selected workload. It uses Copier/Jinja conditional path segments, so
unsupported files are absent from the generated project instead of being empty
placeholders or unused scaffold code.

## Supported Workload Matrix

| Workload | Adapter and contracts | API capability | Task package | Runtime dependencies |
| --- | --- | --- | --- | --- |
| Tabular classification | `tabular.py` | single prediction, JSON batch, CSV/file batch, tabular drift | `tasks/tabular_classification/` | `pandas`, `scikit-learn`, `python-multipart` |
| Image classification | `image.py` | single image prediction, image monitoring | `tasks/image_classification/` | `onnx`, `onnxruntime`, `pillow`, `python-multipart` |

The supported tabular reference is sklearn, synchronous, and CPU-only. The
supported image reference is ONNX, synchronous, and CPU-only; JSON and file
batch are disabled for that workload.

## Pruning Rules

For a tabular project, Template v2 does not generate image adapter, serving
contract, monitoring contract, image task package, ONNX runtime dependencies,
or image prediction routes. For an image project, it does not generate tabular
adapter, serving contract, monitoring contract, tabular task package, pandas or
scikit-learn dependencies, or tabular batch routes.

The base platform and application-composition files remain shared. Composition
wires the one selected adapter, serving contract, and monitoring contract from
the generated workload manifest. This keeps generated source trees reviewable
and avoids implying unsupported multi-workload behavior.

## Validation

`scripts/validate-template.ps1` generates all four supported workload shapes. It
checks the manifest, expected and absent task files, workload-specific
dependencies, route capability pruning, unresolved templates, formatting,
tests, type checks, and Docker Compose syntax.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/validate-template.ps1
```

The template remains an early reusable scaffold. Production NLP, production
LLM/RAG, object detection, segmentation, video, CUDA, streaming, and production CV workloads are not
generated or supported.

CI also runs both generated serving paths at runtime; see
[generated-runtime-ci.md](generated-runtime-ci.md).

The rendered CI workflow follows the same capability matrix. Security and
Docker jobs are omitted when disabled, and unsupported batch or image commands
are absent from generated runtime scripts. See
[generated-project-cicd.md](generated-project-cicd.md).
