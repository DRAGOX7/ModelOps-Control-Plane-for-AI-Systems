# DenseNet121 ONNX Reference Profile Design

**Goal:** Add an explicit real DenseNet121 ONNX profile to both the concrete image reference workload and Template v2 while preserving the deterministic fixture profile and the main tabular product.

The image adapter remains the single serving implementation. A profile-aware model configuration selects either the existing 64x64 two-class fixture or an explicitly supplied 224x224 DenseNet121 artifact plus ImageNet labels. Profile-specific preprocessing, label metadata, checksum validation, readiness details, and top-k postprocessing remain inside shared image workload components; routes, serving contracts, and monitoring contracts are reused.

DenseNet export and optional MLflow registration are separate scripts with separate optional dependencies. No PyTorch or torchvision imports are added to API runtime modules, no pretrained weights are downloaded during pytest or CI, and ONNX/model binaries remain ignored. Unit tests use generated or mocked 1000-logit ONNX outputs and continue to exercise the fixture path deterministically.

The template defaults to `fixture` and keeps generated CI offline. `densenet121` requires explicit model and label paths, validates those files and the positive input size, and fails clearly instead of falling back to the fixture. Real-model performance is documented only when locally measured.
