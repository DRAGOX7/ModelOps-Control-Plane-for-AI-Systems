# AI ModelOps Template

Template v2 is a Copier template for starting a local-first ModelOps project
from the architecture used by ModelOps Control Plane.

It generates fully runnable CPU reference projects for tabular classification,
a lightweight ONNX image-classification fixture, and a deterministic offline RAG
fixture. NLP production workloads, object-detection,
segmentation, video, CUDA, and production CV workloads are not implemented.

## Supported Workload

The complete generated paths currently support:

- `task_modality=tabular`, `task_type=classification`,
  `model_framework=sklearn`, `serving_mode=synchronous`, `hardware_target=cpu`
- `task_modality=image`, `task_type=classification`,
  `model_framework=onnx`, `serving_mode=synchronous`, `hardware_target=cpu`,
  `enable_json_batch=false`, `enable_file_batch=false`
- `task_modality=llm`, `task_type=generation`,
  `model_framework=deterministic`, `serving_mode=synchronous`, `hardware_target=cpu`,
  `enable_json_batch=false`, `enable_file_batch=false`

Unsupported combinations fail during generation with clear validation messages.

## Generate A Project

Install Copier if needed:

```powershell
pip install copier
```

Generate a new project from the repository root:

```powershell
copier copy templates/ai-modelops-template ../my-new-modelops-project
```

## Generated Architecture

Generated projects include:

- `configs/workload.yaml`
- `src/<package>/adapters/`
- `src/<package>/serving/contracts/`
- `src/<package>/monitoring/contracts/`
- `src/<package>/tasks/`
- `src/<package>/composition/`

The composition module explicitly pairs the selected model adapter, serving
contract, and monitoring contract. The RAG fixture exposes
`POST /v1/generation/rag` and uses a fixed in-memory keyword corpus; it does not
call an LLM provider or vector database.

Only workload-relevant files and dependencies are generated. A tabular project
contains the tabular adapter, contracts, task package, sklearn/pandas
dependencies, and JSON/CSV batch routes. An image project contains the image
adapter, contracts, task package, ONNX/image dependencies, and image prediction
routes; it does not contain tabular implementation files or batch routes. A RAG
project contains only deterministic retrieval/generation files and no model or
provider dependencies.

See [conditional rendering](../../docs/template-conditional-rendering.md) for
the generated workload matrix and pruning rules.

## Validate

From the source repository:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/validate-template.ps1
```

## Customize Per Project

- Feature schema and validation
- Training code and data loading
- Evaluation metrics and promotion gates
- Model-specific drift logic
- Sample request bodies and file-batch examples
- Model-specific documentation and screenshots
