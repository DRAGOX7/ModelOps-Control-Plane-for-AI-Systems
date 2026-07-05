# AI ModelOps Template

Template v2 is a Copier template for starting a local-first ModelOps project
from the architecture used by ModelOps Control Plane.

It generates a fully runnable tabular reference project and defines explicit
extension points for future modalities. CV, NLP, and LLM workloads are not yet
fully implemented.

## Supported Workload

The complete generated path currently supports:

- `task_modality=tabular`
- `task_type=classification`
- `model_framework=sklearn`
- `serving_mode=synchronous`
- `hardware_target=cpu`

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
contract, and monitoring contract.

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
