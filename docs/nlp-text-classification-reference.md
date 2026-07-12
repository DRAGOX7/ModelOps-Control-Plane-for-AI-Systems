# NLP Text-Classification Reference Workload

The platform now includes runnable tabular, image-classification, and
text-classification reference workloads. The text classifier is a small
deterministic ONNX fixture used to validate architecture and CI, not a
production NLP model.

## Scope

- Modality: `text`
- Task: binary classification
- Runtime: ONNX Runtime on CPU
- Serving: synchronous single prediction and JSON batch
- File batch: intentionally unsupported
- Monitoring: input-length, token-count, confidence, class distribution, truncation, and unknown-token statistics

The tokenizer is deterministic and offline. It lowercases text, extracts
simple tokens, maps unknown terms to the `unknown` token, and returns padded `input_ids`
plus an `attention_mask`. The fixture model scores a small positive/negative
vocabulary, so `I love this product` and `I hate this product` are stable
validation examples.

## API

Generated text projects expose:

- `POST /v1/predictions/text`
- `POST /v1/predictions/text/batch`

Requests reject empty or whitespace-only text, enforce maximum character and
batch limits, preserve batch order, and do not write raw text to monitoring or
logs.

## Production limitations

This workload is an architecture reference, not a language model benchmark. It
does not provide semantic understanding, embeddings, multilingual quality,
model training, or semantic drift detection. A production NLP workload would
need a reviewed tokenizer/model pair, representative evaluation data,
calibration, privacy review, and domain-specific drift and quality monitoring.
